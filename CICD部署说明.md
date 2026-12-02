# aerospace-sim 自动化部署实现步骤

> 参考「康膳 SmartDiet」部署方案改造。开发者只需 `git push`，GitHub Actions 云端构建镜像推送到阿里云 ACR，ECS 定时检测镜像 digest，发现更新自动拉取、只重建 app、健康检查、失败回滚。
> 文中凭证均以 `<占位符>` 表示，切勿提交到代码仓库。

---

## 一、方案总览

| 角色 | 位置 | 职责 |
| --- | --- | --- |
| 开发者 | 本地 | 改代码、commit、push 到 main（唯一手动操作） |
| GitHub Actions | 云端 | 监听 push，`docker build`（Node 构建前端 + Python 后端），推 ACR |
| 阿里云 ACR | 镜像仓库 | 存 `latest` + commit tag |
| ECS | `121.41.191.122:8000` | 每 2 分钟轮询 digest，自动拉取/重启/健康检查/回滚 |

**为什么 ECS 不构建镜像**：服务器 2核4G，Node 构建会吃内存且环境不一致；镜像作为交付物，构建一次到处运行。

**镜像结构**：本项目后端 `app.py` 已内置 `frontend/dist` 静态托管，因此单镜像即可对外提供完整站点（前端 + API + WebSocket），数据库独立容器。

完整流程：

```text
git push main
  → GitHub Actions 云端 docker build
  → 推送 latest + commit tag 到 ACR
  → ECS cron 每 2 分钟检测 latest 的 digest
  → 有变化：docker pull + 只重建 app（db 不动）
  → 健康检查 curl /api/state
  → 成功：写 digest；失败：回滚上一版
```

---

## 二、前置准备

| 项目 | 说明 |
| --- | --- |
| GitHub 账号 | 已创建仓库 `dev-0517/hangtian`（https://github.com/dev-0517/hangtian），开启 Actions |
| 阿里云 ACR | 个人版实例，命名空间 `hangtian`、仓库 `hangtian`，拿到访问凭证固定密码 |
| ECS | root 权限，已装 Docker + Docker Compose，安全组放行 **8000** 端口 |
| 本地 Git | 能 push 到 GitHub（若网络受限，用 API 同步脚本，见康膳文档第七节） |

### GitHub Secrets 配置

仓库 → Settings → Secrets and variables → Actions，新增：

| Secret | 值 |
| --- | --- |
| ACR_REGISTRY | `crpi-bez2magwy58wcu7z.cn-hangzhou.personal.cr.aliyuncs.com` |
| ACR_NAMESPACE | ACR 命名空间 |
| ACR_REPO | 镜像仓库名 |
| ACR_USERNAME | ACR 登录账号 |
| ACR_PASSWORD | ACR 登录密码 |

> 用 Secrets 而非明文写进 workflow，避免凭证落盘。若只能用 fine-grained PAT 无法建 Secrets，再按康膳文档方式写进私有仓库 workflow。

---

## 三、仓库中的关键文件

已生成：

| 文件 | 作用 |
| --- | --- |
| `Dockerfile` | 多阶段：Node 构建 Vue → Python 运行 FastAPI 并托管 dist |
| `.dockerignore` | 排除 node_modules、dist、.git、.env |
| `docker-compose.yml` | 编排 app + mysql，只拉镜像不构建 |
| `.github/workflows/deploy.yml` | push 触发云端构建推 ACR |
| `scripts/pull-deploy.sh` | ECS 端检测更新、拉取、重启、回滚 |
| `.env.example` | 服务器配置模板 |

### Dockerfile 要点

- 阶段一 `node:20-alpine`：`npm ci` + `npm run build` 生成前端 dist
- 阶段二 `python:3.13-slim`：装 `requirements.txt`（含 pymysql），复制后端与前端 dist
- 后端 `app.py` 检测到 `frontend/dist` 存在时自动挂载静态文件，单端口 8000 同时服务前后端

### docker-compose 要点

- app **无 build 段**，只从 ACR 拉镜像（避免 ECS 本地构建吃内存）
- db 用 `mysql:8.0`，数据卷 `mysql_data` 持久化；账号库名 `hangtian`
- app 通过 `HT_DB_HOST=db` 连接数据库容器，账号密码从 `.env` 注入
- `depends_on` 保证 db 健康后再起 app

---

## 四、配置 ECS 服务器

