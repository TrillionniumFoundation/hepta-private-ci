param(
    [ValidateSet('parent', 'rotate', 'blocked', 'transaction', 'abandon')]
    [string]$Mode = 'parent',
    [string]$StateFile,
    [ValidateSet('A', 'B')][string]$Panel = 'A',
    [string]$EvidenceDirectory
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
if (!$IsWindows -or $env:GITHUB_ACTIONS -ne 'true' -or
    $env:RUNNER_ENVIRONMENT -ne 'github-hosted' -or $env:RUNNER_OS -ne 'Windows') {
    throw 'This account-mutating qualification is restricted to a disposable GitHub-hosted Windows runner.'
}
Add-Type -Path (Join-Path $PSScriptRoot 'Native.cs')
$script:workers = [System.Collections.Generic.List[System.Diagnostics.Process]]::new()
$script:fixture = $null

function Write-Event([string]$Event, [hashtable]$Data = @{}) {
    $record = [ordered]@{ utc = [DateTimeOffset]::UtcNow.ToString('o'); pid = $PID; mode = $Mode; event = $Event }
    foreach ($key in $Data.Keys) {
        if ($key -match 'password|secret|credential') { throw 'Refuse sensitive event field' }
        $record[$key] = $Data[$key]
    }
    $bytes = [Text.Encoding]::UTF8.GetBytes(($record | ConvertTo-Json -Compress -Depth 6) + "`n")
    $path = Join-Path $script:fixture.evidence "events-$PID.jsonl"
    $stream = [IO.FileStream]::new($path, [IO.FileMode]::Append, [IO.FileAccess]::Write, [IO.FileShare]::Read)
    try { $stream.Write($bytes, 0, $bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
}
function Assert-That([bool]$Condition, [string]$Message) {
    if (!$Condition) { throw $Message }
}
function Signal([string]$Name) {
    [IO.File]::WriteAllText((Join-Path $script:fixture.signals $Name), 'ready')
}
function Wait-Signal([string]$Name) {
    $deadline = [DateTime]::UtcNow.AddSeconds(30)
    while (!(Test-Path -LiteralPath (Join-Path $script:fixture.signals $Name))) {
        if ([DateTime]::UtcNow -ge $deadline) { throw "Signal timeout: $Name" }
        [Threading.Thread]::Sleep(10)
    }
}
function Secret-Path([string]$Which) {
    return Join-Path (Join-Path $script:fixture.root $Which) 'sandbox_users.json'
}
function Read-Users([string]$Which) {
    return Get-Content -Raw -LiteralPath (Secret-Path $Which) | ConvertFrom-Json -AsHashtable
}
function Rotate-Users([string]$Which) {
    $users = @{ version = 5 }
    foreach ($account in $script:fixture.accounts) {
        $password = [HeptaE649.Native]::NewPassword()
        [HeptaE649.Native]::SetPassword($account.name, $script:fixture.owner, $account.sid, $password)
        $users[$account.role] = @{ username = $account.name; password = [HeptaE649.Native]::Protect($password) }
    }
    [IO.File]::WriteAllText((Secret-Path $Which), ($users | ConvertTo-Json -Depth 5))
    Write-Event 'rotate_complete' @{ panel = $Which }
}
function Start-Native($Account, $Users, [string]$Phase) {
    $entry = $Users[$Account.role]
    Assert-That ($entry.username -eq $Account.name) 'Stored username differs from owned principal'
    $password = [HeptaE649.Native]::Unprotect($entry.password)
    $child = [HeptaE649.Native]::Spawn($Account.name, $script:fixture.owner, $Account.sid, $password)
    Write-Event 'native_logon' @{ phase = $Phase; role = $Account.role; code = $child.Error;
        child_pid = $child.Pid; child_sid = $child.Sid }
    return $child
}
function Check-Users([string]$Which, [int]$Expected, [string]$Phase) {
    $users = Read-Users $Which
    foreach ($account in $script:fixture.accounts) {
        $child = Start-Native $account $users $Phase
        try {
            Assert-That ($child.Error -eq $Expected) "Native outcome differs in $Phase for $($account.role): $($child.Error)"
            if ($child.Error -eq 0) { $child.Finish() }
        } finally { $child.Dispose() }
    }
}
function Start-Worker([string]$WorkerMode, [string]$Which) {
    $info = [Diagnostics.ProcessStartInfo]::new()
    $info.FileName = Join-Path $PSHOME 'pwsh.exe'
    foreach ($arg in @('-NoLogo', '-NoProfile', '-NonInteractive', '-File', $PSCommandPath,
            '-Mode', $WorkerMode, '-StateFile', $StateFile, '-Panel', $Which)) {
        [void]$info.ArgumentList.Add($arg)
    }
    $info.UseShellExecute = $false
    $process = [Diagnostics.Process]::Start($info)
    $script:workers.Add($process)
    Write-Event 'worker_started' @{ worker_mode = $WorkerMode; worker_pid = $process.Id; panel = $Which }
    return $process
}
function Join-Worker($Process) {
    if (!$Process.WaitForExit(45000)) { throw 'Owned worker exceeded its bounded timeout' }
    Assert-That ($Process.ExitCode -eq 0) "Owned worker failed: $($Process.ExitCode)"
}
function Run-Transaction([string]$Which, [bool]$RequireAbandoned = $false) {
    $lease = [HeptaE649.Lease]::TryTake($script:fixture.mutex, 20000)
    Assert-That ($null -ne $lease) 'Principal transaction lock timed out'
    $children = [Collections.Generic.List[HeptaE649.Child]]::new()
    try {
        try {
            Write-Event 'transaction_acquired' @{ panel = $Which; abandoned = $lease.Abandoned }
            if ($RequireAbandoned) { Assert-That $lease.Abandoned 'Expected abandoned mutex was not observed' }
            foreach ($account in $script:fixture.accounts) {
                $child = Start-Native $account (Read-Users $Which) 'transaction_first'
                if ($child.Error -eq 1326) {
                    $child.Dispose()
                    Rotate-Users $Which
                    $child = Start-Native $account (Read-Users $Which) 'transaction_after_refresh'
                }
                $children.Add($child)
                Assert-That ($child.Error -eq 0) "Protected native logon failed: $($child.Error)"
            }
        } finally {
            $lease.Dispose()
            Write-Event 'transaction_released' @{ panel = $Which }
        }
        # The account guard ends after authenticated creation, before waiting for commands.
        foreach ($child in $children) { $child.Finish() }
    } finally { foreach ($child in $children) { $child.Dispose() } }
}

if ($Mode -ne 'parent') {
    $script:fixture = Get-Content -Raw -LiteralPath $StateFile | ConvertFrom-Json -AsHashtable
    try {
        switch ($Mode) {
            'rotate' { Rotate-Users $Panel; Check-Users $Panel 0 'rotator_control' }
            'transaction' { Run-Transaction $Panel }
            'blocked' {
                Signal 'waiting'
                $early = [HeptaE649.Lease]::TryTake($script:fixture.mutex, 500)
                if ($null -ne $early) { $early.Dispose(); throw 'Competing mutator entered a held transaction' }
                Write-Event 'mutator_blocked'
                Signal 'blocked'
                $lease = [HeptaE649.Lease]::TryTake($script:fixture.mutex, 20000)
                Assert-That ($null -ne $lease) 'Mutator did not acquire after release'
                try { Rotate-Users $Panel } finally { $lease.Dispose() }
                Run-Transaction $Panel
            }
            'abandon' {
                $lease = [HeptaE649.Lease]::TryTake($script:fixture.mutex, 20000)
                Assert-That ($null -ne $lease) 'Abandonment worker could not acquire'
                try { Rotate-Users $Panel; Signal 'held'; [Threading.Thread]::Sleep(45000) }
                finally { $lease.Dispose() }
            }
        }
        Write-Event 'worker_complete'
        exit 0
    } catch {
        Write-Event 'worker_failed' @{ error_type = $_.Exception.GetType().FullName; message = $_.Exception.Message }
        exit 1
    }
}

$runId = [Guid]::NewGuid().ToString('N')
$privateRoot = Join-Path $env:RUNNER_TEMP "hepta-win-e649-private-$runId"
$owned = [Collections.Generic.List[hashtable]]::new()
$summary = [ordered]@{ schema = 'hepta-native-logon-coordination-e649-v1'; source_sha = $env:HEPTA_SOURCE_SHA;
    completed = $false; production_integrated = $false; ci_1326_cause_proven = $false; cleanup = @() }
$fault = $null
try {
    $runnerPrefix = [IO.Path]::GetFullPath($env:RUNNER_TEMP).TrimEnd('\') + '\'
    Assert-That ([IO.Path]::GetFullPath($EvidenceDirectory).StartsWith($runnerPrefix, [StringComparison]::OrdinalIgnoreCase)) 'Evidence must be in this runner temporary directory'
    Assert-That (!(Test-Path -LiteralPath $EvidenceDirectory)) 'Evidence directory must be new'
    [void][IO.Directory]::CreateDirectory($EvidenceDirectory)
    [void][IO.Directory]::CreateDirectory($privateRoot)
    $acl = [Security.AccessControl.DirectorySecurity]::new()
    $acl.SetAccessRuleProtection($true, $false)
    $currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
    $acl.SetOwner($currentSid)
    foreach ($sid in @($currentSid.Value, 'S-1-5-18', 'S-1-5-32-544')) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            [Security.Principal.SecurityIdentifier]::new($sid), 'FullControl',
            'ContainerInherit,ObjectInherit', 'None', 'Allow')
        [void]$acl.AddAccessRule($rule)
    }
    Set-Acl -LiteralPath $privateRoot -AclObject $acl
    $script:fixture = @{ root = $privateRoot; evidence = $EvidenceDirectory; owner = "hepta-e649-isolated:$runId";
        mutex = "Global\HeptaE649.$runId"; signals = (Join-Path $privateRoot 'signals'); accounts = $owned }
    foreach ($part in @('A', 'B', 'signals')) { [void][IO.Directory]::CreateDirectory((Join-Path $privateRoot $part)) }
    $threshold = [HeptaE649.Native]::LockoutThreshold()
    $summary.lockout_threshold = $threshold
    Assert-That ($threshold -eq 0 -or $threshold -ge 4) 'Account lockout policy is too restrictive for these negative controls; unchanged'
    $usersGroup = ([Security.Principal.SecurityIdentifier]::new('S-1-5-32-545')).Translate([Security.Principal.NTAccount]).Value.Split('\')[-1]
    foreach ($role in @('offline', 'online')) {
        $suffix = if ($role -eq 'offline') { 'o' } else { 'n' }
        $account = @{ role = $role; name = "H649$($runId.Substring(0, 12))$suffix"; sid = $null }
        $status = [HeptaE649.Native]::Create($account.name, $script:fixture.owner, [HeptaE649.Native]::NewPassword())
        Assert-That ($status -eq 0) "New dedicated account creation failed: $status; existing accounts untouched"
        $owned.Add($account)
        $account.sid = [HeptaE649.Native]::CreatedSid($account.name, $script:fixture.owner)
        [HeptaE649.Native]::AddToUsers($account.name, $script:fixture.owner, $account.sid, $usersGroup)
    }
    $StateFile = Join-Path $privateRoot 'state.json'
    [IO.File]::WriteAllText($StateFile, ($script:fixture | ConvertTo-Json -Depth 8))
    $summary.accounts = @($owned | ForEach-Object { @{ name = $_.name; sid = $_.sid; role = $_.role } })
    $summary.runtime = @{ powershell = $PSVersionTable.PSVersion.ToString(); os = [Environment]::OSVersion.VersionString;
        image_os = $env:ImageOS; image_version = $env:ImageVersion }
    $summary.sources = @{}
    foreach ($name in @('Run.ps1', 'Native.cs')) {
        $summary.sources[$name] = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $PSScriptRoot $name)).Hash.ToLowerInvariant()
    }
    Write-Event 'fixture_admitted' @{ threshold = $threshold; accounts = $summary.accounts }

    Rotate-Users 'A'
    Check-Users 'A' 0 'initial_control'
    # A null crossing PowerShell's string boundary must never authorize a mutation.
    foreach ($operation in @('update', 'delete')) {
        $rejected = $false
        try {
            $account = $owned[0]
            if ($operation -eq 'update') {
                [HeptaE649.Native]::SetPassword($account.name, $script:fixture.owner, $null, [HeptaE649.Native]::NewPassword())
            } else { [HeptaE649.Native]::Delete($account.name, $script:fixture.owner, $null) }
        } catch {
            $cause = $_.Exception
            while ($null -ne $cause.InnerException) { $cause = $cause.InnerException }
            Assert-That ($cause -is [InvalidOperationException]) 'Unexpected empty-SID guard failure'
            $rejected = $true
        }
        Assert-That $rejected 'Empty SID authorized an account mutation'
        Check-Users 'A' 0 "empty_sid_$operation"
        Write-Event 'empty_sid_rejected' @{ operation = $operation }
    }
    $summary.empty_sid_guards_passed = $true
    Join-Worker (Start-Worker 'rotate' 'B')
    Check-Users 'A' 1326 'cross_home_stale'
    Check-Users 'B' 0 'latest_home_control'
    $summary.cross_home_stale_observed = $true

    # Actual native attempts around one refresh; another process wins before retry.
    Check-Users 'A' 1326 'retry_first'
    Rotate-Users 'A'
    Join-Worker (Start-Worker 'rotate' 'B')
    Check-Users 'A' 1326 'retry_second'
    Check-Users 'B' 0 'retry_competitor_control'
    $summary.single_refresh_race_observed = $true

    $lease = [HeptaE649.Lease]::TryTake($script:fixture.mutex, 20000)
    Assert-That ($null -ne $lease) 'Cannot acquire guarded counterexample transaction'
    $children = [Collections.Generic.List[HeptaE649.Child]]::new()
    try {
        try {
            Check-Users 'A' 1326 'guarded_stale_before_refresh'
            Rotate-Users 'A'
            $contender = Start-Worker 'blocked' 'B'
            Wait-Signal 'waiting'
            Wait-Signal 'blocked'
            foreach ($account in $owned) {
                $child = Start-Native $account (Read-Users 'A') 'guarded_after_refresh'
                $children.Add($child)
                Assert-That ($child.Error -eq 0) 'Held transaction did not protect native authentication'
            }
        } finally { $lease.Dispose(); Write-Event 'guarded_release' }
        foreach ($child in $children) { $child.Finish() }
    } finally { foreach ($child in $children) { $child.Dispose() } }
    Join-Worker $contender
    Run-Transaction 'A'
    $summary.guarded_refresh_to_logon_passed = $true

    $left = Start-Worker 'transaction' 'A'
    $right = Start-Worker 'transaction' 'B'
    Join-Worker $left
    Join-Worker $right
    $left = Start-Worker 'transaction' 'A'
    $right = Start-Worker 'transaction' 'A'
    Join-Worker $left
    Join-Worker $right
    $summary.same_and_different_home_processes_passed = $true

    $abandoningWorker = Start-Worker 'abandon' 'B'
    Wait-Signal 'held'
    $keepAlive = [Threading.Mutex]::OpenExisting($script:fixture.mutex)
    try {
        $abandoningWorker.Kill($true)
        Assert-That ($abandoningWorker.WaitForExit(10000)) 'Owned abandonment worker did not terminate'
        Run-Transaction 'A' $true
    } finally { $keepAlive.Dispose() }
    $summary.abandoned_mutex_recovery_passed = $true
    $summary.completed = $true
} catch {
    $fault = $_.Exception.Message
    $summary.failure = @{ error_type = $_.Exception.GetType().FullName; message = $fault }
} finally {
    foreach ($process in $script:workers) {
        try {
            if (!$process.HasExited) { $process.Kill($true); [void]$process.WaitForExit(10000) }
        } catch { $fault = 'Owned worker cleanup failed; account cleanup still attempted' }
        finally { $process.Dispose() }
    }
    foreach ($account in $owned) {
        try {
            if ($null -eq $account.sid) { $account.sid = [HeptaE649.Native]::CreatedSid($account.name, $script:fixture.owner) }
            [HeptaE649.Native]::Delete($account.name, $script:fixture.owner, $account.sid)
            $absent = [HeptaE649.Native]::IsAbsent($account.name, $script:fixture.owner)
            Assert-That $absent 'Owned account remains after cleanup'
            $summary.cleanup += @{ name = $account.name; sid = $account.sid; deleted = $true }
        } catch {
            $summary.cleanup += @{ name = $account.name; deleted = $false; message = $_.Exception.Message }
            $fault = 'Owned account cleanup failed; inspect recorded status'
        }
    }
    try {
        if (Test-Path -LiteralPath $privateRoot) { Remove-Item -LiteralPath $privateRoot -Recurse -Force }
    } catch { $fault = 'Private fixture directory cleanup failed; never upload that directory' }
    $summary.passed = $summary.completed -and ($null -eq $fault)
    if (Test-Path -LiteralPath $EvidenceDirectory) {
        [IO.File]::WriteAllText((Join-Path $EvidenceDirectory 'summary.json'), ($summary | ConvertTo-Json -Depth 8))
    }
}
Write-Output ($summary | ConvertTo-Json -Depth 8)
if (!$summary.passed) { exit 1 }
