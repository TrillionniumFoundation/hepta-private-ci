//! Real descendants retain all three inherited pipes after the direct worker
//! exits. The control connection releases the descendant on every test path.

use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;

use super::prepared_worker;
use crate::native_memory_process::source16d::execute_owned as execute;

enum Stop {
    Deadline,
    Cancellation,
}

fn inherited_pipe_receipt(stop: Stop) -> Result<serde_json::Value, Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let mut config = prepared_worker(&temp)?;
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_io()
        .enable_time()
        .build()?;
    let listener = runtime.block_on(tokio::net::TcpListener::bind(("127.0.0.1", 0)))?;
    let port = listener.local_addr()?.port();
    // The parent owns done_write until exit. The descendant then waits for
    // signal-0 to report ESRCH, proving the host actually reaped that direct
    // worker before announcing readiness with fd 0, 1 and 2 still held.
    let worker = format!(
        r#"import os
import socket
import sys
import time

sys.stdin.buffer.read()
sys.stdout.buffer.write(b"{{}}")
sys.stdout.buffer.flush()
control = socket.create_connection(("127.0.0.1", {port}), timeout=5)
done_read, done_write = os.pipe()
escaped_read, escaped_write = os.pipe()
direct_pid = os.getpid()
if os.fork():
    os.close(done_read)
    os.close(escaped_write)
    assert os.read(escaped_read, 1) == b"E"
    os.close(escaped_read)
    os._exit(0)
os.close(done_write)
os.close(escaped_read)
os.setsid()
os.write(escaped_write, b"E")
os.close(escaped_write)
assert os.read(done_read, 1) == b""
os.close(done_read)
reaped_deadline = time.monotonic() + 5
while True:
    try:
        os.kill(direct_pid, 0)
    except ProcessLookupError:
        break
    if time.monotonic() >= reaped_deadline:
        raise RuntimeError("direct worker was not observed reaped")
    os.sched_yield()
control.sendall(b"R")
control.settimeout(5)
try:
    control.recv(1)
except TimeoutError:
    pass
os._exit(0)
"#
    );
    let launcher = std::fs::read(codex_utils_cargo_bin::find_resource!(
        "../../scripts/memory_cell_network/model_child.py"
    )?)?;
    std::fs::write(
        config
            .repo
            .join("scripts/memory_cell_native/native_worker.py"),
        worker.as_bytes(),
    )?;
    std::fs::write(
        config
            .repo
            .join("scripts/memory_cell_network/model_child.py"),
        &launcher,
    )?;
    config.pins.worker_sha256 = Digest32::of_bytes(worker.as_bytes()).to_string();
    config.pins.launcher_sha256 = Digest32::of_bytes(&launcher).to_string();
    config.timeout_millis = match stop {
        Stop::Deadline => 100,
        Stop::Cancellation => 30_000,
    };
    let input = b"actual inherited pipe fixture".to_vec();
    let directory = config
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let cancellation = tokio_util::sync::CancellationToken::new();
    let worker_cancellation = cancellation.clone();
    let (sender, receiver) = mpsc::channel();
    let execution = thread::spawn(move || {
        let started = Instant::now();
        let result = execute(&config, input, &worker_cancellation, || Ok(()));
        sender.send((result, started.elapsed())).ok();
    });
    let connected = runtime.block_on(async {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), async {
            let (mut control, _) = listener.accept().await?;
            let mut ready = [0_u8; 1];
            control.read_exact(&mut ready).await?;
            Ok::<_, std::io::Error>((control, ready))
        })
        .await
    });
    if matches!(stop, Stop::Cancellation) {
        cancellation.cancel();
    }
    // The descendant remains alive and holds the pipes throughout this wait.
    // Dropping the control stream releases it before joining the owned thread,
    // including when the bounded observation or fixture readiness failed.
    let observed = receiver.recv_timeout(Duration::from_secs(/*secs*/ 3));
    let ready = match connected {
        Ok(Ok((control, ready))) => {
            drop(control);
            Some(ready)
        }
        Ok(Err(_)) | Err(_) => None,
    };
    execution
        .join()
        .map_err(|_| std::io::Error::other("owned process invocation thread panicked"))?;
    assert_eq!(
        ready,
        Some([b'R']),
        "real descendant reached its held-pipe stage"
    );
    let (result, elapsed) = observed?;
    assert_eq!(
        result
            .as_ref()
            .expect_err("held pipes must not publish output")
            .terminal,
        super::NativeMemoryProcessTerminal::Unconfirmed,
    );
    assert!(
        result.is_err(),
        "held pipes cannot produce a successful result"
    );
    assert!(
        elapsed < Duration::from_secs(/*secs*/ 3),
        "elapsed: {elapsed:?}"
    );
    let report: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("process.json"))?)?;
    assert_eq!(
        serde_json::json!({
            "exit_code": report["exit_code"],
            "stdin_completed": report["stdin_completed"],
            "stdout_bytes": report["stdout_bytes"],
            "stdout_eof": report["stdout_eof"],
            "stderr_eof": report["stderr_eof"],
            "cleanup_pending": report["cleanup_pending"],
        }),
        serde_json::json!({
            "exit_code": 0,
            "stdin_completed": true,
            "stdout_bytes": 2,
            "stdout_eof": false,
            "stderr_eof": false,
            "cleanup_pending": false,
        }),
    );
    let errors = std::fs::read(directory.join("stderr.log"))?;
    let bootstrap_line = errors
        .split(|byte| *byte == b'\n')
        .next()
        .ok_or_else(|| std::io::Error::other("launcher bootstrap receipt is missing"))?;
    let bootstrap: serde_json::Value = serde_json::from_slice(bootstrap_line)?;
    assert_eq!(bootstrap["pid"], report["pid"]);
    assert_eq!(bootstrap["parent_pid"], std::process::id());
    if cfg!(target_os = "linux") {
        assert_eq!(bootstrap["parent_death"]["status"], "bound");
    }
    assert_eq!(report["unix_process_group_cleanup_attempted"], true);
    assert_eq!(report["process_group_error"], serde_json::Value::Null);
    assert_eq!(report["process_reaped"], true);
    Ok(report)
}

#[test]
fn native_memory_deadline_includes_descendant_pipes_after_direct_exit()
-> Result<(), Box<dyn std::error::Error>> {
    let report = inherited_pipe_receipt(Stop::Deadline)?;
    assert_eq!(report["timed_out"], true);
    assert_eq!(report["owner_cancelled"], false);
    Ok(())
}

#[test]
fn native_memory_cancellation_after_direct_exit_rejects_retained_pipes()
-> Result<(), Box<dyn std::error::Error>> {
    let report = inherited_pipe_receipt(Stop::Cancellation)?;
    assert_eq!(report["timed_out"], false);
    assert_eq!(report["owner_cancelled"], true);
    Ok(())
}
