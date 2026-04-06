@echo off
call build_exe.bat
if not exist dist\CNCS_V4_Branded.exe (
  echo EXE build failed.
  pause
  exit /b 1
)
where iscc >nul 2>nul
if errorlevel 1 (
  echo Inno Setup Compiler (iscc) was not found on this PC.
  echo Install Inno Setup, then run this file again.
  pause
  exit /b 1
)
iscc installer\CNCS_Setup.iss
pause
