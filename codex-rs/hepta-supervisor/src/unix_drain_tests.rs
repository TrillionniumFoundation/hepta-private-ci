use std::io::BufRead;
use std::io::BufReader;
use std::io::Read;
use std::io::Write;
use std::net::Shutdown;
use std::os::unix::net::UnixDatagram;
use std::os::unix::net::UnixListener;
use std::os::unix::net::UnixStream;
use std::time::Instant;

use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdPayload;
use codex_hepta_agent_protocol::AgentdResponse;
use codex_hepta_agent_protocol::DrainSnapshot;
use codex_hepta_agent_protocol::HealthSnapshot;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;

use super::AgentHealthProbeIdentity;
use super::DrainIoError;
use super::HEALTH_PROBE_IO_TIMEOUT;
use super::MAX_CONTROL_FRAME_BYTES;
use super::control_io;
use super::drain_io_error;
use super::finish_control_request;
use super::interpret_agent_drain_response;
use super::parse_agent_drain_response;
use super::query_agent_drain_once;
use super::read_agent_drain_frame;
use crate::ProcessDriverError;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;

fn identity(temp: &tempfile::TempDir) -> TestResult<AgentHealthProbeIdentity> {
    Ok(AgentHealthProbeIdentity {
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
        spawn_generation: 7,
        process_id: std::process::id(),
        workspace: temp.path().to_path_buf(),
        home_root: temp.path().join("home"),
        run_root: temp.path().join("run"),
        control_socket: temp.path().join("drain.sock"),
    })
}

fn exchange(
    identity: &AgentHealthProbeIdentity,
    bytes: Vec<u8>,
) -> TestResult<Result<bool, ProcessDriverError>> {
    let listener = UnixListener::bind(&identity.control_socket)?;
    let server = std::thread::spawn(move || -> std::io::Result<()> {
        let (mut stream, _) = listener.accept()?;
        let mut request = String::new();
        BufReader::new(&mut stream).read_line(&mut request)?;
        stream.write_all(&bytes)
    });
    let observed =
        query_agent_drain_once(identity, /*reference*/ None, /*request_id*/ 17);
    let completion = server
        .join()
        .map_err(|_| std::io::Error::other("test server panic"))?;
    std::fs::remove_file(&identity.control_socket)?;
    completion?;
    Ok(observed)
}

fn acknowledgement(identity: &AgentHealthProbeIdentity) -> AgentdResponse {
    AgentdResponse {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 17,
        agent_id: identity.agent_id.clone(),
        spawn_generation: 7,
        current_generation: 9,
        payload: AgentdPayload::Drain(DrainSnapshot {
            admission_closed: true,
            running_turns: 0,
            drained: true,
            lifecycle: AgentLifecycle::Draining,
            fenced: false,
        }),
    }
}

fn frame(response: &AgentdResponse) -> TestResult<Vec<u8>> {
    let mut bytes = serde_json::to_vec(response)?;
    bytes.push(b'\n');
    Ok(bytes)
}

#[test]
fn missing_or_closed_socket_never_becomes_a_drain_acknowledgement() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    assert!(!query_agent_drain_once(
        &identity, /*reference*/ None, /*request_id*/ 17
    )?);
    assert!(!exchange(&identity, Vec::new())??);
    assert!(!query_agent_drain_once(
        &identity, /*reference*/ None, /*request_id*/ 18
    )?);
    Ok(())
}

#[test]
fn malformed_or_wrong_generation_drain_frames_still_reject() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    assert!(parse_agent_drain_response(&identity, /*request_id*/ 17, b"not-json\n").is_err());
    assert!(parse_agent_drain_response(&identity, /*request_id*/ 17, b"{}").is_err());
    let mut response = acknowledgement(&identity);
    response.current_generation = 8;
    assert!(parse_agent_drain_response(&identity, /*request_id*/ 17, &frame(&response)?).is_err());
    response.current_generation = 9;
    response.request_id = 16;
    assert!(parse_agent_drain_response(&identity, /*request_id*/ 17, &frame(&response)?).is_err());
    response.request_id = 17;
    response.payload = AgentdPayload::Health(HealthSnapshot {
        promotion_ready: true,
        ready: false,
        fenced: false,
        lifecycle: AgentLifecycle::Draining,
        process_id: identity.process_id,
        workspace: identity.workspace.clone(),
        home_root: identity.home_root.clone(),
        run_root: identity.run_root.clone(),
    });
    assert!(matches!(
        exchange(&identity, frame(&response)?)?,
        Err(error)
            if error.to_string()
                == "Agentd drain request did not return a drain acknowledgement"
    ));
    Ok(())
}

