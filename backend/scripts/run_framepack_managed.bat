@echo off
setlocal
REM Dedicated LocalAIStudio launcher. Keeps the user's original run.bat untouched.
if not defined FRAMEPACK_WORKDIR (
  echo FRAMEPACK_WORKDIR is not configured.
  exit /b 2
)
if not exist "%FRAMEPACK_WORKDIR%\environment.bat" (
  echo FramePack environment.bat was not found under "%FRAMEPACK_WORKDIR%".
  exit /b 3
)
call "%FRAMEPACK_WORKDIR%\environment.bat"
if errorlevel 1 exit /b %errorlevel%
cd /d "%FRAMEPACK_WORKDIR%\webui"
if errorlevel 1 exit /b %errorlevel%
"%DIR%\python\python.exe" demo_gradio.py --server 127.0.0.1
