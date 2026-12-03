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

# 近地轨道航天器：空间站、舱段、货运/载人飞船、望远镜。
# a: 相对地球的可视化轨道半径（星图缩放后展示，单位 AU），period: 绕地周期(地球年)，phase: 初始相位
SPACECRAFT: list[dict[str, Any]] = [
    {"name": "天宫空间站", "en": "Tiangong", "type": "空间站", "a": 0.006, "period": 0.00018,
     "radius": 1.0, "color": "#5fd0ff", "phase": 0.5, "kind": "station",
     "desc": "中国空间站，由天和核心舱 + 问天/梦天实验舱组成，倾角 41.5°。"},
    {"name": "天和核心舱", "en": "Tianhe", "type": "核心舱", "a": 0.0052, "period": 0.00015,
     "radius": 0.8, "color": "#8fd3dc", "phase": 2.4, "kind": "module",
     "desc": "中国空间站的管理和控制中心。"},
    {"name": "问天实验舱", "en": "Wentian", "type": "实验舱", "a": 0.0056, "period": 0.00016,
     "radius": 0.75, "color": "#7fe3c4", "phase": 4.1, "kind": "module",
     "desc": "以生命科学实验为主的空间站舱段。"},
    {"name": "梦天实验舱", "en": "Mengtian", "type": "实验舱", "a": 0.0056, "period": 0.00016,
     "radius": 0.75, "color": "#a9c4ff", "phase": 5.6, "kind": "module",
     "desc": "以微重力科学实验为主的空间站舱段。"},
    {"name": "神舟飞船", "en": "Shenzhou", "type": "载人飞船", "a": 0.0046, "period": 0.00013,
     "radius": 0.6, "color": "#ffd479", "phase": 1.2, "kind": "ship",
     "desc": "中国载人天地往返运输系统。"},
    {"name": "天舟货船", "en": "Tianzhou", "type": "货运飞船", "a": 0.0044, "period": 0.00012,
     "radius": 0.6, "color": "#ffb26b", "phase": 3.3, "kind": "ship",
     "desc": "中国空间站货运补给飞船。"},
    {"name": "国际空间站", "en": "ISS", "type": "空间站", "a": 0.0072, "period": 0.00022,
     "radius": 1.0, "color": "#e0e8f0", "phase": 0.9, "kind": "station",
     "desc": "低地球轨道最大的载人空间设施，倾角 51.6°。"},
    {"name": "哈勃望远镜", "en": "Hubble", "type": "空间望远镜", "a": 0.0038, "period": 0.00011,
     "radius": 0.5, "color": "#c9a7ff", "phase": 5.0, "kind": "satellite",
     "desc": "美国 NASA 太空望远镜，轨道高度约 540km。"},
    {"name": "星链卫星", "en": "Starlink", "type": "通信卫星", "a": 0.0032, "period": 0.00009,
     "radius": 0.45, "color": "#9fe8ff", "phase": 2.8, "kind": "satellite",
     "desc": "SpaceX 低轨互联网星座，规模化批量部署。"},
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

        # 近地航天器：绕地球公转（叠加在地球位置上）
        spacecraft = []
        for i, s in enumerate(SPACECRAFT):
            angle = (self.time / s["period"] * TAU + s["phase"]) % TAU
            spacecraft.append({
                "id": i,
                "name": s["name"], "en": s["en"], "type": s["type"],
                "kind": s["kind"], "color": s["color"], "radius": s["radius"],
                "desc": s["desc"], "a": s["a"], "angle": round(angle, 4),
                "x": round(earth["x"] + s["a"] * math.cos(angle), 5),
                "y": round(earth["y"] + s["a"] * math.sin(angle), 5),
            })

        return {
            "time": round(self.time, 3),
            "running": self.running,
            "speed": self.speed,
            "selected": self.selected,
            "planets": planets,
            "moon": moon,
            "spacecraft": spacecraft,
        }
