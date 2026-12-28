//! Socket/pidfd protocol fixtures; no deployed Root or signature qualification.
//! The private test fixture pins its real UID/process and bypasses only this
//! typed handle's Root-only constructor. Constructor refusal is tested below.
use super::*;
use codex_hepta_contracts::HostAuthorityPeerPolicy;
use codex_hepta_contracts::HostIssuerPeer;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::os::fd::FromRawFd;
use std::thread;

fn body() -> AuthBusObjectiveBody {
    AuthBusObjectiveBody {
        spawn_generation: 1,
        run_id: "notes-original-run".into(),
        objective_revision: 1,
        source_envelope_json: "{\"text\":\"你好\"}".into(),
        runtime_body_digest: "11".repeat(/*n*/ 32),
        preference_state_digest: "22".repeat(/*n*/ 32),
        model_tuple_digest: "33".repeat(/*n*/ 32),
        prompt_registry_digest: "44".repeat(/*n*/ 32),
        artifact_set_digest: "55".repeat(/*n*/ 32),
        authority_epoch: 1,
        frozen_credit_v1: None,
    }
}

fn signed(body: AuthBusObjectiveBody) -> AuthBusObjectiveIngress {
    AuthBusObjectiveIngress {
        issuer_id: "protocol-fixture-only".into(),
        key_epoch: 1,
        message_id: "fixture:objective:1:2".into(),
        sequence: 2,
        expires_at_ms: 60_000,
        signature_hex: "11".repeat(/*n*/ 64),
        body,
    }
}

type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

fn pidfd(pid: u32) -> io::Result<std::os::fd::OwnedFd> {
    // SAFETY: a live fixture PID and zero flags return a newly owned pidfd.
    let descriptor = unsafe { libc::syscall(libc::SYS_pidfd_open, pid, 0) };
    if descriptor < 0 {
        return Err(io::Error::last_os_error());
    }
    // SAFETY: the successful syscall transferred sole descriptor ownership.
    Ok(unsafe { std::os::fd::OwnedFd::from_raw_fd(descriptor as i32) })
}

fn protocol_fixture(
    stream: UnixStream,
    pid: u32,
    held: std::os::fd::OwnedFd,
    timeout: Duration,
    lifetime: Duration,
) -> FixtureResult<OriginalRootAuthBusClientV1> {
    // SAFETY: geteuid only reads the actual fixture process credential.
    let uid = unsafe { libc::geteuid() };
    let end = Instant::now() + lifetime;
    let channel = HostAuthorityPeerChannel::from_stream(
        stream.try_clone()?,
        HostAuthorityPeerPolicy {
            peer: HostIssuerPeer { uid, pid },
            timeout,
            lifetime,
            request_bound: MAX_RESPONSE_BYTES,
            response_bound: MAX_RESPONSE_BYTES,
        },
        held,
    )?;
    let mut provider = AgentdUnixFinalUseGrantProvider::from_stream(
        stream,
        AgentdFinalUseIssuerPeer { uid, pid },
        timeout,
    )?;
    provider.protected_root = Some(ProtectedRootIssuer {
        channel,
        end,
        original_uid: uid,
    });
    Ok(OriginalRootAuthBusClientV1 {
        provider: Arc::new(provider),
    })
}

fn fixture(lifetime: Duration) -> FixtureResult<(OriginalRootAuthBusClientV1, UnixStream)> {
    let (client, server) = UnixStream::pair()?;
    Ok((
        protocol_fixture(
            client,
            std::process::id(),
            pidfd(std::process::id())?,
            Duration::from_millis(/*millis*/ 500),
            lifetime,
        )?,
        server,
    ))
}

