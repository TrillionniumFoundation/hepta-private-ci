$ErrorActionPreference = 'Stop'

# Git for Windows on the ARM runner does not include unzip. The pinned Rust
# tool installer invokes it to extract checksum-verified release archives.
$unzip = Get-Command unzip.exe -CommandType Application -ErrorAction SilentlyContinue
if ($null -eq $unzip) {
    # This package embeds the upstream binary, avoiding the legacy HTTP mirror
    # used by the older 6.0 Chocolatey package.
    choco.exe install unzip --version=6.0.0.20250209 --yes --no-progress --limit-output
    if ($LASTEXITCODE -ne 0) {
        throw "Installing unzip failed with exit code $LASTEXITCODE"
    }
    $unzip = Get-Command unzip.exe -CommandType Application -ErrorAction Stop
}

& $unzip.Source -v
if ($LASTEXITCODE -ne 0) {
    throw "Verifying unzip failed with exit code $LASTEXITCODE"
}

# Make the executable visible to later Git Bash steps as well as PowerShell.
Split-Path -Parent $unzip.Source | Out-File -FilePath $env:GITHUB_PATH -Encoding utf8 -Append
