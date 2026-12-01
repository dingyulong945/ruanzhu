@echo off
title 软著工坊 - 一键启动
cd /d "%~dp0"
setlocal

echo ============================================
echo   软著工坊  一键启动
echo   （调试模式：任何步骤报错都会暂停显示）
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10 及以上版本，
    echo        安装时务必勾选 "Add Python to PATH"。下载地址:
    echo        https://www.python.org/downloads/
    echo.
    pause
    exit /b 1
)

rem venv 目录存在但缺 Windows 解释器时（常见于从 Mac 拷贝），自动删除重建
if exist ".venv" if not exist ".venv\Scripts\python.exe" (
    echo [警告] 检测到无效的 .venv 目录（可能从 Mac/Linux 拷贝而来），正在自动重建...
    rmdir /s /q ".venv"
)

if not exist ".venv" (
    echo [1/3] 创建虚拟环境...
    python -m venv .venv
    if errorlevel 1 goto :fail
    echo.
    echo [2/3] 安装依赖（清华镜像，约 1-3 分钟，请勿关闭窗口）...
    ".venv\Scripts\python.exe" -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple -r requirements.txt
    if errorlevel 1 goto :fail
    echo.
    echo [3/3] 安装截图内核 Chromium（约 1-2 分钟）...
    ".venv\Scripts\python.exe" -m playwright install chromium
    if errorlevel 1 (
        echo.
        echo [警告] Chromium 安装失败：仅截图功能不可用，控制台与文档生成不受影响。
        echo         如需截图功能，可稍后手动执行：
        echo         .venv\Scripts\python.exe -m playwright install chromium
        echo.
    )
) else (
    echo [1/2] 依赖环境已就绪。
)

echo.
echo 正在启动控制台：http://127.0.0.1:8765
echo 控制台就绪后会自动打开浏览器（等待期间请不要关闭本窗口）。
echo 运行日志将持续显示在本窗口；关闭本窗口即停止控制台。
echo.
".venv\Scripts\python.exe" -m webapp.app
if errorlevel 1 goto :fail

echo.
echo 控制台已停止。如需再次使用，请重新双击本脚本。
pause
exit /b 0

:fail
echo.
echo ============================================
echo   [错误] 启动失败 —— 具体报错信息见上方。
echo   常见原因：
echo     1. pip 安装超时/网络问题 → 重新双击本脚本重试
echo     2. 端口 8765 被占用 → 关闭旧进程后重试
echo     3. Python 版本过低 → 安装 3.10 及以上版本
echo   请截图保存上方完整报错信息后反馈。
echo   按任意键关闭窗口。
echo ============================================
echo.
pause >nul
exit /b 1
