use super::*;
use base64::Engine as _;
use base64::engine::general_purpose::STANDARD_NO_PAD;
use pretty_assertions::assert_eq;
use std::cell::RefCell;
use std::time::Duration;

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap_or_else(|error| panic!("valid stable id: {error}"))
}

fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

fn stage(dispatch_id: &str, generation: u64, request: &[u8]) -> ProviderBoundPromptStageV2 {
    let mut value = ProviderBoundPromptStageV2 {
        dispatch_id: id(dispatch_id),
        generation,
        bundle_digest: digest(&format!("bundle:{generation}")),
        canonical_serialization_proof_digest: digest(&format!("serialization:{generation}")),
        canonical_payload_digest: digest(&format!("payload:{generation}")),
        attachment_digest: digest(&format!("attachment:{generation}")),
        snapshot_successor_digest: digest(&format!("successor:{generation}")),
        preparation_digest: digest(&format!("preparation:{generation}")),
        provider_request_digest: Digest32::of_bytes(request),
        provider_request_coverage_digest: digest(&format!("coverage:{generation}")),
        wire_semantic_digest: digest(&format!("wire:{generation}")),
        tokenizer_identity_digest: digest(&format!("tokenizer-identity:{generation}")),
        tokenizer_attestation_digest: digest(&format!("tokenizer-attestation:{generation}")),
        exact_token_count: u64::try_from(request.len()).unwrap_or(u64::MAX),
        exact_request_bytes_len: u64::try_from(request.len()).unwrap_or(u64::MAX),
        exact_request_bytes: Some(request.to_vec()),
        stage_digest: Digest32::ZERO,
    };
    value.stage_digest = value.compute_digest();
    value.validate().expect("fixture stage validates");
    value
}

#[test]
fn durable_claim_reopens_with_identity_and_no_request_material() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:reopen");
    let attempt_id = id("attempt:provider-bound:one");
    let exact_request = b"provider-final-request\0with-framing\ncontext";
    let prepared_stage = stage(dispatch_id.as_str(), /*generation*/ 1, exact_request);
    let original_stage_digest = prepared_stage.stage_digest();
    let original_request_digest = prepared_stage.provider_request_digest();
    let original_claim_digest;
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        assert_eq!(
            runtime.stage(prepared_stage.clone()).expect("stage"),
            ProviderBoundStageDispositionV2::Inserted
        );
        assert_metadata_only_state(temporary.path(), exact_request);
        let lease = runtime
            .claim_dispatch(
                &dispatch_id,
                /*expected_generation*/ 1,
                attempt_id.clone(),
                /*claimed_at_unix_ms*/ 100,
            )
            .expect("claim dispatch");
        assert_eq!(
            lease.disposition(),
            ProviderBoundDispatchDispositionV2::Claimed
        );
        assert_eq!(lease.exact_request_bytes(), exact_request);
        assert_eq!(lease.provider_request_digest(), original_request_digest);
        original_claim_digest = lease.claim_digest();
        assert_metadata_only_state(temporary.path(), exact_request);
        assert_eq!(
            runtime.claim_dispatch(
                &dispatch_id,
                /*expected_generation*/ 1,
                attempt_id.clone(),
                /*claimed_at_unix_ms*/ 101
            ),
            Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending)
        );
        assert_eq!(
            runtime.stage(prepared_stage),
            Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending)
        );
    }
    let reopened = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("reopen runtime");
    let snapshot = reopened
        .snapshot(&dispatch_id)
        .expect("snapshot")
        .expect("entry");
    assert_eq!(snapshot.stage_digest, original_stage_digest);
    assert_eq!(snapshot.provider_request_digest, original_request_digest);
    assert_eq!(snapshot.dispatch_attempt_id, Some(attempt_id.clone()));
    assert_eq!(snapshot.dispatch_claim_digest, Some(original_claim_digest));
    assert_eq!(
        reopened.claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 1,
            attempt_id.clone(),
            /*claimed_at_unix_ms*/ 999
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending)
    );
    assert_eq!(
        reopened
            .record_terminal_for_test(
                &dispatch_id,
                /*expected_generation*/ 1,
                &attempt_id,
                ContextDeliveryDispositionV2::Delivered,
                /*observed_unix_ms*/ 1000,
                digest("receipt:reopened:completed"),
            )
            .expect("settle recovered claim"),
        ProviderBoundTerminalDispositionV2::Recorded
    );
    assert_metadata_only_state(temporary.path(), exact_request);
    drop(reopened);
    let settled = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("reopen settled runtime");
    let terminal = settled
        .snapshot(&dispatch_id)
        .expect("snapshot")
        .expect("entry");
    assert_eq!(terminal.dispatch_claim_digest, Some(original_claim_digest));
    assert_eq!(
        terminal.terminal_disposition,
        Some(ContextDeliveryDispositionV2::Delivered)
    );
    assert_eq!(
        settled
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 2,
                b"next-request"
            ))
            .expect("new generation"),
        ProviderBoundStageDispositionV2::ReplacedGeneration
    );
}

