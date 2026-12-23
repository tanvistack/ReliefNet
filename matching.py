
def calculate_matching_score(
    distance_km,
    capacity,
    people_needed
):
    """
    Calculate a matching score from 0 to 100.

    Higher score means a better match.
    Resource type and availability must be validated separately.
    """

    distance_km = max(0.0, float(distance_km))
    capacity = max(0, int(capacity))
    people_needed = max(1, int(people_needed))

    # Nearby resources receive higher scores.
    distance_score = max(0.0, 100.0 - (distance_km * 5))

    # Reward resources that have sufficient spare capacity.
    capacity_ratio = capacity / people_needed
    capacity_score = min(100.0, capacity_ratio * 50.0)

    # Combine both scores.
    final_score = (
        0.70 * distance_score
        + 0.30 * capacity_score
    )

    return round(max(0.0, min(100.0, final_score)), 2)


def rank_resources(resources, people_needed):
    """
    Rank a list of eligible resource dictionaries.

    Each resource must contain:
    distance_km and capacity.
    """

    ranked = []

    for resource in resources:
        item = dict(resource)

        item["score"] = calculate_matching_score(
            distance_km=item["distance_km"],
            capacity=item["capacity"],
            people_needed=people_needed
        )

        ranked.append(item)

    ranked.sort(
        key=lambda resource: resource["score"],
        reverse=True
    )

    return ranked


if __name__ == "__main__":
    sample_resources = [
        {
            "name": "Medical Team A",
            "distance_km": 2.0,
            "capacity": 5
        },
        {
            "name": "Medical Team B",
            "distance_km": 1.0,
            "capacity": 2
        },
        {
            "name": "Medical Team C",
            "distance_km": 5.0,
            "capacity": 10
        }
    ]

    results = rank_resources(
        sample_resources,
        people_needed=2
    )

    print("Ranked resources:")

    for position, resource in enumerate(results, start=1):
        print(
            position,
            resource["name"],
            "- Score:",
            resource["score"]
        )
