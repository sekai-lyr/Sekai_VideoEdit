Set-Location $PSScriptRoot
python render.py project.json --frames
python render.py project.json
python verify.py project.json
