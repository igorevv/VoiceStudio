$ErrorActionPreference = "Stop"

Write-Host "VoiceStudio — Kaggle Remote Worker setup" -ForegroundColor Cyan
$url = Read-Host "Paste the HTTPS Cloudflare URL printed by the Kaggle notebook"
if ($url -notmatch '^https://[a-zA-Z0-9.-]+$') {
    throw "Invalid URL. Use the https://...trycloudflare.com address from Kaggle."
}
$secure = Read-Host "Paste the Kaggle worker token (input is hidden)" -AsSecureString
$ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
try {
    $token = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr)
} finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr)
}
if ([string]::IsNullOrWhiteSpace($token) -or $token.Length -lt 32) {
    throw "The worker token must contain at least 32 characters."
}

[Environment]::SetEnvironmentVariable("VOICESTUDIO_WORKER_URL", $url.TrimEnd("/"), "User")
[Environment]::SetEnvironmentVariable("VOICESTUDIO_WORKER_TOKEN", $token, "User")
[Environment]::SetEnvironmentVariable("OMNIVOICE_TTS_BACKEND", "omnivoice-kaggle", "User")
[Environment]::SetEnvironmentVariable("VOICESTUDIO_WORKER_TIMEOUT", "900", "User")

Write-Host ""
Write-Host "Configuration saved to your Windows user environment." -ForegroundColor Green
Write-Host "Close every VoiceStudio window and launch it again so the backend receives the new variables."
Write-Host "When Kaggle restarts and gives you a new tunnel URL, run this script again."
