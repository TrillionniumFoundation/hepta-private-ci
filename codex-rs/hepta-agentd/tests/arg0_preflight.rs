//! Exercise the actual Agentd binary before any daemon configuration is accepted.

use std::fs;
use std::fs::File;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::ExitStatus;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use anyhow::Result;
use anyhow::ensure;
use pretty_assertions::assert_eq;
use tempfile::TempDir;

const CHILD_DEADLINE: Duration = Duration::from_secs(10);
// This is the existing apply-patch helper argument recognized by codex-arg0.
const APPLY_PATCH_ARG: &str = "--codex-run-as-apply-patch";
const PATCH: &str =
    "*** Begin Patch\n*** Add File: helper-output.txt\n+agentd helper dispatched\n*** End Patch\n";

struct OwnedChild(Option<Child>);

impl Drop for OwnedChild {
    fn drop(&mut self) {
        if let Some(child) = self.0.as_mut() {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

struct ChildFixture {
    _temporary: TempDir,
    root: PathBuf,
}

impl ChildFixture {
    fn new() -> Result<Self> {
        let temporary = tempfile::tempdir()?;
        let root = temporary.path().canonicalize()?;
        fs::create_dir(root.join("home"))?;
        fs::create_dir(root.join("temporary"))?;
        fs::write(root.join("sentinel"), b"unchanged\n")?;
        Ok(Self {
            _temporary: temporary,
            root,
        })
    }

    fn run(&self, args: &[&str]) -> Result<ExitStatus> {
        let mut command = Command::new(codex_utils_cargo_bin::cargo_bin("codex-hepta-agentd")?);
        command
            .args(args)
            .current_dir(&self.root)
            .env("CODEX_HOME", self.root.join("home"))
            .env("TMPDIR", self.root.join("temporary"))
            .env("TMP", self.root.join("temporary"))
            .env("TEMP", self.root.join("temporary"))
            // The ordinary entry must reject this exact value before creating aliases.
            .env("HEPTA_COGNITIVE_RETRIEVAL_MODE", "owned-invalid-preflight")
            .env_remove("HEPTA_FLEET_ROOT")
            .env_remove("HEPTA_AGENT_ID")
            .env_remove("HEPTA_AGENT_GENERATION")
            .env_remove("HEPTA_AGENT_HOME")
            .env_remove("HEPTA_AGENT_RUN_ROOT")
            .stdin(Stdio::null())
            .stdout(Stdio::from(File::create(self.root.join("stdout"))?))
            .stderr(Stdio::from(File::create(self.root.join("stderr"))?));
        let mut child = OwnedChild(Some(command.spawn()?));
        let deadline = Instant::now() + CHILD_DEADLINE;
        loop {
            let process = child
                .0
                .as_mut()
                .ok_or_else(|| anyhow::anyhow!("owned child remains until reaped"))?;
            if let Some(status) = process.try_wait()? {
                let _ = child.0.take();
                return Ok(status);
            }
            ensure!(Instant::now() < deadline, "owned Agentd startup timed out");
            std::thread::sleep(Duration::from_millis(10));
        }
    }

    fn assert_no_daemon_startup(&self) -> Result<()> {
        assert!(!self.root.join("home/tmp/arg0").exists());
        assert_eq!(fs::read(self.root.join("sentinel"))?, b"unchanged\n");
        Ok(())
    }
}

#[test]
fn apply_patch_helper_bypasses_agentd_configuration() -> Result<()> {
    let fixture = ChildFixture::new()?;
    let status = fixture.run(&[APPLY_PATCH_ARG, PATCH])?;
    ensure!(
        status.success(),
        "actual Agentd helper failed with {status}: {}",
        fs::read_to_string(fixture.root.join("stderr"))?
    );
    assert_eq!(
        fs::read(fixture.root.join("helper-output.txt"))?,
        b"agentd helper dispatched\n"
    );
    fixture.assert_no_daemon_startup()?;
    Ok(())
}

#[test]
fn ordinary_agentd_preflight_still_rejects_invalid_configuration() -> Result<()> {
    let fixture = ChildFixture::new()?;
    let status = fixture.run(&[])?;
    assert!(!status.success());
    let stderr = fs::read_to_string(fixture.root.join("stderr"))?;
    assert!(
        stderr.contains(
            "HEPTA_COGNITIVE_RETRIEVAL_MODE must be compatibility, shadow, canary, required or hnmf-required"
        ),
        "original Agentd configuration error must be preserved: {stderr}"
    );
    assert!(!fixture.root.join("helper-output.txt").exists());
    fixture.assert_no_daemon_startup()?;
    Ok(())
}
