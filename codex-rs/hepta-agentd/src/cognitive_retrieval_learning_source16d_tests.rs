use super::*;

use codex_hepta_learning_ledger::LedgerAnchor;
use codex_hepta_learning_ledger::LedgerRecovery;

fn sink() -> (tempfile::TempDir, CognitiveRetrievalLearningSink) {
    let (temp, current) = super::sink();
    let writer = current.writer.into_inner().expect("owned writer");
    (
        temp,
        CognitiveRetrievalLearningSink::new_source16d_v1(writer),
    )
}

fn reopen_sink(path: &std::path::Path, anchor: LedgerAnchor) -> CognitiveRetrievalLearningSink {
    let binding = digest("agentd-retrieval-learning");
    let open = |name| {
        OpenOptions::new()
            .read(true)
            .write(true)
            .open(path.join(name))
            .expect("existing owned file")
    };
    let ledger = DurableLedger::recover(
        open("learning.ledger"),
        binding,
        128,
        LedgerRecovery::Acknowledged(anchor),
    )
    .expect("recover with independently retained witness");
    let witness = LedgerWitnessStore::recover(open("learning.witness"), binding)
        .expect("recover original witness");
    let ledger_directory = open_directory_for_sync(path).expect("ledger directory");
    let witness_directory = open_directory_for_sync(path).expect("witness directory");
    let writer = LedgerWriter::from_durable(
        ledger,
        witness,
        activated_trust(),
        &ledger_directory,
        &witness_directory,
    )
    .expect("recovered product writer");
    CognitiveRetrievalLearningSink::new_source16d_v1(writer)
}

#[test]
fn same_rpc_and_observation_replays_idempotently() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    let first = sink
        .append_source16d_observation(&owner(), 1, 77, &observation)
        .expect("first append");
    let second = sink
        .append_source16d_observation(&owner(), 1, 77, &observation)
        .expect("replay");
    assert_eq!(first.disposition, AppendDisposition::Appended);
    assert_eq!(second.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(first.event_digest, second.event_digest);
    let snapshot = sink
        .writer
        .lock()
        .expect("lock")
        .snapshot()
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 1);
}

#[test]
fn same_rpc_with_different_assignment_is_identity_conflict() {
    let (_temp, sink) = sink();
    sink.append_source16d_observation(&owner(), 1, 88, &observation("packet-a"))
        .expect("first append");
    assert!(
        sink.append_source16d_observation(&owner(), 1, 88, &observation("packet-b"))
            .is_err()
    );
    let snapshot = sink
        .writer
        .lock()
        .expect("lock")
        .snapshot()
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 1);
}

#[test]
fn different_rpc_ids_create_distinct_assignment_records() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    sink.append_source16d_observation(&owner(), 1, 1, &observation)
        .expect("first");
    sink.append_source16d_observation(&owner(), 1, 2, &observation)
        .expect("second");
    let snapshot = sink
        .writer
        .lock()
        .expect("lock")
        .snapshot()
        .expect("snapshot");
    assert_eq!(snapshot.records().len(), 2);
}

