
from algorithms.distance import haversine


def calculate_distance(
    source_latitude,
    source_longitude,
    destination_latitude,
    destination_longitude
):
    """
    Calculate approximate straight-line distance in kilometres
    between an emergency and a resource.
    """

    return haversine(
        source_latitude,
        source_longitude,
        destination_latitude,
        destination_longitude
    )


def get_distance_label(distance_km):
    """Return a readable distance label."""

    distance_km = float(distance_km)

    if distance_km < 1:
        return f"{distance_km * 1000:.0f} metres"

    return f"{distance_km:.2f} km"


if __name__ == "__main__":
    distance = calculate_distance(
        30.3165, 78.0322,
        30.3180, 78.0350
    )

    print("Distance:", get_distance_label(distance))
