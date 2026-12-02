# MySQL 账号库配置（hangtian）

后端注册 / 登录全部读写 MySQL 的 `hangtian.users` 表；连不上数据库时返回 503，页面显示错误提示（不回退到任何内置账号）。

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

脚本只建 `hangtian` 库和 `users` 表，**不预置任何账号**。账号由用户在登录页自行注册。
表含 `username` / `phone` / `email` 三个唯一标识列；老库首次启动会自动 `ALTER TABLE` 补上 `phone`、`email` 两列，无需手动迁移。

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

登录页有「登录 / 注册」两个模式，注册时可选三种方式：

| 方式 | 前端传参 | 校验规则 |
| --- | --- | --- |
| 账号 | `kind: "account"` | 2-32 个字符 |
| 手机号 | `kind: "phone"` | `1[3-9]` 开头的 11 位大陆手机号 |
| 邮箱 | `kind: "email"` | 含 `@` 且带域名后缀 |

- **注册**：选方式 → 填标识 + 密码，写入 `users` 表（密码 SHA-256 哈希），成功后自动切到登录
- **登录**：一个输入框通吃，填账号 / 手机号 / 邮箱均可，后端按 `username OR phone OR email` 查库
- 三种标识全局唯一，同一个值不能既作账号又作手机号重复注册

接口统一用 `identity` 字段（兼容旧的 `username` 字段）：

```bash
# 手机号注册
curl -X POST -H "Content-Type: application/json" \
  -d "{\"identity\":\"13800138000\",\"password\":\"123456\",\"kind\":\"phone\"}" \
  http://127.0.0.1:8000/api/register

# 邮箱注册
curl -X POST -H "Content-Type: application/json" \
  -d "{\"identity\":\"a@example.com\",\"password\":\"123456\",\"kind\":\"email\"}" \
  http://127.0.0.1:8000/api/register

# 登录（三种标识都能用）
curl -X POST -H "Content-Type: application/json" \
  -d "{\"identity\":\"13800138000\",\"password\":\"123456\"}" \
  http://127.0.0.1:8000/api/login
```

如需手动加账号，密码用 SHA-256 哈希：

```bash
python -c "import hashlib; print(hashlib.sha256(b'你的密码').hexdigest())"
```

```sql
USE hangtian;
INSERT INTO users (username, phone, email, password_hash, role)
VALUES ('新账号', NULL, NULL, '上一步输出的哈希', '观察员');
```

## 5. 验证

```bash
# 数据库里看已注册用户
mysql -u root -p -e "SELECT id, username, phone, email, role FROM hangtian.users;"
```