#[test]
fn only_exact_closed_admission_with_no_running_turns_is_drained() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let response = acknowledgement(&identity);
    assert!(exchange(&identity, frame(&response)?)??);
    let mut busy = response.clone();
    if let AgentdPayload::Drain(snapshot) = &mut busy.payload {
        snapshot.running_turns = 1;
    }
    assert!(!exchange(&identity, frame(&busy)?)??);
    let mut fenced = response;
    if let AgentdPayload::Drain(snapshot) = &mut fenced.payload {
        snapshot.fenced = true;
    }
    assert!(exchange(&identity, frame(&fenced)?)?.is_err());
    Ok(())
}

#[test]
fn disconnected_peer_never_becomes_a_drain_acknowledgement() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let (stream, peer) = UnixStream::pair()?;
    stream.set_read_timeout(Some(super::HEALTH_PROBE_IO_TIMEOUT))?;
    drop(peer);
    let shutdown = stream.shutdown(Shutdown::Write);
    #[cfg(target_os = "macos")]
    assert_eq!(
        shutdown
            .as_ref()
            .err()
            .map(|error| (error.kind(), error.raw_os_error())),
        Some((std::io::ErrorKind::NotConnected, Some(libc::ENOTCONN)))
    );
    finish_control_request(shutdown)?;
    let mut reader = BufReader::new(stream).take(MAX_CONTROL_FRAME_BYTES + 1);
    let mut response_bytes = Vec::new();
    let count = reader.read_until(b'\n', &mut response_bytes)?;
    assert_eq!(count, 0);
    let observed = parse_agent_drain_response(&identity, /*request_id*/ 17, &response_bytes);
    assert!(
        matches!(observed, Ok(false)),
        "a disconnected peer cannot acknowledge drain: {observed:?}"
    );

    #[cfg(target_os = "linux")]
    {
        // Linux permits shutdown after this peer closes. Obtain a real ENOTCONN
        // from getpeername on an unconnected socket to exercise the same shutdown
        // continuation; this does not reproduce the macOS shutdown race.
        let socket = UnixDatagram::unbound()?;
        let error = socket
            .peer_addr()
            .expect_err("an unconnected datagram must not have a peer");
        assert_eq!(error.kind(), std::io::ErrorKind::NotConnected);
        assert_eq!(error.raw_os_error(), Some(libc::ENOTCONN));
        finish_control_request(Err(error))?;
        let observed = parse_agent_drain_response(&identity, /*request_id*/ 18, &[]);
        assert!(
            matches!(observed, Ok(false)),
            "a disconnected transport cannot acknowledge drain: {observed:?}"
        );
    }
    Ok(())
}

#[test]
fn wrong_socket_protocol_remains_a_driver_fault() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let _wrong_protocol = UnixDatagram::bind(&identity.control_socket)?;
    let error = UnixStream::connect(&identity.control_socket)
        .expect_err("a stream must not connect to a datagram control socket");
    assert_eq!(error.raw_os_error(), Some(libc::EPROTOTYPE));
    let fault = query_agent_drain_once(&identity, /*reference*/ None, /*request_id*/ 17)
        .expect_err("a wrong socket protocol must remain a driver fault");
    assert_eq!(fault.to_string(), format!("Agentd drain connect: {error}"));
    Ok(())
}

// Consume a complete response after its peer closes, using the production
// reader with the same bounded frame and absolute deadline behavior.
#[test]
fn completed_reply_survives_peer_close_before_response_read() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let expected = frame(&acknowledgement(&identity))?;
    let (mut client, mut peer) = UnixStream::pair()?;
    client.set_nonblocking(/*nonblocking*/ true)?;
    peer.write_all(&expected)?;
    drop(peer);
    let observed = control_io::read_response(
        &mut client,
        usize::try_from(MAX_CONTROL_FRAME_BYTES + 1)?,
        Instant::now() + HEALTH_PROBE_IO_TIMEOUT,
    )?;
    assert_eq!(observed, expected);
    assert!(parse_agent_drain_response(
        &identity, /*request_id*/ 17, &observed
    )?);
    Ok(())
}

