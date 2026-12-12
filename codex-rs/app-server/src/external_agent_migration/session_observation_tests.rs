use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;
use std::sync::Mutex;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;
use tempfile::TempDir;

type Capture<'a> =
    dyn FnMut(&ExternalSessionObservationBinding) -> io::Result<ExternalSessionObservation> + 'a;

struct FixtureOwner<F>(F);

impl<F> ExternalSessionObservationOwner for FixtureOwner<F>
where
    F: Fn(
            &ExternalSessionObservationRequest,
            &mut Capture<'_>,
        ) -> io::Result<ExternalSessionObservationDisposition>
        + Send
        + Sync,
{
    fn with_authorized_observation(
        &self,
        request: &ExternalSessionObservationRequest,
        capture: &mut Capture<'_>,
    ) -> io::Result<ExternalSessionObservationDisposition> {
        (self.0)(request, capture)
    }
}

fn host<F>(owner: F) -> ExternalSessionObservationHost
where
    F: Fn(
            &ExternalSessionObservationRequest,
            &mut Capture<'_>,
        ) -> io::Result<ExternalSessionObservationDisposition>
        + Send
        + Sync
        + 'static,
{
    ExternalSessionObservationHost::new(Arc::new(FixtureOwner(owner)))
}

fn context() -> SessionObservationImportContext {
    SessionObservationImportContext {
        import_id: "selected-import".to_string(),
        connection_id: 17,
        request_id: RequestId::Integer(23),
    }
}

fn fixture() -> (TempDir, ExternalAgentSessionMigration, String) {
    let root = TempDir::new().expect("tempdir");
    let source = root.path().join("session.jsonl");
    let raw = format!(
        "{}\n{}\n",
        json!({"type":"user", "cwd":root.path(), "timestamp":"2026-12-05T12:00:00Z",
            "uuid":"original-user", "message":{"content":"selected request"}}),
        json!({"type":"assistant", "uuid":"original-tools", "message":{"content":[
            {"type":"tool_use", "id":"original-call", "name":"Bash",
             "input":{"command":"printf '原始参数'", "unprojected": [1, 2, 3]}}
        ]}}),
    );
    std::fs::write(&source, &raw).expect("source");
    let migration = ExternalAgentSessionMigration {
        path: source,
        cwd: root.path().to_path_buf(),
        title: None,
    };
    (root, migration, raw)
}

fn revision(
    display: &PendingSessionImport,
    source_bytes: usize,
) -> ExternalSessionObservationRevision {
    let mut content_sha256 = [0; 32];
    for (index, byte) in content_sha256.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&display.source_content_sha256[index * 2..index * 2 + 2], 16)
            .expect("original parser digest");
    }
    ExternalSessionObservationRevision {
        content_sha256,
        source_bytes: source_bytes as u64,
        display_timestamp_fallback: None,
    }
}

fn display_view(pending: &PendingSessionImport) -> serde_json::Value {
    json!({
        "path": pending.source_path,
        "digest": pending.source_content_sha256,
        "target": format!("{:?}", pending.target),
        "connectors": pending.attributed_mcp_server_ids,
        "cwd": pending.session.cwd,
        "title": pending.session.title,
        "first_user_message": pending.session.first_user_message,
        "rollout_items": pending.session.rollout_items,
    })
}

#[test]
fn authorized_owner_gets_one_original_capture_and_display_uses_that_same_read() {
    let (root, session, raw) = fixture();
    let original = prepare_validated_session_import_with_metadata_mode(
        root.path(),
        session.clone(),
        SessionMetadataMode::Embedded,
    )
    .expect("original display")
    .expect("pending display");
    let expected = revision(&original, raw.len());
    let accepted = Arc::new(Mutex::new(Vec::new()));
    let accepted_by_owner = Arc::clone(&accepted);
    let owner = host(move |request, capture| {
        // This fixture stands in for the embedding's current consent lock. It does
        // not claim a real user grant or any training authority.
        let mut accepted = accepted_by_owner.lock().expect("consent boundary");
        assert_eq!(request.context, context());
        let observation = capture(&request.bind_revision(expected.clone()))?;
        accepted.push((request.clone(), observation.source_text().to_string()));
        // A second display read would now produce different bytes and a digest.
        std::fs::write(request.canonical_source_path(), "replaced after capture")?;
        Ok(ExternalSessionObservationDisposition::Captured)
    });
    let pending = prepare_session_import(
        root.path(),
        session,
        SessionMetadataMode::Embedded,
        context(),
        Some(&owner),
    )
    .expect("authorized capture")
    .expect("same pending display");
    assert_eq!(display_view(&pending), display_view(&original));
    let accepted = accepted.lock().expect("captures");
    assert_eq!(accepted.len(), 1);
    assert_eq!(accepted[0].1, raw);
}

