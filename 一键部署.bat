@echo off
chcp 65001 >nul
setlocal
set PROJECT=%~dp0
set KEY=%USERPROFILE%\.ssh\id_ed25519
set HOST=root@121.41.191.122

echo ============================================
echo   航天模拟中心 - 一键部署到 ECS
echo ============================================
echo.

echo [1/4] 打包本地代码...
cd /d "%TEMP%"
if exist aerospace-sim.tar.gz del /q aerospace-sim.tar.gz
tar czf aerospace-sim.tar.gz -C "%PROJECT%." --exclude=.git --exclude=node_modules --exclude=dist --exclude=.env .
if errorlevel 1 (echo   打包失败 & pause & exit /b 1)
echo   完成

echo [2/4] 上传到服务器...
scp -i "%KEY%" -o StrictHostKeyChecking=no "%TEMP%\aerospace-sim.tar.gz" %HOST%:/tmp/aerospace-sim.tar.gz
if errorlevel 1 (echo   上传失败 & pause & exit /b 1)
echo   完成

echo [3/4] 解压并重建镜像（约 3-7 分钟）...
ssh -i "%KEY%" -o StrictHostKeyChecking=no %HOST% "tar xzf /tmp/aerospace-sim.tar.gz -C /opt/aerospace-sim && cd /opt/aerospace-sim && docker compose build && docker compose up -d --no-deps --force-recreate app"
if errorlevel 1 (echo   部署失败 & pause & exit /b 1)
echo   完成

echo [4/4] 验证...
ssh -i "%KEY%" -o StrictHostKeyChecking=no %HOST% "sleep 6; curl -s -o /dev/null -w 'HTTP: %%{http_code}\n' http://127.0.0.1:8000/"

echo.
echo ============================================
echo   部署完成！访问 http://121.41.191.122
echo ============================================
pause
