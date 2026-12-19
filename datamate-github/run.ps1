param(
    [string]$Data = "./data/train",
    [ValidateSet("development","validation","all")][string]$Partition = "validation",
    [string]$Python = ""
)
$ErrorActionPreference = "Stop"
if (-not $Python) {
    $venvPy = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
    if (Test-Path -LiteralPath $venvPy) { $Python = $venvPy }
    else { $Python = (Get-Command python -ErrorAction Stop).Source }
}
$runRoot = Join-Path $PSScriptRoot ("runs\" + $Partition)
New-Item -ItemType Directory -Force -Path $runRoot | Out-Null
$prediction = Join-Path $runRoot "submission.jsonl"
$splitArgs = @()
if ($Partition -ne "all") {
    $splitArgs = @("--split-file", (Join-Path $PSScriptRoot "split.json"), "--partition", $Partition)
}
& $Python (Join-Path $PSScriptRoot "baseline.py") --data $Data --output $prediction --logs (Join-Path $runRoot "logs") @splitArgs
if ($LASTEXITCODE -ne 0) { throw "Inference failed." }
if (Test-Path -LiteralPath (Join-Path $Data "answers.jsonl")) {
    & $Python (Join-Path $PSScriptRoot "evaluate.py") --data $Data --predictions $prediction --report (Join-Path $runRoot "score.json") @splitArgs
    if ($LASTEXITCODE -ne 0) { throw "Evaluation failed." }
}
Write-Host "Results: $runRoot"

