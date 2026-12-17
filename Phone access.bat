@echo off
title Inferni Translator - phone access
cd /d "%~dp0"
echo This shares the translator with devices on YOUR Tailscale network only, not the internet.
echo.
tailscale serve --bg --https=8443 http://127.0.0.1:8778
if errorlevel 1 (echo Tailscale is not installed or not signed in on this PC. & pause & exit /b 1)
echo.
tailscale serve status
echo.
echo On your phone (Tailscale app switched on), open the https address above and add /phone
echo   for example  https://your-pc.your-tailnet.ts.net:8443/phone
echo Then in Chrome: menu (3 dots) - Add to Home screen - Install.
echo.
echo To stop sharing later:  tailscale serve --https=8443 off
pause