#[test]
fn a_different_attempt_is_blocked_after_a_durable_claim() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:fence");
    let first_attempt = id("attempt:provider-bound:first");
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        runtime
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 7,
                b"request-seven",
            ))
            .expect("stage");
        runtime
            .claim_dispatch(
                &dispatch_id,
                /*expected_generation*/ 7,
                first_attempt,
                /*claimed_at_unix_ms*/ 700,
            )
            .expect("first claim");
    }

    let reopened = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("reopen runtime");
    assert_eq!(
        reopened.claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 7,
            id("attempt:provider-bound:blind-retry"),
            /*claimed_at_unix_ms*/ 701,
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending)
    );
}

#[test]
fn stage_is_idempotent_but_same_generation_mutation_is_rejected() {
    let runtime = AgentdProviderBoundPromptRuntimeV2::new();
    let dispatch_id = id("dispatch:provider-bound:idempotent");
    let first = stage(dispatch_id.as_str(), /*generation*/ 2, b"request-two");
    assert_eq!(
        runtime.stage(first.clone()).expect("insert"),
        ProviderBoundStageDispositionV2::Inserted
    );
    assert_eq!(
        runtime.stage(first).expect("repeat"),
        ProviderBoundStageDispositionV2::Unchanged
    );
    assert_eq!(
        runtime.stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 2,
            b"mutated-request"
        )),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::StageConflict)
    );
    assert_eq!(
        runtime.stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 1,
            b"older-request"
        )),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration)
    );
}

#[test]
fn indeterminate_terminal_blocks_generation_reuse_until_reconciled() {
    let runtime = AgentdProviderBoundPromptRuntimeV2::new();
    let dispatch_id = id("dispatch:provider-bound:reconcile");
    let attempt_id = id("attempt:provider-bound:reconcile");
    runtime
        .stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 3,
            b"request-three",
        ))
        .expect("stage");
    runtime
        .claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 3,
            attempt_id.clone(),
            /*claimed_at_unix_ms*/ 300,
        )
        .expect("claim");
    assert_eq!(
        runtime
            .record_terminal_for_test(
                &dispatch_id,
                /*expected_generation*/ 3,
                &attempt_id,
                ContextDeliveryDispositionV2::Indeterminate,
                /*observed_unix_ms*/ 301,
                digest("receipt:indeterminate"),
            )
            .expect("record indeterminate"),
        ProviderBoundTerminalDispositionV2::Recorded
    );
    assert_eq!(
        runtime.stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 4,
            b"request-four"
        )),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminatePending)
    );
    assert_eq!(
        runtime
            .record_terminal_for_test(
                &dispatch_id,
                /*expected_generation*/ 3,
                &attempt_id,
                ContextDeliveryDispositionV2::Delivered,
                /*observed_unix_ms*/ 302,
                digest("receipt:completed"),
            )
            .expect("reconcile terminal"),
        ProviderBoundTerminalDispositionV2::Reconciled
    );
    assert_eq!(
        runtime
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 4,
                b"request-four"
            ))
            .expect("advance generation"),
        ProviderBoundStageDispositionV2::ReplacedGeneration
    );
    let snapshot = runtime
        .snapshot(&dispatch_id)
        .expect("snapshot")
        .expect("entry");
    assert_eq!(snapshot.generation, 4);
    assert!(snapshot.dispatch_attempt_id.is_none());
    assert!(snapshot.terminal_disposition.is_none());
}