### 1. 目录结构

```text
/opt/aerospace-sim/
├── docker-compose.yml
├── .env
├── .deployed_digest
├── scripts/pull-deploy.sh
└── (mysql_data 数据卷由 Docker 管理)
```

### 2. 创建 .env

```bash
mkdir -p /opt/aerospace-sim/scripts
cat > /opt/aerospace-sim/.env <<'EOF'
ACR_REGISTRY=crpi-bez2magwy58wcu7z.cn-hangzhou.personal.cr.aliyuncs.com
ACR_USERNAME=<ACR 用户名>
ACR_PASSWORD=<ACR 固定密码>
APP_IMAGE_BASE=crpi-bez2magwy58wcu7z.cn-hangzhou.personal.cr.aliyuncs.com/hangtian/hangtian
MYSQL_ROOT_PASSWORD=<数据库 root 密码>
EOF
chmod 600 /opt/aerospace-sim/.env
```

### 3. 同步配置文件

把仓库的 `docker-compose.yml` 和 `scripts/pull-deploy.sh` 放到服务器对应目录：

```bash
chmod +x /opt/aerospace-sim/scripts/pull-deploy.sh
```

### 4. 首次拉起

```bash
cd /opt/aerospace-sim
echo "<ACR 固定密码>" | docker login crpi-bez2magwy58wcu7z.cn-hangzhou.personal.cr.aliyuncs.com -u <ACR 用户名> --password-stdin
docker compose up -d db
# 等 db 健康后
docker pull <APP_IMAGE_BASE>:latest
APP_IMAGE=<APP_IMAGE_BASE>:latest docker compose up -d --no-deps app
```

### 5. 对齐 digest 基线

```bash
docker manifest inspect <APP_IMAGE_BASE>:latest | grep -m1 '"digest"' | sed 's/.*"digest"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/' > /opt/aerospace-sim/.deployed_digest
```

### 6. 配置 cron

```bash
crontab -e
```

加入（每 2 分钟）：

```cron
*/2 * * * * cd /opt/aerospace-sim && flock -n /tmp/aerospace-cron.lock bash scripts/pull-deploy.sh >> /tmp/aerospace-pull-check.log 2>&1
```

确认 cron 运行：`systemctl status cron` 或 `systemctl status crond`。

### 7. 验证

访问 `http://121.41.191.122:8000`，应看到登录页；查看日志：

```bash
tail -f /tmp/aerospace-pull-check.log
```

看到 `DEPLOY_OK` 即部署成功。

---

## 五、日常发布

1. 本地改代码，`git add` + `git commit` + `git push origin main`
2. GitHub Actions 自动构建推镜像（约 1–3 分钟）
3. ECS 在 2 分钟内自动检测并部署
4. 刷新线上验证

状态查看：
- GitHub 仓库 Actions 页面看构建结果
- ECS：`tail -f /tmp/aerospace-pull-check.log`

---

## 六、数据库说明

线上账号库在 MySQL 容器里，库名 `hangtian`，表 `users`。后端首次启动会自动建库建表，**不预置账号**。用户通过登录页注册，或点「游客直接登录」进入。

如需手动加账号：

```bash
docker exec -it aerospace-db mysql -uroot -p<MYSQL_ROOT_PASSWORD> hangtian
INSERT INTO users (username, password_hash, role) VALUES ('alice', SHA2('密码', 256), '观察员');
```

---

## 七、故障排查

| 现象 | 原因 | 处理 |
| --- | --- | --- |
| Actions 构建失败 | 凭证错误 / 网络 | 检查 Secrets 与 Actions 日志 |
| 线上不更新 | cron 未执行 / digest 未变 | `systemctl status crond`；看日志 |
| 登录报数据库未连接 | db 容器未就绪或密码错 | `docker logs aerospace-db`；核对 .env 密码 |
| 页面空白 | 前端 dist 未进镜像 | 确认 Dockerfile 阶段一构建成功 |
| 日志 `DEPLOY_FAILED` | 健康检查未过 | 已自动回滚；`docker logs aerospace-web` |

---

## 八、安全与改进

1. `.env` 权限 `chmod 600`，绝不入库
2. 定期备份 `mysql_data` 数据卷
3. 需要秒级触发时，可由 Actions 通过 SSH/webhook 主动通知 ECS，替代轮询
4. 回滚可用 commit tag 精确指定历史版本
