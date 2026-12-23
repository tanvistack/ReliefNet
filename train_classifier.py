
from pathlib import Path

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline


BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "emergency_classifier.joblib"


# Small demonstration dataset for the academic prototype.
TRAINING_DATA = [
    ("two people injured in a road accident", "Medical"),
    ("an unconscious person needs medical help", "Medical"),
    ("someone has severe bleeding", "Medical"),
    ("urgent ambulance needed for injured person", "Medical"),
    ("elderly person needs urgent medical attention", "Medical"),

    ("flood water entered our house", "Flood"),
    ("heavy flooding in the village", "Flood"),
    ("river water is rising near homes", "Flood"),
    ("streets are submerged in flood water", "Flood"),
    ("people trapped due to flooding", "Flood"),

    ("family needs temporary shelter", "Shelter"),
    ("many people are homeless after the disaster", "Shelter"),
    ("need tents for displaced families", "Shelter"),
    ("people need a safe place to stay", "Shelter"),
    ("provide temporary housing after evacuation", "Shelter"),

    ("fire broke out in a building", "Fire"),
    ("smoke and flames coming from a house", "Fire"),
    ("building fire needs an emergency response", "Fire"),
    ("fire spreading near residential homes", "Fire"),
    ("urgent firefighting assistance required", "Fire"),

    ("rescue team needed for trapped people", "Rescue"),
    ("people are stuck under debris", "Rescue"),
    ("help evacuate people from the building", "Rescue"),
    ("person trapped after a collapse", "Rescue"),
    ("search and rescue support required", "Rescue"),

    ("people need drinking water and food", "Food_Water"),
    ("emergency food supplies required", "Food_Water"),
    ("need clean water for affected families", "Food_Water"),
    ("distribute packaged meals to residents", "Food_Water"),
    ("food and water shortage after the disaster", "Food_Water"),

    ("road is blocked by fallen trees", "Infrastructure"),
    ("bridge damaged after the storm", "Infrastructure"),
    ("electricity supply has been disrupted", "Infrastructure"),
    ("damaged road needs repair", "Infrastructure"),
    ("power lines are down in the area", "Infrastructure"),
]


def train_model():
    """Train and save the emergency text classifier."""

    descriptions = [item[0] for item in TRAINING_DATA]
    categories = [item[1] for item in TRAINING_DATA]

    model = Pipeline([
        (
            "tfidf",
            TfidfVectorizer(
                lowercase=True,
                ngram_range=(1, 2)
            )
        ),
        (
            "classifier",
            LogisticRegression(
                max_iter=1000,
                random_state=42
            )
        )
    ])

    model.fit(descriptions, categories)

    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(model, MODEL_PATH)

    print("Emergency classifier trained successfully.")
    print("Categories:", sorted(set(categories)))
    print("Model saved to:", MODEL_PATH)
    print("Training samples:", len(descriptions))
    print("Note: this small dataset is for demonstration only.")


if __name__ == "__main__":
    train_model()
