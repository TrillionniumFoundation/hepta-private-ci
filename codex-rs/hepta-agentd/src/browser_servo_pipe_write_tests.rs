use std::os::fd::AsRawFd;
use std::path::PathBuf;

use rustix::fs::OFlags;
use rustix::fs::fcntl_getfl;

use super::super::super::BrowserServoTransport;
use super::super::super::MAX_FRAME_BYTES;
use super::*;

const WRITE_WAIT: Duration = Duration::from_millis(50);
const PAUSED_READER: &str = "printf '\\000\\000\\000\\002{}'; while [ ! -f \"$RELEASE_FILE\" ]; do :; done; /bin/cat > \"$CAPTURE_FILE\"; printf '\\000\\000\\000\\002{}'";

struct PausedPipe {
    registry: TestRegistry,
    transport: Option<ChildBrowserTransport>,
    state: State,
    release: PathBuf,
    capture: PathBuf,
    _directory: tempfile::TempDir,
}

impl PausedPipe {
    fn new(script: &str) -> Self {
        let directory = tempfile::tempdir().expect("private pipe fixture");
        let release = directory.path().join("release");
        let capture = directory.path().join("captured");
        let registry = TestRegistry::new();
        let mut command = child_command(script);
        command
            .env("RELEASE_FILE", &release)
            .env("CAPTURE_FILE", &capture);
        let transport = spawn_in_registry(
            &mut command,
            TEST_WAIT,
            Arc::clone(&registry.0),
            ReaderSetup::default(),
        )
        .expect("real pipe child");
        let ready = transport
            .frames
            .as_ref()
            .expect("receiver")
            .recv_timeout(TEST_WAIT)
            .expect("child readiness")
            .expect("valid readiness frame");
        assert_eq!(ready, frame(b"{}"));
        let state = retained_state(&registry.0);
        Self {
            registry,
            transport: Some(transport),
            state,
            release,
            capture,
            _directory: directory,
        }
    }

    fn transport(&mut self) -> &mut ChildBrowserTransport {
        self.transport.as_mut().expect("same transport")
    }

    fn release(&self) {
        std::fs::write(&self.release, b"release").expect("release original child");
    }

    fn assert_same_child_retained(&self, pid: u32) {
        assert!(Arc::ptr_eq(&retained_state(&self.registry.0), &self.state));
        let mut state = self.state.lock().expect("owner");
        let child = state.child.as_mut().expect("same child");
        assert_eq!(child.id(), pid);
        assert!(
            child
                .try_wait()
                .expect("actual child observation")
                .is_none()
        );
        assert!(!state.exit_observed);
        assert!(state.wait_failure.is_none());
    }

    fn finish(mut self) -> Vec<u8> {
        self.release();
        drop(self.transport.take());
        poll_until_empty(&self.registry.0);
        let state = self.state.lock().expect("settled owner");
        assert!(state.exit_observed);
        assert!(state.reader.is_none());
        assert!(state.wait_failure.is_none());
        std::fs::read(&self.capture).expect("actual bytes accepted by child pipe")
    }
}

impl Drop for PausedPipe {
    fn drop(&mut self) {
        // Only the harmless fixture is released here. TestRegistry retains its
        // existing defensive teardown for a failed assertion, not an oracle.
        let _ = std::fs::write(&self.release, b"release");
        drop(self.transport.take());
    }
}

fn frame(body: &[u8]) -> Vec<u8> {
    let mut bytes = Vec::with_capacity(body.len() + 4);
    bytes.extend_from_slice(
        &u32::try_from(body.len())
            .expect("bounded body")
            .to_be_bytes(),
    );
    bytes.extend_from_slice(body);
    bytes
}

fn maximum_frame() -> Vec<u8> {
    let mut body = br#"{"kind":"authority_enter","payload":{"padding":""#.to_vec();
    let suffix = br#""}}"#;
    body.resize(MAX_FRAME_BYTES - suffix.len(), b'x');
    body.extend_from_slice(suffix);
    frame(&body)
}

