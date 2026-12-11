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
$imageNames = @((Split-Path -Leaf $image), 'codex-fs-helper.exe')
$registries = @(
    $imageNames | ForEach-Object {
        "HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options\$_"
    }
)

$log = Join-Path $env:RUNNER_TEMP ("fs-helper-loader-{0}.log" -f [Guid]::NewGuid())
$process = $null
$createdOptions = [System.Collections.Generic.List[string]]::new()
try {
    foreach ($registry in $registries) {
        # An existing per-image debugger, flags or filter belongs to the host.
        if (Test-Path -LiteralPath $registry) {
            Write-Output 'Windows filesystem helper loader trace did not change existing image options.'
            continue
        }
        New-Item -Path $registry | Out-Null
        $createdOptions.Add($registry)
        # FLG_SHOW_LDR_SNAPS is diagnostic only; it does not change mitigations.
        New-ItemProperty -LiteralPath $registry -Name GlobalFlag -Value '0x00000002' -PropertyType String | Out-Null
    }
    if ($createdOptions.Count -eq 0) {
        return
    }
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
        $initializing = @{}
        $events = [System.Collections.Generic.Queue[string]]::new()
        $relevantCount = 0
        foreach ($line in [IO.File]::ReadLines($log)) {
            $thread = 'unidentified'
            if ($line -match '(?i)^\s*([0-9a-f]+:[0-9a-f]+)\s+@') {
                $thread = $Matches[1]
            }
            $operation = 'exit-status'
            if ($line -match '(?i)\b(Ldr[a-z0-9_]{1,64})\s+-') {
                $operation = $Matches[1]
            }
            $isInitLine = $operation -match 'CallInitRoutine|RunInitializeRoutines' -and
                $line -match '(?i)\b(?:calling|initializing|init routine)\b'
            $kind = if ($line -match '(?i)\b(?:0xc0000142|STATUS_DLL_INIT_FAILED)\b') {
                'init-status'
            } elseif ($line -match '(?i)(?:DLL_PROCESS_ATTACH|\binit(?:ialization)? routine\b).*(?:returned\s+(?:false|0)|failed|error)') {
                'init-routine-failure'
            } elseif ($operation -match 'CallInitRoutine|RunInitializeRoutines|InitializeProcess' -and
                $line -match '(?i)\b(?:error|failed)\b') {
                'loader-initialization-error'
            }
            if (-not $kind -and -not $isInitLine) {
                continue
            }
            $modules = @(
                [regex]::Matches($line, '(?i)\b[a-z0-9_.-]+\.dll\b') |
                    ForEach-Object { $_.Value.ToLowerInvariant() } |
                    Sort-Object -Unique | Select-Object -First 4
            ) -join ','
            if (-not $kind) {
                if ($modules) {
                    $initializing[$thread] = $modules
                }
                continue
            }
            $status = if ($line -match '(?i)\b0x(c[0-9a-f]{7})\b') { $Matches[1] } else { '-' }
            $recent = $initializing[$thread]
            $relevantCount++
            # Do not emit log lines, paths, command lines, addresses or data.
            $events.Enqueue("event=$kind operation=$operation status=$status error-modules=$modules preceding-init-modules=$recent")
            if ($events.Count -gt 30) {
                $null = $events.Dequeue()
            }
        }
        Write-Output "Windows filesystem helper loader terminal events=$relevantCount"
        foreach ($event in $events) {
            Write-Output "Windows filesystem helper loader $event"
        }
    } else {
        Write-Output 'Windows filesystem helper debugger did not create a loader log.'
    }
} finally {
    if ($process) {
        $process.Dispose()
    }
    foreach ($registry in $createdOptions) {
        Remove-Item -LiteralPath $registry -ErrorAction Stop
    }
    if (Test-Path -LiteralPath $log -PathType Leaf) {
        Remove-Item -LiteralPath $log -ErrorAction SilentlyContinue
    }
}
