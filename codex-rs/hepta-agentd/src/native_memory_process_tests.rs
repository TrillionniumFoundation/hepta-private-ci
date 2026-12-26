//! Process-only fixtures never import torch or claim successful inference.
use super::execute;
use crate::native_memory_test_support::config;
use codex_hepta_types::Digest32;
use std::time::Duration;
use std::time::Instant;

fn prepared_worker(temp: &tempfile::TempDir) -> Result<crate::NativeMemoryModelConfigV1, String> {
    let mut c = config(temp.path());
    let python = std::process::Command::new("python3")
        .args(["-c", "import sys; print(sys.executable)"])
        .output()
        .map_err(|error| error.to_string())?;
    assert!(python.status.success());
    c.python = String::from_utf8(python.stdout)
        .map_err(|error| error.to_string())?
        .trim()
        .into();
    for path in [
        "scripts/memory_cell_native",
        "scripts/memory_cell_network",
        "receipts",
    ] {
        std::fs::create_dir_all(temp.path().join(path)).map_err(|error| error.to_string())?;
    }
    let worker = b"import time\ntime.sleep(30)\n";
    let launcher = b"import runpy,sys\nrunpy.run_path(sys.argv[-1],run_name='__main__')\n";
    std::fs::write(
        temp.path()
            .join("scripts/memory_cell_native/native_worker.py"),
        worker,
    )
    .map_err(|error| error.to_string())?;
    std::fs::write(
        temp.path()
            .join("scripts/memory_cell_network/model_child.py"),
        launcher,
    )
    .map_err(|error| error.to_string())?;
    c.pins.worker_sha256 = Digest32::of_bytes(worker).to_string();
    c.pins.launcher_sha256 = Digest32::of_bytes(launcher).to_string();
    Ok(c)
}

#[test]
fn native_memory_timeout_includes_blocked_stdin_and_keeps_failure() {
    let temp = tempfile::tempdir().unwrap();
    let mut c = prepared_worker(&temp).expect("prepare process-only worker");
    c.timeout_millis = 100;
    // A 64 KiB payload can fit entirely in a Unix pipe without blocking.
    let input = vec![b'x'; 2 * 1024 * 1024];
    let directory = c
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let started = Instant::now();
    assert!(
        execute(
            &c,
            input,
            &tokio_util::sync::CancellationToken::new(),
            || Ok(())
        )
        .is_err()
    );
    assert!(started.elapsed() < Duration::from_secs(3));
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("process.json")).unwrap()).unwrap();
    assert!(
        report["timed_out"] == true && report["stdin_completed"] == false,
        "unexpected child process receipt: {report}"
    );
    assert!(directory.join("stderr.log").is_file());
}

#[test]
fn native_memory_daemon_lifetime_cancels_child_and_keeps_failure() {
    let temp = tempfile::tempdir().unwrap();
    let c = prepared_worker(&temp).expect("prepare process-only worker");
    let cancellation = tokio_util::sync::CancellationToken::new();
    let other = cancellation.clone();
    let cancel = std::thread::spawn(move || {
        std::thread::sleep(Duration::from_millis(100));
        other.cancel();
    });
    let started = Instant::now();
    let input = b"closed fixture".to_vec();
    let directory = c
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    assert!(execute(&c, input, &cancellation, || Ok(())).is_err());
    cancel.join().unwrap();
    assert!(started.elapsed() < Duration::from_secs(3));
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("process.json")).unwrap()).unwrap();
    assert!(report["owner_cancelled"] == true);
}

#[test]
fn native_memory_current_guard_runs_after_setup_and_refuses_child_spawn() {
    let temp = tempfile::tempdir().unwrap();
    let c = prepared_worker(&temp).expect("prepare process-only worker");
    let input = b"pre-spawn guard fixture".to_vec();
    let directory = c
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let expected = input.clone();
    let entered = std::cell::Cell::new(false);
    let result = execute(
        &c,
        input,
        &tokio_util::sync::CancellationToken::new(),
        || {
            assert_eq!(
                std::fs::read(directory.join("request.json")).unwrap(),
                expected
            );
            entered.set(true);
            Err("fixture current owner changed before spawn".to_string())
        },
    );
    assert_eq!(
        result.as_ref().unwrap_err().terminal,
        super::NativeMemoryProcessTerminal::NotStarted
    );
    assert_eq!(
        result.map_err(|error| error.message),
        Err("fixture current owner changed before spawn".to_string())
    );
    assert!(entered.get());
    assert!(!directory.join("process.json").exists());
}

#[test]
fn native_memory_cancellation_during_final_guard_refuses_child_spawn() {
    let temp = tempfile::tempdir().unwrap();
    let c = prepared_worker(&temp).expect("prepare process-only worker");
    let input = b"cancel inside final guard fixture".to_vec();
    let directory = c
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let cancellation = tokio_util::sync::CancellationToken::new();
    let entered = std::cell::Cell::new(false);
    let result = execute(&c, input, &cancellation, || {
        assert!(directory.join("request.json").is_file());
        entered.set(true);
        cancellation.cancel();
        Ok(())
    });
    assert!(entered.get());
    assert_eq!(
        result.as_ref().unwrap_err().terminal,
        super::NativeMemoryProcessTerminal::NotStarted
    );
    assert_eq!(
        result.map_err(|error| error.message),
        Err("native owner is closed".to_string())
    );
    assert!(!directory.join("process.json").exists());
}

#[cfg(unix)]
#[path = "native_memory_process_pipe_tests.rs"]
mod pipe_tests;
