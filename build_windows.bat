@echo off
REM =====================================================================
REM  Build a standalone PixelPDF app for WINDOWS.
REM  Produces:  dist\PixelPDF\PixelPDF.exe  (share the whole PixelPDF folder)
REM
REM  Prerequisite to BUILD (not to run): Python with the app's packages.
REM  The easiest is the conda env used during development:
REM     C:\Users\Sagar\anaconda3\envs\pdfeditor\python.exe
REM  or any Python 3.10+ with:  pip install -r requirements.txt pyinstaller
REM =====================================================================
setlocal

REM Prefer the known conda env; fall back to whatever "python" is on PATH.
set "PYEXE=C:\Users\Sagar\anaconda3\envs\pdfeditor\python.exe"
if not exist "%PYEXE%" set "PYEXE=python"

echo Using Python: %PYEXE%
"%PYEXE%" -m pip install --upgrade pyinstaller || goto :err
"%PYEXE%" -m PyInstaller --noconfirm --clean PixelPDF.spec || goto :err

echo.
echo ============================================================
echo  Done.  Your app is in:  dist\PixelPDF\
echo  Share the ENTIRE "PixelPDF" folder. Run PixelPDF.exe inside it.
echo ============================================================
goto :eof

:err
echo.
echo Build failed. See the messages above.
exit /b 1