#[test]
fn complete_write_keeps_the_original_pipe_flags_and_exact_frame() {
    let mut fixture = PausedPipe::new(PAUSED_READER);
    let original = fixture.transport().stdin.as_ref().expect("original stdin");
    let fd = original.as_raw_fd();
    let flags = fcntl_getfl(original).expect("original status flags");
    let expected = frame(b"{}");
    fixture
        .transport()
        .write_frame(&expected)
        .expect("complete synchronous frame");
    let current = fixture.transport().stdin.as_ref().expect("same stdin");
    assert_eq!(current.as_raw_fd(), fd);
    assert_eq!(
        fcntl_getfl(current).expect("current flags"),
        flags | OFlags::NONBLOCK
    );
    assert_eq!(fixture.finish(), expected);
}

#[test]
fn expired_write_fences_without_claiming_non_entry_or_releasing_the_child() {
    let mut fixture = PausedPipe::new(PAUSED_READER);
    let pid = fixture
        .state
        .lock()
        .expect("owner")
        .child
        .as_ref()
        .expect("child")
        .id();
    let bytes = frame(b"{}");
    let error = fixture
        .transport()
        .write_frame_until(&bytes, Instant::now())
        .expect_err("already expired");
    assert!(matches!(error, BrowserServoError::Indeterminate(_)));
    assert!(fixture.transport().stdin.is_none());
    assert!(matches!(
        fixture.transport().write_frame(&bytes),
        Err(BrowserServoError::Indeterminate(_))
    ));
    fixture.assert_same_child_retained(pid);
    assert!(fixture.finish().is_empty());
}

#[test]
fn partial_write_stops_at_one_deadline_and_late_response_does_not_reopen_input() {
    let mut fixture = PausedPipe::new(PAUSED_READER);
    let pid = fixture
        .state
        .lock()
        .expect("owner")
        .child
        .as_ref()
        .expect("child")
        .id();
    let bytes = maximum_frame();
    let started = Instant::now();
    let error = fixture
        .transport()
        .write_frame_until(&bytes, started + WRITE_WAIT)
        .expect_err("bounded pipe cannot accept the entire frame while child is paused");
    assert!(error.to_string().contains("write deadline exceeded"));
    assert!(started.elapsed() < TEST_WAIT);
    assert!(fixture.transport().stdin.is_none());
    fixture.assert_same_child_retained(pid);
    assert!(matches!(
        fixture.transport().write_frame(&frame(b"{}")),
        Err(BrowserServoError::Indeterminate(_))
    ));
    fixture.release();
    let late = fixture
        .transport()
        .frames
        .as_ref()
        .expect("original receiver")
        .recv_timeout(TEST_WAIT)
        .expect("late actual frame")
        .expect("late actual response remains observable");
    assert_eq!(late, frame(b"{}"));
    assert!(fixture.transport().stdin.is_none());
    let captured = fixture.finish();
    assert!(!captured.is_empty());
    assert!(captured.len() < bytes.len());
    assert_eq!(captured, bytes[..captured.len()]);
}

#[test]
fn an_actual_closed_read_end_fences_input_but_keeps_the_same_live_child() {
    let mut fixture = PausedPipe::new(
        ": > \"$CAPTURE_FILE\"; exec 0<&-; printf '\\000\\000\\000\\002{}'; while [ ! -f \"$RELEASE_FILE\" ]; do :; done",
    );
    let pid = fixture
        .state
        .lock()
        .expect("owner")
        .child
        .as_ref()
        .expect("child")
        .id();
    let error = fixture
        .transport()
        .write_frame(&frame(b"{}"))
        .expect_err("the actual pipe read end is closed");
    assert!(matches!(error, BrowserServoError::Indeterminate(_)));
    assert!(fixture.transport().stdin.is_none());
    fixture.assert_same_child_retained(pid);
    assert!(matches!(
        fixture.transport().write_frame(&frame(b"{}")),
        Err(BrowserServoError::Indeterminate(_))
    ));
    assert!(fixture.finish().is_empty());
}

#[test]
fn invalid_frame_bounds_preserve_the_original_no_write_validation() {
    let mut fixture = PausedPipe::new(PAUSED_READER);
    let flags = fcntl_getfl(fixture.transport().stdin.as_ref().expect("original input"))
        .expect("original status flags");
    for bytes in [vec![0; 4], vec![0; MAX_FRAME_BYTES + 5]] {
        assert!(matches!(
            fixture.transport().write_frame(&bytes),
            Err(BrowserServoError::Protocol(_))
        ));
        assert!(fixture.transport().stdin.is_some());
        assert_eq!(
            fcntl_getfl(fixture.transport().stdin.as_ref().expect("same input"))
                .expect("same flags"),
            flags
        );
        assert!(
            fixture
                .state
                .lock()
                .expect("owner")
                .shutdown_started
                .is_none()
        );
    }
    assert!(fixture.finish().is_empty());
}