#[test]
fn terminal_write_is_idempotent_and_conflicting_terminal_is_rejected() {
    let runtime = AgentdProviderBoundPromptRuntimeV2::new();
    let dispatch_id = id("dispatch:provider-bound:terminal-idempotent");
    let attempt_id = id("attempt:provider-bound:terminal-idempotent");
    runtime
        .stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 1,
            b"terminal-request",
        ))
        .expect("stage");
    runtime
        .claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 1,
            attempt_id.clone(),
            /*claimed_at_unix_ms*/ 10,
        )
        .expect("claim");
    let receipt_digest = digest("terminal-receipt");
    assert_eq!(
        runtime
            .record_terminal_for_test(
                &dispatch_id,
                /*expected_generation*/ 1,
                &attempt_id,
                ContextDeliveryDispositionV2::NotDispatched,
                /*observed_unix_ms*/ 11,
                receipt_digest,
            )
            .expect("terminal"),
        ProviderBoundTerminalDispositionV2::Recorded
    );
    assert_eq!(
        runtime
            .record_terminal_for_test(
                &dispatch_id,
                /*expected_generation*/ 1,
                &attempt_id,
                ContextDeliveryDispositionV2::NotDispatched,
                /*observed_unix_ms*/ 11,
                receipt_digest,
            )
            .expect("repeat terminal"),
        ProviderBoundTerminalDispositionV2::Unchanged
    );
    assert_eq!(
        runtime.record_terminal_for_test(
            &dispatch_id,
            /*expected_generation*/ 1,
            &attempt_id,
            ContextDeliveryDispositionV2::Rejected,
            /*observed_unix_ms*/ 12,
            digest("conflicting-terminal"),
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::TerminalConflict)
    );
}

#[test]
fn stale_generation_cannot_claim_or_settle() {
    let runtime = AgentdProviderBoundPromptRuntimeV2::new();
    let dispatch_id = id("dispatch:provider-bound:stale");
    let attempt_id = id("attempt:provider-bound:stale");
    runtime
        .stage(stage(
            dispatch_id.as_str(),
            /*generation*/ 9,
            b"generation-nine",
        ))
        .expect("stage");
    assert_eq!(
        runtime.claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 8,
            attempt_id.clone(),
            /*claimed_at_unix_ms*/ 90
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration)
    );
    runtime
        .claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 9,
            attempt_id.clone(),
            /*claimed_at_unix_ms*/ 90,
        )
        .expect("current generation claim");
    assert_eq!(
        runtime.record_terminal_for_test(
            &dispatch_id,
            /*expected_generation*/ 8,
            &attempt_id,
            ContextDeliveryDispositionV2::Delivered,
            /*observed_unix_ms*/ 91,
            digest("stale-terminal"),
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::StaleGeneration)
    );
}

#[test]
fn corrupt_request_bytes_are_rejected_on_reopen() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:corrupt");
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        runtime
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 1,
                b"original-request",
            ))
            .expect("stage");
    }

    let state_path = temporary.path().join(STATE_FILE);
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&state_path).expect("read state"))
            .expect("decode state");
    value["entries"][0]["stage"]["exact_request_base64"] =
        serde_json::Value::String(STANDARD_NO_PAD.encode(b"tampered-request"));
    std::fs::write(
        &state_path,
        serde_json::to_vec(&value).expect("encode corruption"),
    )
    .expect("write corruption");

    assert!(matches!(
        AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path()),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch)
            | Err(AgentdProviderBoundPromptRuntimeErrorV2::StageDigestMismatch)
            | Err(AgentdProviderBoundPromptRuntimeErrorV2::CorruptState)
    ));
}

#[test]
fn a_second_process_owner_cannot_open_the_same_state_directory() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let first =
        AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path()).expect("first owner");
    assert!(matches!(
        AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path()),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::StateLocked)
    ));
    drop(first);
    AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path()).expect("lock released");
}

#[test]
fn synced_next_file_is_recovered_when_canonical_state_is_missing() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:next-recovery");
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        runtime
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 1,
                b"recover-next",
            ))
            .expect("stage");
    }
    let state_path = temporary.path().join(STATE_FILE);
    let next_path = temporary.path().join(NEXT_FILE);
    std::fs::rename(&state_path, &next_path).expect("simulate crash before rename");

    let recovered = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("recover next file");
    assert!(
        recovered
            .snapshot(&dispatch_id)
            .expect("snapshot")
            .is_some()
    );
    assert!(state_path.exists());
    assert!(!next_path.exists());
}

