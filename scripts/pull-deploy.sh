#!/usr/bin/env bash
set -euo pipefail

APP_DIR=/opt/aerospace-sim
ENV_FILE="$APP_DIR/.env"
DIGEST_FILE="$APP_DIR/.deployed_digest"
CHECK_LOG=/tmp/aerospace-pull-check.log
LOCK_FILE=/tmp/aerospace-pull.lock

cd "$APP_DIR"

# 并发锁
exec 9>"$LOCK_FILE"
if ! flock -n 9; then
  exit 0
fi

# 读取配置
ACR_REGISTRY=$(grep -E '^ACR_REGISTRY=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"'"'"' ' || true)
ACR_USERNAME=$(grep -E '^ACR_USERNAME=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"'"'"' ' || true)
ACR_PASSWORD=$(grep -E '^ACR_PASSWORD=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"'"'"' ' || true)
IMAGE_BASE=$(grep -E '^APP_IMAGE_BASE=' "$ENV_FILE" | head -1 | cut -d= -f2- | tr -d '"'"'"' ' || true)
LATEST_IMAGE="$IMAGE_BASE:latest"

# 登录 ACR（token 会过期，每次都登录）
echo "$ACR_PASSWORD" | docker login "$ACR_REGISTRY" --username "$ACR_USERNAME" --password-stdin >/dev/null 2>&1

# 只取远端 digest
REMOTE_DIGEST=$(docker manifest inspect "$LATEST_IMAGE" 2>/dev/null | grep -m1 '"digest"' | sed 's/.*"digest"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/' || true)
[ -z "$REMOTE_DIGEST" ] && { echo "$(date '+%F %T') cannot get remote digest" >> "$CHECK_LOG"; exit 0; }

OLD_DIGEST=$(cat "$DIGEST_FILE" 2>/dev/null || echo "")
[ "$REMOTE_DIGEST" = "$OLD_DIGEST" ] && exit 0   # 无更新

# 记录回滚点
CURRENT_IMAGE=$(docker inspect -f '{{.Config.Image}}' aerospace-web 2>/dev/null || true)

# 拉取新镜像
docker pull "$LATEST_IMAGE" >/dev/null 2>&1 || { echo "$(date '+%F %T') pull failed" >> "$CHECK_LOG"; exit 1; }

# 只重建 app 容器（--no-deps 保证 db 不动）
if grep -q '^APP_IMAGE=' "$ENV_FILE" 2>/dev/null; then
  sed -i "s|^APP_IMAGE=.*|APP_IMAGE=$LATEST_IMAGE|" "$ENV_FILE"
else
  echo "APP_IMAGE=$LATEST_IMAGE" >> "$ENV_FILE"
fi
APP_IMAGE="$LATEST_IMAGE" docker compose up -d --no-deps --force-recreate app >/dev/null 2>&1

# 健康检查：/api/state 应返回 200
ok=0
for i in $(seq 1 45); do
  code=$(curl -s -o /dev/null -w '%{http_code}' http://127.0.0.1:8000/api/state || true)
  if [ "$code" = "200" ]; then
    ok=1; break
  fi
  sleep 2
done

if [ "$ok" = "1" ]; then
  echo "$REMOTE_DIGEST" > "$DIGEST_FILE"
  docker image prune -f >/dev/null 2>&1 || true
  echo "$(date '+%F %T') DEPLOY_OK http=$code image=$LATEST_IMAGE" >> "$CHECK_LOG"
  exit 0
fi

# 失败回滚
echo "$(date '+%F %T') health failed, rolling back" >> "$CHECK_LOG"
if [ -n "$CURRENT_IMAGE" ]; then
  sed -i "s|^APP_IMAGE=.*|APP_IMAGE=$CURRENT_IMAGE|" "$ENV_FILE"
  APP_IMAGE="$CURRENT_IMAGE" docker compose up -d --no-deps --force-recreate app >/dev/null 2>&1
fi
echo "$(date '+%F %T') DEPLOY_FAILED rolled back" >> "$CHECK_LOG"
exit 1
