//! Real Windows pipe endpoints and process fixtures; no model inference.

use std::process::Command;
use std::sync::mpsc;
use std::thread;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use tokio::io::AsyncReadExt;

use super::communicate;
use super::custody::ProcessCustody;
use super::execute;
use super::pipes::Pipes;

fn worker_fixture(
    temp: &tempfile::TempDir,
    worker: &str,
) -> Result<crate::NativeMemoryModelConfigV1, Box<dyn std::error::Error>> {
    let mut config = crate::native_memory_test_support::config(temp.path());
    let python = Command::new("python3")
        .args(["-c", "import sys; print(sys.executable)"])
        .output()?;
    assert!(python.status.success());
    config.python = String::from_utf8(python.stdout)?.trim().into();
    for relative in [
        "scripts/memory_cell_native",
        "scripts/memory_cell_network",
        "receipts",
    ] {
        std::fs::create_dir_all(temp.path().join(relative))?;
    }
    let launcher = std::fs::read(codex_utils_cargo_bin::find_resource!(
        "../../scripts/memory_cell_network/model_child.py"
    )?)?;
    std::fs::write(
        config
            .repo
            .join("scripts/memory_cell_native/native_worker.py"),
        worker,
    )?;
    std::fs::write(
        config
            .repo
            .join("scripts/memory_cell_network/model_child.py"),
        &launcher,
    )?;
    config.pins.worker_sha256 = Digest32::of_bytes(worker.as_bytes()).to_string();
    config.pins.launcher_sha256 = Digest32::of_bytes(&launcher).to_string();
    config.timeout_millis = 30_000;
    Ok(config)
}

fn descendant_worker(port: u16) -> String {
    format!(
        r#"import os
import socket
import subprocess
import sys

# The descendant opens an actual parent-process HANDLE while that parent is
# still alive. It announces R only after that HANDLE is signaled, retaining
# all three explicitly inherited standard streams throughout.
child_code = r'''
import ctypes
from ctypes import wintypes
import os
import socket
import sys

kernel = ctypes.WinDLL("kernel32", use_last_error=True)
kernel.OpenProcess.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.DWORD)
kernel.OpenProcess.restype = wintypes.HANDLE
kernel.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel.WaitForSingleObject.restype = wintypes.DWORD
kernel.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel.CloseHandle.restype = wintypes.BOOL
parent = kernel.OpenProcess(0x00100000, False, int(sys.argv[1]))
if not parent:
    raise ctypes.WinError(ctypes.get_last_error())
try:
    with socket.create_connection(("127.0.0.1", int(sys.argv[2])), timeout=5) as ready:
        ready.sendall(b"H")
    if kernel.WaitForSingleObject(parent, 5000) != 0:
        raise RuntimeError("direct worker did not exit before held-pipe readiness")
    with socket.create_connection(("127.0.0.1", int(sys.argv[3])), timeout=5) as control:
        control.sendall(b"R")
        control.settimeout(5)
        try:
            control.recv(1)
        except TimeoutError:
            pass
finally:
    kernel.CloseHandle(parent)
os._exit(0)
'''
with socket.socket() as ready:
    ready.bind(("127.0.0.1", 0))
    ready.listen(1)
    ready.settimeout(5)
    subprocess.Popen(
        [sys.executable, "-I", "-B", "-c", child_code,
         str(os.getpid()), str(ready.getsockname()[1]), "{port}"],
        stdin=sys.stdin, stdout=sys.stdout, stderr=sys.stderr,
    )
    connection, _ = ready.accept()
    with connection:
        connection.settimeout(5)
        assert connection.recv(1) == b"H"
sys.stdout.buffer.write(b"{{}}")
sys.stdout.buffer.flush()
os._exit(0)
"#
    )
}

fn control_listener() -> std::io::Result<(tokio::runtime::Runtime, tokio::net::TcpListener)> {
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_io()
        .enable_time()
        .build()?;
    let listener = runtime.block_on(tokio::net::TcpListener::bind(("127.0.0.1", 0)))?;
    Ok((runtime, listener))
}

async fn held_pipe_ready(
    listener: &tokio::net::TcpListener,
) -> std::io::Result<tokio::net::TcpStream> {
    let (mut control, _) = listener.accept().await?;
    let mut ready = [0_u8; 1];
    control.read_exact(&mut ready).await?;
    assert_eq!(ready, [b'R']);
    Ok(control)
}

#[test]
fn windows_complete_input_and_output_close_without_parent_endpoint_copies()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let config = worker_fixture(
        &temp,
        "import hashlib,json,sys\n\
         value=sys.stdin.buffer.read()\n\
         print(json.dumps({'bytes':len(value),'sha256':hashlib.sha256(value).hexdigest()}))\n",
    )?;
    let input = vec![b'x'; 2 * 1024 * 1024];
    let expected = serde_json::json!({
        "bytes": input.len(),
        "sha256": Digest32::of_bytes(&input).to_string(),
    });
    let directory = config
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let output = execute(
        &config,
        input,
        &tokio_util::sync::CancellationToken::new(),
        || Ok(()),
    )?;
    assert_eq!(
        serde_json::from_slice::<serde_json::Value>(&output)?,
        expected
    );
    let receipt: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("process.json"))?)?;
    assert_eq!(
        serde_json::json!({
            "exit_code": receipt["exit_code"],
            "stdin_completed": receipt["stdin_completed"],
            "stdout_eof": receipt["stdout_eof"],
            "stderr_eof": receipt["stderr_eof"],
            "timed_out": receipt["timed_out"],
            "owner_cancelled": receipt["owner_cancelled"],
            "cleanup_pending": receipt["cleanup_pending"],
        }),
        serde_json::json!({
            "exit_code": 0,
            "stdin_completed": true,
            "stdout_eof": true,
            "stderr_eof": true,
            "timed_out": false,
            "owner_cancelled": false,
            "cleanup_pending": false,
        }),
    );
    Ok(())
}

