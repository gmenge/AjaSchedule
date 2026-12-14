@echo off
setlocal
cd /d "%~dp0"

rem ---------------------------------------------------------------------------
rem 1. Executavel (dist\AjaSchedule.exe)
rem ---------------------------------------------------------------------------
py -m PyInstaller --noconfirm --clean --onefile --windowed --name AjaSchedule --icon=logo.ico --add-data "logo.ico;." --add-data "logo.png;." AjaSchedule.py
if errorlevel 1 (
    echo.
    echo Falha ao gerar o executavel.
    pause
    exit /b 1
)

rem ---------------------------------------------------------------------------
rem 2. Instalador (dist\instalador\AjaSchedule-<versao>-instalador.exe)
rem    Requer o Inno Setup 6: https://jrsoftware.org/isinfo.php
rem ---------------------------------------------------------------------------
for /f "delims=" %%v in ('py -c "import config; print(config.VERSAO)"') do set VERSAO=%%v

set ISCC=
for %%p in ("%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe" "%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe" "%ProgramFiles%\Inno Setup 6\ISCC.exe") do (
    if exist %%p set ISCC=%%p
)

if not defined ISCC (
    echo.
    echo Inno Setup 6 nao encontrado: instalador nao gerado.
    echo Executavel pronto em dist\AjaSchedule.exe
    pause
    exit /b 0
)

%ISCC% /Q /DAppVersion=%VERSAO% instalador\AjaSchedule.iss
if errorlevel 1 (
    echo.
    echo Falha ao gerar o instalador.
    pause
    exit /b 1
)

echo.
echo Executavel: dist\AjaSchedule.exe
echo Instalador: dist\instalador\AjaSchedule-%VERSAO%-instalador.exe
pause
