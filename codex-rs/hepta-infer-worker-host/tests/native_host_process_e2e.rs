use pretty_assertions::assert_eq;

use std::process::Command;

use codex_utils_cargo_bin::cargo_bin;

#[test]
fn native_worker_help_executes_the_real_binary_without_state() {
    let scratch = tempfile::TempDir::new().expect("create empty worker directory");
    let worker = cargo_bin("hepta-infer-worker").expect("resolve the real worker binary");
    let output = Command::new(worker)
        .current_dir(scratch.path())
        .arg("--help")
        .output()
        .expect("execute native worker help");
    assert!(output.status.success(), "{output:?}");
    let stdout = std::str::from_utf8(&output.stdout).expect("UTF-8 help output");
    assert!(stdout.contains("--profile native-app-server"));
    assert!(stdout.contains("--final-use-authority-config"));
    assert!(output.stderr.is_empty(), "{output:?}");
    assert_eq!(
        std::fs::read_dir(scratch.path())
            .expect("read worker directory")
            .count(),
        0
    );
}

#[test]
fn native_worker_fails_closed_without_an_explicit_profile() {
    let scratch = tempfile::TempDir::new().expect("create empty worker directory");
    let worker = cargo_bin("hepta-infer-worker").expect("resolve the real worker binary");
    let output = Command::new(worker)
        .current_dir(scratch.path())
        .output()
        .expect("execute native worker without profile");
    assert!(
        !output.status.success(),
        "worker unexpectedly accepted no profile"
    );
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("--profile native-app-server must be selected explicitly"),
        "unexpected stderr: {stderr}"
    );
    assert_eq!(
        std::fs::read_dir(scratch.path())
            .expect("read worker directory")
            .count(),
        0
    );
}
