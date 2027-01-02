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
        /*maximum_in_flight*/ 1,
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
        let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
        native = physical(&mut owner, "one")?;
        original = request(&native)?;
        let pending = owner.begin_native_capture(original.clone())?;
        assert_eq!(pending.response, None);
        assert_eq!(owner.native_record("one"), Some(&native));
    }
    {
        let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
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
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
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
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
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
fn identity_drift_and_nonterminal_records_cannot_start_capture() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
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
        /*maximum_in_flight*/ 1,
    )?;
    assert!(request(&reserved).is_err());
    assert_eq!(owner.native_capture_record("pending")?, None);
    Ok(())
}

#[test]
fn pending_captures_keep_space_for_their_own_responses() -> TestResult {
    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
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
        owner.reserve_native(unrelated, /*maximum_in_flight*/ 1),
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
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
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
        let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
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
    assert!(DurableInferenceControl::open(directory.path(), /*capacity*/ 1).is_err());
    fs::write(directory.path(), original)?;
    let mut file = OpenOptions::new().append(true).open(directory.path())?;
    writeln!(
        file,
        r#"native-capture-v1|{{"kind":"response","unexpected":true}}"#
    )?;
    file.sync_all()?;
    drop(file);
    assert!(DurableInferenceControl::open(directory.path(), /*capacity*/ 1).is_err());
    Ok(())
}

#[test]
fn uncertain_append_poison_fences_both_query_and_further_capture() -> TestResult {
    let directory = Directory::new()?;
    let original;
    {
        let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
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
    let owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 1)?;
    let recovered = owner
        .native_capture_record("one")?
        .ok_or("missing persisted request")?;
    assert_eq!(recovered.request, original);
    assert_eq!(recovered.response, None);
    Ok(())
}

#[test]
fn pending_neuron_receipt_keeps_capture_dispatch_headroom() -> TestResult {
    use super::super::Assignment;
    use super::super::InferenceRequest;
    use super::super::Reservation;
    use crate::NeuronFeatureObservationV1;
    use crate::NeuronFeatureRequestV1;
    use crate::NeuronFeatureTerminalStatusV1;
    use crate::NeuronModelRuntimeTupleV1;
    use crate::neuron_feature_request_digest_v1;
    use codex_hepta_types::Generation;
    use codex_hepta_types::StableId;

    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
    let feature = NeuronFeatureRequestV1 {
        request_id: StableId::new("feature")?,
        generation: Generation::new(/*value*/ 1)?,
        model_id: StableId::new("selected-model")?,
        encoder_digest: digest("encoder"),
        head_digest: digest("head"),
        weights_digest: digest("weights"),
        input_digest: digest("source-bound-input"),
        feature_vector_q24: vec![1 << 24],
        expected_output_width: 1,
    };
    let runtime = NeuronModelRuntimeTupleV1 {
        model_id: StableId::new("selected-model")?,
        model_manifest_digest: digest("manifest"),
        weights_digest: digest("weights"),
        tokenizer_digest: digest("tokenizer"),
        preprocessor_digest: digest("preprocessor"),
        quantization_digest: digest("quantization"),
        runtime_digest: digest("runtime"),
        device_digest: digest("device"),
    };
    let submitted = owner.submit(
        /*now_ms*/ 10,
        InferenceRequest {
            request_id: feature.request_id.to_string(),
            principal_id: "principal".into(),
            model_digest: runtime.model_manifest_digest.to_string(),
            payload_digest: neuron_feature_request_digest_v1(&feature)?.to_string(),
            maximum_tokens: 1,
            deadline_ms: 100,
            semantic_digest: digest("feature-request").to_string(),
        },
    )?;
    let reserved = owner.reserve(
        /*now_ms*/ 10,
        feature.request_id.as_str(),
        submitted.revision,
        Reservation {
            reservation_id: "feature-reservation".into(),
            quota_units: 1,
            maximum_tokens: 1,
            authority_epoch: 1,
            valid_until_ms: 100,
        },
    )?;
    owner.assign(
        feature.request_id.as_str(),
        reserved.revision,
        Assignment {
            worker_id: "worker".into(),
            worker_generation: 1,
            assignment_digest: digest("assignment").to_string(),
        },
    )?;
    owner.begin_neuron_feature_request(/*now_ms*/ 10, feature.clone(), runtime.clone())?;
    let capture = request(&physical(&mut owner, "capture")?)?;
    let encoded = encode(&Event::Begin {
        request: capture.clone(),
    })?;
    let pending_feature = owner.neuron_feature_request_record(&feature)?.cloned();
    let original_bytes = super::super::tests::journal_bytes(&owner.file)?;
    let pending_receipt_bytes = owner.features.pending_request_receipt_bytes_for_test();
    assert!(pending_receipt_bytes > 0);

    // As in the original capture-capacity regression, charge an earlier history
    // without constructing a large unrelated fixture. The remaining half-receipt
    // is insufficient while this independently persisted Neuron intent is pending.
    owner.journal_bytes = MAX_JOURNAL_BYTES
        - encoded.len() as u64
        - RESPONSE_RESERVE_BYTES
        - 2 * MAX_JOURNAL_LINE_BYTES as u64
        - pending_receipt_bytes / 2;
    assert_eq!(
        owner.begin_native_capture(capture.clone()),
        Err(Error::CapacityExceeded)
    );
    assert_eq!(owner.native_capture_record("capture")?, None);
    assert_eq!(
        owner.neuron_feature_request_record(&feature)?.cloned(),
        pending_feature
    );
    assert_eq!(
        super::super::tests::journal_bytes(&owner.file)?,
        original_bytes
    );

    let receipt = owner.record_neuron_feature_observation(
        &feature,
        runtime,
        NeuronFeatureObservationV1 {
            encoder_digest: feature.encoder_digest,
            head_digest: feature.head_digest,
            drive_q24: vec![1 << 23],
            prediction_q24: vec![0],
            observed_memory_bytes: 4096,
            transient_allocation_bytes: 64,
            queue_age_micros: 7,
            latency_micros: 19,
            status: NeuronFeatureTerminalStatusV1::Succeeded,
        },
    )?;
    assert_eq!(owner.features.pending_request_receipt_bytes_for_test(), 0);
    let accepted = owner.begin_native_capture(capture.clone())?;
    assert_eq!(accepted.request, capture);
    assert_eq!(accepted.response, None);
    let bytes = super::super::tests::journal_bytes(&owner.file)?;
    drop(owner);

    let reopened = DurableInferenceControl::open(directory.path(), /*capacity*/ 3)?;
    assert_eq!(reopened.native_capture_record("capture")?, Some(&accepted));
    assert_eq!(
        reopened
            .neuron_feature_request_record(&feature)?
            .and_then(|record| record.receipt.as_ref()),
        Some(&receipt)
    );
    assert_eq!(super::super::tests::journal_bytes(&reopened.file)?, bytes);
    Ok(())
}

