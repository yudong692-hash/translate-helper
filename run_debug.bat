@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [译境] 正在创建虚拟环境并安装依赖…
  py -3 -m venv .venv
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
)

echo [译境] 调试模式启动（可见控制台）…
".venv\Scripts\python.exe" "%~dp0main.py"
pause