fn assert_metadata_only_state(directory: &std::path::Path, request: &[u8]) {
    let bytes = std::fs::read(directory.join(STATE_FILE)).expect("read durable state");
    let value: serde_json::Value = serde_json::from_slice(&bytes).expect("decode durable state");
    assert_eq!(value["schema"], serde_json::Value::from(RUNTIME_SCHEMA));
    assert!(!bytes.windows(request.len()).any(|window| window == request));
    let encoded = STANDARD_NO_PAD.encode(request);
    assert!(!String::from_utf8_lossy(&bytes).contains(&encoded));
    for entry in value["entries"].as_array().expect("entries") {
        let stored_stage = entry["stage"].as_object().expect("stored stage");
        assert!(!stored_stage.contains_key("exact_request_base64"));
        assert!(!stored_stage.contains_key("exact_request_bytes"));
        assert!(
            stored_stage["exact_request_bytes_len"]
                .as_u64()
                .expect("length")
                > 0
        );
        assert!(stored_stage.contains_key("provider_request_digest"));
        assert!(stored_stage.contains_key("stage_digest"));
    }
}

#[test]
fn unclaimed_recovery_requires_the_same_prepared_identity() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:restage");
    let exact_request = b"ordinary-request-to-rehydrate";
    let prepared_stage = stage(dispatch_id.as_str(), /*generation*/ 11, exact_request);
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        runtime.stage(prepared_stage.clone()).expect("stage");
        assert_metadata_only_state(temporary.path(), exact_request);
    }
    let reopened = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("reopen runtime");
    assert_eq!(
        reopened.claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 11,
            id("attempt:restage"),
            /*claimed_at_unix_ms*/ 110
        ),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::RecompileRequired)
    );
    assert!(
        reopened
            .snapshot(&dispatch_id)
            .expect("snapshot")
            .expect("entry")
            .dispatch_attempt_id
            .is_none()
    );
    assert_eq!(
        reopened.stage(prepared_stage.clone()).expect("rehydrate"),
        ProviderBoundStageDispositionV2::Rehydrated
    );
    assert_eq!(
        reopened.stage(prepared_stage).expect("idempotent restage"),
        ProviderBoundStageDispositionV2::Unchanged
    );
    let lease = reopened
        .claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 11,
            id("attempt:restage"),
            /*claimed_at_unix_ms*/ 111,
        )
        .expect("claim rehydrated request");
    assert_eq!(lease.exact_request_bytes(), exact_request);
    assert_metadata_only_state(temporary.path(), exact_request);
}

#[test]
fn valid_legacy_state_migrates_to_metadata_and_retains_request_identity() {
    let temporary = tempfile::tempdir().expect("tempdir");
    let dispatch_id = id("dispatch:provider-bound:migration");
    let request = b"legacy-fixture-request";
    let prepared = stage(dispatch_id.as_str(), /*generation*/ 4, request);
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .expect("open runtime");
        runtime.stage(prepared.clone()).expect("stage");
    }
    let path = temporary.path().join(STATE_FILE);
    let mut value: serde_json::Value =
        serde_json::from_slice(&std::fs::read(&path).expect("read")).expect("decode");
    value["schema"] = serde_json::Value::from(1);
    let stored = value["entries"][0]["stage"].as_object_mut().expect("stage");
    stored.remove("exact_request_bytes_len");
    stored.insert(
        "exact_request_base64".to_owned(),
        serde_json::Value::String(STANDARD_NO_PAD.encode(request)),
    );
    std::fs::write(&path, serde_json::to_vec(&value).expect("legacy encoding"))
        .expect("legacy fixture");
    let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
        .expect("migrate valid legacy record");
    assert_metadata_only_state(temporary.path(), request);
    let snapshot = runtime
        .snapshot(&dispatch_id)
        .expect("snapshot")
        .expect("entry");
    assert_eq!(snapshot.stage_digest, prepared.stage_digest());
    assert_eq!(
        snapshot.provider_request_digest,
        prepared.provider_request_digest()
    );
    assert_eq!(
        runtime
            .stage(prepared)
            .expect("supply validated request after migration"),
        ProviderBoundStageDispositionV2::Rehydrated
    );
    let lease = runtime
        .claim_dispatch(
            &dispatch_id,
            /*expected_generation*/ 4,
            id("attempt:migrated"),
            /*claimed_at_unix_ms*/ 400,
        )
        .expect("dispatch migrated stage");
    assert_eq!(lease.exact_request_bytes(), request);
}