#[cfg(feature = "hia-native")]
#[test]
fn native_budget_faults_cannot_append_publish_poison_or_rewrite_on_reopen() -> TestResult {
    use super::super::journal_budget::tests::Fault;
    use super::super::journal_budget::tests::with_fault;
    use pretty_assertions::assert_eq;
    use std::panic::AssertUnwindSafe;
    use std::panic::catch_unwind;

    let directory = Directory::new()?;
    let mut owner = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
    let native = physical(&mut owner, "budget-fault")?;
    let capture = request(&native)?;
    let before = super::super::tests::journal_bytes(&owner.file)?;
    for fault in [
        Fault::Written,
        Fault::Byte(0),
        Fault::Byte(8),
        Fault::Byte(16),
        Fault::Byte(96),
    ] {
        assert!(
            catch_unwind(AssertUnwindSafe(
                || with_fault(fault, || owner.begin_native_capture(capture.clone()))
            ))
            .is_err()
        );
        assert_eq!(super::super::tests::journal_bytes(&owner.file)?, before);
        assert_eq!(owner.native_capture_record("budget-fault")?, None);
        assert_eq!(owner.native_record("budget-fault"), Some(&native));
        assert!(!owner.poisoned);
    }
    let pending = owner.begin_native_capture(capture.clone())?;
    let before = super::super::tests::journal_bytes(&owner.file)?;
    for fault in [
        Fault::Written,
        Fault::Byte(0),
        Fault::Byte(8),
        Fault::Byte(16),
        Fault::Byte(104),
    ] {
        assert!(
            catch_unwind(AssertUnwindSafe(|| with_fault(fault, || owner
                .record_native_capture_response(
                    "budget-fault",
                    &capture.attempt_id,
                    &capture.request_digest,
                    r#"{"result":"persisted"}"#.to_owned(),
                ))))
            .is_err()
        );
        assert_eq!(super::super::tests::journal_bytes(&owner.file)?, before);
        assert_eq!(owner.native_capture_record("budget-fault")?, Some(&pending));
        assert!(!owner.poisoned);
    }
    let completed = owner.record_native_capture_response(
        "budget-fault",
        &capture.attempt_id,
        &capture.request_digest,
        r#"{"result":"persisted"}"#.to_owned(),
    )?;
    drop(owner);
    let before = fs::read(directory.path())?;
    assert!(
        catch_unwind(
            || with_fault(Fault::Byte(16), || DurableInferenceControl::open(
                directory.path(),
                /*capacity*/ 2
            ))
        )
        .is_err()
    );
    assert_eq!(fs::read(directory.path())?, before);
    let reopened = DurableInferenceControl::open(directory.path(), /*capacity*/ 2)?;
    assert_eq!(
        reopened.native_capture_record("budget-fault")?,
        Some(&completed)
    );
    assert_eq!(reopened.native_record("budget-fault"), Some(&native));
    Ok(())
}

#[path = "native_terminal_read_tests.rs"]
mod terminal_read;
