# A single original Windows test with same-root ACL observations. No retry.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Repo,
    [Parameter(Mandatory = $true)][string]$ExpectedHead,
    [Parameter(Mandatory = $true)][string]$BuildRoot,
    [Parameter(Mandatory = $true)][string]$Output
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$Repo = (Resolve-Path -LiteralPath $Repo).Path
if ([System.IO.Path]::GetFullPath($PSCommandPath) -ne (Join-Path $Repo 'scripts/run_windows_sqlite_acl_diagnostic.ps1')) {
    throw 'The executed runner must be the frozen checkout source.'
}
$Output = [System.IO.Path]::GetFullPath($Output)
if ($ExpectedHead -notmatch '^[0-9a-f]{40}$' -or $BuildRoot -notmatch '^[A-Za-z]:$') {
    throw 'An immutable source HEAD and the configured Dev Drive are required.'
}
if ($Output.StartsWith($Repo.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) {
    throw 'Diagnostic output must be outside the source checkout.'
}
New-Item -ItemType Directory -Path $Output -ErrorAction Stop | Out-Null
$prefix = 'research/hcsn/stem_weight_programming_20270101/windows_sqlite_acl_diagnostic_v1'
$lockPath = Join-Path $Repo "$prefix/SOURCE_LOCK.json"
$observer = Join-Path $Repo 'scripts/windows_acl_inheritance_probe.py'
$python = $null
$bazel = $null
$oldTemp, $oldTmp, $oldGithubEnv = $env:TEMP, $env:TMP, $env:GITHUB_ENV
$receipt = [ordered]@{
    schema = 'hepta.windows-sqlite-acl-diagnostic.run.v1'
    expected_head = $ExpectedHead
    qualification_claimed = $false
    test_command_attempted = $false
    commands = [System.Collections.Generic.List[object]]::new()
    errors = [System.Collections.Generic.List[string]]::new()
    powershell_version = $PSVersionTable.PSVersion.ToString()
    python = $python
    bazel = $bazel
}
$exitCode = 1
$root = $null
$beforeDigest = $null
$initial = Join-Path $Output 'initial.json'

function Save-Receipt {
    $receipt | ConvertTo-Json -Depth 30 | Set-Content -LiteralPath (Join-Path $Output 'RUN.json') -Encoding utf8
}

function Read-Inputs([string]$Label) {
    $actual = (& git --no-replace-objects -C $Repo rev-parse HEAD).Trim()
    if ($LASTEXITCODE -ne 0 -or $actual -ne $ExpectedHead) { throw 'Source HEAD mismatch.' }
    $dirty = & git --no-replace-objects -C $Repo status --porcelain=v1 --untracked-files=all
    if ($LASTEXITCODE -ne 0 -or $dirty) { throw 'The diagnostic requires a clean actual checkout.' }
    $lockRef = $ExpectedHead + ':' + $prefix + '/SOURCE_LOCK.json'
    $lockBlob = (& git --no-replace-objects -C $Repo rev-parse $lockRef).Trim()
    if ($LASTEXITCODE -ne 0) { throw 'The frozen lock is missing from the source commit.' }
    $workBlob = (& git --no-replace-objects -C $Repo hash-object --no-filters $lockPath).Trim()
    if ($LASTEXITCODE -ne 0 -or $workBlob -ne $lockBlob) { throw 'The lock differs from its trusted Git blob.' }
    $locked = Get-Content -LiteralPath $lockPath -Raw | ConvertFrom-Json
    $rows = @()
    foreach ($entry in $locked.files) {
        $path = Join-Path $Repo $entry.path
        $hash = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash.ToLowerInvariant()
        $sourceRef = $ExpectedHead + ':' + $entry.path
        $blob = (& git --no-replace-objects -C $Repo rev-parse $sourceRef).Trim()
        if ($LASTEXITCODE -ne 0) { throw "Missing committed input: $($entry.path)" }
        $work = (& git --no-replace-objects -C $Repo hash-object --no-filters $path).Trim()
        $length = (Get-Item -LiteralPath $path).Length
        if ($LASTEXITCODE -ne 0 -or $work -ne $blob -or $hash -ne $entry.sha256 -or $length -ne $entry.bytes) {
            throw "Frozen diagnostic input changed: $($entry.path)"
        }
        $rows += [ordered]@{ path = $entry.path; sha256 = $hash; bytes = $length; blob = $blob }
    }
    $record = [ordered]@{ head = $actual; lock_blob = $lockBlob; files = $rows }
    $record | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath (Join-Path $Output "$Label.json") -Encoding utf8
    return ($record | ConvertTo-Json -Depth 10 -Compress)
}

function Invoke-Recorded([string]$Name, [string]$File, [string[]]$Arguments) {
    $command = [ordered]@{ name = $Name; file = $File; arguments = $Arguments; started_utc = [DateTime]::UtcNow.ToString('o'); exit_code = $null }
    $receipt.commands.Add($command)
    Save-Receipt
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        & $File @Arguments 1> (Join-Path $Output "$Name.stdout") 2> (Join-Path $Output "$Name.stderr")
        $command.exit_code = $LASTEXITCODE
        return $LASTEXITCODE
    } finally {
        $command.elapsed_ms = $timer.ElapsedMilliseconds
        $command.finished_utc = [DateTime]::UtcNow.ToString('o')
        Save-Receipt
    }
}

