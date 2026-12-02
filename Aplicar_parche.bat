@echo off
rem Arrastra tu ROM de Rune Factory 2 (USA) sobre este archivo, o haz doble clic y eligela.
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0parche\aplicar_bps.ps1" -Rom "%~1"
echo.
pause
