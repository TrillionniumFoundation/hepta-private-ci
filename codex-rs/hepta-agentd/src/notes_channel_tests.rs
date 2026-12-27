use super::*;
use pretty_assertions::assert_eq;
use std::error::Error;
use std::os::unix::net::UnixListener;

type TestResult = Result<(), Box<dyn Error>>;

#[test]
fn independent_recovery_survives_effect_loss_and_filters_late_datagrams() -> TestResult {
    let (owner, mut app) = UnixStream::pair()?;
    let (recovery, recovery_app) = UnixDatagram::pair()?;
    let channel = AgentdNotesChannel::from_private_channels(owner, recovery)?;
    let query = serde_json::json!({"schema_version":1,"action":"observe",
        "target":{"session_instance":"11111111111111111111111111111111","task_id":1,"incarnation":"22222222222222222222222222222222"},
        "operation_id":"exact-operation","payload_sha256":"a".repeat(64)});
    let raw = serde_json::to_vec(&query)?;
    let mut reply = query;
    reply
        .as_object_mut()
        .ok_or("reply object")?
        .remove("action");
    reply["result"] = serde_json::json!({"status":"unknown","current_revision":1});
    let expected = serde_json::to_vec(&reply)?;
    let response = expected.clone();
    let peer = std::thread::spawn(move || -> io::Result<()> {
        let mut effect = [0_u8; 10];
        app.read_exact(&mut effect)?;
        drop(app); // application model survives the effect stream loss
        recovery_app.set_read_timeout(Some(Duration::from_secs(5)))?;
        let mut bytes = [0_u8; 8192];
        recovery_app.recv(&mut bytes)?;
        let mut stale: serde_json::Value = serde_json::from_slice(&response)?;
        stale["operation_id"] = serde_json::json!("unrelated-operation");
        recovery_app.send(&serde_json::to_vec(&stale)?)?;
        recovery_app.send(&response)?;
        Ok(())
    });
    assert!(channel.exchange(b"effect").is_err());
    assert!(channel.exchange(b"effect").is_err());
    assert_eq!(channel.recovery_exchange(&raw)?, expected);
    peer.join().expect("recovery peer")?;
    Ok(())
}

