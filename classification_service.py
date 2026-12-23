
from machine_learning.predict import predict_category


def classify_emergency(description):
    """
    Classify an emergency description using the trained ML model.

    Returns:
        Dictionary containing predicted category and confidence.
    """

    if not isinstance(description, str) or not description.strip():
        raise ValueError("Please provide an emergency description.")

    prediction = predict_category(description)

    return {
        "category": prediction["category"],
        "confidence": prediction["confidence"]
    }


if __name__ == "__main__":
    example = "Two people injured in a road accident"

    try:
        result = classify_emergency(example)
        print("Description:", example)
        print("Category:", result["category"])
        print("Confidence:", result["confidence"], "%")
    except (FileNotFoundError, ValueError) as error:
        print("Could not classify emergency:", error)