fn read(stream: &mut UnixStream) -> FixtureResult<serde_json::Value> {
    let mut length = [0; 4];
    stream.read_exact(&mut length)?;
    let mut bytes = vec![0; u32::from_be_bytes(length) as usize];
    stream.read_exact(&mut bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}

fn send(stream: &mut UnixStream, reply: serde_json::Value) -> FixtureResult<()> {
    let bytes = serde_json::to_vec(&reply)?;
    stream.write_all(&(bytes.len() as u32).to_be_bytes())?;
    stream.write_all(&bytes)?;
    Ok(())
}

#[test]
fn root_issuer_preserves_typed_objective_then_original_final_use_on_one_lane() {
    let (provider, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
    let expected = signed(body());
    let reply = expected.clone();
    let binding = FinalUseBinding {
        subject_id: "original-agent".into(),
        destination_id: "original-notes".into(),
        request_sha256: [1; 32],
        scope_sha256: [2; 32],
        payload_sha256: [3; 32],
    };
    let expected_binding = binding.clone();
    let server = thread::spawn(move || {
        assert_eq!(
            read(&mut server).unwrap(),
            json!({"schema_version":1,"operation":SIGN_OBJECTIVE,"body":body()})
        );
        send(
            &mut server,
            json!({"schema_version":1,"operation":SIGNED_OBJECTIVE,"ingress":reply}),
        )
        .unwrap();
        assert_eq!(
            read(&mut server).unwrap(),
            json!({"schema_version":1,"operation":OPERATION,"binding":expected_binding})
        );
        send(
            &mut server,
            json!({"schema_version":1,"revocations":{"authority_epoch":1,"revision":1,"revoked_grant_ids":[]},"grant":null,"denial_reason":"explicit denial"}),
        ).unwrap();
    });
    assert_eq!(provider.sign_objective(&body()).unwrap(), expected);
    assert_eq!(
        provider.provider.request_grant(&binding),
        Err(AgentdFinalUseIssuerError::Denied)
    );
    server.join().unwrap();
}

#[test]
fn root_issuer_wrong_body_or_extra_field_permanently_closes_both_operations() {
    for extra in [false, true] {
        let (provider, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
        let server = thread::spawn(move || {
            read(&mut server).unwrap();
            let mut ingress = signed(body());
            if !extra {
                ingress.body.source_envelope_json.push(' ');
            }
            let mut reply =
                json!({"schema_version":1,"operation":SIGNED_OBJECTIVE,"ingress":ingress});
            if extra {
                reply["new_permission"] = json!(true);
            }
            send(&mut server, reply).unwrap();
        });
        assert_eq!(
            provider.sign_objective(&body()),
            Err(AgentdFinalUseIssuerError::MalformedResponse)
        );
        assert_eq!(
            provider.sign_objective(&body()),
            Err(AgentdFinalUseIssuerError::ChannelClosed)
        );
        server.join().unwrap();
    }
}

#[test]
fn root_issuer_lifetime_is_absolute_and_lost_ack_never_reopens() {
    let (provider, mut server) = fixture(Duration::from_millis(/*millis*/ 80)).unwrap();
    let server = thread::spawn(move || {
        read(&mut server).unwrap();
        thread::sleep(Duration::from_millis(/*millis*/ 150));
    });
    let before = Instant::now();
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::DeadlineElapsed)
    );
    assert!(before.elapsed() < Duration::from_millis(/*millis*/ 300));
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::ChannelClosed)
    );
    server.join().unwrap();
}

