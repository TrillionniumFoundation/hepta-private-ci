# Diagnostic only: replay one deterministic, read-only fixture using the
# original Windows backend and its original filesystem policy.
$ErrorActionPreference = 'Stop'
$relative = 'bazel-bin/codex-rs/exec-server/exec-server-file_system_windows-test.exe'
if (-not (Test-Path -LiteralPath $relative -PathType Leaf)) {
    return
}

$sdkDebugger = Join-Path ${env:ProgramFiles(x86)} 'Windows Kits/10/Debuggers/x64/cdb.exe'
$debugger = Get-Command cdb.exe -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $debugger -and -not (Test-Path -LiteralPath $sdkDebugger -PathType Leaf)) {
    Write-Output 'Windows filesystem helper loader trace unavailable: SDK debugger not installed.'
    return
}
$debuggerPath = if ($debugger) { $debugger.Source } else { $sdkDebugger }
$image = (Resolve-Path -LiteralPath $relative).ProviderPath
$imageName = Split-Path -Leaf $image
$registry = "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\$imageName"
# An existing per-image debugger, flags, or filter belongs to the host.
if (Test-Path -LiteralPath $registry) {
    Write-Output 'Windows filesystem helper loader trace skipped: image already has execution options.'
    return
}

$log = Join-Path $env:RUNNER_TEMP ("fs-helper-loader-{0}.log" -f [Guid]::NewGuid())
$process = $null
$createdOptions = $false
try {
    New-Item -Path $registry | Out-Null
    $createdOptions = $true
    # FLG_SHOW_LDR_SNAPS is diagnostic only; it does not change mitigations.
    New-ItemProperty -LiteralPath $registry -Name GlobalFlag -Value '0x00000002' -PropertyType String | Out-Null
    $start = [System.Diagnostics.ProcessStartInfo]::new($debuggerPath)
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    $start.RedirectStandardError = $true
    $start.WorkingDirectory = (Get-Location).ProviderPath
    foreach ($argument in @(
        '-o', '-g', '-G', '-logo', $log, $image,
        '--exact', 'file_system_remote_fs_helper_respects_windows_sandbox_write_policy'
    )) {
        $start.ArgumentList.Add($argument)
    }
    $process = [System.Diagnostics.Process]::Start($start)
    # Drain debugger output asynchronously; publish only the bounded summary below.
    $stdout = $process.StandardOutput.ReadToEndAsync()
    $stderr = $process.StandardError.ReadToEndAsync()
    if (-not $process.WaitForExit(90000)) {
        $process.Kill($true)
        $process.WaitForExit()
        Write-Output 'Windows filesystem helper loader trace reached its deadline.'
    } else {
        Write-Output "Windows filesystem helper debugger exit=$($process.ExitCode)"
    }
    $null = $stdout.GetAwaiter().GetResult()
    $null = $stderr.GetAwaiter().GetResult()

    if (Test-Path -LiteralPath $log -PathType Leaf) {
        $loaderErrors = @(
            Select-String -LiteralPath $log -Pattern 'Ldr.*(?:ERROR|failed)|DLL_PROCESS_ATTACH.*(?:false|failed)|\b(?:0xc0000142|STATUS_DLL_INIT_FAILED)\b' |
                Select-Object -Last 80
        )
        $modules = @(
            foreach ($record in $loaderErrors) {
                foreach ($match in [regex]::Matches($record.Line, '(?i)\b[a-z0-9_.-]+\.dll\b')) {
                    $match.Value.ToLowerInvariant()
                }
            }
        )
        $modules = ($modules | Sort-Object -Unique | Select-Object -First 30) -join ','
        Write-Output "Windows filesystem helper loader errors=$($loaderErrors.Count) error-modules=$modules"
    } else {
        Write-Output 'Windows filesystem helper debugger did not create a loader log.'
    }
} finally {
    if ($process) {
        $process.Dispose()
    }
    if ($createdOptions) {
        Remove-Item -LiteralPath $registry -ErrorAction Stop
    }
    if (Test-Path -LiteralPath $log -PathType Leaf) {
        Remove-Item -LiteralPath $log -ErrorAction SilentlyContinue
    }
}
