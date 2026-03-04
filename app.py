import os
import re
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, flash
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.config['SECRET_KEY'] = 'shield-ai-super-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///shield_ai.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

# -------------------- DATABASE MODELS --------------------
class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(100), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    scans = db.relationship('ScanHistory', backref='user', lazy=True)

class ScanHistory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    company = db.Column(db.String(100))
    message = db.Column(db.Text)
    score = db.Column(db.Float)
    status = db.Column(db.String(50))
    risk_class = db.Column(db.String(20))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# -------------------- ULTRA STRICT VALIDATION --------------------

def is_valid_company_name(company):
    """
    Validate company name - must be meaningful
    """
    if not company or not company.strip():
        return True, None  # Company is optional
    
    company = company.strip()
    
    # Check if it's just a single letter
    if len(company) == 1:
        return False, "❌ INVALID COMPANY: Single letter detected. Please enter full company name."
    
    # Check if it's just random letters (e.g., "asdf", "qwerty")
    if len(company) < 3:
        return False, f"❌ INVALID COMPANY: '{company}' is too short. Please enter the full company name."
    
    # Check if it contains only valid characters
    if not re.match(r'^[a-zA-Z0-9\s\.\-&]+$', company):
        return False, "❌ INVALID COMPANY: Contains invalid characters. Use only letters, numbers, spaces, and basic punctuation."
    
    return True, None

def is_valid_internship_message(message):
    """
    EXTREMELY STRICT validation to prevent ANY fake/gibberish input
    """
    # Check if message exists
    if not message or not message.strip():
        return False, "❌ ERROR: Message cannot be empty. Please paste the complete internship offer."
    
    msg = message.strip()
    words = msg.split()
    
    # ===== STRICT VALIDATION RULES =====
    
    # RULE 1: No single characters
    if len(msg) == 1:
        return False, f"❌ ERROR: Single character '{msg}' detected. This is not a valid internship message."
    
    # RULE 2: No single words
    if len(words) == 1:
        return False, f"❌ ERROR: Single word '{words[0]}' detected. Please paste the complete internship message."
    
    # RULE 3: Minimum word count (STRICT)
    if len(words) < 15:
        return False, f"❌ ERROR: Message too short ({len(words)} words). Minimum 15 words required. You pasted: '{msg[:50]}...'"
    
    # RULE 4: Minimum character count
    if len(msg) < 100:
        return False, f"❌ ERROR: Message too short ({len(msg)} characters). Minimum 100 characters required."
    
    # RULE 5: Must contain internship keywords
    internship_keywords = [
        'intern', 'internship', 'position', 'opportunity', 'role', 
        'join', 'hiring', 'apply', 'candidate', 'student', 
        'training', 'program', 'offer', 'selection', 'interview',
        'resume', 'cv', 'application'
    ]
    
    msg_lower = msg.lower()
    found_keywords = [kw for kw in internship_keywords if kw in msg_lower]
    
    if len(found_keywords) == 0:
        return False, f"❌ ERROR: No internship-related keywords found. This doesn't appear to be an internship offer."
    
    if len(found_keywords) < 2:
        return False, f"❌ ERROR: Only 1 internship keyword found. Need at least 2. Found: {', '.join(found_keywords)}"
    
    # RULE 6: Check for gibberish (too many special characters)
    alpha_count = sum(c.isalpha() for c in msg)
    if alpha_count == 0:
        return False, "❌ ERROR: Message contains no letters. This is not a valid message."
    
    alpha_ratio = alpha_count / len(msg)
    if alpha_ratio < 0.5:
        return False, f"❌ ERROR: Message contains too many special characters ({alpha_ratio:.0%} letters). Should be at least 50% letters."
    
    # RULE 7: Check for repeated characters (spam detection)
    for i in range(len(msg) - 3):
        if msg[i] == msg[i+1] == msg[i+2] == msg[i+3]:
            return False, "❌ ERROR: Message contains repeated characters. This looks like spam."
    
    # RULE 8: Check for common test patterns
    test_patterns = ['test', 'checking', 'demo', 'sample', 'hello', 'hi', 'asdf', 'qwerty']
    msg_lower_words = set(msg_lower.split())
    if any(pattern in msg_lower_words for pattern in test_patterns) and len(words) < 20:
        return False, f"❌ ERROR: This appears to be a test message. Please paste a real internship offer."
    
    return True, "✅ Valid internship message"

