
def calculate_priority(description, people_affected):
    """
    Calculate a demonstration priority score between 0 and 100.

    Returns:
        (score, level)
    """

    description = description.lower().strip()
    people_affected = int(people_affected)

    if people_affected < 1:
        raise ValueError("People affected must be at least 1.")

    score = 30

    critical_keywords = [
        "unconscious",
        "not breathing",
        "severe bleeding",
        "life-threatening",
        "trapped"
    ]

    high_keywords = [
        "injured",
        "accident",
        "fire",
        "flood",
        "urgent",
        "rescue"
    ]

    if any(word in description for word in critical_keywords):
        score += 45
    elif any(word in description for word in high_keywords):
        score += 25

    if people_affected >= 20:
        score += 20
    elif people_affected >= 10:
        score += 15
    elif people_affected >= 5:
        score += 10
    elif people_affected >= 2:
        score += 5

    score = min(100, score)

    if score >= 80:
        level = "Critical"
    elif score >= 60:
        level = "High"
    elif score >= 40:
        level = "Medium"
    else:
        level = "Low"

    return score, level


if __name__ == "__main__":
    examples = [
        ("Two people injured in a road accident", 2),
        ("An unconscious person needs urgent help", 1),
        ("A family needs supplies", 4)
    ]

    for description, people in examples:
        score, level = calculate_priority(description, people)
        print(description)
        print("Score:", score, "| Priority:", level)
        print()
