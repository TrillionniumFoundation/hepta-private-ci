use std::ffi::OsString;
use std::io;
use std::path::Path;
use std::process::Command;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use pretty_assertions::assert_eq;

fn run_helper(home: &Path, args: &[OsString]) -> Result<Output, Box<dyn std::error::Error>> {
    let executable = codex_utils_cargo_bin::cargo_bin("codex-test-helper")?;
    let mut child = Command::new(executable)
        .args(args)
        .env("CODEX_HOME", home)
        .env("CODEX_SQLITE_HOME", home)
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 10);
    loop {
        match child.try_wait() {
            Ok(Some(_)) => return Ok(child.wait_with_output()?),
            Ok(None) if Instant::now() < deadline => {
                std::thread::sleep(Duration::from_millis(/*millis*/ 10));
            }
            outcome => {
                let _ = child.kill();
                let _ = child.wait();
                return Err(match outcome {
                    Err(error) => error.into(),
                    _ => io::Error::new(
                        io::ErrorKind::TimedOut,
                        "standalone test helper did not exit within its deadline",
                    )
                    .into(),
                });
            }
        }
    }
}

#[test]
fn standalone_helper_rejects_an_unknown_mode() -> Result<(), Box<dyn std::error::Error>> {
    let home = tempfile::TempDir::new()?;
    let output = run_helper(home.path(), &["not-a-helper-mode".into()])?;
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert!(String::from_utf8(output.stderr)?.contains("expected an exec-server test helper mode"));
    Ok(())
}

#[test]
fn standalone_helper_runs_delayed_output_from_main() -> Result<(), Box<dyn std::error::Error>> {
    let home = tempfile::TempDir::new()?;
    let release_path = home.path().join("release");
    std::fs::write(&release_path, b"ready")?;
    let output = run_helper(
        home.path(),
        &[
            "--codex-test-delayed-output-after-exit-child".into(),
            release_path.into_os_string(),
        ],
    )?;
    assert_eq!(output.status.code(), Some(0));
    assert_eq!(output.stdout, b"late output after exit\n");
    assert!(output.stderr.is_empty());
    Ok(())
}

#[test]
fn standalone_helper_enters_the_real_exec_server() -> Result<(), Box<dyn std::error::Error>> {
    let home = tempfile::TempDir::new()?;
    let output = run_helper(
        home.path(),
        &["exec-server".into(), "--listen".into(), "invalid".into()],
    )?;
    assert_eq!(output.status.code(), Some(1));
    assert!(output.stdout.is_empty());
    assert!(String::from_utf8(output.stderr)?.contains("exec-server failed:"));
    Ok(())
}
