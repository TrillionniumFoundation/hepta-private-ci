use std::fs::File;
use std::io;
use std::path::Path;

pub(crate) fn open_durable_directory(path: &Path) -> io::Result<File> {
    #[cfg(windows)]
    {
        use std::os::windows::fs::OpenOptionsExt;

        // Match the original learning-ledger Windows fixture: retain an actual
        // writable directory handle so production sync_all still reaches the OS.
        std::fs::OpenOptions::new()
            .read(true)
            .write(true)
            .custom_flags(0x0200_0000) // FILE_FLAG_BACKUP_SEMANTICS
            .open(path)
    }
    #[cfg(not(windows))]
    File::open(path)
}

/// Observe flushed fixture bytes without ending the ledger's ownership interval.
/// The caller does not mutate or resize the fixture during this synchronous read.
pub(crate) fn read(path: impl AsRef<Path>) -> io::Result<Vec<u8>> {
    #[cfg(windows)]
    {
        // Windows byte-range locks reject reads through a second file handle,
        // including one opened by the locking process. Read-only mapped views
        // can observe the bytes without unlocking the writer or sharing its
        // private handle. Use the system's safe .NET mapping API in a fixture
        // subprocess; the crate's forbid(unsafe_code) remains in force.
        // https://learn.microsoft.com/windows/win32/fileio/locking-and-unlocking-byte-ranges-in-files
        let output = std::process::Command::new("powershell.exe")
            .args([
                "-NoLogo",
                "-NoProfile",
                "-NonInteractive",
                "-Command",
                r#"
$ErrorActionPreference = 'Stop'
try {
    $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
    $source = [System.IO.File]::Open(
        $env:CODEX_LOCKED_FIXTURE_PATH, [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read, $share)
    try {
        $length = $source.Length
        if ($length -ne 0) {
            # PowerShell converts $null to an empty .NET string. Keep the map anonymous.
            $mapName = [System.Management.Automation.Language.NullString]::Value
            $mapping = [System.IO.MemoryMappedFiles.MemoryMappedFile]::CreateFromFile(
                $source, $mapName, 0, [System.IO.MemoryMappedFiles.MemoryMappedFileAccess]::Read,
                [System.IO.HandleInheritability]::None, $true)
            try {
                # A zero view length exposes page padding beyond the actual file.
                $view = $mapping.CreateViewStream(
                    0, $length, [System.IO.MemoryMappedFiles.MemoryMappedFileAccess]::Read)
                try {
                    $stdout = [Console]::OpenStandardOutput()
                    $view.CopyTo($stdout)
                    $stdout.Flush()
                } finally { $view.Dispose() }
            } finally { $mapping.Dispose() }
        }
    } finally { $source.Dispose() }
} catch {
    [Console]::Error.WriteLine($_.Exception.ToString())
    exit 1
}
exit 0
"#,
            ])
            // Pass the path as data, including Unicode or PowerShell metacharacters.
            .env("CODEX_LOCKED_FIXTURE_PATH", path.as_ref())
            .output()?;
        if !output.status.success() {
            return Err(io::Error::other(format!(
                "read-only fixture mapping failed: {}: {}",
                output.status,
                String::from_utf8_lossy(&output.stderr),
            )));
        }
        Ok(output.stdout)
    }
    #[cfg(not(windows))]
    std::fs::read(path)
}

#[cfg(windows)]
#[path = "filesystem_test_support_tests.rs"]
mod tests;
