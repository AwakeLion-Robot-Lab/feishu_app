@echo off
setlocal enabledelayedexpansion

set TARGET_PACKAGE=attendance-handler

echo === run %TARGET_PACKAGE% ===

REM validate python3, uv and target package

REM python3
where python3 >nul 2>nul
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('python --version 2^>nul') do (
        echo python3 has been installed, version is: %%i.
    )
) else (
    echo you did not install python3 yet, please check https://www.python.org/downloads/.
    pause
    exit /b 1
)

REM uv
where uv >nul 2>nul
if %errorlevel% equ 0 (
    for /f "tokens=*" %%i in ('uv --version 2^>nul') do (
        echo uv has been installed, version is: %%i.
    )
) else (
    echo uv has not been installed, pip install now...
    pip install uv
    if %errorlevel% neq 0 (
        echo uv installation failed.
        pause
        exit /b 1
    )
)

REM target package
uv pip show "%TARGET_PACKAGE%" >nul 2>nul
if %errorlevel% equ 0 (
    echo %TARGET_PACKAGE% has been installed.
) else (
    echo can not find %TARGET_PACKAGE%.whl file, sure you download and install it.
    echo the installation command like: uv pip install %TARGET_PACKAGE%.whl, please replace the real target package .whl file name.
    pause
    exit /b 1
)

REM load parameters
if exist .env (
    echo Loading environment variables from .env file...
    for /f "usebackq delims=" %%i in (.env) do (
        set "line=%%i"
        if not "!line:~0,1!"=="#" (
            for /f "tokens=1,* delims==" %%a in ("!line!") do (
                if not "%%a"=="" if not "%%b"=="" (
                    set "%%a=%%b"
                )
            )
        )
    )
) else (
    echo can not find .env from same dir, please check it out.
    pause
    exit /b 1
)

echo Starting %TARGET_PACKAGE%...
uv run %TARGET_PACKAGE% %*

endlocal