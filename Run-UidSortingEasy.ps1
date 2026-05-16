Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $scriptDir ".paddleocr-venv\Scripts\python.exe"
$ocrScript = Join-Path $scriptDir "paddle_rescan_unknown.py"

function Ask-Choice {
    param(
        [Parameter(Mandatory = $true)][string]$Title,
        [Parameter(Mandatory = $true)][string[]]$Options
    )

    while ($true) {
        Write-Host ""
        Write-Host $Title
        for ($i = 0; $i -lt $Options.Count; $i++) {
            Write-Host ("  {0}. {1}" -f ($i + 1), $Options[$i])
        }

        $answer = Read-Host "请输入数字"
        $number = 0
        if ([int]::TryParse($answer, [ref]$number) -and $number -ge 1 -and $number -le $Options.Count) {
            return $number
        }

        Write-Host "输入无效，请重新输入。" -ForegroundColor Yellow
    }
}

Write-Host "截图 UID 自动分类工具" -ForegroundColor Cyan
Write-Host "这个工具会调用 PaddleOCR 识别截图角落里的 UID。"
Write-Host "建议先选择[预览]，确认日志没问题后，再选择[正式移动]。"
Write-Host ""

if (-not (Test-Path -LiteralPath $python)) {
    throw "找不到 Python 环境：$python"
}
if (-not (Test-Path -LiteralPath $ocrScript)) {
    throw "找不到 OCR 脚本：$ocrScript"
}

$targetRoot = Read-Host "请输入要处理的截图总目录，例如 D:\SomeScreenshots。直接回车表示当前目录"
if ([string]::IsNullOrWhiteSpace($targetRoot)) {
    $targetRoot = $scriptDir
}
$targetRoot = (Resolve-Path -LiteralPath $targetRoot).Path

$folderChoice = Ask-Choice "图片现在放在哪里？" @(
    "放在目标目录里的[未识别]文件夹中",
    "直接放在目标目录中"
)
$unknownFolder = if ($folderChoice -eq 1) { "未识别" } else { "." }

$ruleChoice = Ask-Choice "UID 在截图的哪个位置？" @(
    "右下角：123456789 / 987654321 / 1234567890",
    "左下角：111222333 / 444555666 / 7778889990"
)

if ($ruleChoice -eq 1) {
    $corner = "right-bottom"
    $knownUids = @("123456789", "987654321", "1234567890")
    $minOverlap = "5"
    $logName = "paddle_right_bottom_easy_log.csv"
}
else {
    $corner = "left-bottom"
    $knownUids = @("111222333", "444555666", "7778889990")
    $minOverlap = "6"
    $logName = "paddle_left_bottom_easy_log.csv"
}

$actionChoice = Ask-Choice "这次要怎么执行？" @(
    "只预览，不移动图片",
    "正式移动识别成功的图片"
)

$argsList = @(
    $ocrScript,
    "--root", $targetRoot,
    "--unknown-folder", $unknownFolder,
    "--fast",
    "--corner", $corner,
    "--known-uids"
) + $knownUids + @(
    "--min-overlap", $minOverlap,
    "--progress-every", "25",
    "--log", $logName
)

if ($actionChoice -eq 2) {
    $argsList += "--move"
}

Write-Host ""
Write-Host "即将开始处理：" -ForegroundColor Cyan
Write-Host "目标目录：$targetRoot"
Write-Host "扫描位置：$unknownFolder"
Write-Host "UID 位置：$corner"
Write-Host "合法 UID：$($knownUids -join ', ')"
Write-Host "执行方式：$(if ($actionChoice -eq 2) { '正式移动' } else { '只预览' })"
Write-Host "日志文件：$(Join-Path $targetRoot $logName)"
Write-Host ""

if ($actionChoice -eq 2) {
    $confirm = Read-Host "正式移动会改变文件位置。确认继续请输入 yes"
    if ($confirm -ne "yes") {
        Write-Host "已取消。"
        exit 0
    }
}

& $python @argsList

Write-Host ""
Write-Host "处理完成。请查看上面输出的统计和 CSV 日志。" -ForegroundColor Green



