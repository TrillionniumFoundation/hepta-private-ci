@echo off
setlocal DisableDelayedExpansion
if not "%~1"=="get" exit /b 1
if not "%~2"=="" exit /b 1
"%HEPTA_BUILDBUDDY_PYTHON%" -B "%~dp0buildbuddy_windows_credentials.py" get
exit /b %ERRORLEVEL%