#[test]
fn default_and_declined_imports_keep_display_path_without_observation_limits() {
    let (root, session, _) = fixture();
    // The original display import accepts this record. The observation reader
    // rejects records over 1 MiB, so success also checks that it was not invoked.
    let raw = json!({"type":"user", "cwd":root.path(),
        "timestamp":"2026-12-05T12:00:00Z", "message":{"content":"x".repeat(1_048_577)}})
    .to_string();
    std::fs::write(&session.path, raw).expect("large display source");
    let original = prepare_validated_session_import_with_metadata_mode(
        root.path(),
        session.clone(),
        SessionMetadataMode::Embedded,
    )
    .expect("ordinary display")
    .expect("pending display");
    let default = prepare_session_import(
        root.path(),
        session.clone(),
        SessionMetadataMode::Embedded,
        context(),
        /*host*/ None,
    )
    .expect("default display")
    .expect("pending default");
    let decisions = Arc::new(AtomicUsize::new(0));
    let owner_decisions = Arc::clone(&decisions);
    let owner = host(move |_, _| {
        owner_decisions.fetch_add(1, Ordering::SeqCst);
        Ok(ExternalSessionObservationDisposition::DisplayOnly)
    });
    let declined = prepare_session_import(
        root.path(),
        session,
        SessionMetadataMode::Embedded,
        context(),
        Some(&owner),
    )
    .expect("declined display")
    .expect("pending declined");
    assert_eq!(display_view(&default), display_view(&original));
    assert_eq!(display_view(&declined), display_view(&original));
    assert_eq!(decisions.load(Ordering::SeqCst), 1);
}

#[test]
fn changed_source_import_context_or_runtime_home_never_reaches_observation_consumer() {
    #[derive(Clone, Copy)]
    enum Change {
        Source,
        Import,
        Home,
    }
    for change in [Change::Source, Change::Import, Change::Home] {
        let (root, session, raw) = fixture();
        let original = prepare_validated_session_import_with_metadata_mode(
            root.path(),
            session.clone(),
            SessionMetadataMode::Embedded,
        )
        .expect("original display")
        .expect("pending");
        let expected = revision(&original, raw.len());
        let owner = host(move |request, capture| {
            let mut binding = request.bind_revision(expected.clone());
            match change {
                Change::Import => binding.request.context.import_id = "other-import".to_string(),
                // This checks the binding's isolated scope comparison. It does not
                // model a collision between independently generated import UUIDs.
                Change::Home => {
                    binding.request.codex_home = request.codex_home().join("other-runtime")
                }
                Change::Source => {
                    std::fs::write(request.canonical_source_path(), "source changed")?
                }
            }
            let error = capture(&binding).expect_err("must not deliver raw source");
            assert_eq!(error.kind(), io::ErrorKind::PermissionDenied);
            // Ignoring a capture error cannot manufacture a successful capture.
            Ok(ExternalSessionObservationDisposition::Captured)
        });
        let error = prepare_session_import(
            root.path(),
            session,
            SessionMetadataMode::Embedded,
            context(),
            Some(&owner),
        )
        .expect_err("invalid binding must fail closed");
        assert_eq!(error.kind(), io::ErrorKind::PermissionDenied);
    }
}

#[test]
fn repeated_capture_or_display_downgrade_after_capture_is_rejected() {
    for repeat in [false, true] {
        let (root, session, raw) = fixture();
        let original = prepare_validated_session_import_with_metadata_mode(
            root.path(),
            session.clone(),
            SessionMetadataMode::Embedded,
        )
        .expect("original display")
        .expect("pending");
        let expected = revision(&original, raw.len());
        let owner = host(move |request, capture| {
            let binding = request.bind_revision(expected.clone());
            capture(&binding)?;
            if repeat {
                capture(&binding).expect_err("no second read");
                Ok(ExternalSessionObservationDisposition::Captured)
            } else {
                Ok(ExternalSessionObservationDisposition::DisplayOnly)
            }
        });
        let error = prepare_session_import(
            root.path(),
            session,
            SessionMetadataMode::Embedded,
            context(),
            Some(&owner),
        )
        .expect_err("invalid owner disposition");
        assert_eq!(error.kind(), io::ErrorKind::PermissionDenied);
    }
}

#[test]
fn owner_rejection_is_sanitized_before_existing_progress_and_analytics_path() {
    let (root, session, _) = fixture();
    let owner = host(|_, _| Err(io::Error::other("private consent and source text")));
    let error = prepare_session_import(
        root.path(),
        session,
        SessionMetadataMode::Embedded,
        context(),
        Some(&owner),
    )
    .expect_err("owner rejection");
    assert_eq!(
        error.to_string(),
        "external session observation owner rejected the request"
    );
}

#[test]
fn owner_panic_payload_is_not_returned_to_progress_or_analytics() {
    for after_capture in [false, true] {
        let (root, session, raw) = fixture();
        let original = prepare_validated_session_import_with_metadata_mode(
            root.path(),
            session.clone(),
            SessionMetadataMode::Embedded,
        )
        .expect("original display")
        .expect("pending");
        let expected = revision(&original, raw.len());
        let owner = host(move |request, capture| {
            if after_capture {
                let observed = capture(&request.bind_revision(expected.clone()))?;
                panic!(
                    "private captured source fixture: {}",
                    observed.source_text()
                );
            }
            panic!("private panic payload fixture");
        });
        let error = prepare_session_import(
            root.path(),
            session,
            SessionMetadataMode::Embedded,
            context(),
            Some(&owner),
        )
        .expect_err("owner panic must return a fixed error and no pending display");
        assert_eq!(error.kind(), io::ErrorKind::PermissionDenied);
        assert_eq!(
            error.to_string(),
            "external session observation owner panicked"
        );
    }
}
