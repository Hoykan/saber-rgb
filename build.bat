@echo off
rem Builds dist\SaberRGB.exe (needs Python 3.9+ from python.org, on PATH)
python -m pip install -r requirements.txt -r requirements-build.txt || goto :err
python -m unittest discover tests || goto :err
python -m PyInstaller --noconfirm --onefile --noconsole --name SaberRGB ^
  --icon assets\icon.ico --add-data "assets;assets" ^
  --collect-data customtkinter --hidden-import hid saber_gui.py || goto :err
echo.
echo Done: dist\SaberRGB.exe
echo For the installer: install Inno Setup 6, open installer\SaberRGB.iss and press Compile.
pause
exit /b 0
:err
echo Build failed.
pause
exit /b 1
