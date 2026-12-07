@echo off
setlocal
set "SCRIPT_DIR=%~dp0"

where py >nul 2>&1
if %ERRORLEVEL%==0 (
    py -3 "%SCRIPT_DIR%run_cleaner.py" %*
    goto :done
)

where python >nul 2>&1
if %ERRORLEVEL%==0 (
    python "%SCRIPT_DIR%run_cleaner.py" %*
    goto :done
)

echo Python 3.9+ is required to run System Cleaner.
echo Download Python from https://www.python.org/downloads/ and try again.
if "%~1"=="" pause
exit /b 1

:done
set "EXIT_CODE=%ERRORLEVEL%"
if "%~1"=="" (
    echo.
    pause
)
exit /b %EXIT_CODE%
