@echo off
REM Packages deploy.py into a single-file, windowed vox_deploy.exe.
REM --onefile: one portable exe. --windowed: no console window (it's a Tkinter GUI).
REM Deliberately no --add-data for models/venvs/node_modules: those are fetched or
REM built by the bootstrapper itself at run time, not bundled into the exe.
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python -m PyInstaller --onefile --windowed --name vox_deploy --distpath . --icon "..\logo\icon.ico" deploy.py
echo.
echo Built: %~dp0vox_deploy.exe
