@echo off
echo Starting Shopping Site...
echo.
echo ---------------------------------------------------
echo TO ACCESS THE SITE:
echo 1. The browser should open automatically
echo 2. If not, go to http://127.0.0.1:5000 in Chrome
echo.
echo IMPORTANT: Keep this window open while using the site!
echo ---------------------------------------------------
echo.
start "" "http://127.0.0.1:5000"
python app.py
pause
