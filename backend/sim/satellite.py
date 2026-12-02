"""卫星轨道仿真：二体开普勒轨道 + 星历 + 地面轨迹。"""
import math
from typing import Any

MU = 398600.4418          # 地心引力常数 km^3/s^2
R_EARTH = 6371.0          # 地球平均半径 km
OMEGA_EARTH = 7.2921159e-5  # 地球自转角速度 rad/s


def _norm_lon(deg: float) -> float:
    return (deg + 180.0) % 360.0 - 180.0


class SatelliteSim:
    DEFAULT_CONFIG: dict[str, float] = {
        "perigee_alt": 400.0,
        "eccentricity": 0.01,
        "inclination": 51.6,
        "raan": 30.0,
        "arg_perigee": 0.0,
        "mean_anomaly": 0.0,
        "time_scale": 60.0,
    }

    def __init__(self) -> None:
        self.config = dict(self.DEFAULT_CONFIG)
        self.reset()

    def reset(self, config: dict[str, Any] | None = None) -> None:
        if config:
            for key in self.DEFAULT_CONFIG:
                if key in config:
                    self.config[key] = float(config[key])
        c = self.config
        self.e = min(0.85, max(0.0, c["eccentricity"]))
        self.rp = R_EARTH + c["perigee_alt"]
        self.a = self.rp / (1.0 - self.e)
        self.ra = self.a * (1.0 + self.e)
        self.n = math.sqrt(MU / self.a ** 3)
        self.period = 2.0 * math.pi / self.n
        self.time = 0.0
        self.running = True
        self.ground_track: list[list[float]] = []
        self._track_acc = 0.0
        self.orbit_path = self._build_orbit_path()
        self._update_position()

    def _build_orbit_path(self) -> list[list[float]]:
        points = []
        for i in range(129):
            E = 2.0 * math.pi * i / 128.0
            x, y, z = self._eci_from_E(E)
            points.append([round(x, 1), round(y, 1), round(z, 1)])
        return points

    def _eci_from_E(self, E: float) -> tuple[float, float, float]:
        c = self.config
        e = self.e
        nu = 2.0 * math.atan2(math.sqrt(1 + e) * math.sin(E / 2),
                              math.sqrt(1 - e) * math.cos(E / 2))
        r = self.a * (1.0 - e * math.cos(E))
        xp, yp = r * math.cos(nu), r * math.sin(nu)

        O = math.radians(c["raan"])
        w = math.radians(c["arg_perigee"])
        i = math.radians(c["inclination"])
        cO, sO = math.cos(O), math.sin(O)
        cw, sw = math.cos(w), math.sin(w)
        ci, si = math.cos(i), math.sin(i)

        x = (cO * cw - sO * sw * ci) * xp + (-cO * sw - sO * cw * ci) * yp
        y = (sO * cw + cO * sw * ci) * xp + (-sO * sw + cO * cw * ci) * yp
        z = (sw * si) * xp + (cw * si) * yp
        return x, y, z

    def _solve_kepler(self, M: float) -> float:
        E = M
        for _ in range(10):
            delta = (E - self.e * math.sin(E) - M) / (1.0 - self.e * math.cos(E))
            E -= delta
            if abs(delta) < 1e-10:
                break
        return E

    def _update_position(self) -> None:
        M = (math.radians(self.config["mean_anomaly"]) + self.n * self.time) % (2.0 * math.pi)
        E = self._solve_kepler(M)
        self.position = self._eci_from_E(E)
        self.r = math.sqrt(sum(v * v for v in self.position))
        self.speed = math.sqrt(MU * (2.0 / self.r - 1.0 / self.a))
        self.lat = math.degrees(math.asin(self.position[2] / self.r))
        self.lon = _norm_lon(
            math.degrees(math.atan2(self.position[1], self.position[0]))
            - math.degrees(OMEGA_EARTH * self.time)
        )

    def step(self, dt_real: float) -> None:
        if not self.running:
            return
        sim_dt = dt_real * self.config["time_scale"]
        self.time += sim_dt
        self._update_position()
        self._track_acc += sim_dt
        if self._track_acc >= 25.0:
            self._track_acc = 0.0
            self.ground_track.append([round(self.lon, 2), round(self.lat, 2)])
            if len(self.ground_track) > 240:
                self.ground_track.pop(0)

    def get_state(self) -> dict:
        return {
            "time": round(self.time, 1),
            "running": self.running,
            "altitude": round(self.r - R_EARTH, 1),
            "speed": round(self.speed, 3),
            "lat": round(self.lat, 3),
            "lon": round(self.lon, 3),
            "period": round(self.period, 1),
            "apogee": round(self.ra - R_EARTH, 1),
            "perigee": round(self.rp - R_EARTH, 1),
            "eccentricity": round(self.e, 4),
            "inclination": round(self.config["inclination"], 1),
            "revolutions": round(self.time / self.period, 3),
            "position": [round(v, 1) for v in self.position],
            "orbitPath": self.orbit_path,
            "groundTrack": self.ground_track,
        }
