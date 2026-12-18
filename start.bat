@echo off
chcp 65001 >nul
title Crown Service + Cloudflare Tunnel
echo ========================================
echo   Crown Service + Cloudflare Tunnel
echo ========================================
echo.

:: Запуск сервера
start "Crown Server" /min python server.py

:: Ждём 3 секунды
timeout /t 3 /nobreak >nul

:: Запуск Cloudflare Tunnel
echo Запуск Cloudflare Tunnel...
echo Откройте ссылку выше в браузере
echo.
cloudflared.exe tunnel --url http://localhost:5000

pause