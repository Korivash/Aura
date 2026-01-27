# ═══════════════════════════════════════════════════════════════════════════════
# EXPORT MEDIA GROUP - WATCHDOG SERVICE
# Advanced auto-restart with health monitoring
# ═══════════════════════════════════════════════════════════════════════════════

$ErrorActionPreference = "Continue"

# Configuration
$scriptPath = $PSScriptRoot
$pythonScript = Join-Path $scriptPath "start.py"
$logFile = Join-Path $scriptPath "logs\watchdog.log"
$maxRestarts = 100
$restartDelay = 10
$healthCheckInterval = 60

# Ensure logs directory exists
$logsDir = Join-Path $scriptPath "logs"
if (-not (Test-Path $logsDir)) {
    New-Item -ItemType Directory -Path $logsDir -Force | Out-Null
}

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $logMessage = "[$timestamp] $Message"
    Write-Host $logMessage
    Add-Content -Path $logFile -Value $logMessage
}

function Show-Banner {
    Write-Host ""
    Write-Host "  ███████╗███╗   ███╗ ██████╗ " -ForegroundColor Cyan
    Write-Host "  ██╔════╝████╗ ████║██╔════╝ " -ForegroundColor Cyan
    Write-Host "  █████╗  ██╔████╔██║██║  ███╗" -ForegroundColor Cyan
    Write-Host "  ██╔══╝  ██║╚██╔╝██║██║   ██║" -ForegroundColor Cyan
    Write-Host "  ███████╗██║ ╚═╝ ██║╚██████╔╝" -ForegroundColor Cyan
    Write-Host "  ╚══════╝╚═╝     ╚═╝ ╚═════╝ " -ForegroundColor Cyan
    Write-Host ""
    Write-Host "  Export Media Group v4.1 - Watchdog Mode" -ForegroundColor Green
    Write-Host "  ═══════════════════════════════════════════" -ForegroundColor DarkGray
    Write-Host ""
}

function Start-Bot {
    Write-Log "Starting EMG Bot..."
    
    $process = Start-Process -FilePath "python" -ArgumentList $pythonScript -WorkingDirectory $scriptPath -PassThru -NoNewWindow
    
    return $process
}

# Main loop
Show-Banner
Write-Log "Watchdog started"
Write-Log "Script: $pythonScript"
Write-Log "Max restarts: $maxRestarts"

$restartCount = 0

while ($restartCount -lt $maxRestarts) {
    $process = Start-Bot
    
    if ($null -eq $process) {
        Write-Log "ERROR: Failed to start process"
        Start-Sleep -Seconds $restartDelay
        $restartCount++
        continue
    }
    
    Write-Log "Bot started with PID: $($process.Id)"
    
    # Wait for process to exit
    $process.WaitForExit()
    
    $exitCode = $process.ExitCode
    Write-Log "Bot exited with code: $exitCode"
    
    $restartCount++
    
    if ($restartCount -ge $maxRestarts) {
        Write-Log "ERROR: Max restarts ($maxRestarts) reached. Stopping watchdog."
        break
    }
    
    Write-Log "Restart #$restartCount - Waiting $restartDelay seconds..."
    Start-Sleep -Seconds $restartDelay
}

Write-Log "Watchdog stopped"