#[test]
fn lost_retirement_ack_can_retry_the_exact_datagram_and_cannot_send_effects() -> TestResult {
    let (owner, _app) = UnixStream::pair()?;
    let (recovery, recovery_app) = UnixDatagram::pair()?;
    let channel = AgentdNotesChannel::from_private_channels(owner, recovery)?;
    assert!(
        channel
            .recovery_exchange(br#"{"action":"replace_note"}"#)
            .is_err()
    );
    recovery_app.set_nonblocking(true)?;
    assert_eq!(
        recovery_app
            .recv(&mut [0_u8; 1])
            .expect_err("no effect sent")
            .kind(),
        io::ErrorKind::WouldBlock
    );
    recovery_app.set_nonblocking(false)?;
    let request = serde_json::to_vec(
        &serde_json::json!({"schema_version":1,"action":"acknowledge_terminal",
        "target":{"session_instance":"11111111111111111111111111111111","task_id":1,"incarnation":"22222222222222222222222222222222"},
        "operation_id":"exact-operation","payload_sha256":"a".repeat(64),"receipt_sha256":"b".repeat(64)}),
    )?;
    let expected = request.clone();
    let peer = std::thread::spawn(move || -> io::Result<()> {
        recovery_app.set_read_timeout(Some(Duration::from_secs(5)))?;
        let mut bytes = [0_u8; 8192];
        for attempt in 0..2 {
            let length = recovery_app.recv(&mut bytes)?;
            assert_eq!(&bytes[..length], expected);
            if attempt == 0 {
                continue;
            }
            let mut response: serde_json::Value = serde_json::from_slice(&bytes[..length])?;
            response.as_object_mut().expect("object").remove("action");
            response["status"] = serde_json::json!("already_released");
            recovery_app.send(&serde_json::to_vec(&response)?)?;
        }
        Ok(())
    });
    assert!(channel.recovery_exchange(&request).is_err());
    let response: serde_json::Value =
        serde_json::from_slice(&channel.recovery_exchange(&request)?)?;
    assert_eq!(response["status"], "already_released");
    peer.join().expect("retirement peer")?;
    Ok(())
}

#[test]
fn inherited_socketpair_preserves_exact_frame_bytes() -> TestResult {
    let (owner, mut application) = UnixStream::pair()?;
    let channel = AgentdNotesChannel::from_private_channel(owner)?;
    let peer = std::thread::spawn(move || -> io::Result<(Vec<u8>, UnixStream)> {
        let mut prefix = [0; 4];
        application.read_exact(&mut prefix)?;
        let mut request = vec![0; u32::from_be_bytes(prefix) as usize];
        application.read_exact(&mut request)?;
        application.write_all(&3_u32.to_be_bytes())?;
        application.write_all(b"ack")?;
        // Hold the live application until the complete response has been read.
        // Darwin can reject a new SO_RCVTIMEO after the peer has closed.
        Ok((request, application))
    });
    assert_eq!(channel.exchange(b" exact\nbytes ")?, b"ack");
    let (request, _application) = peer.join().expect("application thread")?;
    assert_eq!(request, b" exact\nbytes ");
    Ok(())
}

#[test]
fn named_socket_is_not_a_bootstrap_channel() -> TestResult {
    let directory = tempfile::tempdir()?;
    let path = directory.path().join("not-private.sock");
    let listener = UnixListener::bind(&path)?;
    let client = UnixStream::connect(&path)?;
    let (server, _) = listener.accept()?;
    assert!(AgentdNotesChannel::from_private_channel(client).is_err());
    assert!(AgentdNotesChannel::from_private_channel(server).is_err());
    Ok(())
}

#[test]
fn lost_reply_permanently_disables_further_effect_entry() -> TestResult {
    let (owner, mut application) = UnixStream::pair()?;
    let channel = AgentdNotesChannel::from_private_channel(owner)?;
    let peer = std::thread::spawn(move || -> io::Result<Vec<u8>> {
        let mut request = [0; 10];
        application.read_exact(&mut request)?;
        Ok(request.to_vec())
    });
    assert!(channel.exchange(b"effect").is_err());
    assert!(channel.exchange(b"effect").is_err());
    assert_eq!(
        peer.join().expect("application thread")?,
        [0, 0, 0, 6, b'e', b'f', b'f', b'e', b'c', b't']
    );
    assert!(channel.disabled.load(Ordering::Acquire));
    Ok(())
}

#[test]
fn malformed_reply_prefix_closes_stream_without_accepting_a_later_reply() -> TestResult {
    let (owner, mut application) = UnixStream::pair()?;
    let channel = AgentdNotesChannel::from_private_channel(owner)?;
    let peer = std::thread::spawn(move || -> io::Result<()> {
        let mut request = [0; 5];
        application.read_exact(&mut request)?;
        application.write_all(&2049_u32.to_be_bytes())?;
        let mut byte = [0; 1];
        assert_eq!(application.read(&mut byte)?, 0);
        Ok(())
    });
    assert!(channel.exchange(b"x").is_err());
    assert!(channel.exchange(b"x").is_err());
    peer.join().expect("application thread")?;
    Ok(())
}

#[test]
fn invalid_bound_does_not_write_and_explicit_invalidation_is_permanent() -> TestResult {
    let (owner, mut application) = UnixStream::pair()?;
    let channel = AgentdNotesChannel::from_private_channel(owner)?;
    assert!(channel.exchange(&[]).is_err());
    assert!(
        channel
            .exchange(&vec![0; NOTES_REQUEST_MAX_BYTES + 1])
            .is_err()
    );
    channel.invalidate();
    assert!(channel.exchange(b"effect").is_err());
    let mut byte = [0; 1];
    assert_eq!(application.read(&mut byte)?, 0);
    Ok(())
}

#[test]
fn recovery_handle_keeps_only_the_datagram_after_effect_owner_is_dropped() -> TestResult {
    let (owner, mut application) = UnixStream::pair()?;
    let (recovery, recovery_app) = UnixDatagram::pair()?;
    let channel = AgentdNotesChannel::from_private_channels(owner, recovery)?;
    let handle = channel.recovery_handle()?;
    application.set_read_timeout(Some(Duration::from_secs(1)))?;
    drop(channel);
    assert_eq!(application.read(&mut [0_u8; 1])?, 0);
    let request = serde_json::to_vec(&serde_json::json!({
        "schema_version": 1, "action": "read_previous_receipt",
        "target": {"session_instance": "1".repeat(32), "task_id": 1,
                   "incarnation": "2".repeat(32)},
        "request_id": "3".repeat(32)
    }))?;
    let expected = request.clone();
    let peer = std::thread::spawn(move || -> io::Result<()> {
        recovery_app.set_read_timeout(Some(Duration::from_secs(5)))?;
        let mut bytes = [0_u8; NOTES_REQUEST_MAX_BYTES];
        let length = recovery_app.recv(&mut bytes)?;
        assert_eq!(&bytes[..length], expected);
        let mut response: serde_json::Value = serde_json::from_slice(&bytes[..length])?;
        response["action"] = serde_json::json!("previous_receipt");
        response["pending_receipt"] = serde_json::Value::Null;
        recovery_app.send(&serde_json::to_vec(&response)?)?;
        Ok(())
    });
    let response: serde_json::Value = serde_json::from_slice(&handle.exchange(&request)?)?;
    assert_eq!(response["action"], "previous_receipt");
    assert!(response["pending_receipt"].is_null());
    peer.join().expect("recovery-only peer")?;
    Ok(())
}

#[test]
fn read_only_recovery_correlates_exact_target_nonce_and_response_action() -> TestResult {
    for (action, response_action) in [
        ("read_document_state", "document_state"),
        ("read_previous_receipt", "previous_receipt"),
    ] {
        let (endpoint, peer_endpoint) = UnixDatagram::pair()?;
        let channel = AgentdNotesRecoveryChannel::from_private_channel(endpoint)?;
        let request = serde_json::to_vec(&serde_json::json!({
            "schema_version": 1, "action": action,
            "target": {"session_instance": "1".repeat(32), "task_id": 1,
                       "incarnation": "2".repeat(32)},
            "request_id": "3".repeat(32)
        }))?;
        let expected = request.clone();
        let peer = std::thread::spawn(move || -> io::Result<Vec<u8>> {
            peer_endpoint.set_read_timeout(Some(Duration::from_secs(5)))?;
            let mut bytes = [0_u8; NOTES_REQUEST_MAX_BYTES];
            let length = peer_endpoint.recv(&mut bytes)?;
            assert_eq!(&bytes[..length], expected);
            let mut response: serde_json::Value = serde_json::from_slice(&bytes[..length])?;
            response["action"] = serde_json::json!(response_action);
            let exact = serde_json::to_vec(&response)?;
            for mismatch in 0..4 {
                let mut stale = response.clone();
                match mismatch {
                    0 => stale["schema_version"] = serde_json::json!(2),
                    1 => stale["target"]["task_id"] = serde_json::json!(2),
                    2 => stale["request_id"] = serde_json::json!("4".repeat(32)),
                    3 => stale["action"] = serde_json::json!("unrelated"),
                    _ => unreachable!(),
                }
                peer_endpoint.send(&serde_json::to_vec(&stale)?)?;
            }
            peer_endpoint.send(&exact)?;
            Ok(exact)
        });
        let response = channel.exchange(&request)?;
        assert_eq!(response, peer.join().expect("correlation peer")?);
    }
    Ok(())
}

#[test]
fn recovery_only_descriptor_rejects_effects_before_any_datagram_is_sent() -> TestResult {
    let (endpoint, peer) = UnixDatagram::pair()?;
    let channel = AgentdNotesRecoveryChannel::from_private_channel(endpoint)?;
    for action in ["replace_note", "fence_note_operation", "unknown"] {
        let request = serde_json::to_vec(&serde_json::json!({"action": action}))?;
        assert_eq!(
            channel
                .exchange(&request)
                .expect_err("effect must be rejected"),
            "Notes recovery cannot carry effects"
        );
    }
    peer.set_nonblocking(true)?;
    assert_eq!(
        peer.recv(&mut [0_u8; 1]).expect_err("no datagram").kind(),
        io::ErrorKind::WouldBlock
    );
    Ok(())
}

#[test]
fn closed_peer_buffered_frame_remains_readable() -> TestResult {
    let (mut owner, mut application) = UnixStream::pair()?;
    application.write_all(&3_u32.to_be_bytes())?;
    application.write_all(b"ack")?;
    drop(application);

    let deadline = Instant::now() + Duration::from_secs(2);
    let mut prefix = [0; 4];
    read_before(&mut owner, &mut prefix, deadline)?;
    assert_eq!(u32::from_be_bytes(prefix), 3);
    let mut response = [0; 3];
    read_before(&mut owner, &mut response, deadline)?;
    assert_eq!(&response, b"ack");
    Ok(())
}

#[test]
fn closed_peer_partial_frame_still_returns_unexpected_eof() -> TestResult {
    let (mut owner, mut application) = UnixStream::pair()?;
    application.write_all(&3_u32.to_be_bytes())?;
    application.write_all(b"ac")?;
    drop(application);

    let deadline = Instant::now() + Duration::from_secs(2);
    let mut prefix = [0; 4];
    read_before(&mut owner, &mut prefix, deadline)?;
    assert_eq!(u32::from_be_bytes(prefix), 3);
    let mut response = [0; 3];
    assert_eq!(
        read_before(&mut owner, &mut response, deadline)
            .expect_err("a partial response cannot be accepted")
            .kind(),
        io::ErrorKind::UnexpectedEof
    );
    Ok(())
}

#[test]
fn detached_recovery_handles_correlate_reads_without_retaining_effect_authority() -> TestResult {
    let (effect, mut application_effect) = UnixStream::pair()?;
    let (recovery, application) = UnixDatagram::pair()?;
    let channel = AgentdNotesChannel::from_private_channels(effect, recovery)?;
    let recovery_only = channel.recovery_handle()?;
    // Darwin may reject SO_RCVTIMEO after the peer closes. Set the same bound
    // while both peers are live, then require EOF after dropping the effect owner.
    application_effect.set_read_timeout(Some(Duration::from_secs(/*secs*/ 1)))?;
    drop(channel);
    assert_eq!(
        application_effect.read(&mut [0_u8; 1])?,
        0,
        "a detached recovery handle cannot retain the effect stream"
    );

    assert!(
        recovery_only
            .exchange(br#"{"schema_version":1,"action":"fence_note_operation"}"#)
            .is_err()
    );
    application.set_nonblocking(/*nonblocking*/ true)?;
    assert_eq!(
        application
            .recv(&mut [0_u8; 1])
            .expect_err("a fence effect must not be sent on recovery")
            .kind(),
        io::ErrorKind::WouldBlock
    );
    application.set_nonblocking(/*nonblocking*/ false)?;

    let target = serde_json::json!({
        "session_instance": "1".repeat(/*n*/ 32),
        "task_id": 1,
        "incarnation": "2".repeat(/*n*/ 32),
    });
    let cases = [
        (
            serde_json::json!({"schema_version":1,"action":"observe_fence",
                "target":target,"operation_id":"exact-fence","payload_sha256":"a".repeat(/*n*/ 64)}),
            serde_json::json!({"schema_version":1,"target":target,
                "operation_id":"exact-fence","payload_sha256":"a".repeat(/*n*/ 64),
                "result":{"status":"unknown","current_revision":1}}),
        ),
        (
            serde_json::json!({"schema_version":1,"action":"read_document_state",
                "target":target,"request_id":"3".repeat(/*n*/ 32)}),
            serde_json::json!({"schema_version":1,"action":"document_state",
                "target":target,"request_id":"3".repeat(/*n*/ 32),"revision":1,
                "text_sha256":"b".repeat(/*n*/ 64),"receipt_pending":false}),
        ),
        (
            serde_json::json!({"schema_version":1,"action":"read_previous_receipt",
                "target":target,"request_id":"4".repeat(/*n*/ 32)}),
            serde_json::json!({"schema_version":1,"action":"previous_receipt",
                "target":target,"request_id":"4".repeat(/*n*/ 32),"pending_receipt":null}),
        ),
    ];
    let peer_cases = cases.clone();
    let peer = std::thread::spawn(move || -> io::Result<()> {
        application.set_read_timeout(Some(Duration::from_secs(/*secs*/ 5)))?;
        for (expected, response) in peer_cases {
            let mut bytes = [0_u8; NOTES_REQUEST_MAX_BYTES];
            let size = application.recv(&mut bytes)?;
            assert_eq!(
                serde_json::from_slice::<serde_json::Value>(&bytes[..size])?,
                expected
            );
            let mut unrelated = response.clone();
            if expected["action"] == "observe_fence" {
                unrelated["payload_sha256"] = serde_json::json!("c".repeat(/*n*/ 64));
            } else {
                unrelated["request_id"] = serde_json::json!("5".repeat(/*n*/ 32));
            }
            application.send(&serde_json::to_vec(&unrelated)?)?;
            application.send(&serde_json::to_vec(&response)?)?;
        }
        Ok(())
    });
    for (request, expected) in cases {
        let raw = recovery_only.exchange(&serde_json::to_vec(&request)?)?;
        assert_eq!(serde_json::from_slice::<serde_json::Value>(&raw)?, expected);
    }
    peer.join().expect("exact recovery reply peer")?;
    Ok(())
}
