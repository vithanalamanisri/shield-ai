"""
Train the ML model for internship fraud detection
Run this file first to create model.pkl and vectorizer.pkl
"""
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
import pickle
import os

print("Training Internship Fraud Detection Model...")

# Expanded dataset with more realistic examples
data = {
    "message": [
        # FAKE MESSAGES (Label = 1)
        "Pay registration fee of Rs 2000 to confirm your internship position",
        "Urgent payment required for your internship certificate and offer letter",
        "Please deposit security deposit of Rs 5000 for laptop and training",
        "Send money for processing your internship application immediately",
        "Pay Rs 2500 for training materials and join our WhatsApp group",
        "Transfer Rs 1500 as registration fee to block your seat",
        "Kindly pay the processing fee to receive your offer letter",
        "Join our Telegram group and pay Rs 1000 for internship guidance",
        "Pay through Google Pay or PhonePe to confirm your selection",
        "Send advance payment for stipend processing and documentation",
        
        # GENUINE MESSAGES (Label = 0)
        "Congratulations on your selection for internship at our company",
        "We are impressed with your resume and would like to schedule an interview",
        "Your application has been shortlisted for the internship position",
        "Please visit our office for a personal interview next week",
        "We would like to discuss your internship opportunity further",
        "Your profile matches our requirements for the internship role",
        "Please share your availability for a telephonic interview",
        "We are pleased to offer you an internship at our organization",
        "Kindly confirm your interest in joining our internship program",
        "Please bring your documents for verification on the interview day"
    ],
    "label": [1,1,1,1,1,1,1,1,1,1, 0,0,0,0,0,0,0,0,0,0]  # 1=Fake, 0=Genuine
}

# Create DataFrame
df = pd.DataFrame(data)

# Initialize and train vectorizer
vectorizer = TfidfVectorizer(
    max_features=1000,
    stop_words='english',
    ngram_range=(1, 2)  # Use both unigrams and bigrams
)

# Transform messages
X = vectorizer.fit_transform(df["message"])
y = df["label"]

# Train model
model = MultinomialNB(alpha=0.5)  # Add smoothing
model.fit(X, y)

# Save models
with open("model.pkl", "wb") as f:
    pickle.dump(model, f)
    
with open("vectorizer.pkl", "wb") as f:
    pickle.dump(vectorizer, f)

print("✅ Model training complete!")
print(f"Model saved: model.pkl")
print(f"Vectorizer saved: vectorizer.pkl")
print(f"Training samples: {len(df)} messages")
print("\nTest the model by running: python model.py")