use std::fs::File;
use std::fs::OpenOptions;
use std::path::PathBuf;

use anyhow::Context;
use anyhow::Result;
use tempfile::TempDir;

// Keep the same cross-process account lock as core, exec-server, and sandbox tests.
pub fn lock_elevated_sandbox_test_accounts() -> Result<File> {
    let app_data = dirs::data_local_dir().context("resolve Windows local application data")?;
    let file = OpenOptions::new()
        .read(true)
        .write(true)
        .create(true)
        .truncate(false)
        .open(app_data.join("codex-elevated-sandbox-test-accounts.lock"))
        .context("open the elevated sandbox test accounts lock")?;
    file.lock()
        .context("lock the elevated sandbox test accounts")?;
    Ok(file)
}

// Reproduce the installed sibling layout while retaining its directory for the subprocess.
pub fn stage_windows_sandbox_test_binary(
    binary_name: &str,
    helper_names: &[&str],
) -> Result<(TempDir, PathBuf)> {
    let runtime = match std::env::var_os("TEST_TMPDIR") {
        Some(test_tmpdir) => TempDir::new_in(test_tmpdir)?,
        None => TempDir::new()?,
    };
    let binary = codex_utils_cargo_bin::cargo_bin(binary_name)?;
    let staged_binary = runtime.path().join(
        binary
            .file_name()
            .context("Windows test binary should have a filename")?,
    );
    for name in std::iter::once(binary_name).chain(helper_names.iter().copied()) {
        let source = codex_utils_cargo_bin::cargo_bin(name)?;
        let destination = runtime.path().join(
            source
                .file_name()
                .context("Windows test executable should have a filename")?,
        );
        std::fs::hard_link(&source, &destination)
            .or_else(|_| std::fs::copy(&source, &destination).map(|_| ()))
            .with_context(|| format!("stage Windows test executable {}", source.display()))?;
    }
    Ok((runtime, staged_binary))
}
