@echo off
title Build Inferni Speaker model
cd /d "%~dp0"
echo Building "inferni-speaker" from gemma4:12b with the Polish, German and Swedish guide...
ollama create inferni-speaker -f Modelfile
if errorlevel 1 (echo Something went wrong. Is Ollama running? & pause & exit /b 1)
if not exist .env copy .env.example .env >nul
powershell -NoProfile -Command "$f='.env'; $c=@(Get-Content $f | Where-Object { $_ -notmatch '^REPLY_MODEL=' }); $c += 'REPLY_MODEL=inferni-speaker'; Set-Content $f $c -Encoding ASCII"
echo.
echo Done. Replies now use inferni-speaker. Restart Start Translator.bat to use it.
echo To go back: change REPLY_MODEL in .env to gemma4:12b
pause
