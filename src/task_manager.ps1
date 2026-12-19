param(
    [ValidateSet('status','save-time','enable','disable','run','install')][string]$Action = 'status',
    [string]$Time = '00:10'
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$taskName = 'Codex-LeiXiaoYi-Daily-1500'
try {
    $task = Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue
    if ($Action -eq 'install') {
        if ($task -and $task.State -eq 'Running') { throw 'The task is already running or waiting.' }
        $automation = Join-Path $PSScriptRoot 'automation.exe'
        if (-not (Test-Path -LiteralPath $automation)) { throw 'automation.exe is missing. Extract the full release package.' }
        $actionDefinition = New-ScheduledTaskAction -Execute $automation -WorkingDirectory $PSScriptRoot
        if ($task) {
            Set-ScheduledTask -TaskName $taskName -Action $actionDefinition | Out-Null
        } else {
            $china=[TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTimeOffset]::Now,'China Standard Time')
            $trigger=New-ScheduledTaskTrigger -Daily -At '01:10'
            $trigger.StartBoundary=$china.ToString('yyyy-MM-dd')+'T00:10:00+08:00'
            $principal=New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Highest
            $settings=New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -ExecutionTimeLimit ([TimeSpan]::Zero) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
            Register-ScheduledTask -TaskName $taskName -Action $actionDefinition -Trigger $trigger -Principal $principal -Settings $settings -Description 'LeiXiaoYi local automation with game protection' | Out-Null
        }
        $task=Get-ScheduledTask -TaskName $taskName
    }
    if (-not $task) {
        if ($Action -ne 'status') { throw 'The scheduled task does not exist.' }
        @{ ok=$true; exists=$false } | ConvertTo-Json -Compress
        exit 0
    }
    switch ($Action) {
        'save-time' {
            $parsed = [datetime]::ParseExact($Time, 'HH:mm', [Globalization.CultureInfo]::InvariantCulture)
            $china = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([DateTimeOffset]::Now, 'China Standard Time')
            $trigger = New-ScheduledTaskTrigger -Daily -At '01:10'
            $trigger.StartBoundary = $china.ToString('yyyy-MM-dd') + 'T' + $parsed.ToString('HH:mm') + ':00+08:00'
            Set-ScheduledTask -TaskName $taskName -Trigger $trigger | Out-Null
        }
        'enable' { Enable-ScheduledTask -TaskName $taskName | Out-Null }
        'disable' { Disable-ScheduledTask -TaskName $taskName | Out-Null }
        'run' {
            if ($task.State -eq 'Running') { throw 'The task is already running or waiting.' }
            if (-not $task.Settings.Enabled) { throw 'Enable the schedule before running it.' }
            $settingsFile = Join-Path $PSScriptRoot 'app_settings.json'
            $executablePath = Join-Path $PSScriptRoot '雷小伊脱机日常.exe'
            if (Test-Path -LiteralPath $settingsFile) {
                $settingsData = Get-Content -LiteralPath $settingsFile -Raw -Encoding UTF8 | ConvertFrom-Json
                if (-not $settingsData.executable_path) { throw 'Configure the software location first.' }
                $executablePath = [string]$settingsData.executable_path
            }
            if (-not (Test-Path -LiteralPath $executablePath -PathType Leaf)) { throw 'The configured EXE cannot be found. Update the software location.' }
            $processName = [IO.Path]::GetFileNameWithoutExtension($executablePath)
            $app = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -eq $processName }
            if ($app) { throw 'LeiXiaoYi is already open. Close it before starting another run.' }
            Start-ScheduledTask -TaskName $taskName
        }
    }
    $task = Get-ScheduledTask -TaskName $taskName
    $info = Get-ScheduledTaskInfo -TaskName $taskName
    $boundary = @($task.Triggers)[0].StartBoundary
    $dailyTime = ([DateTimeOffset]::Parse($boundary)).ToOffset([TimeSpan]::FromHours(8)).ToString('HH:mm')
    $nextChina = ''
    $nextLocal = ''
    $lastLocal = ''
    if ($info.NextRunTime.Year -gt 2000) {
        $nextChina = [TimeZoneInfo]::ConvertTimeBySystemTimeZoneId([datetime]$info.NextRunTime, 'China Standard Time').ToString('yyyy-MM-dd HH:mm')
        $nextLocal = $info.NextRunTime.ToString('yyyy-MM-dd HH:mm')
    }
    if ($info.LastRunTime.Year -gt 2000) { $lastLocal = $info.LastRunTime.ToString('yyyy-MM-dd HH:mm:ss') }
    @{ ok=$true; exists=$true; enabled=[bool]$task.Settings.Enabled;
       state=$task.State.ToString(); time=$dailyTime; nextChina=$nextChina; nextLocal=$nextLocal;
       lastLocal=$lastLocal; result=[long]$info.LastTaskResult;
       unlimitedWait=($task.Settings.ExecutionTimeLimit -eq 'PT0S')
    } | ConvertTo-Json -Compress
} catch {
    @{ ok=$false; error=$_.Exception.Message } | ConvertTo-Json -Compress
    exit 1
}
