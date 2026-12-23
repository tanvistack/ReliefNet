
from math import radians, sin, cos, sqrt, atan2


def haversine(lat1, lon1, lat2, lon2):
    """
    Calculate the approximate distance between two coordinates.

    Parameters:
        lat1, lon1: Latitude and longitude of the first location.
        lat2, lon2: Latitude and longitude of the second location.

    Returns:
        Distance in kilometres.
    """

    earth_radius = 6371.0

    # Convert degrees into radians
    lat1 = radians(float(lat1))
    lon1 = radians(float(lon1))
    lat2 = radians(float(lat2))
    lon2 = radians(float(lon2))

    # Differences between coordinates
    delta_lat = lat2 - lat1
    delta_lon = lon2 - lon1

    # Haversine calculation
    a = (
        sin(delta_lat / 2) ** 2
        + cos(lat1) * cos(lat2)
        * sin(delta_lon / 2) ** 2
    )

    # Protect against floating-point rounding errors
    a = max(0.0, min(1.0, a))

    central_angle = 2 * atan2(
        sqrt(a),
        sqrt(1 - a)
    )

    distance = earth_radius * central_angle

    return round(distance, 2)


if __name__ == "__main__":
    # Example: calculate distance between two locations
    distance = haversine(
        30.3165, 78.0322,
        30.3180, 78.0350
    )

    print("Distance:", distance, "km")
