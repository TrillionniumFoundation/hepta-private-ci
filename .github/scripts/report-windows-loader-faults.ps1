$since = (Get-Date).AddMinutes(-45)
$ownedImage = '^(?:codex(?:[-_][a-z0-9_-]+)?|exec-server(?:[-_][a-z0-9_-]+)?|app-server(?:[-_][a-z0-9_-]+)?|core-all-test(?:-bin)?)\.exe$'
$applicationError = @{
    LogName = 'Application'
    ProviderName = 'Application Error'
    ID = 1000
    StartTime = $since
}
$applicationPopup = @{
    LogName = 'System'
    ProviderName = 'Application Popup'
    ID = 26
    StartTime = $since
}
$found = $false
foreach ($event in (Get-WinEvent -FilterHashtable $applicationError -MaxEvents 100 -ErrorAction SilentlyContinue)) {
    $fields = @{}
    $document = [xml]$event.ToXml()
    foreach ($field in $document.SelectNodes("/*[local-name()='Event']/*[local-name()='EventData']/*[local-name()='Data']")) {
        if ($field.HasAttribute('Name')) {
            $fields[$field.GetAttribute('Name')] = $field.InnerText
        }
    }
    $application = $fields['AppName']
    if ($application -notmatch $ownedImage) {
        continue
    }
    $module = $fields['ModuleName']
    if ($module -notmatch '^[a-z0-9_.-]+$') {
        $module = 'unknown'
    }
    $code = $fields['ExceptionCode']
    if ($code -notmatch '^(0x)?[0-9a-f]{8}$') {
        $code = 'unknown'
    }
    $time = $event.TimeCreated.ToUniversalTime().ToString('o')
    Write-Output "$time application=$application module=$module code=$code"
    $found = $true
}

# A loader initialization failure can be recorded as a System hard-error
# popup without an Application Error or fault-module event.
foreach ($event in (Get-WinEvent -FilterHashtable $applicationPopup -MaxEvents 100 -ErrorAction SilentlyContinue)) {
    $properties = @($event.Properties | ForEach-Object { [string]$_.Value })
    $image = $null
    foreach ($property in $properties) {
        if ($property -match '(?:^|[\\/])([a-z0-9_-]+\.exe)(?=\s|$|")') {
            $candidate = $Matches[1]
            if ($candidate -match $ownedImage) {
                $image = $candidate
                break
            }
        }
    }
    if ($image -and (($properties -join ' ') -match '\b0xc0000142\b')) {
        $time = $event.TimeCreated.ToUniversalTime().ToString('o')
        Write-Output "$time application=$image event=application-popup code=0xc0000142"
        $found = $true
    }
}
if (-not $found) {
    Write-Output 'No matching Windows fault or loader popup event was recorded.'
}

# Only inspect named repository build outputs. Never print arbitrary paths,
# PE symbols, raw event messages, or inherited environment data.
if (-not $env:VCToolsInstallDir) {
    return
}
$dumpbin = Join-Path $env:VCToolsInstallDir 'bin/Hostx64/x64/dumpbin.exe'
if (-not (Test-Path -LiteralPath $dumpbin -PathType Leaf)) {
    return
}
$targets = @(
    'bazel-bin/codex-rs/cli/codex.exe',
    'bazel-bin/codex-rs/app-server/codex-app-server.exe',
    'bazel-bin/codex-rs/app-server/app-server-all-test-bin.exe',
    'bazel-bin/codex-rs/core/core-all-test-bin.exe',
    'bazel-bin/codex-rs/exec-server/codex-fs-helper.exe',
    'bazel-bin/codex-rs/exec-server/exec-server-file_system_windows-test.exe'
)
foreach ($target in $targets) {
    if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
        continue
    }
    $imports = @()
    $readingImports = $false
    foreach ($line in (& $dumpbin /nologo /dependents $target 2>$null)) {
        if ($line -match '^\s*Image has the following dependencies:\s*$') {
            $readingImports = $true
        } elseif ($readingImports -and $line -match '^\s*([a-z0-9_.-]+\.dll)\s*$') {
            $imports += $Matches[1].ToLowerInvariant()
        } elseif ($readingImports -and $line.Trim()) {
            break
        }
    }
    if ($imports.Count -gt 0) {
        $name = Split-Path -Leaf $target
        $dependencies = ($imports | Sort-Object -Unique | Select-Object -First 50) -join ','
        Write-Output "application=$name static-dependencies=$dependencies"
        if ($imports -contains 'bcrypt.dll') {
            # Expected Win32 exports only; ignore all other symbols and raw dumpbin output.
            $cryptoImports = @(
                (& $dumpbin /nologo /imports:bcrypt.dll $target 2>$null) |
                    ForEach-Object {
                        if ($_ -match '^\s*[0-9A-Fa-f]+\s+(BCrypt[A-Za-z0-9]{1,64})\s*$') {
                            $Matches[1]
                        }
                    } |
                    Sort-Object -Unique
            ) -join ','
            Write-Output "application=$name bcrypt-exports=$cryptoImports"
        }
    }
}
