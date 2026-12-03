"""火箭发射仿真：垂直上升 + 两级分离 + 简易气动/重力模型。"""
import math
from typing import Any

G0 = 9.80665
EARTH_R = 6_371_000.0
KARMAN_KM = 100.0  # 卡门线：大气层与太空边界

# 大气分层（高度 km，名称）
ATMOSPHERE_LAYERS = [
    (0, 12, "对流层", "TROPOSPHERE"),
    (12, 50, "平流层", "STRATOSPHERE"),
    (50, 85, "中间层", "MESOSPHERE"),
    (85, KARMAN_KM, "热层", "THERMOSPHERE"),
]


def atmosphere_at(alt_km: float) -> dict:
    """根据高度返回当前大气分层与进入太空状态。"""
    for lo, hi, name, en in ATMOSPHERE_LAYERS:
        if alt_km < hi:
            return {"name": name, "en": en, "in_space": False, "boundary_km": hi}
    return {"name": "外太空", "en": "OUTER SPACE", "in_space": True, "boundary_km": KARMAN_KM}


class RocketSim:
    DEFAULT_CONFIG: dict[str, float] = {
        "dry_mass": 25000.0,       # 总干质量 kg（一级 18000 + 二级/载荷 7000）
        "stage1_fuel": 35000.0,    # 一级燃料 kg（约 300km 亚轨道弹道）
        "stage2_fuel": 2500.0,     # 二级燃料 kg
        "stage1_thrust": 9.0e5,    # 一级海平面推力 N
        "stage2_thrust": 1.5e5,    # 二级真空推力 N
        "isp1": 300.0,             # 一级比冲 s
        "isp2": 348.0,             # 二级比冲 s
        "drag_coeff": 0.35,
        "area": 12.0,              # 迎风面积 m^2
        "time_scale": 8.0,         # 仿真加速倍率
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
        self.stage1_dry = c["dry_mass"] * 0.72
        self.stage2_dry = c["dry_mass"] * 0.28
        self.time = 0.0
        self.altitude = 0.0
        self.velocity = 0.0
        self.stage = 1
        self.fuel = c["stage1_fuel"]
        self.throttle = 1.0
        self.running = False
        self.phase = "READY"
        self.apogee = 0.0
        self.max_q = 0.0
        self.events: list[dict] = []
        self.history: list[dict] = []
        self.debris: list[dict] = []          # 分离的残骸（级间/整流罩）
        self.model = "cz5"                     # 当前火箭型号 id
        self.payload = "试验卫星"              # 载荷名称
        self._karman_logged = False            # 是否已记录突破卡门线
        self._sample_acc = 0.0
        self._log("系统就绪，等待点火指令")

    def _log(self, text: str) -> None:
        self.events.append({"t": round(self.time, 1), "text": text})
        if len(self.events) > 60:
            self.events.pop(0)

    def _attitude(self) -> tuple[float, float]:
        if self.phase in ("READY", "LANDED"):
            return 90.0, 0.0
        pitch = max(55.0, 90.0 - min(35.0, self.time * 0.28))
        aoa = 0.0 if self.phase in ("COAST", "DESCENT") else max(0.0, 2.2 * math.sin(self.time / 3.5))
        return round(pitch, 1), round(aoa, 1)

    def launch(self) -> None:
        if self.phase in ("READY", "LANDED"):
            if self.phase == "LANDED":
                self.reset()
            self.running = True
            self.phase = "IGNITION"
            self._log("点火！T+0  liftoff")
        elif self.running:
            self.running = False
            self._log("暂停仿真")

    def set_throttle(self, value: float) -> None:
        self.throttle = max(0.0, min(1.0, value))

    def set_model(self, model_id: str, payload: str = "") -> None:
        """设置火箭型号与载荷名称，用于前端差异化外观与入轨标记。"""
        self.model = model_id
        if payload:
            self.payload = payload

    def step(self, dt_real: float) -> None:
        if not self.running:
            return
        sim_dt = dt_real * self.config["time_scale"]
        steps = max(1, math.ceil(sim_dt / 0.05))
        h = sim_dt / steps
        for _ in range(steps):
            if not self.running:
                break
            self._integrate(h)
            self._sample_acc += h
            if self._sample_acc >= 0.5:
                self._sample_acc = 0.0
                self._sample()

    def _integrate(self, h: float) -> None:
        c = self.config
        self.time += h

        mass = self.stage2_dry + self.fuel + (self.stage1_dry if self.stage == 1 else 0.0)
        thrust = (c["stage1_thrust"] if self.stage == 1 else c["stage2_thrust"]) * self.throttle
        isp = c["isp1"] if self.stage == 1 else c["isp2"]

        rho = 1.225 * math.exp(-self.altitude / 8500.0)
        g = G0 * (EARTH_R / (EARTH_R + self.altitude)) ** 2
        drag = 0.5 * rho * self.velocity * abs(self.velocity) * c["drag_coeff"] * c["area"]
        accel = (thrust / mass if self.fuel > 0 else 0.0) - g - drag / mass

        self.velocity += accel * h
        self.altitude += self.velocity * h
        if self.altitude < 0.0:
            self.altitude = 0.0
            self.velocity = 0.0

        fuel_before = self.fuel
        if self.fuel > 0:
            self.fuel = max(0.0, self.fuel - thrust / (isp * G0) * h)

        q = 0.5 * rho * self.velocity ** 2
        self.max_q = max(self.max_q, q)
        self.apogee = max(self.apogee, self.altitude)

        alt_km = self.altitude / 1000.0
        if not self._karman_logged and alt_km >= KARMAN_KM:
            self._karman_logged = True
            self._log(f"突破卡门线 {KARMAN_KM:.0f}km，进入太空")
            # 整流罩抛弃，形成伴随残骸
            self.debris.append({"t": round(self.time, 1), "alt": round(alt_km, 2), "kind": "fairing"})

        if self.phase == "IGNITION" and self.time > 2.0:
            self.phase = "ASCENT"
            self._log("一级持续工作，姿态正常")

        if fuel_before > 0 and self.fuel <= 0:
            if self.stage == 1:
                self.stage = 2
                self.fuel = c["stage2_fuel"]
                self.phase = "ASCENT"
                self._log(f"级间分离 T+{self.time:.1f}s，二级点火")
                # 一级箭体分离后开始坠落
                self.debris.append({"t": round(self.time, 1), "alt": round(self.altitude / 1000.0, 2), "kind": "stage1"})
            else:
                self.phase = "COAST"
                self._log("二级燃尽，进入滑行段")

        if self.velocity <= 0 and self.altitude > 0 and self.phase in ("COAST", "DESCENT"):
            self.phase = "DESCENT"

        if self.altitude <= 0 and self.time > 1.0:
            self.phase = "LANDED"
            self.running = False
            self._log(f"着陆，飞行结束 T+{self.time:.1f}s")

    def _sample(self) -> None:
        pitch, aoa = self._attitude()
        self.history.append({
            "t": round(self.time, 1),
            "alt": round(self.altitude / 1000.0, 2),
            "vel": round(self.velocity, 1),
            "pitch": pitch,
            "aoa": aoa,
        })
        if len(self.history) > 800:
            self.history.pop(0)

    def get_state(self) -> dict:
        c = self.config
        rho = 1.225 * math.exp(-self.altitude / 8500.0)
        q = 0.5 * rho * self.velocity ** 2
        temperature = 288.15 - 0.0065 * min(self.altitude, 11000.0)
        sound_speed = 340.3 * math.sqrt(max(temperature, 200.0) / 288.15)
        mass = self.stage2_dry + self.fuel + (self.stage1_dry if self.stage == 1 else 0.0)
        thrust = (c["stage1_thrust"] if self.stage == 1 else c["stage2_thrust"]) * self.throttle
        pitch, aoa = self._attitude()
        return {
            "time": round(self.time, 1),
            "altitude": round(self.altitude, 1),
            "velocity": round(self.velocity, 1),
            "fuel": round(self.fuel, 1),
            "fuelPct": round(self.fuel / (c["stage1_fuel"] if self.stage == 1 else c["stage2_fuel"]) * 100, 1),
            "stage": self.stage,
            "phase": self.phase,
            "running": self.running,
            "throttle": round(self.throttle, 2),
            "accel": round((thrust / mass if self.fuel > 0 else 0.0) / G0, 2),
            "dynamicPressure": round(q, 1),
            "maxQ": round(self.max_q, 1),
            "mach": round(abs(self.velocity) / sound_speed, 2),
            "apogee": round(self.apogee / 1000.0, 2),
            "pitch": pitch,
            "aoa": aoa,
            "atmosphere": atmosphere_at(self.altitude / 1000.0),
            "karmanKm": KARMAN_KM,
            "inOrbit": self.altitude / 1000.0 >= KARMAN_KM,
            "model": self.model,
            "payload": self.payload,
            "debris": self.debris[-8:],
            "history": self.history,
            "events": self.events[-12:],
        }
