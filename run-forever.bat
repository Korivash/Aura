@echo off
:: ═══════════════════════════════════════════════════════════════════════════════
:: Aura - AUTO-RESTART LAUNCHER
:: This script will automatically restart the bot if it crashes
:: ═══════════════════════════════════════════════════════════════════════════════

title Aura Bot - Auto Restart
color 0A

:logo
echo.
echo.
echo  Aura - Auto Restart Mode
echo  ═══════════════════════════════════════════
echo.

:start
echo [%date% %time%] Starting Aura Bot...
echo.

python start.py

echo.
echo [%date% %time%] Bot stopped! Restarting in 10 seconds...
echo Press Ctrl+C to stop auto-restart
echo.

timeout /t 10 /nobreak

goto start
