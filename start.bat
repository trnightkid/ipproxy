@echo off
chcp 65001 >nul 2>&1
title Proxy Pool - 代理池管理工具

echo.
echo  ╔══════════════════════════════════════╗
echo  ║       Proxy Pool - 代理池管理        ║
echo  ║       自动爬取 · 滚动更新 · 一键连接 ║
echo  ╚══════════════════════════════════════╝
echo.

cd /d "%~dp0"

REM ── Create venv if not exists ──
if not exist ".venv" (
    echo  [1/3] 创建虚拟环境...
    python -m venv .venv
)

REM ── Activate venv ──
call .venv\Scripts\activate.bat

REM ── Install dependencies ──
echo  [2/3] 检查依赖...
pip install -q -r requirements.txt 2>nul

REM ── Start server ──
echo  [3/3] 启动服务器...
echo.
echo  ═══════════════════════════════════════
echo   Web 仪表盘:  http://127.0.0.1:8899
echo   CLI 命令:    python cli.py help
echo   停止服务:    Ctrl+C
echo  ═══════════════════════════════════════
echo.

python server.py

pause
