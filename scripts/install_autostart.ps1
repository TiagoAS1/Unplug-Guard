$ErrorActionPreference = "Stop"

# Locate the project root directory (anchored to script location, with CWD fallback)
$ProjectRoot = if (Test-Path "$PSScriptRoot\..\.venv\Scripts") {
    (Resolve-Path "$PSScriptRoot\..").Path
} elseif (Test-Path ".\.venv\Scripts") {
    (Resolve-Path ".").Path
} else {
    throw "Virtual environment (.venv) not found. Run this script from the project root directory."
}

# Prefer the custom UnplugGuard.exe wrapper; fall back to pythonw.exe for contributors
$CustomExe = Join-Path $ProjectRoot ".venv\Scripts\UnplugGuard.exe"
$DefaultExe = Join-Path $ProjectRoot ".venv\Scripts\pythonw.exe"

if (Test-Path $CustomExe) {
    $ExePath = $CustomExe
} elseif (Test-Path $DefaultExe) {
    $ExePath = $DefaultExe
} else {
    throw "No Python executable found in .venv\Scripts\."
}

$TaskName = "UnplugGuard"

# Configure executable, module entrypoint, and working directory at the project root
$Action = New-ScheduledTaskAction `
    -Execute $ExePath `
    -Argument "-m unplug_guard.main" `
    -WorkingDirectory $ProjectRoot

# Trigger on user logon with a 5s delay so the system tray is ready
$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$Trigger.Delay = "PT5S"

# Laptop-friendly settings: allow starting and keep running while on battery
$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Days 0) `
    -MultipleInstances IgnoreNew

# Interactive user session without requiring administrator elevation (UAC)
$Principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Principal $Principal `
    -Force | Out-Null

Write-Host "Success! Scheduled task '$TaskName' registered for: $ExePath" -ForegroundColor Green
