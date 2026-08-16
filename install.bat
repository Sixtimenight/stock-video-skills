@echo off
setlocal
where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0install.py" %*
  exit /b %errorlevel%
)
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 "%~dp0install.py" %*
  exit /b %errorlevel%
)
echo Python 3 is required. Install Python and run install.bat again.
exit /b 1
