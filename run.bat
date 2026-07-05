@echo off
REM Launch PixelPDF using the dedicated conda environment.
set PYEXE=C:\Users\Sagar\anaconda3\envs\pdfeditor\python.exe
"%PYEXE%" "%~dp0run.py" %*
