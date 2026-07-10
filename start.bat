@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动中文信息检索系统...
echo 若 7860 端口被占用，程序会自动改用其他端口。
python main.py
if errorlevel 1 (
    echo.
    echo 启动失败。若提示端口占用，请先关闭之前运行的实例。
    pause
)
