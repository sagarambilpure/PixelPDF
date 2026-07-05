# Launch PixelPDF using the dedicated conda environment.
$PyExe = "C:\Users\Sagar\anaconda3\envs\pdfeditor\python.exe"
& $PyExe (Join-Path $PSScriptRoot "run.py") @args
