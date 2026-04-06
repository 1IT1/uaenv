@echo off
cd /d "%~dp0\.."
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
if exist CNCS_V4_Branded.spec del /f /q CNCS_V4_Branded.spec
if exist .venv rmdir /s /q .venv
py -3.11 -m venv .venv
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install setuptools==80.9.0 wheel
pip install -r requirements.txt
pip install pyinstaller==6.12.0 altgraph==0.17.4 pywin32-ctypes==0.2.3
pyinstaller --noconfirm --clean --onedir --windowed --icon static\branding\cncs_logo.ico --name CNCS_V4_Branded app.py
pause
