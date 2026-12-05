$ErrorActionPreference = 'Stop'

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
$isAdmin = $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Start-Process -FilePath 'powershell.exe' -Verb RunAs -ArgumentList @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$PSCommandPath`""
    )
    exit
}

$base = $PSScriptRoot
$dataDir = Join-Path $base 'data'
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null
Start-Transcript -Path (Join-Path $base 'setup.log') -Force | Out-Null

Write-Host '=== 桌面监控安装 ===' -ForegroundColor Cyan

# 0. Python 虚拟环境与依赖
$venvPython = Join-Path $base '.venv\Scripts\python.exe'
$venvPythonw = Join-Path $base '.venv\Scripts\pythonw.exe'
if (-not (Test-Path $venvPythonw)) {
    Write-Host '创建 Python 虚拟环境...' -ForegroundColor Yellow
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        & $pyLauncher.Source -3 -m venv (Join-Path $base '.venv')
    } else {
        $python = Get-Command python -ErrorAction SilentlyContinue
        if (-not $python) {
            throw '未找到 Python，请先安装 Python 3.10+ 并加入 PATH。'
        }
        & $python.Source -m venv (Join-Path $base '.venv')
    }
    if (-not (Test-Path $venvPythonw)) {
        throw '虚拟环境创建失败，请检查 Python 安装。'
    }
}
$pipCheck = & $venvPython -m pip --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host '虚拟环境缺少 pip，正在修复...' -ForegroundColor Yellow
    & $venvPython -m ensurepip --upgrade | Out-Null
}
Write-Host '安装 Python 依赖...' -ForegroundColor Yellow
& $venvPython -m pip install --disable-pip-version-check -q -r (Join-Path $base 'requirements.txt')
if ($LASTEXITCODE -ne 0) {
    throw '依赖安装失败，请检查网络或 requirements.txt。'
}
Write-Host 'Python 依赖已就绪。' -ForegroundColor Green

# 1. PawnIO 驱动
$pawnioKey = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\PawnIO'
$pawnioSetup = Join-Path $base 'vendor\LHM\PawnIO_setup.exe'
if (-not (Test-Path $pawnioKey)) {
    if (-not (Test-Path $pawnioSetup)) {
        throw "找不到 PawnIO_setup.exe，请确认 vendor\LHM 完整。"
    }
    Write-Host '安装 PawnIO 驱动...' -ForegroundColor Yellow
    & $pawnioSetup -install -silent
    Start-Sleep -Seconds 3
}
if (-not (Test-Path $pawnioKey)) {
    throw 'PawnIO 安装失败，请查看安装器提示。'
}
Write-Host 'PawnIO 已就绪。' -ForegroundColor Green

# 2. 清理旧的桥接进程
Get-CimInstance Win32_Process |
    Where-Object { $_.CommandLine -like '*bridge.ps1*' } |
    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 3. 注册后台数据源计划任务
$taskName = 'DesktopMonitorWidgetBridge'
$bridge = Join-Path $base 'bridge.ps1'
$powershell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
$user = $identity.Name

$action = New-ScheduledTaskAction -Execute $powershell `
    -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$bridge`""
$trigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$taskPrincipal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew `
    -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1)

Stop-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $taskName -Action $action -Trigger $trigger `
    -Principal $taskPrincipal -Settings $settings -Force | Out-Null
Start-ScheduledTask -TaskName $taskName
Write-Host '后台数据源计划任务已注册并启动。' -ForegroundColor Green

# 4. 注册悬浮窗计划任务（开机自启，普通权限）
$widgetTask = 'DesktopMonitorWidget'
$wscript = Join-Path $env:SystemRoot 'System32\wscript.exe'
$widgetAction = New-ScheduledTaskAction -Execute $wscript `
    -Argument "`"$base\start.vbs`""
$widgetTrigger = New-ScheduledTaskTrigger -AtLogOn -User $user
$widgetPrincipal = New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive
$widgetSettings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit ([TimeSpan]::Zero) -MultipleInstances IgnoreNew

Stop-ScheduledTask -TaskName $widgetTask -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $widgetTask -Action $widgetAction -Trigger $widgetTrigger `
    -Principal $widgetPrincipal -Settings $widgetSettings -Force | Out-Null
Start-ScheduledTask -TaskName $widgetTask
Write-Host '悬浮窗计划任务已注册并启动。' -ForegroundColor Green

# 删除旧的启动文件夹快捷方式，避免重复启动
$startup = [Environment]::GetFolderPath('Startup')
$shortcutPath = Join-Path $startup '桌面监控.lnk'
if (Test-Path $shortcutPath) {
    Remove-Item $shortcutPath -Force
    Write-Host '已清理旧的启动文件夹快捷方式。' -ForegroundColor DarkGray
}

Start-Sleep -Seconds 8
$json = Join-Path $dataDir 'sensors.json'
if (Test-Path $json) {
    $age = [int]((Get-Date) - (Get-Item $json).LastWriteTime).TotalSeconds
    Write-Host "数据源正常，传感器文件更新于 $age 秒前。" -ForegroundColor Green
} else {
    Write-Host '数据源暂未写出文件，请查看 data\bridge.log。' -ForegroundColor Yellow
}

# 新安装默认开启开机自启
Remove-Item -LiteralPath (Join-Path $dataDir 'autostart.off') -Force -ErrorAction SilentlyContinue

Write-Host ''
Write-Host '完成。以后开机自动运行；托盘图标右键可退出。' -ForegroundColor Cyan
Write-Host '如需调整位置，直接拖动悬浮窗即可，位置会自动保存。'
Stop-Transcript | Out-Null
