//! Local journal fixtures only; no provider, model, or authority service runs.

use std::fs;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use super::super::native::NativeBoundaryStatus;
use super::super::native::NativeDispatch;
use super::super::native::NativeOwnerAuthority;
use super::super::native::NativeRequest;
use super::super::native::NativeRunOutput;
use super::super::native::NativeRunStatus;
use super::super::tests::held_journal_bytes;
use super::*;
use pretty_assertions::assert_eq;

static NEXT: AtomicU64 = AtomicU64::new(0);

fn checked<T, E: std::fmt::Debug>(result: Result<T, E>) -> T {
    result.unwrap_or_else(|error| panic!("{error:?}"))
}

fn digest(label: &str) -> String {
    Digest32::of_bytes(label.as_bytes()).to_string()
}

struct Fixture(PathBuf);

impl Fixture {
    fn new() -> Self {
        let serial = NEXT.fetch_add(1, Ordering::Relaxed);
        let directory = std::env::temp_dir().join(format!(
            "hepta-native-candidate-{}-{serial}",
            std::process::id()
        ));
        checked(fs::create_dir(&directory));
        Self(directory.join("control"))
    }

    fn open(&self) -> DurableInferenceControl {
        checked(DurableInferenceControl::open(&self.0, /*capacity*/ 8))
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(self.0.parent().expect("fixture directory"));
    }
}

fn start(control: &mut DurableInferenceControl, id: &str) {
    checked(control.reserve_native(
        NativeRequest {
            request_id: id.into(),
            principal_id: "fixture-principal".into(),
            worker_generation: 7,
            model: "fixture-service-model".into(),
            payload_digest: digest("physical-payload"),
        },
        /*maximum_in_flight*/ 1,
    ));
    checked(control.dispatch_native(
        id,
        NativeDispatch {
            thread_id: "fixture-thread".into(),
            model_provider: "fixture-provider".into(),
            context_digest: digest("context"),
            owner_context_digest: Some(digest("owner-context")),
            codex_payload_digest: Some(digest("codex-payload")),
            codex_request_digest: Some(digest("codex-request")),
            app_server_version: Some("fixture-version".into()),
            protocol_id: Some("codex.app-server.v2".into()),
            codex_source_admission_digest: Some(digest("admission")),
            codex_home_digest: Some(digest("home")),
            codex_connection_id: Some(3),
            codex_session_id: Some("fixture-session".into()),
            codex_deadline_ms: Some(10_000),
            codex_authority_epoch: Some(2),
            codex_revocation_revision: Some(4),
            codex_revocation_head_sha256: Some(digest("frontier")),
            codex_authority_witness_sha256: Some(digest("witness")),
        },
    ));
    checked(control.native_started(id, "fixture-turn".into()));
}

fn output() -> NativeRunOutput {
    NativeRunOutput {
        thread_id: "fixture-thread".into(),
        turn_id: "fixture-turn".into(),
        model: "fixture-service-model".into(),
        model_provider: "fixture-provider".into(),
        status: NativeRunStatus::Completed,
        boundary_status: NativeBoundaryStatus::Succeeded,
        output: "exact fixture: 字节\n".into(),
        observed_output_tokens: None,
        terminal_observed: true,
        stop_reason: None,
        owner_authority: NativeOwnerAuthority::ObservedReady,
        codex_terminal_correlation_digest: Some(digest("terminal")),
    }
}

fn binding(source: &NativeRunRecord) -> NativeCandidateBindingV1 {
    NativeCandidateBindingV1 {
        run_id: "fixture-candidate".into(),
        principal_id: source.request.principal_id.clone(),
        session_id: 1,
        decision_version: 2,
        decision_digest: digest("decision"),
        task_digest: digest("task"),
        profile_digest: digest("profile"),
        source_request_id: source.request.request_id.clone(),
        source_revision: source.revision,
        output_digest: Digest32::of_bytes(output().output.as_bytes()).to_string(),
    }
}

