//! Isolate real Agentd/App Server hosts without resetting the product home binding.

use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;

use std::os::unix::fs::PermissionsExt as _;
use std::os::unix::process::CommandExt as _;
use tokio::time::Instant;

use super::Result;

const HOST_CASE_ENV: &str = "HEPTA_NATIVE_ISOLATED_HOST_CASE";
const HOST_DONE_ENV: &str = "HEPTA_NATIVE_ISOLATED_HOST_DONE";
const HOST_TIMEOUT: Duration = Duration::from_secs(50);

// Leave room for the generated fixture name and the nested Fleet sockets;
// Darwin's default per-user temporary location can exceed sun_path.
pub(crate) fn host_tempdir(prefix: &str) -> std::io::Result<tempfile::TempDir> {
    // The real authority refuses symlink ancestors. On Darwin /tmp itself
    // is a symlink, so measure and use the physical path before binding.
    let configured = std::env::temp_dir();
    let configured = configured.is_absolute().then(|| configured.canonicalize());
    let root = match configured {
        Some(Ok(path)) if path.as_os_str().as_encoded_bytes().len() <= 32 => path,
        _ => std::path::Path::new("/tmp").canonicalize()?,
    };
    tempfile::Builder::new()
        .prefix(prefix)
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir_in(root)
}

pub(super) struct HostCompletion {
    path: PathBuf,
    test_name: &'static str,
}

impl HostCompletion {
    pub(super) fn complete(self) -> Result<()> {
        std::fs::write(self.path, self.test_name.as_bytes())?;
        Ok(())
    }
}

#[path = "native_test_process_custody.rs"]
mod custody;

static HOST_CHILDREN: custody::ChildCustodyTable<tempfile::TempDir, 16> =
    custody::ChildCustodyTable::new();

fn stop_host_process(child: &mut Child) -> std::io::Result<()> {
    // This exact child was created as its group leader. Cleanup does not prove
    // every descendant exited or that the original business task completed.
    let _ = rustix::process::kill_process_group(
        rustix::process::Pid::from_child(child),
        rustix::process::Signal::KILL,
    );
    child.kill()
}

// libtest normally prints a returned test error after the whole binary finishes.
// Preserve the original child diagnostic immediately if a different Tokio task
// later aborts the parent process before that final summary can be printed.
fn report_isolated_host_failure(failure: String) -> String {
    use std::io::Write as _;

    let _ = writeln!(std::io::stderr().lock(), "{failure}");
    failure
}

/// The outer harness waits; only the exact child test may initialize a host.
pub(super) async fn isolate_host(test_name: &'static str) -> Result<Option<HostCompletion>> {
    if let Some(marker) = std::env::var_os(HOST_CASE_ENV) {
        if marker != test_name {
            return Err("isolated native host marker does not match the selected test".into());
        }
        let path = PathBuf::from(
            std::env::var_os(HOST_DONE_ENV)
                .ok_or("isolated native host completion path is missing")?,
        );
        if !path.is_absolute() {
            return Err("isolated native host completion path must be absolute".into());
        }
        return Ok(Some(HostCompletion { path, test_name }));
    }

    let directory = tempfile::Builder::new().prefix("hnt-").tempdir()?;
    let host_directory = directory.path().canonicalize()?;
    let completion_path = host_directory.join("complete");
    let log_path = host_directory.join("host.log");
    let log = std::fs::File::create(&log_path)?;
    // The exact test runs in a fresh host process. core_test_support also
    // registers the production arg0 helpers used by the embedded App Server.
    let mut command = Command::new(std::env::current_exe()?);
    command
        .args(["--exact", test_name, "--nocapture"])
        .env(HOST_CASE_ENV, test_name)
        .env(HOST_DONE_ENV, &completion_path)
        .stdout(Stdio::from(log.try_clone()?))
        .stderr(Stdio::from(log))
        .process_group(0);
    let mut process = custody::ChildCustody::reserve(&HOST_CHILDREN, directory, stop_host_process)?;
    process.spawn(&mut command)?;
    let child_pid = process.id()?;
    let deadline = Instant::now() + HOST_TIMEOUT;
    let status = loop {
        if let Some(status) = process.try_wait()? {
            break status;
        }
        if Instant::now() >= deadline {
            let failure = format!(
                "isolated native host {test_name} (pid {child_pid}) exceeded its deadline: {}",
                std::fs::read_to_string(&log_path)?,
            );
            // Cleanup cannot turn timeout into success. A failed wait retains
            // this same child and directory after the original error return.
            let _ = process.terminate_and_wait();
            return Err(report_isolated_host_failure(failure).into());
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    };
    if !status.success() {
        return Err(report_isolated_host_failure(format!(
            "isolated native host {test_name} failed ({status}): {}",
            std::fs::read_to_string(&log_path)?,
        ))
        .into());
    }
    if std::fs::read(&completion_path).ok().as_deref() != Some(test_name.as_bytes()) {
        return Err(report_isolated_host_failure(format!(
            "isolated native host {test_name} exited without completing its assertions: {}",
            std::fs::read_to_string(&log_path)?,
        ))
        .into());
    }
    Ok(None)
}
