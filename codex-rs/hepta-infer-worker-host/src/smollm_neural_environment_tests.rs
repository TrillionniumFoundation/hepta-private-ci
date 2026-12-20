use super::*;
use pretty_assertions::assert_eq;
use std::fs;

const CLEAN_LOADER_CHILD: &str = "HEPTA_SMOLLM_ENVIRONMENT_TEST_CHILD";

// The test harness may already carry loader configuration. Exercise the
// production rejection and Python isolation in an independently spawned test
// process, without mutating the process-wide environment of parallel tests.
fn run_with_clean_loader(test_name: &str) -> bool {
    let test_name = test_name
        .split_once("::")
        .expect("test module has a crate prefix")
        .1;
    if std::env::var(CLEAN_LOADER_CHILD).as_deref() == Ok(test_name) {
        return false;
    }
    let mut child = Command::new(std::env::current_exe().expect("current test executable"));
    child
        .args(["--exact", test_name, "--nocapture"])
        .env(CLEAN_LOADER_CHILD, test_name);
    for (name, _) in std::env::vars_os() {
        if name.to_string_lossy().starts_with("LD_") || name == "GLIBC_TUNABLES" {
            child.env_remove(name);
        }
    }
    let output = child.output().expect("isolated test process");
    assert!(output.status.success(), "{output:?}");
    let stdout = String::from_utf8(output.stdout).expect("test output");
    assert!(stdout.contains("running 1 test"), "{stdout}");
    assert!(stdout.contains("1 passed; 0 failed"), "{stdout}");
    true
}

#[test]
fn explicit_loader_overrides_are_refused_before_spawn() {
    if run_with_clean_loader(concat!(
        module_path!(),
        "::explicit_loader_overrides_are_refused_before_spawn"
    )) {
        return;
    }
    for name in [
        "LD_PRELOAD",
        "LD_LIBRARY_PATH",
        "LD_AUDIT",
        "LD_UNRECOGNIZED",
        "GLIBC_TUNABLES",
    ] {
        let mut command = Command::new("python3");
        command.env(name, "unapproved");
        assert_eq!(
            configure_python_environment(&mut command),
            Err("neural Python loader overrides are not allowed".to_owned())
        );
    }
}

#[test]
fn ambient_python_injection_cannot_enter_supervisor_or_descendant() {
    if run_with_clean_loader(concat!(
        module_path!(),
        "::ambient_python_injection_cannot_enter_supervisor_or_descendant"
    )) {
        return;
    }
    let directory = tempfile::tempdir().unwrap();
    let marker = directory.path().join("ambient-imported");
    fs::write(
        directory.path().join("sitecustomize.py"),
        format!("from pathlib import Path\nPath({marker:?}).write_text('injected')\n"),
    )
    .unwrap();
    let script = directory.path().join("trusted-script.py");
    // Keep the trusted script outside the poisoned import directory.
    let trusted = tempfile::tempdir().unwrap();
    let script = trusted.path().join(script.file_name().unwrap());
    fs::write(
        &script,
        "import subprocess,sys\nassert sys.flags.ignore_environment == 1\nassert sys.flags.no_user_site == 1\nsubprocess.run([sys.executable,'-c','import sys; assert sys.flags.no_user_site == 1; print(\"clean descendant\")'],check=True)\n",
    )
    .unwrap();
    let mut command = Command::new("python3");
    command
        .env("PYTHONPATH", directory.path())
        .env("PYTHONHOME", directory.path().join("missing-python-home"))
        .env("PYTHONUSERBASE", directory.path());
    configure_python_environment(&mut command).unwrap();
    let output = command.arg(script).output().unwrap();
    assert!(output.status.success(), "{output:?}");
    assert_eq!(
        String::from_utf8(output.stdout).unwrap(),
        "clean descendant\n"
    );
    assert!(!marker.exists());
}
