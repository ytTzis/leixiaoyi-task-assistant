param([Parameter(Mandatory=$true)][string]$Root,[Parameter(Mandatory=$true)][string]$Stage,[int]$ParentId=0,[switch]$NoRestart)
$ErrorActionPreference='Stop'
$files=@('LeiXiaoYiAssistant.exe','automation.exe','task_manager.ps1','install_task.ps1','app.ico','updater.ps1','VERSION')
$Root=[IO.Path]::GetFullPath($Root)
$Stage=[IO.Path]::GetFullPath($Stage)
$updatesRoot=Join-Path $Root '.updates'
if (-not $Stage.StartsWith($updatesRoot+[IO.Path]::DirectorySeparatorChar,[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid staging directory' }
foreach ($name in $files) { if (-not (Test-Path -LiteralPath (Join-Path $Stage $name) -PathType Leaf)) { throw 'Incomplete update' } }
$backup=Join-Path (Split-Path $Stage -Parent) ('backup-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $backup | Out-Null
$replaced=@()
$created=@()
$restoreEnabled=$false
function Copy-WithRetry([string]$Source,[string]$Destination) {
    for ($attempt=0; $attempt -lt 30; $attempt++) {
        try { Copy-Item -LiteralPath $Source -Destination $Destination -Force; return }
        catch { if ($attempt -eq 29) { throw }; Start-Sleep -Milliseconds 300 }
    }
}
try {
    if ($ParentId -gt 0) {
        $parent=Get-Process -Id $ParentId -ErrorAction SilentlyContinue
        if ($parent -and -not $parent.WaitForExit(45000)) { throw 'App did not close' }
    }
    $running=Get-ScheduledTask -TaskName 'Codex-LeiXiaoYi-Daily-1500' -ErrorAction SilentlyContinue
    if ($running -and $running.State -eq 'Running') { throw 'Automation is running; update postponed' }
    if ($running -and $running.Settings.Enabled) {
        Disable-ScheduledTask -TaskName $running.TaskName | Out-Null
        $restoreEnabled=$true
        if ((Get-ScheduledTask -TaskName $running.TaskName).State -eq 'Running') { throw 'Automation started; update postponed' }
    }
    foreach ($name in $files) {
        $target=Join-Path $Root $name
        if (Test-Path -LiteralPath $target) { Copy-Item -LiteralPath $target -Destination (Join-Path $backup $name); $replaced += $name }
        else { $created += $name }
        Copy-WithRetry (Join-Path $Stage $name) $target
    }
    'Update installed' | Set-Content -LiteralPath (Join-Path $Root 'update.log') -Encoding UTF8
} catch {
    $failure=$_
    foreach ($name in $replaced) { Copy-WithRetry (Join-Path $backup $name) (Join-Path $Root $name) }
    foreach ($name in $created) { Remove-Item -LiteralPath (Join-Path $Root $name) -Force -ErrorAction SilentlyContinue }
    $failure | Out-String | Set-Content -LiteralPath (Join-Path $Root 'update.log') -Encoding UTF8
} finally {
    if ($restoreEnabled) { Enable-ScheduledTask -TaskName 'Codex-LeiXiaoYi-Daily-1500' | Out-Null }
    if (-not $NoRestart) {
        $env:PYINSTALLER_RESET_ENVIRONMENT='1'
        Start-Process -FilePath (Join-Path $Root 'LeiXiaoYiAssistant.exe')
    }
}
