//! Explicit same-UID channel fixtures exercise the real client, not a deployed
//! root service, authority issuance, checkpoint CAS or durable publication.
use super::*;
use codex_hepta_memory::CognitiveCheckpointCommand;
use std::io::Write;
use std::os::fd::FromRawFd;
use std::sync::Arc;

#[path = "cognitive_checkpoint_initial_tests.rs"]
mod initial;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn identity() -> TestResult<AgentdCognitiveCheckpointPeer> {
    identity_for(std::process::id())
}

fn identity_for(pid: u32) -> TestResult<AgentdCognitiveCheckpointPeer> {
    let stat = bounded_text(&format!("/proc/{pid}/stat"), 8192)?;
    Ok(AgentdCognitiveCheckpointPeer {
        pid,
        boot_id: bounded_text("/proc/sys/kernel/random/boot_id", 128)?
            .trim()
            .into(),
        process_start_ticks: stat
            .rsplit_once(") ")
            .ok_or("process stat has no field separator")?
            .1
            .split_whitespace()
            .nth(19)
            .ok_or("process stat has no start-time field")?
            .parse()?,
    })
}

fn pidfd() -> OwnedFd {
    pidfd_for(std::process::id())
}

fn pidfd_for(pid: u32) -> OwnedFd {
    // SAFETY: pidfd_open with a live test PID and zero flags returns a fresh fd.
    let descriptor = unsafe { libc::syscall(libc::SYS_pidfd_open, pid, 0) };
    assert!(descriptor >= 0);
    // SAFETY: the successful syscall returned sole descriptor ownership.
    unsafe { OwnedFd::from_raw_fd(descriptor as i32) }
}

#[tokio::test]
async fn original_peer_exit_refuses_even_while_a_child_retains_the_connected_descriptor() {
    use std::io::BufRead;
    use std::process::Command;
    use std::process::Stdio;

    let directory = tempfile::tempdir().unwrap();
    let socket = directory.path().join("root-fixture.sock");
    // The actual connected peer is this Python process. Its short-lived child
    // inherits the accepted stream so EOF cannot explain immediate refusal.
    let script = r#"
import os, socket, subprocess, sys
listener = socket.socket(socket.AF_UNIX)
listener.bind(sys.argv[1]); listener.listen(1)
print('READY', flush=True)
stream, _ = listener.accept()
if sys.stdin.buffer.read(1) != b'X': sys.exit(0)
subprocess.Popen(['/bin/sleep', '0.6'], pass_fds=(stream.fileno(),),
    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
"#;
    let mut child = Command::new("python3")
        .args(["-I", "-B", "-c", script])
        .arg(&socket)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let pinned = pidfd_for(child.id());
    let mut ready = String::new();
    std::io::BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut ready)
        .unwrap();
    assert_eq!(ready, "READY\n");
    let stream = UnixStream::connect(&socket).unwrap();
    let uid = unsafe { libc::geteuid() };
    let transport = AgentdUnixCognitiveCheckpointTransport::from_stream_for_uid(
        stream,
        identity_for(child.id()).unwrap(),
        pinned,
        Duration::from_secs(2),
        Duration::from_secs(5),
        uid,
    )
    .unwrap();
    child.stdin.take().unwrap().write_all(b"X").unwrap();
    assert!(child.wait().unwrap().success());
    let start = Instant::now();
    assert!(transport.exchange(&request().unwrap()).await.is_err());
    assert!(start.elapsed() < Duration::from_millis(300));
    assert!(transport.exchange(&request().unwrap()).await.is_err());
}

pub(crate) fn fixture(
    timeout: Duration,
) -> TestResult<(AgentdUnixCognitiveCheckpointTransport, UnixStream)> {
    let (client, server) = UnixStream::pair()?;
    // Explicit fixture-only UID. The public production constructor pins UID0.
    let uid = unsafe { libc::geteuid() };
    let transport = AgentdUnixCognitiveCheckpointTransport::from_stream_for_uid(
        client,
        identity()?,
        pidfd(),
        timeout,
        Duration::from_secs(10),
        uid,
    )?;
    Ok((transport, server))
}

