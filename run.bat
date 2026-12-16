@echo off
chcp 65001 >nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo [译境] 正在创建虚拟环境…
  py -3 -m venv .venv
  if errorlevel 1 (
    echo 创建虚拟环境失败，请确认已安装 Python 3.10+
    pause
    exit /b 1
  )
  echo [译境] 正在安装依赖…
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt
  if errorlevel 1 (
    echo 依赖安装失败
    pause
    exit /b 1
  )
)

echo [译境] 启动中…
start "" ".venv\Scripts\pythonw.exe" "%~dp0main.py"
exit /b 0
