
from pathlib import Path

import joblib


MODEL_PATH = (
    Path(__file__).resolve().parent
    / "emergency_classifier.joblib"
)


def load_model():
    """Load the trained emergency classifier."""

    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Model not found. Run "
            "'python -m machine_learning.train_classifier' first."
        )

    return joblib.load(MODEL_PATH)


def predict_category(description):
    """
    Predict an emergency category.

    Returns:
        Dictionary containing category and confidence percentage.
    """

    description = description.strip()

    if not description:
        raise ValueError("Emergency description cannot be empty.")

    model = load_model()

    category = model.predict([description])[0]

    probabilities = model.predict_proba([description])[0]
    confidence = float(max(probabilities)) * 100

    return {
        "category": category,
        "confidence": round(confidence, 2)
    }


if __name__ == "__main__":
    examples = [
        "Two people injured in a road accident",
        "Flood water entered our house",
        "Family needs temporary shelter",
        "Fire broke out in a building",
        "Rescue team needed for trapped people"
    ]

    for description in examples:
        result = predict_category(description)

        print("\nDescription:", description)
        print("Predicted category:", result["category"])
        print("Confidence:", result["confidence"], "%")
