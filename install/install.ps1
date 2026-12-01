# EB Meta Ads skill installer (Windows). Safe to run again to update.
#   powershell -ExecutionPolicy Bypass -File install.ps1
$ErrorActionPreference = "Stop"

$Src    = Split-Path -Parent $PSScriptRoot
$Dest   = Join-Path $HOME ".claude\skills\eb-meta-ads"
$EnvDir = Join-Path $HOME ".eb-meta-ads"
$Py     = Join-Path $EnvDir "venv\Scripts\python.exe"

function Step($i, $t) { Write-Host "`n[$i/5] $t" -ForegroundColor Cyan }
function Fail($t) { Write-Host "`nSetup stopped: $t`nSend a screenshot of this window to Edu." -ForegroundColor Red; exit 1 }

Step 1 "Copying the skill into Claude Code"
New-Item -ItemType Directory -Force -Path (Join-Path $HOME ".claude\skills") | Out-Null
if ((Resolve-Path $Src).Path -ne $Dest) {
  if (Test-Path $Dest) { Remove-Item -Recurse -Force $Dest }
  Copy-Item -Recurse $Src $Dest
}
Write-Host "  ok  $Dest"

Step 2 "Getting uv (installs Python for the skill, nothing system-wide)"
$Uv = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $Uv) { $Uv = Join-Path $HOME ".local\bin\uv.exe" }
if (-not (Test-Path $Uv)) {
  try { $env:UV_NO_MODIFY_PATH = "1"; Invoke-RestMethod https://astral.sh/uv/install.ps1 | Invoke-Expression | Out-Null }
  catch { Fail "could not download uv (check the internet connection)" }
}
Write-Host "  ok  $Uv"

Step 3 "Creating the skill's Python and installing Playwright + Pillow"
New-Item -ItemType Directory -Force -Path $EnvDir | Out-Null
if (-not (Test-Path $Py)) { & $Uv venv (Join-Path $EnvDir "venv") --python 3.12 --quiet; if ($LASTEXITCODE) { Fail "could not create the Python environment" } }
& $Uv pip install --python $Py --quiet --upgrade playwright pillow; if ($LASTEXITCODE) { Fail "could not install playwright/pillow" }
Write-Host "  ok  $Py"

Step 4 "Downloading the headless browser used for ad screenshots (about 150 MB, once)"
& $Py -m playwright install chromium | Out-Null; if ($LASTEXITCODE) { Fail "could not download Chromium" }
Write-Host "  ok  chromium"

Step 5 "Self-test"
& $Py (Join-Path $Dest "scripts\selftest.py"); if ($LASTEXITCODE) { Fail "self-test failed" }


Write-Host "`nAll set." -ForegroundColor Green
Write-Host "Next: restart Claude Code, then type:   set up eb-meta-ads"
Write-Host "Claude will check your Meta, Google Drive and ClickUp connections with you."
