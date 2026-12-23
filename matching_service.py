
from database.db import get_db
from algorithms.distance import haversine
from algorithms.matching import calculate_matching_score


def find_matching_resources(emergency):
    """
    Find eligible resources and rank them by matching score.

    emergency can be a dictionary or a SQLite Row.
    """

    db = get_db()

    required_type = emergency["required_resource_type"]
    people_needed = int(emergency["people_affected"])
    emergency_lat = float(emergency["latitude"])
    emergency_lon = float(emergency["longitude"])

    resources = db.execute(
        """
        SELECT *
        FROM Resources
        WHERE resource_type = ?
          AND availability = 'Available'
          AND status = 'Available'
          AND capacity >= ?
        """,
        (required_type, people_needed)
    ).fetchall()

    matches = []

    for resource in resources:
        distance = haversine(
            emergency_lat,
            emergency_lon,
            resource["latitude"],
            resource["longitude"]
        )

        score = calculate_matching_score(
            distance_km=distance,
            capacity=resource["capacity"],
            people_needed=people_needed
        )

        matches.append({
            "resource_id": resource["id"],
            "name": resource["name"],
            "resource_type": resource["resource_type"],
            "capacity": resource["capacity"],
            "distance_km": distance,
            "score": score,
            "reason": (
                f"Correct resource type, available status, "
                f"sufficient capacity, distance {distance} km."
            )
        })

    matches.sort(
        key=lambda resource: resource["score"],
        reverse=True
    )

    return matches