#[test]
fn exact_source_and_unknown_usage_survive_prepare_commit_and_reopen() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    start(&mut control, "source");
    let source = checked(control.settle_native("source", output()));
    let bytes = output().output.into_bytes();
    let prepared = checked(control.prepare_native_candidate(binding(&source), bytes.clone()));
    assert_eq!(prepared.source, source);
    assert_eq!(prepared.output_bytes, bytes);
    assert_eq!(prepared.phase, NativeCandidatePhaseV1::Prepared);
    assert!(control.get("source").is_none());
    let journal = checked(held_journal_bytes(&control.file));
    assert_eq!(
        checked(control.prepare_native_candidate(binding(&source), bytes)),
        prepared
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), journal);
    drop(control);
    let mut control = fixture.open();
    assert_eq!(
        control.native_candidate("fixture-candidate"),
        Some(&prepared)
    );
    let committed =
        checked(control.commit_native_candidate("fixture-candidate", &prepared.preparation_digest));
    let mut expected = prepared;
    expected.phase = NativeCandidatePhaseV1::Committed;
    assert_eq!(committed, expected);
    let mut refined = output();
    refined.observed_output_tokens = Some(9);
    checked(control.settle_native("source", refined));
    drop(control);
    let mut control = fixture.open();
    let journal = checked(held_journal_bytes(&control.file));
    assert_eq!(
        checked(
            control.commit_native_candidate("fixture-candidate", &committed.preparation_digest,)
        ),
        committed
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), journal);
    assert_eq!(
        committed
            .source
            .observation
            .as_ref()
            .expect("observation")
            .observed_output_tokens,
        None
    );
    assert_eq!(control.native_candidate.pending_commit_bytes(), 0);
    assert!(control.records.is_empty());
}

#[test]
fn preparation_rejects_missing_terminal_wrong_principal_revision_and_bytes() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    start(&mut control, "source");
    let running = control.native_record("source").expect("source").clone();
    let bytes = output().output.into_bytes();
    assert_eq!(
        control.prepare_native_candidate(binding(&running), bytes.clone()),
        Err(Error::TerminalObservationMissing)
    );
    let source = checked(control.settle_native("source", output()));
    let journal = checked(held_journal_bytes(&control.file));
    let mut wrong = binding(&source);
    wrong.principal_id = "other-principal".into();
    assert_eq!(
        control.prepare_native_candidate(wrong, bytes.clone()),
        Err(Error::AssignmentMismatch)
    );
    let mut stale = binding(&source);
    stale.source_revision -= 1;
    assert_eq!(
        control.prepare_native_candidate(stale, bytes.clone()),
        Err(Error::StaleRevision)
    );
    assert_eq!(
        control.prepare_native_candidate(binding(&source), b"replacement".to_vec()),
        Err(Error::AssignmentMismatch)
    );
    let mut wrong_digest = binding(&source);
    wrong_digest.output_digest = digest("different output");
    assert_eq!(
        control.prepare_native_candidate(wrong_digest, bytes.clone()),
        Err(Error::AssignmentMismatch)
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), journal);
    start(&mut control, "unverified");
    let mut unverified = output();
    unverified.owner_authority = NativeOwnerAuthority::Unverified;
    let source = checked(control.settle_native("unverified", unverified));
    assert_eq!(
        control.prepare_native_candidate(binding(&source), bytes),
        Err(Error::AssignmentMismatch)
    );
    assert!(control.native_candidate.records.is_empty());
}

#[test]
fn source_refinement_fences_prepared_commit_and_replay() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    start(&mut control, "source");
    let source = checked(control.settle_native("source", output()));
    let prepared =
        checked(control.prepare_native_candidate(binding(&source), output().output.into_bytes()));
    let mut refined = output();
    refined.observed_output_tokens = Some(9);
    checked(control.settle_native("source", refined));
    let journal = checked(held_journal_bytes(&control.file));
    assert_eq!(
        control.commit_native_candidate("fixture-candidate", &prepared.preparation_digest),
        Err(Error::StaleRevision)
    );
    assert_eq!(checked(held_journal_bytes(&control.file)), journal);
    assert_eq!(
        control.native_candidate("fixture-candidate"),
        Some(&prepared)
    );
    assert!(control.native_candidate.pending_commit_bytes() > 0);
    drop(control);
    let mut control = fixture.open();
    assert_eq!(
        control.commit_native_candidate("fixture-candidate", &prepared.preparation_digest),
        Err(Error::StaleRevision)
    );
    drop(control);
    // Replay independently rejects this invalid local transition; the public
    // API above never wrote it. This is not a provider or authority fixture.
    let event = Event::Commit {
        run_id: "fixture-candidate".into(),
        preparation_digest: prepared.preparation_digest,
    };
    let json = checked(serde_json::to_string(&event));
    let mut file = checked(fs::OpenOptions::new().append(true).open(&fixture.0));
    checked(writeln!(file, "{JOURNAL_PREFIX}{json}"));
    drop(file);
    assert!(matches!(
        DurableInferenceControl::open(&fixture.0, /*capacity*/ 8),
        Err(Error::StaleRevision)
    ));
}

