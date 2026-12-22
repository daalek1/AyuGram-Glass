@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul || (echo Install Python 3.10 x64 with the Python launcher. & exit /b 2)
if not defined AYUGLASS_BUILD_ROOT set /p "AYUGLASS_BUILD_ROOT=Dedicated empty build folder, e.g. D:\AyuGlassBuild: "
if not defined AYUGLASS_BUILD_ROOT exit /b 2
py -3.10 scripts\build.py all --root "%AYUGLASS_BUILD_ROOT%" --output "%~dp0dist"
exit /b %errorlevel%