#[test]
fn root_issuer_legacy_constructor_cannot_request_signing_or_bypass_uid_zero() {
    let (client, mut server) = UnixStream::pair().unwrap();
    let provider = AgentdUnixFinalUseGrantProvider::from_stream(
        client,
        AgentdFinalUseIssuerPeer {
            uid: unsafe { libc::geteuid() },
            pid: std::process::id(),
        },
        Duration::from_millis(/*millis*/ 100),
    )
    .unwrap();
    let provider = Arc::new(provider);
    assert!(matches!(
        OriginalRootAuthBusClientV1::from_original_root(Arc::clone(&provider)),
        Err(AgentdFinalUseIssuerError::InvalidConfiguration)
    ));
    drop(provider);
    assert_eq!(server.read(&mut [0; 1]).unwrap(), 0);
    let (protected, _server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
    let checked = OriginalRootAuthBusClientV1::from_original_root(Arc::clone(&protected.provider));
    // SAFETY: geteuid only reads the current process credential.
    if unsafe { libc::geteuid() } != 0 {
        assert!(matches!(
            checked,
            Err(AgentdFinalUseIssuerError::PeerDenied)
        ));
        let (client, _) = UnixStream::pair().unwrap();
        assert!(
            AgentdUnixFinalUseGrantProvider::from_root_stream(
                client,
                std::process::id(),
                pidfd(std::process::id()).unwrap(),
                Duration::from_millis(/*millis*/ 100),
                Duration::from_secs(/*secs*/ 1),
            )
            .is_err()
        );
    } else {
        let checked = checked.unwrap();
        assert!(Arc::ptr_eq(&checked.provider, &protected.provider));
    }
}

#[test]
fn root_issuer_dead_original_process_cannot_authorize_inherited_stream_reply() {
    use std::io::BufRead;
    use std::io::BufReader;
    use std::process::Command;
    use std::process::Stdio;
    let temporary = tempfile::tempdir().unwrap();
    let socket = temporary.path().join("issuer.sock");
    let reply = serde_json::to_string(
        &json!({"schema_version":1,"operation":SIGNED_OBJECTIVE,"ingress":signed(body())}),
    )
    .unwrap();
    let mut child = Command::new("python3")
        .arg("-c")
        .arg("import socket,sys,os,time,struct\ns=socket.socket(socket.AF_UNIX);s.bind(sys.argv[1]);s.listen(1);print('ready',flush=True)\nc,_=s.accept()\ndef take(n):\n b=b''\n while len(b)<n:b+=c.recv(n-len(b))\n return b\ntake(struct.unpack('>I',take(4))[0])\nif os.fork():os._exit(0)\ntime.sleep(.15);r=sys.argv[2].encode();c.sendall(struct.pack('>I',len(r))+r);os._exit(0)")
        .arg(&socket)
        .arg(reply)
        .stdout(Stdio::piped())
        .spawn()
        .unwrap();
    let held = pidfd(child.id()).unwrap();
    let mut ready = String::new();
    BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut ready)
        .unwrap();
    assert_eq!(ready, "ready\n");
    let provider = protocol_fixture(
        UnixStream::connect(&socket).unwrap(),
        child.id(),
        held,
        Duration::from_millis(/*millis*/ 500),
        Duration::from_secs(/*secs*/ 3),
    )
    .unwrap();
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::PeerDenied)
    );
    assert!(child.wait().unwrap().success());
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::ChannelClosed)
    );
}

fn human_ingress() -> AuthBusTextIngress {
    AuthBusTextIngress {
        issuer_id: "protocol-fixture-only".into(),
        key_epoch: 1,
        message_id: "original-human-message".into(),
        sequence: 2,
        expires_at_ms: 60_000,
        signature_hex: "11".repeat(/*n*/ 64),
        body: crate::AuthBusTextBody {
            spawn_generation: 1,
            thread_id: "existing-thread".into(),
            text: "original human text".into(),
        },
    }
}

fn human_owner() -> FixtureResult<TextOwnerReceipt> {
    Ok(TextOwnerReceipt {
        schema_version: 1,
        protocol: "hepta.ui-chat-owner.v1".into(),
        principal_id: "original-human".into(),
        session_id: "original-session".into(),
        permission_revision: 1,
        expires_at_ms: 60_000,
        route: crate::text_session::AgentdTextSessionConfig {
            control_socket: "/original/control.sock".into(),
            agent_id: "11111111-1111-4111-8111-111111111111".parse()?,
            spawn_generation: 1,
            thread_id: "existing-thread".into(),
            app_server_session_id: "existing-app-session".into(),
            codex_home: "/original/home".into(),
        },
        can_interrupt: true,
        can_resolve_approvals: false,
        intent_namespace: "original:human".into(),
        next_intent_sequence: 1,
    })
}