#[test]
fn generic_compaction_keeps_native_candidate_cut_and_historical_source() {
    for committed in [false, true] {
        let fixture = Fixture::new();
        let mut control = fixture.open();
        checked(control.append(&"\n".repeat(/*n*/ 16 * 1024)));
        start(&mut control, "source");
        let source = checked(control.settle_native("source", output()));
        let prepared = checked(
            control.prepare_native_candidate(binding(&source), output().output.into_bytes()),
        );
        let retained = if committed {
            checked(
                control.commit_native_candidate("fixture-candidate", &prepared.preparation_digest),
            )
        } else {
            prepared
        };
        let mut refined = output();
        refined.observed_output_tokens = Some(9);
        let current_source = checked(control.settle_native("source", refined));
        let before = checked(held_journal_bytes(&control.file));
        let offset = before
            .windows(JOURNAL_PREFIX.len())
            .position(|bytes| bytes == JOURNAL_PREFIX.as_bytes())
            .expect("original preparation frame");
        let reserved = control.journal_capacity_status().reserved_headroom_bytes;
        assert_eq!(
            control.compact_native_journal(),
            Err(Error::InvalidTransition)
        );
        assert_eq!(checked(held_journal_bytes(&control.file)), before);
        let receipt = checked(control.compact_journal());
        assert!(receipt.after_bytes < receipt.before_bytes);
        assert_eq!(receipt.reserved_headroom_bytes, reserved);
        assert!(checked(held_journal_bytes(&control.file)).ends_with(&before[offset..]));
        assert_eq!(control.native_record("source"), Some(&current_source));
        assert_eq!(
            control.native_candidate("fixture-candidate"),
            Some(&retained)
        );
        drop(control);

        let mut reopened = fixture.open();
        assert_eq!(reopened.native_record("source"), Some(&current_source));
        assert_eq!(
            reopened.native_candidate("fixture-candidate"),
            Some(&retained)
        );
        assert_eq!(
            reopened.journal_capacity_status().reserved_headroom_bytes,
            reserved
        );
        let before = checked(held_journal_bytes(&reopened.file));
        let completed =
            reopened.commit_native_candidate("fixture-candidate", &retained.preparation_digest);
        if committed {
            assert_eq!(completed, Ok(retained));
        } else {
            assert_eq!(completed, Err(Error::StaleRevision));
        }
        assert_eq!(checked(held_journal_bytes(&reopened.file)), before);
    }
}

#[test]
fn reconciliation_marker_is_not_an_observed_candidate_payload() {
    let fixture = Fixture::new();
    let mut control = fixture.open();
    start(&mut control, "source");
    let source = checked(control.settle_native("source", output()));
    let prepared =
        checked(control.prepare_native_candidate(binding(&source), output().output.into_bytes()));
    assert_eq!(
        NativeCandidateJournalV1::validate(&prepared, &control.native.records),
        Ok(())
    );

    // A typed validation fixture only. It does not issue signed evidence or
    // install this synthetic source into the owner or its physical journal.
    let mut opaque_source = source;
    let marker = format!("hepta-reconciled-output-v1:{}", digest("protected output"));
    opaque_source
        .observation
        .as_mut()
        .expect("observation")
        .output = marker.clone();
    opaque_source.reconciliation = Some(super::super::native::NativeReconciliationAudit {
        receipt_digest: digest("receipt"),
        authenticated_key_id: "fixture-key".into(),
        terminal_sequence: 1,
        usage_microunits: None,
        output_digest: Some(digest("protected output")),
        encrypted_output_reference: None,
    });
    let mut opaque = prepared;
    opaque.binding.output_digest = Digest32::of_bytes(marker.as_bytes()).to_string();
    opaque.source = opaque_source.clone();
    opaque.output_bytes = marker.into_bytes();
    opaque.preparation_digest = checked(preparation_digest(
        &opaque.binding,
        &opaque.source,
        &opaque.output_bytes,
    ));
    let sources = BTreeMap::from([(opaque_source.request.request_id.clone(), opaque_source)]);
    assert_eq!(
        NativeCandidateJournalV1::validate(&opaque, &sources),
        Err(Error::AssignmentMismatch)
    );
}
