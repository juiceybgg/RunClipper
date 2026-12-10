@echo off
rem Builds Run Clipper with the game's own compiler, merges it into the vanilla cache and installs it, then starts VHOLUME.
rem Close VHOLUME first. Safe to re-run any time; RESTORE.cmd puts the stock game back.
rem OBS: the installer also adds the OBS script, which only works while OBS is closed.
tasklist /FI "IMAGENAME eq obs64.exe" 2>nul | find /I "obs64.exe" >nul
if not errorlevel 1 (
  echo OBS is open. The game part installs either way, but to add the OBS script as well, close OBS now.
  pause
)
rem First: which version is this, which is installed, which is newest online.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Version.ps1"
if errorlevel 10 goto done
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\Build.ps1" -Action Install -StartGame
:done
pause
