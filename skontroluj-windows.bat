@echo off
chcp 65001 >nul
REM Pretiahni priecinok s playlistom na tento subor (drag and drop).
if "%~1"=="" (
  set /p PRIECINOK=Vloz cestu k priecinku s playlistom: 
) else (
  set PRIECINOK=%~1
)
python "%~dp0skontroluj.py" "%PRIECINOK%"
if errorlevel 9009 py "%~dp0skontroluj.py" "%PRIECINOK%"
pause
