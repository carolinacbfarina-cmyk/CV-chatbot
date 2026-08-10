@echo off
cd /d "%~dp0"
title CV Chatbot - keep this window open

echo ===============================================
echo   Carolina's CV Chatbot
echo ===============================================
echo.

REM --- Step 1: make sure the API key file exists ---
if not exist ".env" (
    echo First time setup: you need to paste your Anthropic API key.
    echo.
    echo A Notepad window will open now.
    echo Replace the text after the = sign with your real key,
    echo then SAVE the file ^(Ctrl+S^) and CLOSE Notepad.
    echo.
    pause
    copy /y ".env.example" ".env" >nul
    notepad ".env"
    echo.
)

REM --- Step 2: make sure the Claude library is installed ---
py -c "import anthropic" 2>nul
if errorlevel 1 (
    echo Installing the Claude library, one moment...
    py -m pip install -r requirements.txt
    echo.
)

REM --- Step 3: open the browser, then start the server ---
echo Starting up, your browser will open in a moment...
echo.
echo ===============================================
echo   The chatbot is now running.
echo   KEEP THIS WINDOW OPEN while you use it.
echo   Close this window (or press Ctrl+C) to stop.
echo ===============================================
echo.

py dev.py

echo.
echo The chatbot has stopped.
pause
