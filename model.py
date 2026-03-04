"""
Model prediction module for internship fraud detection
"""
import pickle
import os

# Load models with error handling
def load_models():
    """Load the trained model and vectorizer"""
    try:
        if os.path.exists("model.pkl") and os.path.exists("vectorizer.pkl"):
            with open("model.pkl", "rb") as f:
                model = pickle.load(f)
            with open("vectorizer.pkl", "rb") as f:
                vectorizer = pickle.load(f)
            return model, vectorizer
        else:
            print("⚠️ Model files not found. Please run train_model.py first")
            return None, None
    except Exception as e:
        print(f"⚠️ Error loading models: {e}")
        return None, None

# Load models globally
model, vectorizer = load_models()

def predict_message(message):
    """
    Predict if a message is fake (1) or genuine (0)
    Returns: (prediction, probability_percentage)
    """
    if model is None or vectorizer is None:
        # Return default values if model not loaded
        return 0, 25.0
    
    try:
        # Transform the message
        X = vectorizer.transform([message])
        
        # Get prediction
        prediction = model.predict(X)[0]
        
        # Get probability
        probabilities = model.predict_proba(X)[0]
        
        # Probability of being fake (class 1)
        if len(probabilities) > 1:
            probability = probabilities[1] * 100
        else:
            probability = 0.0
            
        return int(prediction), round(float(probability), 2)
        
    except Exception as e:
        print(f"⚠️ Prediction error: {e}")
        return 0, 0.0

# Test function
if __name__ == "__main__":
    print("Testing the model...")
    
    test_messages = [
        "Pay registration fee of Rs 2000 for internship",
        "Congratulations! You are selected for internship at Google"
    ]
    
    for msg in test_messages:
        pred, prob = predict_message(msg)
        result = "FAKE" if pred == 1 else "GENUINE"
        print(f"\nMessage: {msg}")
        print(f"Result: {result} (Confidence: {prob}%)")