fn request() -> TestResult<Vec<u8>> {
    // Keep the byte-for-byte assertion against the same wire DTO as the
    // production initial read, rather than json! object's sorted field order.
    Ok(serde_json::to_vec(&CognitiveCheckpointRequest {
        schema_version: 1,
        operation: "runtime.cognitive.checkpoint.v1".into(),
        request_id: "00000000000000010000000000000001".into(),
        command: CognitiveCheckpointCommand::ReadHead,
        expected: None,
        proposal: None,
    })?)
}

fn read_request(server: &mut UnixStream) -> TestResult<()> {
    server.set_read_timeout(Some(Duration::from_secs(2)))?;
    let mut prefix = [0; 4];
    server.read_exact(&mut prefix)?;
    let mut bytes = vec![0; u32::from_be_bytes(prefix) as usize];
    server.read_exact(&mut bytes)?;
    assert_eq!(bytes, request()?);
    Ok(())
}

fn response() -> TestResult<Vec<u8>> {
    Ok(serde_json::to_vec(&serde_json::json!({
        "schema_version":1,"request_id":"00000000000000010000000000000001",
        "status":"refused","reason":"unavailable","token":null,"head":null,
    }))?)
}

#[tokio::test]
async fn exact_framing_keeps_a_complete_refusal_lane_usable_without_retrying() {
    let (transport, mut server) = fixture(Duration::from_secs(1)).unwrap();
    let peer = std::thread::spawn(move || {
        for _ in 0..2 {
            read_request(&mut server).unwrap();
            let response = response().unwrap();
            server
                .write_all(&(response.len() as u32).to_be_bytes())
                .unwrap();
            server.write_all(&response).unwrap();
        }
    });
    assert_eq!(
        transport.exchange(&request().unwrap()).await.unwrap(),
        response().unwrap()
    );
    // Two explicit read calls, never an automatic retry of a failed mutation.
    assert_eq!(
        transport.exchange(&request().unwrap()).await.unwrap(),
        response().unwrap()
    );
    peer.join().unwrap();
}

#[tokio::test]
async fn concurrent_checkpoint_read_cannot_consume_the_original_inflight_reply() {
    let (transport, mut server) = fixture(Duration::from_secs(1)).unwrap();
    let transport = Arc::new(transport);
    let (requested_tx, requested_rx) = tokio::sync::oneshot::channel();
    let (release_tx, release_rx) = std::sync::mpsc::channel();
    let peer = std::thread::spawn(move || {
        read_request(&mut server).unwrap();
        requested_tx.send(()).unwrap();
        release_rx.recv().unwrap();
        for index in 0..2 {
            if index != 0 {
                read_request(&mut server).unwrap();
            }
            let response = response().unwrap();
            server
                .write_all(&(response.len() as u32).to_be_bytes())
                .unwrap();
            server.write_all(&response).unwrap();
        }
    });
    let first_transport = Arc::clone(&transport);
    let first = tokio::spawn(async move { first_transport.exchange(&request().unwrap()).await });
    requested_rx.await.unwrap();
    assert!(matches!(
        transport.exchange(&request().unwrap()).await,
        Err(ObjectiveSenderCheckpointError::Unavailable)
    ));
    release_tx.send(()).unwrap();
    assert_eq!(first.await.unwrap().unwrap(), response().unwrap());
    assert_eq!(
        transport.exchange(&request().unwrap()).await.unwrap(),
        response().unwrap()
    );
    peer.join().unwrap();
}

