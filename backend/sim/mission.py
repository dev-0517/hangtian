"""航天任务控制台：任务清单、指令解析与事件日志。"""
from datetime import datetime
from typing import Any, Callable


class MissionSim:
    def __init__(
        self,
        on_launch: Callable[[], None] | None = None,
        on_abort: Callable[[], None] | None = None,
        on_reset: Callable[[], None] | None = None,
    ) -> None:
        self.on_launch = on_launch
        self.on_abort = on_abort
        self.on_reset = on_reset
        self.reset()

    def reset(self) -> None:
        self.tasks: list[dict] = [
            {"id": 1, "name": "发射前系统检查", "status": "DONE", "progress": 100},
            {"id": 2, "name": "载荷与遥测自检", "status": "DONE", "progress": 100},
            {"id": 3, "name": "一级推进段监测", "status": "ACTIVE", "progress": 0},
            {"id": 4, "name": "级间分离确认", "status": "PENDING", "progress": 0},
            {"id": 5, "name": "卫星入轨验证", "status": "PENDING", "progress": 0},
            {"id": 6, "name": "地面站链路建立", "status": "PENDING", "progress": 0},
        ]
        self.log: list[dict] = []
        self.emit("INFO", "任务控制中心已上线，输入 HELP 查看指令")

    def emit(self, level: str, text: str) -> None:
        self.log.append({
            "time": datetime.now().strftime("%H:%M:%S"),
            "level": level,
            "text": text,
        })
        if len(self.log) > 120:
            self.log.pop(0)

    def _task(self, tid: int) -> dict | None:
        return next((t for t in self.tasks if t["id"] == tid), None)

    def sync(self, rocket: dict, satellite: dict) -> None:
        """根据仿真状态推进任务进度。"""
        if rocket["running"] and rocket["phase"] in ("ASCENT", "IGNITION"):
            t = self._task(3)
            if t:
                t["status"] = "ACTIVE"
                t["progress"] = min(100, round(min(rocket["time"] / 150.0, 1.0) * 100))
        if rocket["stage"] >= 2:
            t = self._task(4)
            if t and t["status"] == "PENDING":
                t["status"] = "DONE"
                t["progress"] = 100
                self.emit("SUCCESS", "级间分离确认完成，二级工作正常")
        if satellite["revolutions"] >= 0.25:
            t = self._task(5)
            if t and t["status"] == "PENDING":
                t["status"] = "DONE"
                t["progress"] = 100
                self.emit("SUCCESS", "卫星入轨验证通过，轨道参数正常")
        if satellite["revolutions"] >= 0.6:
            t = self._task(6)
            if t and t["status"] == "PENDING":
                t["status"] = "DONE"
                t["progress"] = 100
                self.emit("SUCCESS", "地面站链路已建立，遥测下传正常")

    def command(self, raw: str) -> dict:
        text = raw.strip()
        if not text:
            return {"ok": False, "reply": "空指令"}
        self.emit("CMD", f"> {text}")
        parts = text.split()
        cmd = parts[0].upper()

        if cmd == "HELP":
            reply = ("可用指令: HELP | STATUS | LAUNCH | ABORT | RESET | "
                     "TASK ADD <名称> | TASK START <ID> | TASK DONE <ID> | CLEAR")
        elif cmd == "STATUS":
            done = sum(1 for t in self.tasks if t["status"] == "DONE")
            reply = f"任务进度 {done}/{len(self.tasks)}，运行正常"
        elif cmd == "LAUNCH":
            if self.on_launch:
                self.on_launch()
            reply = "已下发发射指令"
            self.emit("WARN", "发射指令已下发")
        elif cmd == "ABORT":
            if self.on_abort:
                self.on_abort()
            reply = "紧急中止已执行"
            self.emit("WARN", "任务紧急中止")
        elif cmd == "RESET":
            self.reset()
            if self.on_reset:
                self.on_reset()
            reply = "系统已复位"
        elif cmd == "CLEAR":
            self.log = [self.log[-1]] if self.log else []
            reply = "日志已清空"
        elif cmd == "TASK" and len(parts) >= 3:
            action, arg = parts[1].upper(), parts[2]
            if action == "ADD":
                tid = max((t["id"] for t in self.tasks), default=0) + 1
                self.tasks.append({"id": tid, "name": " ".join(parts[2:]), "status": "PENDING", "progress": 0})
                reply = f"已添加任务 #{tid}"
            else:
                tid = int(arg) if arg.isdigit() else -1
                t = self._task(tid)
                if not t:
                    reply = f"未找到任务 #{arg}"
                else:
                    t["status"] = {"START": "ACTIVE", "DONE": "DONE"}.get(action, t["status"])
                    t["progress"] = 100 if action == "DONE" else t["progress"]
                    reply = f"任务 #{tid} 状态更新为 {t['status']}"
        else:
            reply = f"未知指令: {cmd}，输入 HELP 查看帮助"

        self.emit("INFO", reply)
        return {"ok": True, "reply": reply}

    def get_state(self) -> dict:
        done = sum(1 for t in self.tasks if t["status"] == "DONE")
        return {
            "tasks": self.tasks,
            "log": self.log[-40:],
            "progress": round(done / len(self.tasks) * 100) if self.tasks else 0,
            "done": done,
            "total": len(self.tasks),
        }
