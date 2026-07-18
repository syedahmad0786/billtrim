$ErrorActionPreference = "Continue"
Set-Location $PSScriptRoot
git init -b main 2>$null
git config core.longpaths true

$env:PYTHONUTF8 = "1"; $env:PYTHONIOENCODING = "utf-8"
Write-Host "`n=== VERIFY (real run on your machine) ==="
python verify.py
if ($LASTEXITCODE -ne 0) { Write-Host "VERIFY FAILED - not shipping."; exit 1 }

gh repo create syedahmad0786/billtrim --public --description "The AI Bill Audit: a smart meter for AI spend. Cache + route + compress your LLM traffic - same answers, 45-79% smaller bill (papers' band). Zero model calls in the audit path; planted-ground-truth verify suite." 2>&1 | Select-Object -Last 1
git remote remove origin 2>$null
git remote add origin https://github.com/syedahmad0786/billtrim.git
git add -A
git -c user.name="Ahmad Bukhari" -c user.email="ahmadbukhari4245@gmail.com" commit -m "ship: billtrim v1 - verified AI bill audit (cache+route+compress)" 2>&1 | Select-Object -Last 1
git push -u origin main 2>&1 | Select-Object -Last 1
Write-Host "`nbilltrim shipped -> https://github.com/syedahmad0786/billtrim"
