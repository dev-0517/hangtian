# 航天模拟中心 · CI/CD 部署说明

## 一、整体流程

```
本地改代码
   │
   ├─ 推送到 GitHub（dev-0517/hangtian，main 分支）
   │
   ▼
GitHub Actions（.github/workflows/deploy.yml）
   │
   ├─ Job 1「构建校验」
   │    · npm ci + npm run build（前端构建）
   │    · pip install + compileall（后端语法检查）
   │
   └─ Job 2「部署到 ECS」（依赖 Job 1 成功）
        · 打包源码 tar.gz（排除 .git / node_modules / dist / .env）
        · scp 上传到 ECS:/tmp/src.tar.gz
        · SSH 执行：
            cd /opt/aerospace-sim
            tar xzf /tmp/src.tar.gz
            docker compose build
            docker compose up -d --no-deps app
            健康检查 /api/state == 200
```

**关键点**：镜像在 ECS 本地构建（不走镜像仓库），源码由 Actions 直接 scp 投递。
这样绕开了两个国内环境常见坑：ECS 访问 GitHub 不稳定、ACR 仓库权限配置麻烦。

数据库容器 `aerospace-db` 不参与重建，**数据不会丢**。

## 二、GitHub Secrets（已配置）

仓库 → Settings → Secrets and variables → Actions：

| 名称 | 说明 |
| --- | --- |
| `ECS_HOST` | 服务器公网 IP |
| `ECS_USER` | SSH 用户名（root） |
| `ECS_SSH_KEY` | 部署用 SSH 私钥全文 |

> 私钥对应 `C:\Users\Lenovo\.ssh\id_ed25519`，公钥已写入服务器 `/root/.ssh/authorized_keys`。

## 三、触发方式

- **自动**：向 `main` 分支推送代码即触发
- **手动**：GitHub 仓库页 → Actions → 航天模拟中心 CI/CD → Run workflow

## 四、服务器侧要求（已就绪）

| 项目 | 状态 |
| --- | --- |
| 系统 | Alibaba Cloud Linux 4 |
| 项目目录 | `/opt/aerospace-sim`（同时是 git 仓库） |
| Docker | CE 29.10.1 + Compose v5.8.1，已设开机自启 |
| 容器名 | `aerospace-web`（应用）、`aerospace-db`（MySQL） |
| 端口 | 80 → 容器 8000，8000 → 容器 8000 |
| 环境变量 | `/opt/aerospace-sim/.env`（数据库密码，权限 600） |
| git 配置 | `http.version=HTTP/1.1`（解决国内拉取中断） |

## 五、访问地址

```
http://121.41.191.122
```

（80 端口已映射，不需要再带 `:8000`。带 `:8000` 也能访问。）

## 六、常见问题

### 1. Actions 报 `Empty reply from server` / `unable to access github.com`

ECS 到 GitHub 的网络间歇性中断。当前方案已改为 **scp 投递源码**，不再由 ECS 拉 GitHub，正常不会出现。
如果服务器上手动 `git fetch` 报错，先确认：

```bash
git config --global http.version HTTP/1.1
git config --global http.postBuffer 524288000
```

### 2. 部署成功但页面没变化

浏览器缓存，按 `Ctrl + F5` 强制刷新。

### 3. 健康检查失败 `DEPLOY_FAILED`

看应用日志：

```bash
ssh root@121.41.191.122 "cd /opt/aerospace-sim && docker compose logs --tail 50 app"
```

### 4. 回滚到上一个版本

```bash
ssh root@121.41.191.122
cd /opt/aerospace-sim
git log --oneline -5          # 找目标提交
git reset --hard <commit>
docker compose build && docker compose up -d --no-deps app
```

## 七、本地一键部署（备用）

服务器或 GitHub 都不可用时的兜底方案：双击项目根目录的 `一键部署.bat`。
它会打包 → scp 上传 → 服务器重建镜像 → 验证，效果与 CI/CD 一致，只是不经过 GitHub。

## 八、相关文件

| 文件 | 作用 |
| --- | --- |
| `.github/workflows/deploy.yml` | CI/CD 流水线定义 |
| `Dockerfile` | 多阶段构建（Node 构建前端 → Python 运行后端） |
| `docker-compose.yml` | app + db 两个服务 |
| `一键部署.bat` | 本地兜底部署脚本 |
| `线上部署说明.md` | 运维命令速查 |
