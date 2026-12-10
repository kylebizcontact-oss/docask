@echo off
cd /d "%~dp0"
title DocAsk

rem ---- 找 Python ----
set "PY="
set "PYARG="
py -3 --version >nul 2>nul && set "PY=py" && set "PYARG=-3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY=%%D\python.exe"
if not defined PY goto nopython

rem ---- 第一次執行：建立環境並安裝套件 ----
if exist ".venv\ok.txt" goto run
echo 第一次執行：正在安裝需要的套件，大約 2 到 5 分鐘，請不要關掉這個視窗...
if exist ".venv" rmdir /s /q ".venv"
"%PY%" %PYARG% -m venv .venv
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fail
echo ok> ".venv\ok.txt"

:run
if not exist ".env" copy ".env.example" ".env" >nul
if not exist "%USERPROFILE%\.streamlit" mkdir "%USERPROFILE%\.streamlit"
if exist "%USERPROFILE%\.streamlit\credentials.toml" goto start
> "%USERPROFILE%\.streamlit\credentials.toml" echo [general]
>> "%USERPROFILE%\.streamlit\credentials.toml" echo email = ""

:start
echo.
echo DocAsk 啟動中，瀏覽器會自動打開 http://localhost:8501
echo 要關掉程式時，直接關掉這個黑色視窗。
echo.
".venv\Scripts\python.exe" -m streamlit run app.py --server.port 8501 --server.address localhost
pause
exit /b 0

:nopython
echo [錯誤] 這台電腦找不到 Python。
echo 請先安裝「下載」資料夾裡的 python-3.11.9-amd64.exe。
echo 安裝第一個畫面最下面要勾選 Add python.exe to PATH。
pause
exit /b 1

:fail
echo [錯誤] 套件安裝失敗。請確認網路有連線，再重新點兩下這個檔案。
pause
exit /b 1