#[test]
fn request_bearing_debug_values_expose_identity_and_lengths_only() {
    let request = b"ordinary-request-debug-marker";
    let prepared = stage(
        "dispatch:provider-bound:debug",
        /*generation*/ 1,
        request,
    );
    let rendered = format!("{prepared:?}");
    assert!(!rendered.contains(&format!("{request:?}")));
    assert!(!rendered.contains("ordinary-request-debug-marker"));
    assert!(rendered.contains("provider_request_digest"));
    let runtime = AgentdProviderBoundPromptRuntimeV2::new();
    runtime.stage(prepared).expect("stage");
    let lease = runtime
        .claim_dispatch(
            &id("dispatch:provider-bound:debug"),
            /*expected_generation*/ 1,
            id("attempt:debug"),
            /*claimed_at_unix_ms*/ 1,
        )
        .expect("claim");
    let rendered = format!("{lease:?}");
    assert!(!rendered.contains(&format!("{request:?}")));
    assert!(!rendered.contains("ordinary-request-debug-marker"));
    assert!(rendered.contains("exact_request_bytes_len"));
}

#[test]
fn corrupted_legacy_request_digest_is_rejected_without_migration()
-> Result<(), Box<dyn std::error::Error>> {
    let temporary = tempfile::tempdir()?;
    let dispatch_id = id("dispatch:provider-bound:legacy-corrupt");
    let request = b"legacy-fixture-request";
    let changed_request = b"legacy-fixture-requesx";
    assert_eq!(request.len(), changed_request.len());
    assert_ne!(
        Digest32::of_bytes(request),
        Digest32::of_bytes(changed_request)
    );
    {
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())?;
        assert_eq!(
            runtime.stage(stage(dispatch_id.as_str(), /*generation*/ 4, request))?,
            ProviderBoundStageDispositionV2::Inserted
        );
    }
    let path = temporary.path().join(STATE_FILE);
    let mut value: serde_json::Value = serde_json::from_slice(&std::fs::read(&path)?)?;
    assert_eq!(value["schema"], serde_json::Value::from(RUNTIME_SCHEMA));
    value["schema"] = serde_json::Value::from(1);
    let stored = value["entries"][0]["stage"]
        .as_object_mut()
        .ok_or("missing staged legacy fixture")?;
    stored.remove("exact_request_bytes_len");
    stored.insert(
        "exact_request_base64".to_owned(),
        serde_json::Value::String(STANDARD_NO_PAD.encode(changed_request)),
    );
    let corrupted = serde_json::to_vec(&value)?;
    std::fs::write(&path, &corrupted)?;

    assert!(matches!(
        AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path()),
        Err(AgentdProviderBoundPromptRuntimeErrorV2::RequestDigestMismatch)
    ));
    assert_eq!(std::fs::read(&path)?, corrupted);
    Ok(())
}

type DirectorySyncHook = Box<dyn FnOnce() -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2>>;

thread_local! {
    static AFTER_AVAILABILITY_CHECK: RefCell<Option<Box<dyn FnOnce()>>> =
        const { RefCell::new(/*value*/ None) };
    static BEFORE_DIRECTORY_SYNC: RefCell<Option<DirectorySyncHook>> =
        const { RefCell::new(/*value*/ None) };
}

pub(super) fn after_availability_check() {
    let hook = AFTER_AVAILABILITY_CHECK.with(|slot| slot.borrow_mut().take());
    if let Some(hook) = hook {
        hook();
    }
}

pub(super) fn before_directory_sync() -> Result<(), AgentdProviderBoundPromptRuntimeErrorV2> {
    let hook = BEFORE_DIRECTORY_SYNC.with(|slot| slot.borrow_mut().take());
    match hook {
        Some(hook) => hook(),
        None => Ok(()),
    }
}