#[test]
fn historical_assignment_retry_keeps_original_predecessor_after_later_appends() {
    let (_temp, sink) = sink();
    let observation = observation("packet");
    let first = sink
        .append_source16d_observation(&owner(), 1, 1, &observation)
        .expect("first");
    for request in 2..=64 {
        sink.append_source16d_observation(&owner(), 1, request, &observation)
            .expect("later");
    }
    let before = sink
        .writer
        .lock()
        .expect("lock")
        .witness_frontier()
        .expect("frontier");
    let retry = sink
        .append_source16d_observation(&owner(), 1, 1, &observation)
        .expect("historical retry");
    assert_eq!(retry.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(retry.sequence, first.sequence);
    assert_eq!(retry.event_digest, first.event_digest);
    assert_eq!(retry.chain_digest, first.chain_digest);
    let writer = sink.writer.lock().expect("lock");
    assert_eq!(writer.witness_frontier().expect("frontier"), before);
    assert_eq!(writer.snapshot().expect("snapshot").records().len(), 64);
}

#[test]
fn indexed_historical_identity_does_not_accept_changed_assignment() {
    let (_temp, sink) = sink();
    sink.append_source16d_observation(&owner(), 1, 1, &observation("packet-a"))
        .expect("first");
    sink.append_source16d_observation(&owner(), 1, 2, &observation("packet-b"))
        .expect("later");
    let before = sink
        .writer
        .lock()
        .expect("lock")
        .witness_frontier()
        .expect("frontier");
    assert!(
        sink.append_source16d_observation(&owner(), 1, 1, &observation("replacement"))
            .is_err()
    );
    let writer = sink.writer.lock().expect("lock");
    assert_eq!(writer.witness_frontier().expect("frontier"), before);
    assert_eq!(writer.snapshot().expect("snapshot").records().len(), 2);
}

fn append_response(
    sink: &CognitiveRetrievalLearningSink,
    observation: &RetrievalAssignmentObservationV1,
    request_id: u64,
) -> Result<AppendReceipt, String> {
    sink.append_context_evidence(RetrievalPreparationRequestV1 {
        owner: &owner(),
        body_generation: 1,
        request_id,
        observation,
        prepared_candidates: &observation.selected_candidates,
        prepared_context_digest: Some(digest("exact-response")),
        downstream_policy_digest: Some(digest("downstream-policy")),
        delivery_propensity: ProbabilityQ32::ONE,
    })
}

#[test]
fn default_profile_stays_unexposed_and_rejects_the_explicit_legacy_method() {
    let (_temp, current) = super::sink();
    let observation = observation("profile-boundary");
    append_response(&current, &observation, 701).expect("current preparation");
    assert!(
        current
            .append_source16d_observation(&owner(), 1, 702, &observation)
            .is_err()
    );
    let writer = current.writer.lock().expect("writer");
    let snapshot = writer.snapshot().expect("snapshot");
    assert_eq!(snapshot.records().len(), 1);
    let LedgerEvent::RetrievalPrepared(prepared) = &snapshot.records()[0].event else {
        panic!("default product profile changed event kind");
    };
    assert!(!prepared.assignment.context_exposed);
    assert!(prepared.assignment.delivered_candidate_indices.is_empty());
    assert_eq!(prepared.assignment.published_context_digest, None);
    assert_eq!(prepared.prepared_candidate_indices, vec![0]);
    assert_eq!(
        prepared.prepared_context_digest,
        Some(digest("exact-response"))
    );
}

#[test]
fn explicit_source_history_reopens_without_becoming_native_delivery() {
    use crate::retrieval_delivery::RetrievalNativeBindingV1;
    use codex_hepta_agent_components::infer_core::durable_control::DurableInferenceControl;
    use codex_hepta_agent_components::infer_core::durable_control::native::NativeDispatch;
    use codex_hepta_agent_components::infer_core::durable_control::native::NativeRequest;
    use serde_json::json;

    let (temp, original) = sink();
    let observation = observation("source-profile-reopen");
    let first = append_response(&original, &observation, 703).expect("source assignment");
    let legacy = only_assignment(&original);
    assert!(legacy.context_exposed);
    assert_eq!(legacy.delivered_candidate_indices, vec![0]);
    assert_eq!(
        legacy.published_context_digest,
        Some(digest("exact-response"))
    );
    let anchor = original
        .writer
        .lock()
        .expect("writer")
        .witness_frontier()
        .expect("independently retained witness")
        .anchor;
    drop(original);

    let ledger_before = std::fs::read(temp.path().join("learning.ledger")).expect("ledger bytes");
    let witness_before =
        std::fs::read(temp.path().join("learning.witness")).expect("witness bytes");
    let recovered = reopen_sink(temp.path(), anchor);
    assert_eq!(only_assignment(&recovered), legacy);
    let replay = append_response(&recovered, &observation, 703).expect("historical retry");
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, first.sequence);
    assert_eq!(replay.event_digest, first.event_digest);
    assert_eq!(replay.chain_digest, first.chain_digest);
    assert!(append_response(&recovered, &super::observation("changed-assignment"), 703).is_err());
    assert_eq!(only_assignment(&recovered), legacy);

    let binding = RetrievalNativeBindingV1 {
        request_id: "native-source-history".to_string(),
        principal_id: "principal".to_string(),
        worker_generation: 7,
    };
    let journal_path = temp.path().join("native.journal");
    let mut native = DurableInferenceControl::open(&journal_path, 16).expect("native owner");
    native
        .reserve_native(
            NativeRequest {
                request_id: binding.request_id.clone(),
                principal_id: binding.principal_id.clone(),
                worker_generation: binding.worker_generation,
                model: "model".to_string(),
                payload_digest: digest("payload").to_string(),
            },
            2,
        )
        .expect("reserve actual native request");
    let dispatch: NativeDispatch = serde_json::from_value(json!({
        "thread_id": "thread", "model_provider": "provider",
        "context_digest": digest("additional-context").to_string(),
        "owner_context_digest": digest("exact-response").to_string(),
    }))
    .expect("actual native dispatch");
    native
        .dispatch_native(&binding.request_id, dispatch)
        .expect("write-ahead dispatch");
    native
        .native_started(&binding.request_id, "turn".to_string())
        .expect("durable native start");
    let error = recovered
        .native_delivery_receipt(&legacy.record_id, &binding, &native)
        .expect_err("tag-9 is not a preparation even with a matching real native owner");
    assert_eq!(
        error,
        "record is not a current-profile tag-12 retrieval preparation"
    );
    drop(native);
    let native = DurableInferenceControl::open(&journal_path, 16).expect("reopen native owner");
    assert_eq!(
        recovered
            .native_delivery_receipt(&legacy.record_id, &binding, &native)
            .expect_err("restart must not promote historical exposure"),
        error
    );
    // Windows denies a second file handle while this writer owns the lock.
    // Complete all receipt/replay checks before releasing the real owner.
    drop(recovered);
    assert_eq!(
        std::fs::read(temp.path().join("learning.ledger")).expect("ledger bytes"),
        ledger_before
    );
    assert_eq!(
        std::fs::read(temp.path().join("learning.witness")).expect("witness bytes"),
        witness_before
    );
}

#[test]
fn explicit_source_rejection_does_not_fall_back_to_a_current_preparation() {
    let (_temp, source) = sink();
    let observation = observation("invalid-source-response");
    assert!(
        source
            .append_context_evidence(RetrievalPreparationRequestV1 {
                owner: &owner(),
                body_generation: 1,
                request_id: 704,
                observation: &observation,
                prepared_candidates: &observation.selected_candidates,
                prepared_context_digest: None,
                downstream_policy_digest: None,
                delivery_propensity: ProbabilityQ32::ONE,
            })
            .is_err()
    );
    assert!(
        source
            .writer
            .lock()
            .expect("writer")
            .snapshot()
            .expect("snapshot")
            .records()
            .is_empty()
    );
}
