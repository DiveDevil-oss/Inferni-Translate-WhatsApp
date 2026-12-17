@echo off
title Inferni Translator - desktop shortcuts
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0make-shortcuts.ps1"
pause
