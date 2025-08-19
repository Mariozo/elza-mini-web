param(
    [int]$Port = 8000,
    [string]$Bind = "0.0.0.0",
    [string]$VenvDir = ".venv",
    [switch]$NoDeps,
    [int]$TestSeconds = 0
)

$ErrorActionPreference = "Stop"

$startDir = Get-Location
try {
    Set-Location -Path (Split-Path -Parent $PSCommandPath)

    $stamp   = Get-Date -Format "yyyyMMdd_HHmmss"
    $logPath = Join-Path $env:TEMP "elza_ui_$stamp.transcript.log"
    Start-Transcript -Path $logPath -Force | Out-Null

    $py = Join-Path $VenvDir "Scripts\python.exe"
    if (!(Test-Path $py)) {
        python -m venv $VenvDir | Out-Null
        $py = Join-Path $VenvDir "Scripts\python.exe"
    }

    if (-not $NoDeps) {
        & $py -m pip install --upgrade pip | Out-Null
        if (Test-Path "requirements.txt") { & $py -m pip install -r requirements.txt | Out-Null }
    }

    $uvArgs = @("-m","uvicorn","web.server:app","--app-dir","..","--host",$Bind,"--port",$Port.ToString(),"--reload")

    if ($TestSeconds -gt 0) {
        $outFile = Join-Path $env:TEMP "elza_ui_$stamp.stdout.log"
        $errFile = Join-Path $env:TEMP "elza_ui_$stamp.stderr.log"

        $proc = Start-Process -FilePath $py -ArgumentList $uvArgs -NoNewWindow -PassThru `
                              -RedirectStandardOutput $outFile -RedirectStandardError $errFile

        Start-Sleep -Seconds $TestSeconds

        try { $wshell = New-Object -ComObject WScript.Shell; $wshell.SendKeys('^c'); Start-Sleep -Milliseconds 200 } catch {}
        if (!$proc.HasExited) { try { $proc.CloseMainWindow() | Out-Null } catch {}; Start-Sleep -Milliseconds 300 }
        if (!$proc.HasExited) { try { Stop-Process -Id $proc.Id -Force } catch {} }

        $combined = @()
        if (Test-Path $logPath) { $combined += (Get-Content $logPath -Raw) }
        if (Test-Path $outFile) { $combined += (Get-Content $outFile -Raw) }
        if (Test-Path $errFile) { $combined += (Get-Content $errFile -Raw) }
        $combined -join "`r`n" | Set-Clipboard
        Clear-Host
    } else {
        & $py @uvArgs
    }
}
finally {
    try { Stop-Transcript | Out-Null } catch {}
    Set-Location $startDir
}
