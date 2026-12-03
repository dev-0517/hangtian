"""航天模拟数据中心：FastAPI + WebSocket 实时推送。"""
import asyncio
import hashlib
import json
import os
import re
import secrets
import time
from pathlib import Path
from urllib.request import Request, urlopen

from fastapi import Body, FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from sim import (
    RocketSim, SatelliteSim, MissionSim, GalaxySim,
    ROCKETS, LAUNCHES, SATELLITES,
)

app = FastAPI(title="Aerospace Sim API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

rocket = RocketSim()
satellite = SatelliteSim()
galaxy = GalaxySim()


def _abort() -> None:
    rocket.running = False
    if rocket.phase not in ("READY", "LANDED"):
        rocket.phase = "DESCENT"


mission = MissionSim(
    on_launch=rocket.launch,
    on_abort=_abort,
    on_reset=lambda: (rocket.reset(), satellite.reset()),
)
connections: set[WebSocket] = set()


def snapshot() -> dict:
    r = rocket.get_state()
    s = satellite.get_state()
    mission.sync(r, s)
    return {"rocket": r, "satellite": s, "mission": mission.get_state(), "galaxy": galaxy.get_state()}


@app.get("/api/state")
def get_state() -> dict:
    return snapshot()


@app.get("/api/facts")
def get_facts() -> dict:
    return {"rockets": ROCKETS, "launches": LAUNCHES, "satellites": SATELLITES}


# 账号：全部存 MySQL 的 hangtian.users；不预置任何账号，用户自行注册
DB_CFG = {
    "host": os.getenv("HT_DB_HOST", "127.0.0.1"),
    "port": int(os.getenv("HT_DB_PORT", "3306")),
    "user": os.getenv("HT_DB_USER", "root"),
    "password": os.getenv("HT_DB_PASSWORD", "root"),
    "database": "hangtian",
    "charset": "utf8mb4",
}


def _connect():
    import pymysql
    return pymysql.connect(**DB_CFG)


def _init_users_table() -> bool:
    """确保库表存在；返回是否成功。"""
    import pymysql
    cfg = {k: v for k, v in DB_CFG.items() if k != "database"}
    try:
        conn = pymysql.connect(**cfg)
        try:
            with conn.cursor() as cur:
                cur.execute("CREATE DATABASE IF NOT EXISTS hangtian DEFAULT CHARACTER SET utf8mb4")
                cur.execute("USE hangtian")
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS users (
                      id INT AUTO_INCREMENT PRIMARY KEY,
                      username VARCHAR(64) NOT NULL UNIQUE,
                      phone VARCHAR(20) NULL UNIQUE,
                      email VARCHAR(120) NULL UNIQUE,
                      password_hash CHAR(64) NOT NULL,
                      role VARCHAR(32) NOT NULL DEFAULT '观察员',
                      created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
                """)
                cur.execute("""
                    SELECT COLUMN_NAME FROM information_schema.COLUMNS
                    WHERE TABLE_SCHEMA = 'hangtian' AND TABLE_NAME = 'users'
                """)
                cols = {r[0] for r in cur.fetchall()}
                if "phone" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN phone VARCHAR(20) NULL UNIQUE")
                if "email" not in cols:
                    cur.execute("ALTER TABLE users ADD COLUMN email VARCHAR(120) NULL UNIQUE")
        finally:
            conn.close()
        return True
    except Exception:
        return False


PHONE_RE = re.compile(r"^1[3-9]\d{9}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
KINDS = {"account", "phone", "email"}


def _identity(body: dict) -> str:
    return str(body.get("identity") or body.get("username") or "").strip()


def _check_identity(kind: str, value: str) -> str | None:
    if kind == "phone" and not PHONE_RE.match(value):
        return "手机号格式不正确（需 11 位大陆手机号）"
    if kind == "email" and not EMAIL_RE.match(value):
        return "邮箱格式不正确"
    if kind == "account" and not (2 <= len(value) <= 32):
        return "账号需 2-32 个字符"
    return None


# 验证码（Spug 推送助手）：完整调用 URL 含模板编码，从环境变量读取，切勿写入前端。
# 未配置对应 URL 时自动进入演示模式：不真正发送，验证码随响应返回，方便本地验收。
SPUG_SMS_URL = os.getenv("SPUG_SMS_URL", "").strip()
SPUG_MAIL_URL = os.getenv("SPUG_MAIL_URL", "").strip()
SMS_TTL = 300  # 验证码有效期 5 分钟
_SMS_CODES: dict[str, tuple[str, float]] = {}  # target -> (code, 过期时间戳)


def _post_spug(url: str, payload: dict) -> tuple[bool, str]:
    if not url:
        return True, "demo"
    try:
        body = json.dumps(payload).encode("utf-8")
        req = Request(url, data=body,
                      headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("code") == 200:
            return True, data.get("request_id", "")
        return False, str(data.get("msg", "发送失败"))
    except Exception as exc:
        return False, str(exc)


def _check_code(target: str, code: str) -> bool:
    item = _SMS_CODES.get(target)
    if not item:
        return False
    real_code, expire = item
    if time.time() > expire or str(code).strip() != real_code:
        _SMS_CODES.pop(target, None)
        return False
    _SMS_CODES.pop(target, None)
    return True


@app.post("/api/code/send")
def code_send(body: dict = Body(...)) -> dict:
    """统一发码：手机号走短信，邮箱走邮件。"""
    target = str(body.get("target") or body.get("phone") or body.get("identity") or "").strip()
    is_mail = EMAIL_RE.match(target) is not None
    if not is_mail and not PHONE_RE.match(target):
        return JSONResponse(status_code=400, content={"ok": False, "error": "请输入正确的手机号或邮箱"})
    url = SPUG_MAIL_URL if is_mail else SPUG_SMS_URL
    code = f"{secrets.randbelow(900000) + 100000}"
    payload = ({"to": target, "scene": "登录验证", "code": code, "minute": "5"}
               if is_mail else {"to": target, "code": code})
    ok, info = _post_spug(url, payload)
    if not ok:
        return JSONResponse(status_code=502, content={"ok": False, "error": f"验证码发送失败：{info}"})
    _SMS_CODES[target] = (code, time.time() + SMS_TTL)
    data = {"ok": True, "msg": "验证码已发送"}
    if not url:
        data["demo_code"] = code  # 演示模式直接回传，便于验收
    return data


@app.post("/api/sms/send")
def sms_send(body: dict = Body(...)) -> dict:
    """兼容旧接口：只接受手机号。"""
    body = dict(body)
    body["target"] = body.get("phone") or body.get("identity") or ""
    result = code_send(body)
    return result


@app.post("/api/register")
def register(body: dict = Body(...)) -> dict:
    kind = str(body.get("kind") or "account").strip()
    if kind not in KINDS:
        kind = "account"
    identity = _identity(body)
    password = str(body.get("password", ""))
    if not identity or (kind == "account" and not password):
        return JSONResponse(status_code=400, content={"ok": False, "error": "账号和密码不能为空"})
    # 手机号/邮箱注册免密码：用验证码验证归属，密码随机生成，之后用验证码登录
    if kind in ("phone", "email") and not password:
        password = secrets.token_hex(16)
    err = _check_identity(kind, identity)
    if err:
        return JSONResponse(status_code=400, content={"ok": False, "error": err})
    if kind in ("phone", "email") and not _check_code(identity, str(body.get("code", ""))):
        label = "手机号" if kind == "phone" else "邮箱"
        return JSONResponse(status_code=400, content={"ok": False, "error": f"{label}验证码错误或已过期"})
    if not _init_users_table():
        return JSONResponse(status_code=503, content={"ok": False, "error": "数据库未连接，请检查 MySQL"})
    try:
        conn = _connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT id FROM users WHERE username = %s OR phone = %s OR email = %s",
                    (identity, identity, identity),
                )
                if cur.fetchone():
                    label = {"account": "账号", "phone": "手机号", "email": "邮箱"}[kind]
                    return JSONResponse(status_code=400, content={"ok": False, "error": f"该{label}已注册"})
                cur.execute(
                    "INSERT INTO users (username, phone, email, password_hash, role) "
                    "VALUES (%s, %s, %s, %s, %s)",
                    (
                        identity,
                        identity if kind == "phone" else None,
                        identity if kind == "email" else None,
                        hashlib.sha256(password.encode("utf-8")).hexdigest(),
                        "观察员",
                    ),
                )
            conn.commit()
        finally:
            conn.close()
    except Exception:
        return JSONResponse(status_code=503, content={"ok": False, "error": "注册失败，请稍后重试"})
    return {"ok": True, "username": identity, "role": "观察员", "kind": kind}


@app.post("/api/login")
def login(body: dict = Body(...)) -> dict:
    identity = _identity(body)
    password = str(body.get("password", ""))
    by_code = str(body.get("method", "")) in ("sms", "mail") or bool(body.get("code"))
    if by_code and not (PHONE_RE.match(identity) or EMAIL_RE.match(identity)):
        return JSONResponse(status_code=400, content={"ok": False, "error": "验证码登录需使用手机号或邮箱"})
    if not by_code and not password:
        return JSONResponse(status_code=400, content={"ok": False, "error": "密码不能为空"})
    if not _init_users_table():
        return JSONResponse(status_code=503, content={"ok": False, "error": "数据库未连接，请检查 MySQL"})
    try:
        conn = _connect()
        try:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT password_hash, role, username FROM users "
                    "WHERE username = %s OR phone = %s OR email = %s LIMIT 1",
                    (identity, identity, identity),
                )
                row = cur.fetchone()
        finally:
            conn.close()
    except Exception:
        return JSONResponse(status_code=503, content={"ok": False, "error": "数据库未连接，请检查 MySQL"})

    if not row:
        return JSONResponse(status_code=401, content={"ok": False, "error": "账号或密码错误"})
    if by_code:
        if not _check_code(identity, str(body.get("code", ""))):
            return JSONResponse(status_code=401, content={"ok": False, "error": "验证码错误或已过期"})
    elif row[0] != hashlib.sha256(password.encode("utf-8")).hexdigest():
        return JSONResponse(status_code=401, content={"ok": False, "error": "账号或密码错误"})
    return {"ok": True, "username": row[2], "role": row[1], "source": "mysql"}


@app.post("/api/guest")
def guest_login() -> dict:
    """游客直接登录，不查库、不写库。"""
    return {"ok": True, "username": "guest", "role": "观察员", "source": "guest"}


@app.post("/api/rocket/preset")
def rocket_preset(body: dict = Body(...)) -> dict:
    preset = next((r for r in ROCKETS if r["id"] == body.get("id")), None)
    if not preset:
        return JSONResponse(status_code=404, content={"ok": False, "error": "未知火箭型号"})
    rocket.reset(preset["sim"])
    rocket.set_model(preset["id"], preset.get("name", ""))
    return {"ok": True, "id": preset["id"], "name": preset["name"]}


@app.post("/api/satellite/preset")
def satellite_preset(body: dict = Body(...)) -> dict:
    preset = next((s for s in SATELLITES if s["id"] == body.get("id")), None)
    if not preset:
        return JSONResponse(status_code=404, content={"ok": False, "error": "未知卫星"})
    satellite.reset({
        "perigee_alt": preset["alt"],
        "eccentricity": preset["ecc"],
        "inclination": preset["inc"],
        "time_scale": 60,
    })
    return {"ok": True, "id": preset["id"], "name": preset["name"]}


@app.post("/api/rocket/launch")
def rocket_launch() -> dict:
    rocket.launch()
    return {"ok": True, "running": rocket.running}


@app.post("/api/rocket/reset")
def rocket_reset(config: dict = Body(default={})) -> dict:
    rocket.reset(config)
    return {"ok": True}


@app.post("/api/rocket/throttle")
def rocket_throttle(body: dict = Body(...)) -> dict:
    rocket.set_throttle(float(body.get("value", 1.0)))
    return {"ok": True, "throttle": rocket.throttle}


@app.post("/api/satellite/config")
def satellite_config(config: dict = Body(...)) -> dict:
    satellite.reset(config)
    return {"ok": True}


@app.post("/api/satellite/toggle")
def satellite_toggle() -> dict:
    satellite.running = not satellite.running
    return {"ok": True, "running": satellite.running}


@app.post("/api/mission/command")
def mission_command(body: dict = Body(...)) -> dict:
    return mission.command(str(body.get("command", "")))


@app.post("/api/galaxy/select")
def galaxy_select(body: dict = Body(...)) -> dict:
    galaxy.select(int(body.get("index", 0)))
    return {"ok": True, "selected": galaxy.selected}


@app.post("/api/galaxy/config")
def galaxy_config(body: dict = Body(...)) -> dict:
    if "speed" in body:
        galaxy.set_speed(body["speed"])
    if "running" in body:
        galaxy.running = bool(body["running"])
    if body.get("reset"):
        galaxy.reset()
    return {"ok": True, "speed": galaxy.speed, "running": galaxy.running}


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket) -> None:
    await ws.accept()
    connections.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        connections.discard(ws)


async def ticker() -> None:
    """10Hz 推进仿真并向所有客户端广播。"""
    while True:
        rocket.step(0.1)
        satellite.step(0.1)
        galaxy.step(0.1)
        payload = snapshot()
        if connections:
            stale = []
            for ws in list(connections):
                try:
                    await asyncio.wait_for(ws.send_json(payload), timeout=0.2)
                except Exception:
                    stale.append(ws)
            for ws in stale:
                connections.discard(ws)
        await asyncio.sleep(0.1)


@app.on_event("startup")
async def startup() -> None:
    asyncio.create_task(ticker())


# 构建后的前端可直接由后端托管（兼容本地 backend/ 结构与容器 /app 结构）
_base = Path(__file__).resolve().parent
_candidates = [_base.parent / "frontend" / "dist", _base / "frontend" / "dist"]
_dist = next((p for p in _candidates if p.is_dir()), None)
if _dist is not None:
    from fastapi.staticfiles import StaticFiles

    app.mount("/", StaticFiles(directory=str(_dist), html=True), name="frontend")
