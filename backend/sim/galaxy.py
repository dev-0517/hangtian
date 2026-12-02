"""太阳系星图仿真：行星轨道位置 + 月球绕地，纯圆轨道近似。"""
import math
from typing import Any

TAU = 2.0 * math.pi

# a: 轨道半长轴(AU), period: 公转周期(地球年), radius: 相对地球半径, tilt: 轨道倾角视觉偏移
PLANETS: list[dict[str, Any]] = [
    {"name": "水星", "en": "Mercury", "type": "类地行星", "a": 0.39, "period": 0.24, "radius": 0.38, "color": "#a89c90", "temp": "167°C", "phase": 0.4, "moons": 0},
    {"name": "金星", "en": "Venus", "type": "类地行星", "a": 0.72, "period": 0.62, "radius": 0.95, "color": "#e6c98a", "temp": "464°C", "phase": 1.8, "moons": 0},
    {"name": "地球", "en": "Earth", "type": "类地行星", "a": 1.00, "period": 1.00, "radius": 1.00, "color": "#4ea8de", "temp": "15°C", "phase": 3.1, "moons": 1},
    {"name": "火星", "en": "Mars", "type": "类地行星", "a": 1.52, "period": 1.88, "radius": 0.53, "color": "#d96b4a", "temp": "-63°C", "phase": 5.0, "moons": 2},
    {"name": "木星", "en": "Jupiter", "type": "气态巨行星", "a": 5.20, "period": 11.86, "radius": 11.21, "color": "#d9a679", "temp": "-110°C", "phase": 2.2, "moons": 95},
    {"name": "土星", "en": "Saturn", "type": "气态巨行星", "a": 9.58, "period": 29.46, "radius": 9.45, "color": "#e3c98f", "temp": "-140°C", "phase": 4.6, "moons": 146},
    {"name": "天王星", "en": "Uranus", "type": "冰巨星", "a": 19.2, "period": 84.0, "radius": 4.01, "color": "#8fd3dc", "temp": "-195°C", "phase": 0.9, "moons": 28},
    {"name": "海王星", "en": "Neptune", "type": "冰巨星", "a": 30.1, "period": 164.8, "radius": 3.88, "color": "#4f6fd0", "temp": "-200°C", "phase": 3.7, "moons": 16},
    {"name": "冥王星", "en": "Pluto", "type": "矮行星", "a": 39.5, "period": 248.0, "radius": 0.19, "color": "#b6aaa0", "temp": "-229°C", "phase": 5.6, "moons": 5},
]


class GalaxySim:
    def __init__(self) -> None:
        self.time = 0.0          # 仿真时间，单位：地球年
        self.running = True
        self.speed = 2.0         # 每年 / 秒
        self.selected = 2        # 默认选中地球

    def reset(self) -> None:
        self.time = 0.0

    def select(self, index: int) -> None:
        self.selected = max(0, min(len(PLANETS) - 1, int(index)))

    def set_speed(self, value: float) -> None:
        self.speed = max(0.1, min(20.0, float(value)))

    def step(self, dt_real: float) -> None:
        if self.running:
            self.time += dt_real * self.speed

    def get_state(self) -> dict:
        planets = []
        for i, p in enumerate(PLANETS):
            angle = (self.time / p["period"] * TAU + p["phase"]) % TAU
            planets.append({
                "id": i,
                "name": p["name"],
                "en": p["en"],
                "type": p["type"],
                "a": p["a"],
                "period": p["period"],
                "radius": p["radius"],
                "color": p["color"],
                "temp": p["temp"],
                "moons": p["moons"],
                "angle": round(angle, 4),
                "x": round(p["a"] * math.cos(angle), 4),
                "y": round(p["a"] * math.sin(angle), 4),
                "distanceKm": round(p["a"] * 149_597_870.7),
            })

        earth = planets[2]
        moon_angle = (self.time / 0.0748 * TAU + 1.2) % TAU
        moon = {
            "x": round(earth["x"] + 0.045 * math.cos(moon_angle), 4),
            "y": round(earth["y"] + 0.045 * math.sin(moon_angle), 4),
        }
        return {
            "time": round(self.time, 3),
            "running": self.running,
            "speed": self.speed,
            "selected": self.selected,
            "planets": planets,
            "moon": moon,
        }
