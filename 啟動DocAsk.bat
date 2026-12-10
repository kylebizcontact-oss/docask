@echo off
chcp 65001 >nul
cd /d "%~dp0"
title DocAsk

set "PYEXE="
py -3 --version >nul 2>nul && set "PYEXE=py -3"
if not defined PYEXE python --version >nul 2>nul && set "PYEXE=python"
if not defined PYEXE goto :nopython

if not exist ".venv\ok.txt" (
  echo 第一次執行：正在安裝需要的套件，大約 2 到 5 分鐘，請不要關掉這個視窗...
  if exist ".venv" rmdir /s /q ".venv"
  %PYEXE% -m venv .venv || goto :fail
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto :fail
  echo ok> ".venv\ok.txt"
)

if not exist ".env" copy ".env.example" ".env" >nul
if not exist "%USERPROFILE%\.streamlit" mkdir "%USERPROFILE%\.streamlit"
if not exist "%USERPROFILE%\.streamlit\credentials.toml" (
  > "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
  >> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""
)

echo.
echo DocAsk 啟動中，瀏覽器會自動打開 http://localhost:8501
echo 要關掉程式時，直接關掉這個黑色視窗。
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501 --server.address localhost
pause
exit /b 0

:nopython
echo [錯誤] 這台電腦找不到 Python。
echo 請先安裝「下載」資料夾裡的 python-3.11.9-amd64.exe，安裝第一個畫面最下面要勾選 Add python.exe to PATH。
pause
exit /b 1

:fail
echo [錯誤] 套件安裝失敗。請確認網路有連線，再重新點兩下這個檔案。
pause
exit /b 1