#[test]
fn queued_access_rechecks_poison_before_mutation_or_snapshot() {
    for mutate in [false, true] {
        let temporary =
            tempfile::tempdir().unwrap_or_else(|error| panic!("create runtime directory: {error}"));
        let runtime = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .unwrap_or_else(|error| panic!("open runtime: {error}"));
        let dispatch_id = id("dispatch:queued-poison");
        let attempt_id = id("attempt:queued-poison");
        let later_id = id("dispatch:after-poison");
        let terminal_digest = digest("published-terminal-before-directory-sync");
        runtime
            .stage(stage(
                dispatch_id.as_str(),
                /*generation*/ 1,
                b"first request",
            ))
            .unwrap_or_else(|error| panic!("stage first request: {error}"));
        runtime
            .claim_dispatch(
                &dispatch_id,
                /*expected_generation*/ 1,
                attempt_id.clone(),
                /*claimed_at_unix_ms*/ 100,
            )
            .unwrap_or_else(|error| panic!("claim first request: {error}"));
        let mut expected = runtime
            .snapshot(&dispatch_id)
            .unwrap_or_else(|error| panic!("read initial claim: {error}"))
            .unwrap_or_else(|| panic!("initial claim missing"));
        expected.terminal_receipt_digest = Some(terminal_digest);
        expected.terminal_disposition = Some(ContextDeliveryDispositionV2::Delivered);

        let (writer_result, waiter_result) = std::thread::scope(|scope| {
            let (published, published_rx) = std::sync::mpsc::channel();
            let (release, release_rx) = std::sync::mpsc::channel();
            let runtime_ref = &runtime;
            let dispatch_ref = &dispatch_id;
            let attempt_ref = &attempt_id;
            let writer = scope.spawn(move || {
                BEFORE_DIRECTORY_SYNC.with(|slot| {
                    *slot.borrow_mut() = Some(Box::new(move || {
                        published
                            .send(())
                            .unwrap_or_else(|error| panic!("report published terminal: {error}"));
                        release_rx
                            .recv_timeout(Duration::from_secs(/*secs*/ 5))
                            .unwrap_or_else(|error| {
                                panic!("release directory sync failure: {error}")
                            });
                        Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminateDurability)
                    }));
                });
                runtime_ref.record_terminal_for_test(
                    dispatch_ref,
                    /*expected_generation*/ 1,
                    attempt_ref,
                    ContextDeliveryDispositionV2::Delivered,
                    /*observed_unix_ms*/ 200,
                    terminal_digest,
                )
            });
            published_rx
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .unwrap_or_else(|error| panic!("wait for real terminal rename: {error}"));

            let (checked, checked_rx) = std::sync::mpsc::channel();
            let later_ref = &later_id;
            let waiter = scope.spawn(move || {
                AFTER_AVAILABILITY_CHECK.with(|slot| {
                    *slot.borrow_mut() = Some(Box::new(move || {
                        checked
                            .send(())
                            .unwrap_or_else(|error| panic!("report initial availability: {error}"));
                    }));
                });
                if mutate {
                    runtime_ref
                        .stage(stage(
                            later_ref.as_str(),
                            /*generation*/ 1,
                            b"later request",
                        ))
                        .map(|_| ())
                } else {
                    runtime_ref.snapshot(dispatch_ref).map(|_| ())
                }
            });
            checked_rx
                .recv_timeout(Duration::from_secs(/*secs*/ 5))
                .unwrap_or_else(|error| panic!("wait for availability before state lock: {error}"));
            // The first writer still holds the state lock after its real rename.
            // The waiter has already passed its initial availability check.
            release
                .send(())
                .unwrap_or_else(|error| panic!("release terminal writer: {error}"));
            (
                writer
                    .join()
                    .unwrap_or_else(|_| panic!("terminal writer panicked")),
                waiter
                    .join()
                    .unwrap_or_else(|_| panic!("queued caller panicked")),
            )
        });
        assert_eq!(
            writer_result,
            Err(AgentdProviderBoundPromptRuntimeErrorV2::IndeterminateDurability)
        );
        assert_eq!(
            waiter_result,
            Err(AgentdProviderBoundPromptRuntimeErrorV2::ReopenRequired)
        );
        assert!(runtime.requires_reopen());
        drop(runtime);
        let reopened = AgentdProviderBoundPromptRuntimeV2::open_state_dir(temporary.path())
            .unwrap_or_else(|error| panic!("reopen published terminal: {error}"));
        assert_eq!(
            reopened
                .snapshot(&dispatch_id)
                .unwrap_or_else(|error| panic!("read preserved terminal: {error}")),
            Some(expected)
        );
        assert_eq!(
            reopened
                .snapshot(&later_id)
                .unwrap_or_else(|error| panic!("read refused mutation: {error}")),
            None
        );
    }
}
