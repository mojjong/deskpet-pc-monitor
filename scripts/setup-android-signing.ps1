# DeskPet owner-only one-time Android signing setup (Windows PowerShell 5.1+).
# Private key stays outside the repo; never share the password or the .p12 file.
$ErrorActionPreference = 'Stop'
$repo = 'mojjong/deskpet-pc-monitor'
$gh = Get-Command gh -ErrorAction SilentlyContinue
if (-not $gh) { throw 'Install GitHub CLI: winget install --id GitHub.cli -e ; reopen PowerShell then retry.' }
$kt = Get-Command keytool -ErrorAction SilentlyContinue
if ($kt) { $keytool = $kt.Source } else {
    $keytool = Join-Path $env:ProgramFiles 'Android\Android Studio\jbr\bin\keytool.exe'
    if (-not (Test-Path $keytool)) { throw 'keytool not found. Install JDK 17 or add its bin folder to PATH.' }
}
function Check-Exit($message) { if ($LASTEXITCODE -ne 0) { throw $message } }
function Read-Password($prompt) {
    $secure = Read-Host $prompt -AsSecureString
    $ptr = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
    try { [Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr); $secure.Dispose() }
}
& gh auth status --hostname github.com
if ($LASTEXITCODE -ne 0) {
    & gh auth login --hostname github.com --git-protocol https --web
    Check-Exit 'GitHub login failed.'
}
$secretJson = & gh secret list --repo $repo --json name
Check-Exit 'Cannot access repository Actions Secrets. Sign in as the repository administrator.'
$secretNames = @($secretJson | ConvertFrom-Json | ForEach-Object { $_.name })
$varJson = & gh variable list --repo $repo --json name,value
Check-Exit 'Cannot access repository Actions Variables.'
$pin = @($varJson | ConvertFrom-Json | Where-Object { $_.name -eq 'ANDROID_SIGNING_CERT_SHA256' }) | Select-Object -First 1
$dir = Join-Path $env:USERPROFILE 'DeskPetSigning'
$key = Join-Path $dir 'deskpet-release.p12'
$exists = Test-Path -LiteralPath $key
if (-not $exists -and ($pin -or ($secretNames -contains 'ANDROID_KEYSTORE_BASE64') -or ($secretNames -contains 'ANDROID_KEYSTORE_PASSWORD'))) {
    throw 'Signing is already configured. Restore the original deskpet-release.p12 into your DeskPetSigning folder; never generate a replacement.'
}
New-Item -ItemType Directory -Path $dir -Force | Out-Null
$password = Read-Password 'Signing password (12+ ASCII characters, save in password manager)'
if ($password.Length -lt 12 -or $password -notmatch '^[\x21-\x7E]+$') { throw 'Use at least 12 printable ASCII characters without spaces.' }
$cert = Join-Path ([IO.Path]::GetTempPath()) ("deskpet-" + [Guid]::NewGuid().ToString() + ".cer")
try {
    if (-not $exists) {
        $confirmation = Read-Password 'Repeat signing password'
        if ($confirmation -cne $password) { throw 'Passwords do not match.' }
    }
    $env:DESKPET_KEYSTORE_PASSWORD = $password
    if (-not $exists) {
        & $keytool -genkeypair -keystore $key -storetype PKCS12 -alias deskpet -keyalg RSA -keysize 3072 -validity 10000 -dname 'CN=DeskPet Android Release' -storepass:env DESKPET_KEYSTORE_PASSWORD -keypass:env DESKPET_KEYSTORE_PASSWORD
        Check-Exit 'Key generation failed.'
    }
    & $keytool -exportcert -keystore $key -storetype PKCS12 -alias deskpet -storepass:env DESKPET_KEYSTORE_PASSWORD -file $cert
    Check-Exit 'Cannot read certificate. Check your signing password and key.'
    $fingerprint = (Get-FileHash -LiteralPath $cert -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($pin -and ($pin.value.ToLowerInvariant() -ne $fingerprint)) { throw 'Certificate mismatch. Refusing to replace the existing signing identity.' }
    # Send secrets over stdin; do not print their values or pass them in CLI arguments.
    [Convert]::ToBase64String([IO.File]::ReadAllBytes($key)) | & gh secret set ANDROID_KEYSTORE_BASE64 --repo $repo
    Check-Exit 'Failed to register keystore secret.'
    $password | & gh secret set ANDROID_KEYSTORE_PASSWORD --repo $repo
    Check-Exit 'Failed to register signing password secret.'
    if (-not $pin) {
        & gh variable set ANDROID_SIGNING_CERT_SHA256 --repo $repo --body $fingerprint
        Check-Exit 'Failed to register certificate fingerprint.'
    }
    Write-Host "Signing configured. Back up this key and password: $key"
    Write-Host "Public certificate SHA-256: $fingerprint"
    & gh workflow run build-android.yml --repo $repo --ref main
    Check-Exit 'Signing configured, but dispatch failed. Run Build Android & Windows manually in GitHub Actions.'
    Write-Host 'Build dispatched. Check GitHub Actions for results.'
} finally {
    Remove-Item -LiteralPath $cert -ErrorAction SilentlyContinue
    Remove-Item Env:DESKPET_KEYSTORE_PASSWORD -ErrorAction SilentlyContinue
    $password = $null
    $confirmation = $null
}