# -------------------- REALISTIC FRAUD DETECTION --------------------
def analyze_message(message):
    """
    Analyze message content with realistic scoring
    FAKE messages → 85-100%
    GENUINE messages → 0-25%
    """
    msg_lower = message.lower()
    score = 0
    reasons = []
    
    # ===== CRITICAL RED FLAGS (Fake indicators) =====
    
    # 1. PAYMENT REQUESTS (Major red flag - adds 50-70 points)
    payment_patterns = [
        ('registration fee', 70),
        ('security deposit', 70),
        ('processing fee', 65),
        ('training fee', 65),
        ('joining fee', 65),
        ('pay rs', 60),
        ('pay inr', 60),
        ('money', 50),
        ('deposit', 55),
        ('bank account', 50),
        ('payment', 45),
        ('advance', 40)
    ]
    
    payment_found = False
    for pattern, points in payment_patterns:
        if pattern in msg_lower:
            score += points
            if not payment_found:
                reasons.append(f"🔴 CRITICAL: Payment request detected - '{pattern}'")
                payment_found = True
            break
    
    # 2. UNPROFESSIONAL COMMUNICATION (Adds 30-40 points)
    unprofessional = [
        ('whatsapp', 40),
        ('telegram', 40),
        ('personal number', 35),
        ('dm me', 30),
        ('inbox me', 30),
        ('contact me directly', 25)
    ]
    
    for pattern, points in unprofessional:
        if pattern in msg_lower:
            score += points
            reasons.append(f"🔴 UNPROFESSIONAL: '{pattern}' - Legitimate companies use official email")
            break
    
    # 3. PERSONAL EMAILS (Adds 35 points)
    personal_domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'hotmail.com', 'rediffmail.com']
    for domain in personal_domains:
        if f'@{domain}' in msg_lower:
            score += 35
            reasons.append(f"🔴 SUSPICIOUS: Personal email @{domain} - Legitimate companies use company domain")
            break
    
    # 4. URGENCY/SCARE TACTICS (Adds 20-30 points)
    urgency = [
        ('limited seats', 25),
        ('hurry', 20),
        ('last chance', 30),
        ('urgent', 20),
        ('immediately', 20),
        ('first come', 25),
        ('only few', 25)
    ]
    
    for pattern, points in urgency:
        if pattern in msg_lower:
            score += points
            reasons.append(f"🟠 PRESSURE TACTIC: '{pattern}' - Scammers create urgency")
            break
    
    # 5. UNREALISTIC PROMISES (Adds 25 points)
    unrealistic = [
        ('guaranteed job', 25),
        ('100% placement', 30),
        ('high salary', 20),
        ('easy money', 25),
        ('get rich', 30)
    ]
    
    for pattern, points in unrealistic:
        if pattern in msg_lower:
            score += points
            reasons.append(f"🟠 UNREALISTIC: '{pattern}' - Too good to be true")
            break
    
    # ===== POSITIVE INDICATORS (Reduce score for genuine messages) =====
    
    # Professional indicators (only reduce if NO payment requests found)
    if not payment_found:
        professional = [
            'company website',
            'official website',
            'careers page',
            'hr department',
            'human resources',
            'interview process',
            'background verification',
            'offer letter',
            'company email',
            'meet the team',
            'office address'
        ]
        
        professional_count = 0
        for pattern in professional:
            if pattern in msg_lower:
                professional_count += 1
                if professional_count == 1:
                    score = max(0, score - 15)
                    reasons.append(f"✅ PROFESSIONAL: '{pattern}' - Legitimate company practice")
                elif professional_count == 2:
                    score = max(0, score - 10)
        
        # If multiple professional indicators, it's likely genuine
        if professional_count >= 3:
            score = max(0, score - 20)
            reasons.append(f"✅ MULTIPLE PROFESSIONAL INDICATORS - This appears legitimate")
    
    # ===== FINAL SCORE ADJUSTMENTS =====
    
    # Ensure score is within realistic ranges
    if payment_found:
        # If payment requested, score should be high (85-100)
        score = min(100, max(85, score))
    elif score > 70:
        # Cap at 70 if no payment but other red flags
        score = min(70, score)
    elif score < 15 and not payment_found:
        # Genuine messages should be low (0-25)
        if len(reasons) == 0:
            reasons.append(f"✅ NO RED FLAGS DETECTED - This appears to be a genuine internship offer")
    
    # Final score bounds
    score = min(100, max(0, score))
    
    # Add final verdict with realistic ranges
    if score >= 85:
        reasons.append(f"🔴 FINAL VERDICT: FAKE ({score}%) - DO NOT PROCEED! This is a scam")
    elif score >= 70:
        reasons.append(f"🔴 FINAL VERDICT: VERY SUSPICIOUS ({score}%) - Almost certainly fake")
    elif score >= 50:
        reasons.append(f"🟠 FINAL VERDICT: SUSPICIOUS ({score}%) - Verify carefully with company")
    elif score >= 25:
        reasons.append(f"🟡 FINAL VERDICT: MEDIUM RISK ({score}%) - Some concerns, verify details")
    else:
        reasons.append(f"🟢 FINAL VERDICT: GENUINE ({score}%) - This appears to be a legitimate offer")
    
    return score, reasons