#[test]
fn typed_human_verification_binds_exact_original_message_and_owner() {
    let (client, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
    let ingress = human_ingress();
    let owner = human_owner().unwrap();
    let expected_ingress = ingress.clone();
    let expected_owner = owner.clone();
    let server = thread::spawn(move || {
        assert_eq!(
            read(&mut server).unwrap(),
            json!({
                "schema_version": 1,
                "operation": "runtime.authbus.human_text.verify.v1",
                "ingress": expected_ingress,
            }),
        );
        let encoded = serde_json::to_vec(&expected_ingress).unwrap();
        send(
            &mut server,
            json!({
                "schema_version": 1,
                "operation": "runtime.authbus.human_text.verified.v1",
                "ingress_sha256": Digest32::of_bytes(&encoded).to_string(),
                "owner": expected_owner,
            }),
        )
        .unwrap();
    });
    assert_eq!(client.verify_original_human_text(&ingress).unwrap(), owner);
    server.join().unwrap();
}

#[test]
fn typed_human_reply_mismatch_fences_the_same_grant_transport() {
    let original = human_ingress();
    let encoded = serde_json::to_vec(&original).unwrap();
    let good = json!({
        "schema_version": 1,
        "operation": "runtime.authbus.human_text.verified.v1",
        "ingress_sha256": Digest32::of_bytes(&encoded).to_string(),
        "owner": human_owner().unwrap(),
    });
    let mut wrong_message = good.clone();
    let mut other_message = original.clone();
    other_message.message_id.push('x');
    wrong_message["ingress_sha256"] =
        json!(Digest32::of_bytes(&serde_json::to_vec(&other_message).unwrap()).to_string());
    let mut wrong_thread = good.clone();
    wrong_thread["owner"]["route"]["thread_id"] = json!("other-thread");
    let mut wrong_generation = good.clone();
    wrong_generation["owner"]["route"]["spawn_generation"] = json!(2);
    let mut invalid_owner = good.clone();
    invalid_owner["owner"]["permission_revision"] = json!(0);
    let mut wrong_operation = good.clone();
    wrong_operation["operation"] = json!(SIGNED_OBJECTIVE);
    let mut unknown = good;
    unknown["extra"] = json!(true);
    for reply in [
        wrong_message,
        wrong_thread,
        wrong_generation,
        invalid_owner,
        wrong_operation,
        unknown,
    ] {
        let (client, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
        let server = thread::spawn(move || {
            read(&mut server).unwrap();
            send(&mut server, reply).unwrap();
            assert_eq!(server.read(&mut [0; 1]).unwrap(), 0);
        });
        assert_eq!(
            client.verify_original_human_text(&original),
            Err(AgentdFinalUseIssuerError::MalformedResponse),
        );
        let binding = FinalUseBinding {
            subject_id: "original-agent".into(),
            destination_id: "original-notes".into(),
            request_sha256: [1; 32],
            scope_sha256: [2; 32],
            payload_sha256: [3; 32],
        };
        assert_eq!(
            client.provider.request_grant(&binding),
            Err(AgentdFinalUseIssuerError::ChannelClosed),
        );
        server.join().unwrap();
    }
}

#[test]
fn typed_authbus_and_grants_share_busy_state_and_uncertain_close() {
    use std::sync::mpsc;
    let (client, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
    let provider = Arc::clone(&client.provider);
    let (entered_tx, entered_rx) = mpsc::channel();
    let (release_tx, release_rx) = mpsc::channel();
    let server = thread::spawn(move || {
        assert_eq!(
            read(&mut server).unwrap(),
            json!({"schema_version": 1, "operation": SIGN_OBJECTIVE, "body": body()}),
        );
        entered_tx.send(()).unwrap();
        release_rx
            .recv_timeout(Duration::from_secs(/*secs*/ 1))
            .unwrap();
        let mut reply = signed(body());
        reply.message_id.clear();
        send(
            &mut server,
            json!({
                "schema_version": 1,
                "operation": SIGNED_OBJECTIVE,
                "ingress": reply,
            }),
        )
        .unwrap();
        assert_eq!(server.read(&mut [0; 1]).unwrap(), 0);
    });
    let work = thread::spawn(move || client.sign_objective(&body()));
    entered_rx
        .recv_timeout(Duration::from_secs(/*secs*/ 1))
        .unwrap();
    let binding = FinalUseBinding {
        subject_id: "original-agent".into(),
        destination_id: "original-notes".into(),
        request_sha256: [1; 32],
        scope_sha256: [2; 32],
        payload_sha256: [3; 32],
    };
    let busy = provider.request_grant(&binding);
    release_tx.send(()).unwrap();
    assert_eq!(busy, Err(AgentdFinalUseIssuerError::Busy));
    assert_eq!(
        work.join().unwrap(),
        Err(AgentdFinalUseIssuerError::MalformedResponse)
    );
    assert_eq!(
        provider.request_grant(&binding),
        Err(AgentdFinalUseIssuerError::ChannelClosed)
    );
    server.join().unwrap();
}

#[test]
fn current_frozen_credit_and_human_fields_are_bounded_before_any_request() {
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditBatchV1;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditRow;
    use codex_hepta_agent_protocol::frozen_credit::FrozenCreditSplit;
    let (client, mut server) = fixture(Duration::from_secs(/*secs*/ 3)).unwrap();
    let mut oversized = body();
    oversized.frozen_credit_v1 = Some(FrozenCreditBatchV1 {
        cutoff_sequence: 1,
        global_training_count: 1,
        rows: vec![FrozenCreditRow {
            action_id: "x".repeat(MAX_RESPONSE_BYTES),
            source_receipt_digest: "11".repeat(/*n*/ 32),
            feedback_receipt_digest: "22".repeat(/*n*/ 32),
            action_sequence: 1,
            feedback_sequence: 1,
            split: FrozenCreditSplit::Training,
            signed_drive_q24: [0, 0],
            probability_q24: [0, 0],
            observed_group: 0,
        }],
    });
    assert_eq!(
        client.sign_objective(&oversized),
        Err(AgentdFinalUseIssuerError::InvalidGrant)
    );
    let mut oversized_human = human_ingress();
    oversized_human.message_id = "x".repeat(/*n*/ 193);
    assert_eq!(
        client.verify_original_human_text(&oversized_human),
        Err(AgentdFinalUseIssuerError::InvalidConfiguration),
    );
    let mut short_signature = human_ingress();
    short_signature.signature_hex.pop();
    assert_eq!(
        client.verify_original_human_text(&short_signature),
        Err(AgentdFinalUseIssuerError::InvalidConfiguration),
    );
    let mut original = oversized;
    original.frozen_credit_v1.as_mut().unwrap().rows[0].action_id = "original-action".into();
    let expected = signed(original.clone());
    let expected_body = original.clone();
    let reply = expected.clone();
    let server = thread::spawn(move || {
        // Rejected encodings wrote no frame and did not replace the original
        // stream. The first observed request is this complete current body.
        assert_eq!(
            read(&mut server).unwrap(),
            json!({"schema_version": 1, "operation": SIGN_OBJECTIVE, "body": expected_body}),
        );
        send(
            &mut server,
            json!({
                "schema_version": 1,
                "operation": SIGNED_OBJECTIVE,
                "ingress": reply,
            }),
        )
        .unwrap();
    });
    assert_eq!(client.sign_objective(&original).unwrap(), expected);
    server.join().unwrap();
}
