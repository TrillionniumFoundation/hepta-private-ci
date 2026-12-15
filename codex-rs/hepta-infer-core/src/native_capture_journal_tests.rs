use super::*;

use std::fs;
use std::fs::OpenOptions;
use std::io::Write;
use std::path::PathBuf;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use super::super::MAX_JOURNAL_BYTES;
use super::super::MAX_JOURNAL_LINE_BYTES;
use super::super::native::NativeBoundaryStatus;
use super::super::native::NativeDispatch;
use super::super::native::NativeRequest;
use super::super::native::NativeRunOutput;
use super::super::native::NativeRunStatus;

type TestResult<T = ()> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct Directory(PathBuf);

impl Directory {
    fn new() -> TestResult<Self> {
        static NEXT: AtomicU64 = AtomicU64::new(1);
        let path = std::env::temp_dir().join(format!(
            "hepta-capture-journal-{}-{}",
            std::process::id(),
            NEXT.fetch_add(1, Ordering::Relaxed)
        ));
        fs::create_dir(&path)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            fs::set_permissions(&path, fs::Permissions::from_mode(0o700))?;
        }
        Ok(Self(path))
    }

    fn path(&self) -> PathBuf {
        self.0.join("control.journal")
    }
}

impl Drop for Directory {
    fn drop(&mut self) {
        let _ = fs::remove_dir_all(&self.0);
    }
}

fn digest(label: &str) -> Digest32 {
    Digest32::of_bytes(label.as_bytes())
}

fn physical(owner: &mut DurableInferenceControl, id: &str) -> TestResult<NativeRunRecord> {
    owner.reserve_native(
        NativeRequest {
            request_id: id.to_string(),
            principal_id: "fixture-user".to_string(),
            worker_generation: 1,
            model: "fixture-model".to_string(),
            payload_digest: digest("payload").to_string(),
        },
        1,
    )?;
    owner.dispatch_native(
        id,
        NativeDispatch {
            thread_id: "fixture-thread".to_string(),
            model_provider: "fixture-provider".to_string(),
            context_digest: digest("context").to_string(),
            owner_context_digest: None,
            codex_payload_digest: Some(digest("codex-payload").to_string()),
            codex_request_digest: Some(digest("codex-request").to_string()),
            app_server_version: Some("fixture-version".to_string()),
            protocol_id: Some("codex.app-server.v2".to_string()),
            codex_source_admission_digest: None,
            codex_home_digest: None,
            codex_connection_id: None,
            codex_session_id: None,
            codex_deadline_ms: None,
            codex_authority_epoch: None,
            codex_revocation_revision: None,
            codex_revocation_head_sha256: None,
            codex_authority_witness_sha256: None,
        },
    )?;
    owner.native_started(id, "fixture-turn".to_string())?;
    Ok(owner.settle_native(
        id,
        NativeRunOutput {
            thread_id: "fixture-thread".to_string(),
            turn_id: "fixture-turn".to_string(),
            model: "fixture-model".to_string(),
            model_provider: "fixture-provider".to_string(),
            status: NativeRunStatus::Completed,
            boundary_status: NativeBoundaryStatus::Succeeded,
            output: "local physical fixture only".to_string(),
            observed_output_tokens: None,
            terminal_observed: true,
            stop_reason: None,
            owner_authority: NativeOwnerAuthority::ObservedReady,
            codex_terminal_correlation_digest: Some(digest("correlation").to_string()),
        },
    )?)
}

fn request(native: &NativeRunRecord) -> TestResult<NativeCaptureRequestV1> {
    Ok(native_capture_request_v1(
        native,
        digest("ledger"),
        digest("observer"),
        digest("predecessor"),
        r#"{"observation":"fixture"}"#.to_string(),
    )?)
}

