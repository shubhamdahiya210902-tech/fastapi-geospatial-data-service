from math import asin, cos, radians, sin, sqrt


EARTH_RADIUS_KM = 6371.0088


def haversine_distance_km(
    origin_latitude: float,
    origin_longitude: float,
    target_latitude: float,
    target_longitude: float,
) -> float:
    """Calculate great-circle distance between two latitude/longitude pairs."""

    origin_latitude_rad = radians(origin_latitude)
    target_latitude_rad = radians(target_latitude)
    latitude_delta = radians(target_latitude - origin_latitude)
    longitude_delta = radians(target_longitude - origin_longitude)

    a = (
        sin(latitude_delta / 2) ** 2
        + cos(origin_latitude_rad)
        * cos(target_latitude_rad)
        * sin(longitude_delta / 2) ** 2
    )
    c = 2 * asin(sqrt(a))
    return EARTH_RADIUS_KM * c