# -------------------- ROUTES --------------------
@app.route('/', methods=['GET', 'POST'])
def home():
    result = None
    
    if request.method == 'POST':
        company = request.form.get('company', '').strip()
        message = request.form.get('message', '').strip()
        
        # STEP 1: Validate company name if provided
        if company:
            is_valid_company, company_error = is_valid_company_name(company)
            if not is_valid_company:
                result = {
                    'status': 'COMPANY NAME ERROR',
                    'is_valid': False,
                    'class': 'danger',
                    'reasons': [company_error],
                    'score': 0,
                    'company': company
                }
                return render_template('index.html', result=result)
        
        # STEP 2: STRICTLY validate message
        is_valid_message, message_error = is_valid_internship_message(message)
        
        if not is_valid_message:
            result = {
                'status': 'INVALID MESSAGE',
                'is_valid': False,
                'class': 'danger',
                'reasons': [message_error],
                'score': 0,
                'company': company if company else 'Not provided'
            }
        else:
            # STEP 3: Analyze the valid message with realistic scoring
            score, reasons = analyze_message(message)
            
            # Determine risk level with realistic thresholds
            if score >= 85:
                status, css = 'FAKE - HIGH RISK', 'danger'
            elif score >= 70:
                status, css = 'VERY SUSPICIOUS', 'danger'
            elif score >= 50:
                status, css = 'SUSPICIOUS', 'warning'
            elif score >= 25:
                status, css = 'MEDIUM RISK', 'warning'
            else:
                status, css = 'GENUINE - SAFE', 'success'
            
            result = {
                'status': status,
                'is_valid': True,
                'score': score,
                'class': css,
                'reasons': reasons,
                'company': company if company else 'Not provided'
            }
            
            # Save to history if logged in
            if current_user.is_authenticated:
                try:
                    scan = ScanHistory(
                        company=company if company else 'Unknown',
                        message=message[:100] + '...',
                        score=score,
                        status=status,
                        risk_class=css,
                        user_id=current_user.id
                    )
                    db.session.add(scan)
                    db.session.commit()
                except:
                    pass
    
    return render_template('index.html', result=result)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password, password):
            login_user(user)
            flash('Login successful!', 'success')
            return redirect(url_for('home'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('home'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not email or not password:
            flash('Please fill all fields', 'danger')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters', 'danger')
            return render_template('register.html')
        
        if User.query.filter_by(email=email).first():
            flash('Email already registered', 'danger')
            return render_template('register.html')
        
        hashed_password = generate_password_hash(password)
        new_user = User(email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Registration successful! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully', 'info')
    return redirect(url_for('home'))

@app.route('/history')
@login_required
def history():
    scans = ScanHistory.query.filter_by(user_id=current_user.id)\
                             .order_by(ScanHistory.timestamp.desc())\
                             .all()
    return render_template('history.html', scans=scans)

@app.route('/delete_scan/<int:scan_id>')
@login_required
def delete_scan(scan_id):
    scan = ScanHistory.query.get_or_404(scan_id)
    if scan.user_id == current_user.id:
        db.session.delete(scan)
        db.session.commit()
        flash('Scan deleted successfully', 'success')
    return redirect(url_for('history'))

# -------------------- INIT DATABASE --------------------
with app.app_context():
    db.create_all()
    if not User.query.first():
        test_user = User(
            email='test@example.com',
            password=generate_password_hash('password123')
        )
        db.session.add(test_user)
        db.session.commit()
        print("✅ Test user created: test@example.com / password123")

if __name__ == '__main__':
    app.run(debug=True, port=5000)