#[test]
fn pending_and_response_survive_reopen_without_mutating_physical_work() -> TestResult {
    let directory = Directory::new()?;
    let native;
    let original;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
        native = physical(&mut owner, "one")?;
        original = request(&native)?;
        let pending = owner.begin_native_capture(original.clone())?;
        assert_eq!(pending.response, None);
        assert_eq!(owner.native_record("one"), Some(&native));
    }
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
        let pending = owner
            .native_capture_record("one")?
            .ok_or("missing pending attempt")?
            .clone();
        assert_eq!(pending.request, original);
        assert_eq!(pending.response, None);
        owner.record_native_capture_response(
            "one",
            &original.attempt_id,
            &original.request_digest,
            r#"{"claim":"fixture-response"}"#.to_string(),
        )?;
        assert_eq!(owner.native_record("one"), Some(&native));
    }
    let owner = DurableInferenceControl::open(directory.path(), 2)?;
    let recovered = owner
        .native_capture_record("one")?
        .ok_or("missing response")?;
    assert_eq!(recovered.request, original);
    assert_eq!(
        recovered
            .response
            .as_ref()
            .map(|value| value.response_json.as_str()),
        Some(r#"{"claim":"fixture-response"}"#)
    );
    assert_eq!(owner.native_record("one"), Some(&native));
    Ok(())
}

#[test]
fn exact_retries_are_read_only_and_conflicting_attempts_are_rejected() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 2)?;
    let native = physical(&mut owner, "one")?;
    let original = request(&native)?;
    let first = owner.begin_native_capture(original.clone())?;
    let bytes = owner.file.metadata()?.len();
    assert_eq!(owner.begin_native_capture(original.clone())?, first);
    assert_eq!(owner.file.metadata()?.len(), bytes);
    let mut changed = original.clone();
    changed.observer_endpoint_digest = digest("different-observer").to_string();
    changed.attempt_id = attempt_digest(&changed)?.to_string();
    assert_eq!(owner.begin_native_capture(changed), Err(Error::Conflict));
    let response = owner.record_native_capture_response(
        "one",
        &original.attempt_id,
        &original.request_digest,
        r#"{"claim":"fixture-response"}"#.to_string(),
    )?;
    let bytes = owner.file.metadata()?.len();
    assert_eq!(
        owner.record_native_capture_response(
            "one",
            &original.attempt_id,
            &original.request_digest,
            r#"{"claim":"fixture-response"}"#.to_string()
        )?,
        response
    );
    assert_eq!(owner.file.metadata()?.len(), bytes);
    assert!(
        owner
            .record_native_capture_response(
                "one",
                &original.attempt_id,
                &original.request_digest,
                r#"{"claim":"changed-response"}"#.to_string()
            )
            .is_err()
    );
    assert_eq!(owner.file.metadata()?.len(), bytes);
    Ok(())
}

#[test]
fn refreshed_commit_intent_is_single_exact_durable_and_preserves_observer_bytes() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
    let native = physical(&mut owner, "one")?;
    let original = request(&native)?;
    owner.begin_native_capture(original.clone())?;
    let response_json = r#"{"claim":"unchanged-signed-response"}"#.to_string();
    let intent = NativeCaptureCommitIntentV1 {
        attempt_id: original.attempt_id.clone(),
        request_digest: original.request_digest.clone(),
        response_digest: Digest32::of_bytes(response_json.as_bytes()).to_string(),
        expected_predecessor: digest("refreshed-predecessor").to_string(),
    };
    let before = owner.file.metadata()?.len();
    assert_eq!(
        owner.record_native_capture_commit_intent("one", intent.clone()),
        Err(Error::Conflict)
    );
    assert_eq!(owner.file.metadata()?.len(), before);
    let signed = owner.record_native_capture_response(
        "one",
        &original.attempt_id,
        &original.request_digest,
        response_json,
    )?;
    let before = owner.file.metadata()?.len();
    for field in 0..3 {
        let mut changed = intent.clone();
        match field {
            0 => changed.attempt_id = digest("other-attempt").to_string(),
            1 => changed.request_digest = digest("other-request").to_string(),
            _ => changed.response_digest = digest("other-response").to_string(),
        }
        assert_eq!(
            owner.record_native_capture_commit_intent("one", changed),
            Err(Error::Conflict)
        );
        assert_eq!(owner.file.metadata()?.len(), before);
    }
    let saved = owner.record_native_capture_commit_intent("one", intent.clone())?;
    assert_eq!(saved.request, signed.request);
    assert_eq!(saved.response, signed.response);
    assert_eq!(saved.commit_intent, Some(intent.clone()));
    assert_eq!(owner.native_record("one"), Some(&native));
    let after = owner.file.metadata()?.len();
    assert_eq!(
        owner.record_native_capture_commit_intent("one", intent.clone())?,
        saved
    );
    let mut changed = intent;
    changed.expected_predecessor = digest("second-refresh-forbidden").to_string();
    assert_eq!(
        owner.record_native_capture_commit_intent("one", changed.clone()),
        Err(Error::Conflict)
    );
    assert_eq!(owner.file.metadata()?.len(), after);
    drop(owner);
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
    assert_eq!(owner.native_capture_record("one")?, Some(&saved));
    assert_eq!(owner.native_record("one"), Some(&native));
    drop(owner);

    // Cold replay applies the same one-intent rule as the live owner.
    let forbidden = Event::CommitIntent {
        native_request_id: "one".into(),
        intent: changed,
    };
    OpenOptions::new()
        .append(true)
        .open(directory.path())?
        .write_all(encode(&forbidden)?.as_bytes())?;
    assert!(DurableInferenceControl::open(directory.path(), /*capacity*/ 2).is_err());
    Ok(())
}

