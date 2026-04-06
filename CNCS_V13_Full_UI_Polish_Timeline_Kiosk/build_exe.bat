@echo off
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install pyinstaller
pyinstaller --noconfirm --name CNCS_V4_Branded --onefile --add-data "templates;templates" --add-data "static;static" --add-data "data;data" app.py
pause
