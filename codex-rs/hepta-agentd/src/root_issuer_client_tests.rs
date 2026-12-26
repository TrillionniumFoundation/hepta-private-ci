//! Socket/pidfd protocol fixtures; no deployed Root or signature qualification.
#[path = "paired_learning_consent_tests.rs"]
mod paired_learning_consent_tests;

use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::os::fd::FromRawFd;
use std::thread;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn body() -> AuthBusObjectiveBody {
    AuthBusObjectiveBody {
        spawn_generation: 1,
        run_id: "notes-original-run".into(),
        objective_revision: 1,
        source_envelope_json: "{\"text\":\"你好\"}".into(),
        runtime_body_digest: "11".repeat(32),
        preference_state_digest: "22".repeat(32),
        model_tuple_digest: "33".repeat(32),
        prompt_registry_digest: "44".repeat(32),
        artifact_set_digest: "55".repeat(32),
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
        signature_hex: "11".repeat(64),
        body,
    }
}

fn pidfd(pid: u32) -> OwnedFd {
    // SAFETY: a live fixture PID and zero flags return a newly owned pidfd.
    let descriptor = unsafe { libc::syscall(libc::SYS_pidfd_open, pid, 0) };
    assert!(descriptor >= 0);
    // SAFETY: the successful syscall transferred sole descriptor ownership.
    unsafe { OwnedFd::from_raw_fd(descriptor as i32) }
}

fn fixture(lifetime: Duration) -> TestResult<(AgentdUnixFinalUseGrantProvider, UnixStream)> {
    let (client, server) = UnixStream::pair()?;
    let provider = AgentdUnixFinalUseGrantProvider::protected_stream(
        client,
        std::process::id(),
        pidfd(std::process::id()),
        Duration::from_millis(500),
        lifetime,
        unsafe { libc::geteuid() },
    )?;
    Ok((provider, server))
}

fn read(stream: &mut UnixStream) -> TestResult<serde_json::Value> {
    let mut length = [0; 4];
    stream.read_exact(&mut length)?;
    let mut bytes = vec![0; u32::from_be_bytes(length) as usize];
    stream.read_exact(&mut bytes)?;
    Ok(serde_json::from_slice(&bytes)?)
}

fn send(stream: &mut UnixStream, reply: serde_json::Value) -> TestResult<()> {
    let bytes = serde_json::to_vec(&reply)?;
    stream.write_all(&(bytes.len() as u32).to_be_bytes())?;
    stream.write_all(&bytes)?;
    Ok(())
}

#[test]
fn root_issuer_preserves_typed_objective_then_original_final_use_on_one_lane() {
    let (provider, mut server) = fixture(Duration::from_secs(3)).unwrap();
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
        provider.request_grant(&binding),
        Err(AgentdFinalUseIssuerError::Denied)
    );
    server.join().unwrap();
}

#[test]
fn root_text_sign_then_lookup_keeps_original_generation_and_signature_identity() {
    let (provider, mut server) = fixture(Duration::from_secs(3)).unwrap();
    let original = crate::AuthBusTextIngress {
        issuer_id: "protocol-fixture-only".into(),
        key_epoch: 1,
        message_id: "protocol-fixture-only:text:1:2".into(),
        sequence: 2,
        expires_at_ms: 60_000,
        signature_hex: "11".repeat(64),
        body: crate::AuthBusTextBody {
            spawn_generation: 1,
            thread_id: "existing-thread".into(),
            text: "原身份".into(),
        },
    };
    let expected = original.clone();
    let thread = thread::spawn(move || {
        for mode in ["sign", "lookup"] {
            let request = read(&mut server).unwrap();
            assert_eq!(request["operation"], "runtime.authbus.text.v1");
            assert_eq!(request["request_id"], "original:1");
            assert_eq!(request["mode"], mode);
            send(
                &mut server,
                json!({"schema_version":1,"operation":"runtime.authbus.text.signed.v1","request_id":"original:1","ingress":original}),
            ).unwrap();
        }
    });
    assert_eq!(
        provider
            .text(
                "original:1",
                &expected.body,
                crate::TextIssuerOperation::Sign
            )
            .unwrap(),
        expected
    );
    let mut newer = expected.body.clone();
    newer.spawn_generation = 2;
    assert_eq!(
        provider
            .text("original:1", &newer, crate::TextIssuerOperation::Lookup)
            .unwrap(),
        expected
    );
    thread.join().unwrap();
}

#[test]
fn root_issuer_wrong_body_or_extra_field_permanently_closes_both_operations() {
    for extra in [false, true] {
        let (provider, mut server) = fixture(Duration::from_secs(3)).unwrap();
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
    let (provider, mut server) = fixture(Duration::from_millis(80)).unwrap();
    let server = thread::spawn(move || {
        read(&mut server).unwrap();
        thread::sleep(Duration::from_millis(150));
    });
    let before = Instant::now();
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::DeadlineElapsed)
    );
    assert!(before.elapsed() < Duration::from_millis(300));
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
        Duration::from_millis(100),
    )
    .unwrap();
    assert_eq!(
        provider.sign_objective(&body()),
        Err(AgentdFinalUseIssuerError::InvalidConfiguration)
    );
    drop(provider);
    assert_eq!(server.read(&mut [0; 1]).unwrap(), 0);
    if unsafe { libc::geteuid() } != 0 {
        let (client, _) = UnixStream::pair().unwrap();
        assert!(
            AgentdUnixFinalUseGrantProvider::from_root_stream(
                client,
                std::process::id(),
                pidfd(std::process::id()),
                Duration::from_millis(100),
                Duration::from_secs(1),
            )
            .is_err()
        );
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
    let held = pidfd(child.id());
    let mut ready = String::new();
    BufReader::new(child.stdout.take().unwrap())
        .read_line(&mut ready)
        .unwrap();
    assert_eq!(ready, "ready\n");
    let provider = AgentdUnixFinalUseGrantProvider::protected_stream(
        UnixStream::connect(&socket).unwrap(),
        child.id(),
        held,
        Duration::from_millis(500),
        Duration::from_secs(3),
        unsafe { libc::geteuid() },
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
