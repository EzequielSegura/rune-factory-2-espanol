@echo off
rem Arrastra tu ROM de Rune Factory 2 (USA) sobre este archivo para generar la version traducida.
rem Para otro idioma: python construir.py "ruta\rom.nds" --idioma fr   (ver GUIA.md)
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py -3
%PY% --version >nul 2>nul || (
    echo Necesitas Python 3.10 o superior: https://www.python.org/downloads/
    echo Al instalarlo marca "Add python.exe to PATH".
    pause
    exit /b 1
)
if "%~1"=="" (
    echo Arrastra tu ROM sobre Construir.bat, o ejecuta:
    echo     python construir.py "ruta\a\tu_rom.nds"
    pause
    exit /b 1
)
%PY% construir.py "%~1"
echo.
pause
