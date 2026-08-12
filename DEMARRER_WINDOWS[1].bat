@echo off
echo Installation de PharmaVision RDC...
if not exist venv python -m venv venv
call venv\Scripts\activate
python -m pip install -r requirements.txt
start http://127.0.0.1:5000
python app.py
pause