#[test]
fn transport_context_retains_error_kind_and_original_errno() -> TestResult {
    // Synthetic I/O values only; no denied operation or permission probe.
    for code in [libc::EACCES, libc::ENOTCONN, libc::ECONNRESET] {
        let original = std::io::Error::from_raw_os_error(code);
        let original_kind = original.kind();
        let original_text = original.to_string();
        let error = drain_io_error("read_response", original);
        assert_eq!(error.kind(), original_kind);
        assert_eq!(
            error.to_string(),
            format!("Agentd drain read_response: {original_text}")
        );
        let source = error
            .get_ref()
            .and_then(|value| value.downcast_ref::<DrainIoError>())
            .ok_or_else(|| std::io::Error::other("missing original drain error"))?;
        assert_eq!(source.source.raw_os_error(), Some(code));
    }
    Ok(())
}

// A full AF_UNIX listen queue blocks the old blocking connect before either
// socket I/O timeout is installed. Closing our own listener also releases the
// old implementation after the watchdog, so a red run leaves no worker behind.
#[cfg(target_os = "linux")]
#[test]
fn full_unix_listen_queue_cannot_hold_drain_or_health_polling() -> TestResult {
    use rustix::io::Errno;
    use rustix::net::AddressFamily;
    use rustix::net::SocketAddrUnix;
    use rustix::net::SocketFlags;
    use rustix::net::SocketType;

    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let listener = UnixListener::bind(&identity.control_socket)?;
    rustix::net::listen(&listener, /*backlog*/ 0)?;
    let address = SocketAddrUnix::new(&identity.control_socket)?;
    let mut queued = Vec::new();
    let mut full = false;
    for _ in 0..16 {
        let socket = rustix::net::socket_with(
            AddressFamily::UNIX,
            SocketType::STREAM,
            SocketFlags::CLOEXEC | SocketFlags::NONBLOCK,
            /*protocol*/ None,
        )?;
        match rustix::net::connect(&socket, &address) {
            Ok(()) => queued.push(socket),
            Err(Errno::AGAIN) => {
                full = true;
                break;
            }
            Err(error) => return Err(error.into()),
        }
    }
    assert!(full, "the private Unix listen queue was not full");
    let matrix_identity = super::MatrixHealthProbeIdentity {
        agent_id: identity.agent_id.clone(),
        agent_generation: 7,
        binding_revision: 11,
        binding_digest: codex_hepta_contracts::Sha256Digest::for_bytes(b"bounded-control"),
        release_id: "matrixd-bounded-control".to_string(),
        process_incarnation: "matrixd-bounded-incarnation".to_string(),
        plane_epoch: 13,
        process_id: std::process::id(),
        control_socket: identity.control_socket.clone(),
    };
    let (send, receive) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || {
        let drain =
            query_agent_drain_once(&identity, /*reference*/ None, /*request_id*/ 17);
        let health = super::query_agent_health_once(&identity, /*request_id*/ 18);
        let matrix = super::query_matrix_health_once(&matrix_identity, /*request_id*/ 19);
        let _ = send.send((drain, health, matrix));
    });
    let observed = receive.recv_timeout(std::time::Duration::from_secs(2));
    drop(listener);
    drop(queued);
    worker
        .join()
        .map_err(|_| std::io::Error::other("backlog probe panic"))?;
    let (drain, health, matrix) = observed?;
    assert!(!drain?);
    assert!(
        health.is_err(),
        "unavailable health cannot become readiness"
    );
    assert!(
        matrix.is_err(),
        "unavailable Matrix health cannot become readiness"
    );
    Ok(())
}