#[test]
fn identity_drift_and_nonterminal_records_cannot_start_capture() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 3)?;
    let native = physical(&mut owner, "one")?;
    let bytes = owner.file.metadata()?.len();
    let mut changed = native.clone();
    changed
        .observation
        .as_mut()
        .ok_or("fixture observation")?
        .output
        .push_str("changed");
    let wrong = request(&changed)?;
    assert_eq!(owner.begin_native_capture(wrong), Err(Error::Conflict));
    let mut wrong = request(&native)?;
    wrong.native_request_id = "missing".to_string();
    wrong.attempt_id = attempt_digest(&wrong)?.to_string();
    assert_eq!(
        owner.begin_native_capture(wrong),
        Err(Error::RequestNotFound)
    );
    assert_eq!(owner.file.metadata()?.len(), bytes);
    let reserved = owner.reserve_native(
        NativeRequest {
            request_id: "pending".to_string(),
            principal_id: "fixture-user".to_string(),
            worker_generation: 1,
            model: "fixture-model".to_string(),
            payload_digest: digest("payload").to_string(),
        },
        1,
    )?;
    assert!(request(&reserved).is_err());
    assert_eq!(owner.native_capture_record("pending")?, None);
    Ok(())
}

#[test]
fn pending_captures_keep_space_for_their_own_responses() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 3)?;
    let first = request(&physical(&mut owner, "one")?)?;
    let second = request(&physical(&mut owner, "two")?)?;
    owner.begin_native_capture(first.clone())?;
    let initial_length = owner.file.metadata()?.len();

    // Simulate the bytes already charged by earlier journal events.
    owner.journal_bytes = MAX_JOURNAL_BYTES
        - 2 * MAX_JOURNAL_LINE_BYTES as u64
        - RESPONSE_RESERVE_BYTES
        - MAX_CAPTURE_REQUEST_BYTES_V1 as u64;
    assert_eq!(
        owner.begin_native_capture(second),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(owner.native_capture_record("two")?, None);

    owner.journal_bytes = MAX_JOURNAL_BYTES - RESPONSE_RESERVE_BYTES;
    let unrelated = NativeRequest {
        request_id: "other".into(),
        principal_id: "fixture-user".into(),
        worker_generation: 1,
        model: "fixture-model".into(),
        payload_digest: digest("payload").to_string(),
    };
    assert_eq!(
        owner.reserve_native(unrelated, 1),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(owner.file.metadata()?.len(), initial_length);
    assert!(owner.native_record("other").is_none());

    let response = owner.record_native_capture_response(
        "one",
        &first.attempt_id,
        &first.request_digest,
        "{}".into(),
    )?;
    assert!(response.response.is_some());
    Ok(())
}

#[test]
fn oversized_invalid_and_wrong_attempt_responses_never_append() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), 1)?;
    let native = physical(&mut owner, "one")?;
    let bytes = owner.file.metadata()?.len();
    assert!(
        native_capture_request_v1(
            &native,
            digest("ledger"),
            digest("observer"),
            digest("predecessor"),
            "x".repeat(MAX_CAPTURE_REQUEST_BYTES_V1 + 1)
        )
        .is_err()
    );
    assert_eq!(owner.file.metadata()?.len(), bytes);
    let original = request(&native)?;
    owner.begin_native_capture(original.clone())?;
    let bytes = owner.file.metadata()?.len();
    for response in [
        "[]".to_string(),
        "{".to_string(),
        "x".repeat(MAX_CAPTURE_RESPONSE_BYTES_V1 + 1),
    ] {
        assert!(
            owner
                .record_native_capture_response(
                    "one",
                    &original.attempt_id,
                    &original.request_digest,
                    response
                )
                .is_err()
        );
    }
    assert!(
        owner
            .record_native_capture_response(
                "one",
                &digest("wrong-attempt").to_string(),
                &original.request_digest,
                "{}".to_string()
            )
            .is_err()
    );
    assert_eq!(owner.file.metadata()?.len(), bytes);
    assert_eq!(
        owner
            .native_capture_record("one")?
            .ok_or("missing attempt")?
            .response,
        None
    );
    Ok(())
}

