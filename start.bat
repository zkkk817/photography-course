@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ==================================================
echo   摄影系统学习 v1.0 - 本地桌面端启动器
echo ==================================================
echo.

where node >nul 2>nul
if errorlevel 1 (
  echo [错误] 未检测到 Node.js，请先安装 Node.js 20+ 后重试。
  goto fail
)

if exist "node_modules\astro\astro.js" goto check_build
echo [1/3] 首次启动，正在安装前端依赖...
call npm install
if errorlevel 1 (
  echo [错误] npm install 失败，请检查网络或代理设置。
  goto fail
)

:check_build
set "NEED_BUILD=0"
if /I "%~1"=="--rebuild" set "NEED_BUILD=1"
if not exist "dist\index.html" set "NEED_BUILD=1"
if not exist "dist\pagefind\pagefind.js" set "NEED_BUILD=1"
if "%NEED_BUILD%"=="1" goto do_build
goto start_preview

:do_build
echo [2/3] 正在构建静态站点并生成 Pagefind 中文搜索索引...
call npm run build
if errorlevel 1 (
  echo [错误] 站点构建失败，请查看上方日志。
  goto fail
)

:start_preview
echo [3/3] 正在启动本地静态预览服务: http://127.0.0.1:4321
echo       服务就绪后将自动打开浏览器；请保持本窗口开启（按 Ctrl+C 可停止）。
echo       加参数 --rebuild 可强制重新构建。
echo.
set "OPEN_FLAG=--open"
if "%START_BAT_NO_BROWSER%"=="1" set "OPEN_FLAG="
node "node_modules\astro\astro.js" preview --host 127.0.0.1 --port 4321 %OPEN_FLAG%
if errorlevel 1 goto fail
exit /b 0

:fail
set "EXIT_CODE=%errorlevel%"
if "%EXIT_CODE%"=="0" set "EXIT_CODE=1"
if not "%START_BAT_NO_BROWSER%"=="1" (
  echo.
  pause
)
exit /b %EXIT_CODE%
