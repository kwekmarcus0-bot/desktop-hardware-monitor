$ErrorActionPreference = 'Stop'

$base = $PSScriptRoot
$lhmDir = Join-Path $base 'vendor\LHM'
$dataDir = Join-Path $base 'data'
New-Item -ItemType Directory -Force -Path $dataDir | Out-Null

$outFile = Join-Path $dataDir 'sensors.json'
$logFile = Join-Path $dataDir 'bridge.log'

function Write-Log([string]$message) {
    try {
        $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') $message"
        Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
        if ((Get-Item -LiteralPath $logFile).Length -gt 1MB) {
            Move-Item -LiteralPath $logFile -Destination "$logFile.old" -Force
        }
    } catch { }
}

$autostartFlag = Join-Path $dataDir 'autostart.off'
if (Test-Path -LiteralPath $autostartFlag) {
    Write-Log 'autostart disabled, bridge exiting'
    exit 0
}

Write-Log 'bridge starting'

$dll = Join-Path $lhmDir 'LibreHardwareMonitorLib.dll'
if (-not (Test-Path -LiteralPath $dll)) {
    Write-Log "missing $dll"
    exit 1
}

[Environment]::CurrentDirectory = $lhmDir

try {
    [Reflection.Assembly]::LoadFrom($dll) | Out-Null
    Add-Type -ReferencedAssemblies $dll -TypeDefinition @"
using LibreHardwareMonitor.Hardware;
public class UpdateVisitor : IVisitor {
    public void VisitComputer(IComputer computer) { computer.Traverse(this); }
    public void VisitHardware(IHardware hardware) {
        hardware.Update();
        foreach (IHardware sub in hardware.SubHardware) sub.Accept(this);
    }
    public void VisitSensor(ISensor sensor) { }
    public void VisitParameter(IParameter parameter) { }
}
"@
} catch {
    Write-Log ("load error: " + ($_ | Out-String))
    exit 1
}

$computer = $null
try {
    $computer = New-Object LibreHardwareMonitor.Hardware.Computer
    $computer.IsCpuEnabled = $true
    $computer.IsGpuEnabled = $true
    $computer.IsMotherboardEnabled = $true
    $computer.IsMemoryEnabled = $true
    $computer.IsStorageEnabled = $false
    $computer.IsNetworkEnabled = $false
    $computer.Open()
    Write-Log 'computer opened'
} catch {
    Write-Log ("open error: " + ($_ | Out-String))
    exit 1
}

function Get-SensorList([object]$hardware, [System.Collections.ArrayList]$list) {
    foreach ($sensor in $hardware.Sensors) {
        $value = $null
        if ($null -ne $sensor.Value) { $value = [double]$sensor.Value }
        $null = $list.Add([ordered]@{
            hw     = $hardware.HardwareType.ToString()
            hwName = $hardware.Name
            type   = $sensor.SensorType.ToString()
            name   = $sensor.Name
            id     = $sensor.Identifier.ToString()
            value  = $value
        })
    }
    foreach ($sub in $hardware.SubHardware) {
        Get-SensorList $sub $list
    }
}

$visitor = New-Object UpdateVisitor
$utf8 = New-Object System.Text.UTF8Encoding($false)

try {
    while ($true) {
        try {
            $computer.Accept($visitor)
            $list = New-Object System.Collections.ArrayList
            foreach ($hardware in $computer.Hardware) {
                Get-SensorList $hardware $list
            }
            $payload = [ordered]@{
                ts      = [DateTimeOffset]::UtcNow.ToUnixTimeMilliseconds()
                sensors = $list
            }
            $json = $payload | ConvertTo-Json -Depth 6 -Compress
            $tmp = "$outFile.tmp"
            [IO.File]::WriteAllText($tmp, $json, $utf8)
            Move-Item -LiteralPath $tmp -Destination $outFile -Force
        } catch {
            Write-Log ("loop error: " + ($_ | Out-String))
        }
        Start-Sleep -Milliseconds 1000
    }
} finally {
    if ($null -ne $computer) { $computer.Close() }
    Write-Log 'bridge stopped'
}
