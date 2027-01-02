#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;

use pretty_assertions::assert_eq;
use tempfile::TempDir;

pub(crate) fn private_tempdir(label: &str) -> TempDir {
    let temporary = tempfile::tempdir().unwrap_or_else(|error| panic!("{label}: {error}"));
    #[cfg(unix)]
    std::fs::set_permissions(temporary.path(), std::fs::Permissions::from_mode(0o700))
        .unwrap_or_else(|error| panic!("secure {label}: {error}"));
    #[cfg(windows)]
    {
        // Replace only this fresh, empty test allocation with an atomically
        // private directory. Existing product state is never repaired.
        std::fs::remove_dir(temporary.path())
            .unwrap_or_else(|error| panic!("prepare private {label}: {error}"));
        let directory = codex_utils_path::open_private_state_directory(temporary.path())
            .unwrap_or_else(|error| panic!("secure {label}: {error}"));
        drop(directory);
    }
    temporary
}

pub(crate) struct TestSshIdentity {
    pub(crate) private_key: std::path::PathBuf,
    pub(crate) public_blob: String,
    pub(crate) fingerprint: String,
}

pub(crate) fn test_ssh_identity(root: &std::path::Path) -> TestSshIdentity {
    let private_key = root.join("operator-key");
    let generated = ssh_keygen()
        .args(["-q", "-t", "ed25519", "-N", "", "-f"])
        .arg(&private_key)
        .output()
        .must("start test-only ssh-keygen");
    assert!(
        generated.status.success(),
        "generate test-only Ed25519 key (path length {}): {}",
        private_key.as_os_str().len(),
        oracle_exit_diagnostic(&generated)
    );
    let public_key = private_key.with_extension("pub");
    let public = std::fs::read_to_string(&public_key).must("read generated public key");
    let mut fields = public.split_ascii_whitespace();
    assert_eq!(fields.next(), Some("ssh-ed25519"));
    let public_blob = fields.next().must("OpenSSH public key blob").to_string();

    let output = ssh_keygen()
        .args(["-E", "sha256", "-lf"])
        .arg(public_key)
        .output()
        .must("fingerprint test-only public key");
    assert!(output.status.success(), "fingerprint test-only Ed25519 key");
    let fingerprint = std::str::from_utf8(&output.stdout)
        .must("UTF-8 fingerprint output")
        .split_ascii_whitespace()
        .nth(1)
        .must("OpenSSH fingerprint field")
        .to_string();
    TestSshIdentity {
        private_key,
        public_blob,
        fingerprint,
    }
}

pub(crate) fn oracle_exit_diagnostic(output: &std::process::Output) -> String {
    let format_stream =
        |bytes: &[u8]| String::from_utf8_lossy(&bytes[..bytes.len().min(512)]).into_owned();
    let code = output.status.code().map_or_else(
        || "no exit code".to_string(),
        |code| format!("{:#010x}", code as u32),
    );
    format!(
        "{} ({code}); stdout={:?}; stderr={:?}",
        output.status,
        format_stream(&output.stdout),
        format_stream(&output.stderr)
    )
}

pub(crate) const MALFORMED_SSHSIG_TEST_ENVELOPE: &[u8] =
    b"-----BEGIN SSH SIGNATURE-----\nbackend-unavailable-test\n-----END SSH SIGNATURE-----\n";

pub(crate) fn capture_tree(
    root: &std::path::Path,
) -> std::collections::BTreeMap<std::path::PathBuf, Option<Vec<u8>>> {
    let mut result = std::collections::BTreeMap::new();
    let mut pending = vec![root.to_path_buf()];
    while let Some(directory) = pending.pop() {
        for entry in std::fs::read_dir(directory).must("read fixture tree") {
            let path = entry.must("fixture entry").path();
            let relative = path.strip_prefix(root).must("fixture child").to_path_buf();
            if path.is_dir() {
                result.insert(relative, None);
                pending.push(path);
            } else {
                result.insert(relative, Some(std::fs::read(path).must("fixture bytes")));
            }
        }
    }
    result
}

// The test oracle is the platform's real OpenSSH executable. Production
// verification does not spawn it or discover an executable on PATH.
pub(crate) fn ssh_keygen() -> std::process::Command {
    #[cfg(windows)]
    let executable = std::path::PathBuf::from(
        std::env::var_os("SystemRoot")
            .must("Windows SystemRoot is required for the OpenSSH oracle"),
    )
    .join("System32")
    .join("OpenSSH")
    .join("ssh-keygen.exe");
    #[cfg(not(windows))]
    let executable = std::path::PathBuf::from("/usr/bin/ssh-keygen");
    std::process::Command::new(executable)
}

#[cfg(windows)]
pub(crate) fn retain_oracle_output(path: &std::path::Path) {
    // The test owns this freshly generated OpenSSH output. Preserve its exact
    // bytes in a new, atomically private file instead of repairing its ACL or
    // accepting the elevated process token's default owner as a product owner.
    let bytes = std::fs::read(path).must("read independent OpenSSH output");
    std::fs::remove_file(path).must("remove owned oracle output before private publication");
    crate::durable::write_private_new(path, &bytes).must("publish exact private oracle output");
    assert_eq!(
        std::fs::read(path).must("reread retained oracle output"),
        bytes
    );
}

// Fixture assertions preserve their call-site context while production code
// continues to reject direct unwrap/expect operations.
pub(crate) trait TestMust<T> {
    fn must(self, label: &str) -> T;
}

impl<T, E: std::fmt::Debug> TestMust<T> for Result<T, E> {
    fn must(self, label: &str) -> T {
        self.unwrap_or_else(|error| panic!("{label}: {error:?}"))
    }
}

impl<T> TestMust<T> for Option<T> {
    fn must(self, label: &str) -> T {
        self.unwrap_or_else(|| panic!("{label}: expected a value"))
    }
}

pub(crate) trait TestMustErr<E> {
    fn must_err(self, label: &str) -> E;
}

impl<T: std::fmt::Debug, E> TestMustErr<E> for Result<T, E> {
    fn must_err(self, label: &str) -> E {
        match self {
            Ok(value) => panic!("{label}: unexpectedly succeeded: {value:?}"),
            Err(error) => error,
        }
    }
}