#[tokio::test]
async fn partial_frame_deadline_permanently_closes_the_original_stream() {
    let (transport, mut server) = fixture(Duration::from_millis(40)).unwrap();
    let peer = std::thread::spawn(move || {
        read_request(&mut server).unwrap();
        server.write_all(&[0, 0]).unwrap();
        std::thread::sleep(Duration::from_millis(100));
        let _ = server.write_all(&[0, 1, b'{']);
    });
    let start = Instant::now();
    assert!(transport.exchange(&request().unwrap()).await.is_err());
    assert!(start.elapsed() < Duration::from_secs(1));
    assert!(transport.exchange(&request().unwrap()).await.is_err());
    peer.join().unwrap();
}

#[tokio::test]
async fn cancelling_an_exchange_discards_its_late_reply_and_cannot_rearm_the_lane() {
    let (transport, mut server) = fixture(Duration::from_secs(2)).unwrap();
    let peer = std::thread::spawn(move || {
        read_request(&mut server).unwrap();
        std::thread::sleep(Duration::from_millis(120));
        let response = response().unwrap();
        let _ = server.write_all(&(response.len() as u32).to_be_bytes());
        let _ = server.write_all(&response);
    });
    assert!(
        tokio::time::timeout(
            Duration::from_millis(40),
            transport.exchange(&request().unwrap())
        )
        .await
        .is_err()
    );
    assert!(transport.exchange(&request().unwrap()).await.is_err());
    peer.join().unwrap();
}

#[tokio::test]
async fn malformed_or_mismatched_reply_never_leaves_a_reusable_stream() {
    for raw in [
        Vec::new(),
        vec![b'x'; COGNITIVE_CHECKPOINT_FRAME_LIMIT + 1],
        b"{\"schema_version\":1}".to_vec(),
        String::from_utf8(response().unwrap())
            .unwrap()
            .replace("00000001\"", "00000002\"")
            .into_bytes(),
    ] {
        let (transport, mut server) = fixture(Duration::from_secs(1)).unwrap();
        let peer = std::thread::spawn(move || {
            read_request(&mut server).unwrap();
            server.write_all(&(raw.len() as u32).to_be_bytes()).unwrap();
            let _ = server.write_all(&raw);
        });
        assert!(transport.exchange(&request().unwrap()).await.is_err());
        assert!(transport.exchange(&request().unwrap()).await.is_err());
        peer.join().unwrap();
    }
}

#[tokio::test]
async fn invalid_request_is_refused_before_io_without_consuming_the_channel() {
    let (transport, mut server) = fixture(Duration::from_secs(1)).unwrap();
    assert!(transport.exchange(b"{}").await.is_err());
    assert!(
        transport
            .exchange(&vec![0; COGNITIVE_CHECKPOINT_FRAME_LIMIT + 1])
            .await
            .is_err()
    );
    let peer = std::thread::spawn(move || {
        read_request(&mut server).unwrap();
        let response = response().unwrap();
        server
            .write_all(&(response.len() as u32).to_be_bytes())
            .unwrap();
        server.write_all(&response).unwrap();
    });
    assert_eq!(
        transport.exchange(&request().unwrap()).await.unwrap(),
        response().unwrap()
    );
    peer.join().unwrap();
}

#[tokio::test]
async fn bootstrap_rejects_wrong_lifetime_peer_and_non_pidfd_capabilities() {
    let uid = unsafe { libc::geteuid() };
    for mismatch in 0..4 {
        let (client, _server) = UnixStream::pair().unwrap();
        let mut peer = identity().unwrap();
        if mismatch == 0 {
            peer.process_start_ticks += 1;
        }
        if mismatch == 1 {
            peer.boot_id = "0".repeat(36);
        }
        let descriptor = if mismatch == 2 {
            File::open("/dev/null").unwrap().into()
        } else {
            pidfd()
        };
        assert!(
            AgentdUnixCognitiveCheckpointTransport::from_stream_for_uid(
                client,
                peer,
                descriptor,
                Duration::from_secs(1),
                Duration::from_secs(2),
                if mismatch == 3 { uid + 1 } else { uid },
            )
            .is_err()
        );
    }
}
