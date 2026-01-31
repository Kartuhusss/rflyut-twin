# geo_mapper.py
import math
from dataclasses import dataclass
from typing import Tuple

# WGS84 constants
_A = 6378137.0
_F = 1.0 / 298.257223563
_E2 = _F * (2.0 - _F)


def _deg2rad(d: float) -> float:
    return d * math.pi / 180.0


def geodetic_to_ecef(lat_deg: float, lon_deg: float, h_m: float) -> Tuple[float, float, float]:
    lat = _deg2rad(lat_deg)
    lon = _deg2rad(lon_deg)

    sin_lat = math.sin(lat)
    cos_lat = math.cos(lat)
    sin_lon = math.sin(lon)
    cos_lon = math.cos(lon)

    N = _A / math.sqrt(1.0 - _E2 * sin_lat * sin_lat)

    x = (N + h_m) * cos_lat * cos_lon
    y = (N + h_m) * cos_lat * sin_lon
    z = (N * (1.0 - _E2) + h_m) * sin_lat
    return x, y, z


def ecef_to_ned(
    x: float, y: float, z: float,
    lat0_deg: float, lon0_deg: float,
    x0: float, y0: float, z0: float
) -> Tuple[float, float, float]:
    """
    Convert ECEF (x,y,z) to local NED w.r.t. reference (lat0, lon0, ecef0).
    Returns (north, east, down) in meters.
    """
    lat0 = _deg2rad(lat0_deg)
    lon0 = _deg2rad(lon0_deg)

    dx = x - x0
    dy = y - y0
    dz = z - z0

    sin_lat = math.sin(lat0)
    cos_lat = math.cos(lat0)
    sin_lon = math.sin(lon0)
    cos_lon = math.cos(lon0)

    # ECEF->NED rotation
    n = -sin_lat * cos_lon * dx - sin_lat * sin_lon * dy + cos_lat * dz
    e = -sin_lon * dx + cos_lon * dy
    d = -cos_lat * cos_lon * dx - cos_lat * sin_lon * dy - sin_lat * dz
    return n, e, d


@dataclass
class GeoAirsimMapper:
    """
    Maps GPS (lat, lon, alt) to AirSim NED xyz.
    - Anchor GPS: (lat0, lon0, alt0)
    - Anchor AirSim: (x0, y0, z0)
    """
    lat0: float
    lon0: float
    alt0: float
    airsim_x0: float = 0.0
    airsim_y0: float = 0.0
    airsim_z0: float = 0.0

    def __post_init__(self):
        self._ecef0 = geodetic_to_ecef(self.lat0, self.lon0, self.alt0)

    def gps_to_airsim(self, lat: float, lon: float, alt: float) -> Tuple[float, float, float]:
        x, y, z = geodetic_to_ecef(lat, lon, alt)
        n, e, d = ecef_to_ned(x, y, z, self.lat0, self.lon0, *self._ecef0)
        # AirSim NED + anchor offset
        return (self.airsim_x0 + n, self.airsim_y0 + e, self.airsim_z0 + d)