Save-Receipt
try {
    $sourceBefore = Read-Inputs 'INPUTS_BEFORE'
    $python = (Get-Command python -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    $bazel = (Get-Command bazel -CommandType Application -ErrorAction Stop | Select-Object -First 1).Source
    if ($python -isnot [string] -or [string]::IsNullOrWhiteSpace($python) -or
        $bazel -isnot [string] -or [string]::IsNullOrWhiteSpace($bazel)) {
        throw 'Command resolution must produce one non-empty Application source per tool.'
    }
    $receipt.python = $python
    $receipt.bazel = $bazel
    $receipt.python_binary_sha256 = (Get-FileHash -LiteralPath $python -Algorithm SHA256).Hash.ToLowerInvariant()
    $receipt.bazel_launcher_sha256 = (Get-FileHash -LiteralPath $bazel -Algorithm SHA256).Hash.ToLowerInvariant()
    Push-Location $Repo
    try { $versionCode = Invoke-Recorded 'bazel_version' $bazel @('--version') } finally { Pop-Location }
    $version = (Get-Content -LiteralPath (Join-Path $Output 'bazel_version.stdout') -Raw).Trim()
    $receipt.bazel_version = $version
    if ($versionCode -ne 0 -or $version -ne 'bazel 9.2.0') { throw 'The configured Bazel 9.2.0 is required.' }
    $env:GITHUB_ENV = Join-Path $Output 'setup.environment'
    $setupScript = Join-Path $Repo '.github/scripts/setup-private-windows-temp.ps1'
    & $setupScript -BuildRoot $BuildRoot 1> (Join-Path $Output 'setup.stdout') 2> (Join-Path $Output 'setup.stderr')
    $setup = Get-Content -LiteralPath (Join-Path $Output 'setup.stdout') -Raw | ConvertFrom-Json
    $root = $setup.path
    $receipt.root = $root
    $env:TEMP, $env:TMP = $root, $root
    $baseArgs = @('-I', '-S', '-B', $observer, '--repo', $Repo, '--expected-head', $ExpectedHead, '--root', $root)
    $initialCode = Invoke-Recorded 'initial' $python ($baseArgs + @('--phase', 'initial', '--setup-record', (Join-Path $Output 'setup.stdout'), '--output', $initial))
    if (Test-Path -LiteralPath $initial) { $beforeDigest = (Get-FileHash -LiteralPath $initial -Algorithm SHA256).Hash.ToLowerInvariant() }
    $receipt.initial_sha256 = $beforeDigest
    if ($initialCode -ne 0) { throw "Initial ACL observation failed: $initialCode" }
    $case = 'local_lease_outbox::outcome_tests::store_tests::real_sqlite_replay_keeps_per_event_decode_owner_and_transition_error_order'
    $arguments = @()
    if ($env:BAZEL_OUTPUT_USER_ROOT) { $arguments += "--output_user_root=$env:BAZEL_OUTPUT_USER_ROOT" }
    if ($env:BAZEL_OUTPUT_BASE) { $arguments += "--output_base=$env:BAZEL_OUTPUT_BASE" }
    $arguments += @(
        'test', '--test_output=all', '--nocache_test_results', '--runs_per_test=1',
        '--flaky_test_attempts=1', '--test_sharding_strategy=disabled',
        "--test_env=TEMP=$root", "--test_env=TMP=$root",
        "--test_arg=$case", '--test_arg=--exact', '--test_arg=--nocapture', '--test_arg=--test-threads=1',
        '//codex-rs/hepta-memory:hepta-memory-unit-tests'
    )
    Push-Location $Repo
    try {
        $receipt.test_command_attempted = $true
        $exitCode = Invoke-Recorded 'test' $bazel $arguments
    } finally { Pop-Location }
} catch {
    $receipt.errors.Add($_.Exception.ToString())
    $exitCode = 1
} finally {
    if ($root -and $beforeDigest) {
        try {
            $finalCode = Invoke-Recorded 'final' $python ($baseArgs + @('--phase', 'final', '--before', $initial, '--before-sha256', $beforeDigest, '--output', (Join-Path $Output 'final.json')))
            if ($finalCode -ne 0) { $exitCode = 1 }
        } catch { $receipt.errors.Add($_.Exception.ToString()); $exitCode = 1 }
    }
    try {
        $sourceAfter = Read-Inputs 'INPUTS_AFTER'
        $receipt.inputs_unchanged = $sourceBefore -eq $sourceAfter
        if (-not $receipt.inputs_unchanged) { $exitCode = 1 }
    } catch { $receipt.errors.Add($_.Exception.ToString()); $exitCode = 1 }
    $env:TEMP, $env:TMP, $env:GITHUB_ENV = $oldTemp, $oldTmp, $oldGithubEnv
    $receipt.exit_code = $exitCode
    Save-Receipt
}
exit $exitCode