#[test]
fn windows_hundred_millisecond_io_deadline_bounds_real_descendant_pipes()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let (runtime, listener) = control_listener()?;
    let config = worker_fixture(&temp, &descendant_worker(listener.local_addr()?.port()))?;
    let cancellation = tokio_util::sync::CancellationToken::new();
    let mut custody = ProcessCustody::reserve(&cancellation, temp.path())?;
    let mut command = Command::new(&config.python);
    command
        .args(["-I", "-B"])
        .arg(
            config
                .repo
                .join("scripts/memory_cell_network/model_child.py"),
        )
        .arg("--parent-pid")
        .arg(std::process::id().to_string())
        .arg(
            config
                .repo
                .join("scripts/memory_cell_native/native_worker.py"),
        );
    let pipes = Pipes::configure(&mut command)?;
    custody.spawn(&mut command)?;
    drop(command);
    let control = runtime.block_on(async {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), held_pipe_ready(&listener)).await
    })??;
    let child = custody
        .child
        .as_mut()
        .ok_or_else(|| std::io::Error::other("actual child custody is missing"))?;
    assert_eq!(
        child
            .try_wait()?
            .ok_or_else(|| std::io::Error::other("real direct worker is still live"))?
            .code(),
        Some(0)
    );
    // Start the exact I/O budget only after the real direct-exit/held-pipe
    // state is observed; Python startup is not the subject of this oracle.
    let started = Instant::now();
    let io = communicate(
        child,
        &[],
        &cancellation,
        started + Duration::from_millis(/*millis*/ 100),
        &mut custody.wait_failed,
        pipes,
    );
    let elapsed = started.elapsed();
    let cleanup = custody.finish();
    drop(control);
    assert!(
        elapsed < Duration::from_secs(/*secs*/ 3),
        "elapsed: {elapsed:?}"
    );
    assert_eq!(
        (
            io.status.and_then(|status| status.code()),
            io.stdin_completed,
            io.output,
            io.stdout_eof,
            io.stderr_eof,
            io.timed_out,
            io.failure,
            cleanup.pending,
            cancellation.is_cancelled(),
        ),
        (
            Some(0),
            true,
            b"{}".to_vec(),
            false,
            false,
            true,
            None,
            false,
            false
        ),
    );
    Ok(())
}

#[test]
fn windows_owner_cancellation_after_direct_exit_rejects_held_pipes()
-> Result<(), Box<dyn std::error::Error>> {
    let temp = tempfile::tempdir()?;
    let (runtime, listener) = control_listener()?;
    let config = worker_fixture(&temp, &descendant_worker(listener.local_addr()?.port()))?;
    let input = b"real Windows inherited-pipe fixture".to_vec();
    let directory = config
        .receipt_directory
        .join(Digest32::of_bytes(&input).to_string());
    let cancellation = tokio_util::sync::CancellationToken::new();
    let worker_cancellation = cancellation.clone();
    let (sender, receiver) = mpsc::channel();
    let invocation = thread::spawn(move || {
        let started = Instant::now();
        let result = execute(&config, input, &worker_cancellation, || Ok(()));
        sender.send((result, started.elapsed())).ok();
    });
    let connected = runtime.block_on(async {
        tokio::time::timeout(Duration::from_secs(/*secs*/ 3), held_pipe_ready(&listener)).await
    });
    cancellation.cancel();
    let observed = receiver.recv_timeout(Duration::from_secs(/*secs*/ 3));
    // Always release the actual descendant before joining the owned invocation
    // thread, including an assertion failure or a failed readiness observation.
    let readiness_failure = match &connected {
        Ok(Ok(_)) => None,
        Ok(Err(error)) => Some(format!("control socket error: {error}")),
        Err(error) => Some(format!("readiness deadline: {error}")),
    };
    let ready = match connected {
        Ok(Ok(control)) => {
            drop(control);
            true
        }
        Ok(Err(_)) | Err(_) => false,
    };
    invocation
        .join()
        .map_err(|_| std::io::Error::other("owned execute invocation panicked"))?;
    assert!(
        ready,
        "direct child exited while its descendant retained the pipes; \
         readiness={readiness_failure:?}; execution={observed:?}; \
         process={:?}; stderr={:?}; stdout={:?}",
        std::fs::read_to_string(directory.join("process.json")),
        std::fs::read_to_string(directory.join("stderr.log")),
        std::fs::read_to_string(directory.join("stdout.json")),
    );
    let (result, elapsed) = observed?;
    assert!(result.is_err());
    assert!(
        elapsed < Duration::from_secs(/*secs*/ 3),
        "elapsed: {elapsed:?}"
    );
    let receipt: serde_json::Value =
        serde_json::from_slice(&std::fs::read(directory.join("process.json"))?)?;
    assert_eq!(
        serde_json::json!({
            "exit_code": receipt["exit_code"],
            "stdout_eof": receipt["stdout_eof"],
            "stderr_eof": receipt["stderr_eof"],
            "timed_out": receipt["timed_out"],
            "owner_cancelled": receipt["owner_cancelled"],
            "cleanup_pending": receipt["cleanup_pending"],
        }),
        serde_json::json!({
            "exit_code": 0,
            "stdout_eof": false,
            "stderr_eof": false,
            "timed_out": false,
            "owner_cancelled": true,
            "cleanup_pending": false,
        }),
    );
    Ok(())
}