#[test]
fn partial_drain_frame_does_not_refresh_the_exchange_deadline() -> TestResult {
    use std::io::ErrorKind;
    use std::sync::mpsc::RecvTimeoutError;
    use std::time::Duration;
    use std::time::Instant;

    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let bytes = frame(&acknowledgement(&identity))?;
    let listener = UnixListener::bind(&identity.control_socket)?;
    listener.set_nonblocking(/*nonblocking*/ true)?;
    let (stop, cancelled) = std::sync::mpsc::channel();
    let server = std::thread::spawn(move || -> std::io::Result<usize> {
        let accept_deadline = Instant::now() + Duration::from_secs(2);
        let mut stream = loop {
            match listener.accept() {
                Ok((stream, _)) => break stream,
                Err(error) if error.kind() == ErrorKind::WouldBlock => {
                    if Instant::now() >= accept_deadline {
                        return Err(std::io::Error::new(
                            ErrorKind::TimedOut,
                            "test accept deadline",
                        ));
                    }
                    match cancelled.recv_timeout(Duration::from_millis(10)) {
                        Ok(()) | Err(RecvTimeoutError::Disconnected) => return Ok(0),
                        Err(RecvTimeoutError::Timeout) => {}
                    }
                }
                Err(error) => return Err(error),
            }
        };
        stream.set_read_timeout(Some(Duration::from_secs(2)))?;
        stream.set_write_timeout(Some(super::HEALTH_PROBE_IO_TIMEOUT))?;
        let mut request = String::new();
        BufReader::new(&mut stream).read_line(&mut request)?;
        let mut written = 0;
        for (index, chunk) in bytes.chunks(bytes.len().div_ceil(4)).enumerate() {
            if index > 0 {
                match cancelled.recv_timeout(Duration::from_millis(75)) {
                    Ok(()) | Err(RecvTimeoutError::Disconnected) => break,
                    Err(RecvTimeoutError::Timeout) => {}
                }
            }
            match stream.write_all(chunk) {
                Ok(()) => written += 1,
                Err(error)
                    if matches!(
                        error.kind(),
                        ErrorKind::BrokenPipe | ErrorKind::ConnectionReset
                    ) =>
                {
                    break;
                }
                Err(error) => return Err(error),
            }
        }
        Ok(written)
    });
    let observed =
        query_agent_drain_once(&identity, /*reference*/ None, /*request_id*/ 17);
    let _ = stop.send(());
    let written = server
        .join()
        .map_err(|_| std::io::Error::other("partial reply server panic"))??;
    assert!(
        written >= 2,
        "the fixture did not deliver a progressing partial frame"
    );
    assert!(
        !observed?,
        "partial progress must not renew the original 200 ms budget"
    );
    Ok(())
}

#[test]
fn missing_drain_socket_retains_connect_context_without_acknowledging() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    let error = read_agent_drain_frame(&identity, /*reference*/ None, b"drain\n")
        .expect_err("missing control socket must reject the exchange");
    assert_eq!(error.kind(), std::io::ErrorKind::NotFound);
    let source = error
        .get_ref()
        .and_then(|value| value.downcast_ref::<DrainIoError>())
        .ok_or_else(|| std::io::Error::other("missing original drain error"))?;
    assert_eq!(
        (source.stage, source.source.raw_os_error()),
        ("connect", Some(libc::ENOENT))
    );
    assert!(!query_agent_drain_once(
        &identity, /*reference*/ None, /*request_id*/ 17
    )?);
    Ok(())
}

#[test]
fn disconnected_drain_transport_does_not_abort_polling_or_acknowledge_drain() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    assert!(!interpret_agent_drain_response(
        &identity,
        /*request_id*/ 17,
        Err(std::io::Error::from_raw_os_error(libc::ENOTCONN)),
    )?);
    let response = acknowledgement(&identity);
    assert!(interpret_agent_drain_response(
        &identity,
        /*request_id*/ 17,
        Ok(frame(&response)?),
    )?);
    Ok(())
}

#[test]
fn drain_permission_failure_still_propagates() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    assert!(
        interpret_agent_drain_response(
            &identity,
            /*request_id*/ 17,
            Err(std::io::ErrorKind::PermissionDenied.into()),
        )
        .is_err()
    );
    Ok(())
}

#[test]
fn source_malformed_or_wrong_generation_frames_reject_through_transport() -> TestResult {
    let temp = tempfile::tempdir()?;
    let identity = identity(&temp)?;
    assert!(exchange(&identity, b"not-json\n".to_vec())?.is_err());
    assert!(exchange(&identity, b"{}".to_vec())?.is_err());
    let mut response = acknowledgement(&identity);
    response.current_generation = 8;
    assert!(exchange(&identity, frame(&response)?)?.is_err());
    response.current_generation = 9;
    response.request_id = 16;
    assert!(exchange(&identity, frame(&response)?)?.is_err());
    Ok(())
}
