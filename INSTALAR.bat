@echo off
setlocal
cd /d "%~dp0"
py -3.12 -V >nul 2>&1
if not errorlevel 1 (
 py -3.12 install.py %*
 goto done
)
py -3.11 -V >nul 2>&1
if not errorlevel 1 (
 py -3.11 install.py %*
 goto done
)
python install.py %*
:done
if errorlevel 1 echo Falha na instalacao. Confira a mensagem acima e o README.md.
pause