#[test]
fn final_use_scope_does_not_leave_an_authorization_writer_after_its_timeout() {
    use std::collections::BTreeSet;
    use std::time::SystemTime;
    use std::time::UNIX_EPOCH;

    use codex_hepta_contracts::FinalUseAuthority;
    use codex_hepta_contracts::FinalUseBinding;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_contracts::SignedFinalUseGrant;
    use codex_hepta_contracts::claim_final_use;
    use codex_hepta_contracts::dispatch_final_use;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;

    let mut fixture = PausedPipe::new(PAUSED_READER);
    let signing = SigningKey::from_bytes(&[9u8; 32]);
    let authority = FinalUseAuthority::open_state_dir(
        &fixture._directory.path().join("authority"),
        "browser-write-test".to_string(),
        signing.verifying_key().to_bytes(),
        FinalUseRevocations {
            authority_epoch: 7,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        },
    )
    .expect("actual authority");
    let binding = FinalUseBinding {
        subject_id: "principal.1".to_string(),
        destination_id: "browser.profile.1".to_string(),
        request_sha256: [0x11; 32],
        scope_sha256: [0x22; 32],
        payload_sha256: [0x33; 32],
    };
    let now = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .expect("clock")
            .as_millis(),
    )
    .expect("clock width");
    let grant = FinalUseGrant {
        schema_version: 1,
        signer_id: "browser-write-test".to_string(),
        authority_epoch: 7,
        grant_id: "browser-write-grant.1".to_string(),
        nonce: [0x44; 32],
        binding: binding.clone(),
        not_before_unix_ms: now.saturating_sub(1_000),
        expires_at_unix_ms: now + 60_000,
    };
    let signature = signing
        .sign(&grant.signing_bytes().expect("canonical grant"))
        .to_bytes()
        .to_vec();
    let signed = SignedFinalUseGrant { grant, signature };
    let token = claim_final_use(&authority, &signed, &binding).expect("original claim");
    let revoke_authority = authority.clone();
    let (entered, in_scope) = mpsc::channel();
    let (attempted, attempting) = mpsc::channel();
    let (revoked, completion) = mpsc::channel();
    let revoker = thread::spawn(move || {
        in_scope.recv_timeout(TEST_WAIT).expect("dispatch entered");
        attempted.send(()).expect("revocation attempt");
        let result = revoke_authority.update_revocations(FinalUseRevocations {
            authority_epoch: 7,
            revision: 2,
            revoked_grant_ids: BTreeSet::from(["browser-write-grant.1".to_string()]),
        });
        revoked.send(result).expect("revocation result");
    });
    let bytes = maximum_frame();
    let outcome = dispatch_final_use(&authority, token, &binding, || {
        entered.send(()).expect("entered actual scope");
        attempting.recv_timeout(TEST_WAIT).expect("revoker started");
        assert!(matches!(
            completion.recv_timeout(Duration::from_millis(10)),
            Err(mpsc::RecvTimeoutError::Timeout)
        ));
        fixture
            .transport()
            .write_frame_until(&bytes, Instant::now() + WRITE_WAIT)
    })
    .expect("actual dispatch authority");
    assert!(matches!(outcome, Err(BrowserServoError::Indeterminate(_))));
    completion
        .recv_timeout(TEST_WAIT)
        .expect("revocation after synchronous write returned")
        .expect("revocation committed");
    revoker.join().expect("revoker");
    assert!(fixture.transport().stdin.is_none());
    assert!(matches!(
        fixture.transport().write_frame(&frame(b"{}")),
        Err(BrowserServoError::Indeterminate(_))
    ));
    // The original pipe is now closed; permitting the harmless child to read
    // cannot resume a background writer or append a second frame after return.
    let captured = fixture.finish();
    assert!(!captured.is_empty());
    assert!(captured.len() < bytes.len());
    assert_eq!(captured, bytes[..captured.len()]);
}
