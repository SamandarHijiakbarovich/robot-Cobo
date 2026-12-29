# Kobo Robot o'rnatish skripti (Ornatish.bat chaqiradi)
$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"   # aks holda yuklab olish juda sekin
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
function Tekshir($nima) { if ($LASTEXITCODE -ne 0) { throw "$nima bajarilmadi (kod $LASTEXITCODE). Internetni tekshirib, qayta urinib ko'ring." } }
$Dir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Dir
function Qadam($m) { Write-Host "`n==> $m" -ForegroundColor Cyan }
function YangilaPath { $env:Path = [Environment]::GetEnvironmentVariable("Path","Machine") + ";" + [Environment]::GetEnvironmentVariable("Path","User") }

Qadam "Python tekshirilmoqda"
$py = $null
foreach ($c in @("py -3", "python")) {
  try { $v = & cmd /c "$c --version" 2>$null; if ($v -match "Python 3\.(1[0-9])") { $py = $c; break } } catch {}
}
if (-not $py) {
  Qadam "Python 3.12 o'rnatilmoqda (winget)"
  winget install -e --id Python.Python.3.12 --scope machine --accept-package-agreements --accept-source-agreements; Tekshir "Python o'rnatish"
  YangilaPath
  $py = "py -3"
}

Qadam "Tesseract OCR tekshirilmoqda"
$TessDir = "C:\Program Files\Tesseract-OCR"
if (-not (Test-Path "$TessDir\tesseract.exe")) {
  winget install -e --id UB-Mannheim.TesseractOCR --accept-package-agreements --accept-source-agreements
}
if (-not (Test-Path "$TessDir\tesseract.exe")) { throw "Tesseract o'rnatilmadi. Internetni tekshirib, qayta urinib ko'ring." }

Qadam "O'zbek (kirill) va rus til fayllari"
foreach ($t in @("uzb_cyrl", "rus", "eng")) {
  $f = "$TessDir\tessdata\$t.traineddata"
  if (-not (Test-Path $f)) {
    Invoke-WebRequest -UseBasicParsing "https://github.com/tesseract-ocr/tessdata_fast/raw/main/$t.traineddata" -OutFile $f
  }
}

Qadam "Python muhiti va kutubxonalar"
if (-not (Test-Path ".venv\Scripts\python.exe")) { & cmd /c "$py -m venv .venv"; Tekshir "Python muhitini yaratish" }
& ".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet; Tekshir "pip yangilash"
& ".venv\Scripts\python.exe" -m pip install -r requirements.txt --quiet; Tekshir "Kutubxonalarni o'rnatish"

Qadam "Ish stolida yorliq"
$desk = [Environment]::GetFolderPath("CommonDesktopDirectory")
$sh = (New-Object -ComObject WScript.Shell).CreateShortcut("$desk\Kobo Robot.lnk")
$sh.TargetPath = "$Dir\Robot.bat"
$sh.WorkingDirectory = $Dir
$sh.IconLocation = "$env:SystemRoot\System32\shell32.dll,165"
$sh.Save()

Write-Host "`nTayyor! Ish stolidagi 'Kobo Robot' yorlig'ini bosing." -ForegroundColor Green
