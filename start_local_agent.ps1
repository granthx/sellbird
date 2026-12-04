# Start Harvey Local Multi-Product AI Sales Agent with optimal local acceleration.
# Enables Ollama Vulkan iGPU acceleration when available (falls back to CPU automatically)
# and keeps the active model warm in memory for fast interactive responses.

$ErrorActionPreference = "SilentlyContinue"
$ollamaExe = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"

$env:OLLAMA_IGPU_ENABLE = "1"
$env:OLLAMA_KEEP_ALIVE = "30m"

try {
    Invoke-RestMethod -Uri "http://127.0.0.1:11434/api/tags" -TimeoutSec 2 | Out-Null
    Write-Host "Local Ollama is already running at http://127.0.0.1:11434"
} catch {
    if (Test-Path $ollamaExe) {
        Write-Host "Starting local Ollama server (Vulkan iGPU enabled where supported)..."
        Start-Process -FilePath $ollamaExe -ArgumentList "serve" -WindowStyle Hidden
        Start-Sleep -Seconds 3
    } else {
        Write-Warning "Ollama executable not found at $ollamaExe. Start Ollama manually with 'ollama serve'."
    }
}

Set-Location $PSScriptRoot
& ".\.venv\Scripts\python.exe" "run_local_agent.py"
