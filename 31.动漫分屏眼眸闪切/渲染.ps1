Set-Location -LiteralPath $PSScriptRoot
python render.py
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python verify.py
