param([Parameter(Mandatory = $true)][string]$OutputDirectory)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

if (Test-Path -LiteralPath $OutputDirectory) { throw 'observation output already exists' }
$output = [IO.Path]::GetFullPath($OutputDirectory)
[void][IO.Directory]::CreateDirectory($output)
$program = (Get-Command ssh-keygen.exe -CommandType Application | Select-Object -First 1).Source
if (-not $program) { throw 'the original ssh-keygen.exe lookup did not resolve' }
if (-not $env:ProgramData) { throw 'the runner has no ProgramData to inherit' }
$selectedEnvironment = @{}
foreach ($name in @('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC', 'ProgramData')) {
    $selectedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name)
}
$observations = [Collections.Generic.List[object]]::new()
$report = [ordered]@{
    scope = 'Native OpenSSH fixture environment diagnostic; original product tests are separate'
    completed = $false
    os = [Environment]::OSVersion.ToString()
    powershell = $PSVersionTable.PSVersion.ToString()
    program = $program
    program_sha256 = (Get-FileHash -LiteralPath $program -Algorithm SHA256).Hash
    program_version = (Get-Item -LiteralPath $program).VersionInfo.FileVersion
    selected_runner_environment = $selectedEnvironment
    observations = $observations
}

try {
    foreach ($spelling in @('ordinary', 'extended')) {
        foreach ($mode in @('inherited', 'inherited-without-programdata', 'minimal-without-programdata', 'minimal-with-programdata')) {
            $root = Join-Path $output "$spelling-$mode"
            [void][IO.Directory]::CreateDirectory($root)
            $cwd = if ($spelling -eq 'extended') { '\\?\' + $root } else { $root }
            $start = [Diagnostics.ProcessStartInfo]::new()
            $start.FileName = $program
            $start.Arguments = '-q -t ed25519 -N "" -f operator-key'
            $start.WorkingDirectory = $cwd
            $start.UseShellExecute = $false
            $start.RedirectStandardInput = $true
            $start.RedirectStandardOutput = $true
            $start.RedirectStandardError = $true
            if ($mode.StartsWith('minimal-')) {
                $start.EnvironmentVariables.Clear()
                foreach ($name in @('PATH', 'SYSTEMROOT', 'WINDIR', 'COMSPEC')) {
                    if ($null -ne $selectedEnvironment[$name]) {
                        $start.EnvironmentVariables[$name] = $selectedEnvironment[$name]
                    }
                }
            }
            if ($mode -eq 'minimal-with-programdata') {
                $start.EnvironmentVariables['ProgramData'] = $selectedEnvironment['ProgramData']
            }
            if ($mode -eq 'inherited-without-programdata') {
                $start.EnvironmentVariables.Remove('ProgramData')
            }
            $environmentNames = @($start.EnvironmentVariables.Keys | Sort-Object)
            $process = [Diagnostics.Process]::new()
            $process.StartInfo = $start
            try {
                if (-not $process.Start()) { throw 'key generator did not start' }
                $process.StandardInput.Close()
                $stdoutTask = $process.StandardOutput.ReadToEndAsync()
                $stderrTask = $process.StandardError.ReadToEndAsync()
                if (-not $process.WaitForExit(15000)) {
                    $process.Kill()
                    $process.WaitForExit()
                    throw 'key generator exceeded the diagnostic deadline'
                }
                $record = [ordered]@{
                    mode = $mode
                    path_spelling = $spelling
                    working_directory = $cwd
                    arguments = $start.Arguments
                    environment_names = $environmentNames
                    programdata = $start.EnvironmentVariables['ProgramData']
                    exit_code = $process.ExitCode
                    stdout = $stdoutTask.GetAwaiter().GetResult()
                    stderr = $stderrTask.GetAwaiter().GetResult()
                    private_exists = [IO.File]::Exists((Join-Path $root 'operator-key'))
                    public_exists = [IO.File]::Exists((Join-Path $root 'operator-key.pub'))
                }
                $observations.Add($record)
                $expectedSuccess = $mode -eq 'inherited' -or $mode -eq 'minimal-with-programdata'
                if ($expectedSuccess) {
                    if ($record.exit_code -ne 0 -or -not $record.private_exists -or -not $record.public_exists) {
                        throw "key generation failed in $spelling/$mode"
                    }
                    $publicKey = [IO.File]::ReadAllText((Join-Path $root 'operator-key.pub'))
                    if (-not $publicKey.StartsWith('ssh-ed25519 ')) { throw 'unexpected public key algorithm' }
                    $record['private_sha256'] = (Get-FileHash -LiteralPath (Join-Path $root 'operator-key') -Algorithm SHA256).Hash
                    $record['public_sha256'] = (Get-FileHash -LiteralPath (Join-Path $root 'operator-key.pub') -Algorithm SHA256).Hash
                } elseif ($record.exit_code -ne 255 -or $record.private_exists -or $record.public_exists) {
                    throw "the missing ProgramData counterfactual changed in $spelling/$mode"
                }
            } finally {
                $process.Dispose()
            }
        }
    }
    $report.completed = $true
} finally {
    $report | ConvertTo-Json -Depth 12 | Set-Content -LiteralPath (Join-Path $output 'observations.json') -Encoding UTF8
}
