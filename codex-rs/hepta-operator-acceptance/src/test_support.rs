#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

use tempfile::TempDir;

pub(crate) fn private_tempdir(label: &str) -> TempDir {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("{label}: {error}"));
    #[cfg(unix)]
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))
        .unwrap_or_else(|error| panic!("secure {label}: {error}"));
    temporary
}

pub(crate) fn ssh_keygen() -> std::process::Command {
    #[cfg(windows)]
    let program = "ssh-keygen.exe";
    #[cfg(not(windows))]
    let program = "/usr/bin/ssh-keygen";
    std::process::Command::new(program)
}