#[test]
fn replay_rejects_changed_response_bytes_and_unknown_fields() -> TestResult {
    let directory = Directory::new()?;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 1)?;
        let native = physical(&mut owner, "one")?;
        let original = request(&native)?;
        owner.begin_native_capture(original.clone())?;
        owner.record_native_capture_response(
            "one",
            &original.attempt_id,
            &original.request_digest,
            r#"{"claim":"fixture-response"}"#.to_string(),
        )?;
    }
    // The original locked owner is closed before opening a second file handle.
    let original = fs::read_to_string(directory.path())?;
    let changed = original.replace("fixture-response", "changed-response");
    assert_ne!(original, changed);
    fs::write(directory.path(), changed)?;
    assert!(DurableInferenceControl::open(directory.path(), 1).is_err());
    fs::write(directory.path(), original)?;
    let mut file = OpenOptions::new().append(true).open(directory.path())?;
    writeln!(
        file,
        r#"native-capture-v1|{{"kind":"response","unexpected":true}}"#
    )?;
    file.sync_all()?;
    drop(file);
    assert!(DurableInferenceControl::open(directory.path(), 1).is_err());
    Ok(())
}

#[test]
fn uncertain_append_poison_fences_both_query_and_further_capture() -> TestResult {
    let directory = Directory::new()?;
    let original;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), 1)?;
        let native = physical(&mut owner, "one")?;
        original = request(&native)?;
        owner.begin_native_capture(original.clone())?;
        // Keep the original locked descriptor. A separate private, read-only
        // handle injects an actual write failure without opening the locked
        // journal through a new handle (including on Windows).
        let failed_path = directory.0.join("read-only-sink");
        let created = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&failed_path)?;
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            created.set_permissions(fs::Permissions::from_mode(0o600))?;
        }
        drop(created);
        let read_only = OpenOptions::new().read(true).open(failed_path)?;
        let locked = std::mem::replace(&mut owner.file, read_only);
        assert!(
            owner
                .record_native_capture_response(
                    "one",
                    &original.attempt_id,
                    &original.request_digest,
                    "{}".to_string()
                )
                .is_err()
        );
        assert_eq!(
            owner.native_capture_record("one"),
            Err(Error::WriterUnavailable)
        );
        assert_eq!(
            owner.begin_native_capture(original.clone()),
            Err(Error::WriterUnavailable)
        );
        drop(owner);
        drop(locked);
    }
    let owner = DurableInferenceControl::open(directory.path(), 1)?;
    let recovered = owner
        .native_capture_record("one")?
        .ok_or("missing persisted request")?;
    assert_eq!(recovered.request, original);
    assert_eq!(recovered.response, None);
    Ok(())
}
