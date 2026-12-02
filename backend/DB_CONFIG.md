# MySQL 账号库配置（hangtian）

后端登录接口优先从 MySQL 的 `hangtian.users` 表校验账号；连不上数据库时自动回退到内置演示账号，页面不会卡死。

## 1. 安装 MySQL（若尚未安装）

- Windows 推荐 MySQL Installer 或 `winget install Oracle.MySQL`
- 安装时设置 root 密码，并确认 3306 端口可访问

## 2. 初始化数据库

方式 A —— 命令行导入 SQL：

```bash
mysql -u root -p < hangtian.sql
```

方式 B —— 用 Python 脚本（可自定义连接参数）：

```bash
# 默认 root/root
python init_db.py

# 自定义
set HT_DB_PASSWORD=你的密码
python init_db.py
```

脚本只建 `hangtian` 库和 `users` 表，**不预置任何账号**。账号由用户在登录页点「注册」自行创建，或点「游客直接登录」免账号进入。

## 3. 配置后端连接

后端从环境变量读取连接参数（默认值：127.0.0.1:3306 / root / root）：

| 环境变量 | 含义 | 默认值 |
|---|---|---|
| HT_DB_HOST | 主机 | 127.0.0.1 |
| HT_DB_PORT | 端口 | 3306 |
| HT_DB_USER | 账号 | root |
| HT_DB_PASSWORD | 密码 | root |

库名固定为 `hangtian`。Windows 启动前设置：

```bash
set HT_DB_HOST=127.0.0.1
set HT_DB_PORT=3306
set HT_DB_USER=root
set HT_DB_PASSWORD=你的密码
python -m uvicorn app:app --host 127.0.0.1 --port 8000
```

## 4. 使用方式

登录页有三个入口：
- **注册**：填账号密码，点「注册」写入 `users` 表（密码 SHA-256 哈希），注册成功自动切到登录
- **登录**：用已注册账号登录
- **游客直接登录**：无需账号密码，直接进入（不写库）

如需手动加账号，密码用 SHA-256 哈希：

```bash
python -c "import hashlib; print(hashlib.sha256(b'你的密码').hexdigest())"
```

```sql
USE hangtian;
INSERT INTO users (username, password_hash, role) VALUES ('新账号', '上一步输出的哈希', '观察员');
```

## 5. 验证

```bash
# 注册（首次）
curl -X POST -H "Content-Type: application/json" -d "{\"username\":\"alice\",\"password\":\"123456\"}" http://127.0.0.1:8000/api/register

# 登录
curl -X POST -H "Content-Type: application/json" -d "{\"username\":\"alice\",\"password\":\"123456\"}" http://127.0.0.1:8000/api/login

# 游客直接登录
curl -X POST http://127.0.0.1:8000/api/guest
```

