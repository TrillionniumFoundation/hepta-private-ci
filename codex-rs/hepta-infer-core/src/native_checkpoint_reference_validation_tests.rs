//! Exercise state reachability through real content-addressed checkpoints.
use super::super::super::ndu_evidence;
use super::*;
use pretty_assertions::assert_eq;
use std::path::Path;

fn assert_readdressed_checkpoint_rejected(
    journal_path: &Path,
    wal: &[u8],
    reference: &Event,
    checkpoint_path: &Path,
    changed: &NativeCheckpoint,
    expected: Error,
) {
    let bytes = serde_json::to_vec(changed).unwrap();
    let digest = sha256_hex(b"hepta.inference-control.checkpoint.v1\0", &bytes);
    let changed_path = checkpoint_path
        .parent()
        .unwrap()
        .join(format!("{digest}.json"));
    write_content_addressed(&changed_path, &bytes).unwrap();
    let mut changed_reference = reference.clone();
    let Event::CheckpointReference {
        checkpoint_path,
        checkpoint_digest,
        ..
    } = &mut changed_reference
    else {
        unreachable!();
    };
    *checkpoint_path = changed_path.to_str().unwrap().to_owned();
    *checkpoint_digest = digest;
    let changed_wal = replace_reference(wal, &changed_reference);
    std::fs::write(journal_path, &changed_wal).unwrap();

    // The exact reference must fail before installing any partial native owner.
    let mut native = NativeJournal::default();
    assert_eq!(native.apply(changed_reference).unwrap_err(), expected);
    assert!(native.records.is_empty());
    assert!(native.ndu_final_use.is_empty());
    assert_eq!(native.maximum_in_flight, None);
    assert_eq!(native.in_flight_count, 0);
    assert_eq!(native.pending_headroom_bytes, 0);
    assert_eq!(native.checkpoint_generation, 0);
    assert_eq!(native.archive_chain_digest, None);
    assert_eq!(native.checkpoint_digest, None);

    let error = match DurableInferenceControl::open(journal_path, /*capacity*/ 8) {
        Ok(_) => panic!("unreachable checkpoint state was admitted"),
        Err(error) => error,
    };
    assert_eq!(error, expected);
    assert_eq!(std::fs::read(journal_path).unwrap(), changed_wal);
    assert_eq!(std::fs::read(&changed_path).unwrap(), bytes);
    std::fs::write(journal_path, wal).unwrap();
}

#[test]
fn modern_reference_rejects_reserved_cancellation_and_missing_limit_before_install() {
    let path = path("reference-reserved-reachability");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("reserved"), /*maximum_in_flight*/ 1)
        .unwrap();
    let expected = control.native_record("reserved").unwrap().clone();
    control.compact_native_journal().unwrap();
    let (wal, reference, checkpoint_path, bytes) = checkpoint_image(&control);
    let original: NativeCheckpoint = serde_json::from_slice(&bytes).unwrap();
    drop(control);

    let mut cancelled = original.clone();
    cancelled
        .records
        .get_mut("reserved")
        .unwrap()
        .cancel_requested = true;
    assert_readdressed_checkpoint_rejected(
        &path,
        &wal,
        &reference,
        &checkpoint_path,
        &cancelled,
        Error::CorruptJournal("native checkpoint without dispatch"),
    );
    let mut missing_limit = original;
    missing_limit.maximum_in_flight = None;
    assert_readdressed_checkpoint_rejected(
        &path,
        &wal,
        &reference,
        &checkpoint_path,
        &missing_limit,
        Error::CorruptJournal("native checkpoint limit"),
    );
    assert_eq!(std::fs::read(&checkpoint_path).unwrap(), bytes);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("reserved"), Some(&expected));
    assert_eq!(reopened.native.maximum_in_flight, Some(1));
    assert_eq!(reopened.native.in_flight_count, 1);
}

#[test]
fn modern_reference_rejects_impossible_retained_ndu_owner_revision() {
    let path = path("reference-ndu-reachability");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    control
        .reserve_native(request("ndu"), /*maximum_in_flight*/ 1)
        .unwrap();
    let original_owner = control.dispatch_native("ndu", dispatch()).unwrap();
    let body = serde_json::json!({
        "schema": "hepta.native-generation.ndu-final-use.v1",
        "native_request_id": "ndu",
        "owner_record_digest": native_ndu_record_digest_v1(&original_owner).unwrap().to_string(),
    })
    .to_string();
    let evidence = control.record_native_ndu_final_use("ndu", body).unwrap();
    let expected = control.native_started("ndu", "turn-1".into()).unwrap();
    control.compact_native_journal().unwrap();
    let (wal, reference, checkpoint_path, bytes) = checkpoint_image(&control);
    let mut changed: NativeCheckpoint = serde_json::from_slice(&bytes).unwrap();
    drop(control);

    let saved = changed.ndu_final_use.get_mut("ndu").unwrap();
    assert_eq!(saved.owner_record, original_owner);
    assert_eq!(saved.owner_record.revision, 2);
    // Reserve plus Dispatch cannot have revision one. Rebind every data digest,
    // so neither a stale content address nor a mismatched evidence hash masks it.
    saved.owner_record.revision = 1;
    saved.evidence.owner_record_digest = native_ndu_record_digest_v1(&saved.owner_record)
        .unwrap()
        .to_string();
    let mut body: serde_json::Value = serde_json::from_str(&saved.evidence.evidence_json).unwrap();
    body["owner_record_digest"] = serde_json::json!(saved.evidence.owner_record_digest);
    saved.evidence.evidence_json = serde_json::to_string(&body).unwrap();
    saved.evidence.evidence_digest = ndu_evidence::evidence_digest(&saved.evidence).to_string();
    ndu_evidence::require_dispatch(&saved.owner_record).unwrap();
    ndu_evidence::validate_body(&saved.evidence).unwrap();
    assert_readdressed_checkpoint_rejected(
        &path,
        &wal,
        &reference,
        &checkpoint_path,
        &changed,
        Error::CorruptJournal("native checkpoint revision"),
    );
    assert_eq!(std::fs::read(&checkpoint_path).unwrap(), bytes);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(reopened.native_record("ndu"), Some(&expected));
    assert_eq!(
        reopened.native_ndu_final_use("ndu").unwrap(),
        Some(&evidence)
    );
    assert_eq!(
        reopened
            .native
            .ndu_final_use
            .get("ndu")
            .unwrap()
            .owner_record,
        original_owner
    );
}

#[test]
fn modern_reference_roundtrips_all_six_states_and_complete_prepared_input() {
    for state in [
        NativeReservationState::Reserved,
        NativeReservationState::Dispatching,
        NativeReservationState::Running,
        NativeReservationState::Cancelling,
        NativeReservationState::Indeterminate,
        NativeReservationState::Released,
    ] {
        let path = path(&format!("reference-state-{state:?}"));
        let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        if state == NativeReservationState::Reserved {
            let input = NativePreparedInputV2 {
                schema_version: 2,
                prompt: "the original admitted prompt".into(),
                context_query: Some("retained context".into()),
                agentd_socket: path.with_extension("sock"),
                timeout_ms: 1000,
                intelligence: Some(NativeIntelligenceInputBindingV2 {
                    snapshot: NativeRunSnapshotV2 {
                        run_id: "retained-run".into(),
                        request_digest: "1".repeat(/*n*/ 64),
                        objective_digest: "2".repeat(/*n*/ 64),
                        body_digest: "3".repeat(/*n*/ 64),
                        artifact_set_digest: "4".repeat(/*n*/ 64),
                        authority_epoch: 5,
                        generation: 6,
                        fence_digest: "5".repeat(/*n*/ 64),
                        deadline_ms: 1000,
                    },
                    expected_revision: 7,
                    context_digest: "6".repeat(/*n*/ 64),
                    envelope_digest: "7".repeat(/*n*/ 64),
                }),
            };
            let mut prepared_request = request("owner");
            prepared_request.payload_digest = input.payload_digest().unwrap();
            control
                .reserve_native_prepared_v2(prepared_request, /*maximum_in_flight*/ 1, input)
                .unwrap();
        } else {
            control
                .reserve_native(request("owner"), /*maximum_in_flight*/ 1)
                .unwrap();
        }
        match state {
            NativeReservationState::Reserved => {}
            NativeReservationState::Released => {
                control
                    .stop_native_before_dispatch("owner", "known pre-effect stop".into())
                    .unwrap();
            }
            _ => {
                control.dispatch_native("owner", dispatch()).unwrap();
                if state != NativeReservationState::Dispatching {
                    control.native_started("owner", "turn-1".into()).unwrap();
                }
                if state == NativeReservationState::Cancelling {
                    control.cancel_native("owner").unwrap();
                }
                if state == NativeReservationState::Indeterminate {
                    control
                        .settle_native(
                            "owner",
                            output(NativeRunStatus::Indeterminate, /*tokens*/ None),
                        )
                        .unwrap();
                }
            }
        }
        assert_eq!(control.native_record("owner").unwrap().state, state);
        let records = control.native.records.clone();
        let in_flight = control.native.in_flight_count;
        let headroom = control.native.pending_headroom_bytes;
        let receipt = control.compact_native_journal().unwrap();
        let (wal, _, _, _) = checkpoint_image(&control);
        drop(control);
        let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
        assert_eq!(reopened.native.records, records);
        assert_eq!(reopened.native.maximum_in_flight, Some(1));
        assert_eq!(reopened.native.in_flight_count, in_flight);
        assert_eq!(reopened.native.pending_headroom_bytes, headroom);
        assert_eq!(reopened.native.checkpoint_generation, receipt.generation);
        assert_eq!(held_journal_bytes(&reopened.file).unwrap(), wal);
    }
}

#[test]
fn modern_reference_roundtrips_empty_unconfigured_owner() {
    let path = path("reference-empty-owner");
    let mut control = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert_eq!(control.native.maximum_in_flight, None);
    let receipt = control.compact_native_journal().unwrap();
    let (wal, _, _, _) = checkpoint_image(&control);
    drop(control);
    let reopened = DurableInferenceControl::open(&path, /*capacity*/ 8).unwrap();
    assert!(reopened.native.records.is_empty());
    assert!(reopened.native.ndu_final_use.is_empty());
    assert_eq!(reopened.native.maximum_in_flight, None);
    assert_eq!(reopened.native.in_flight_count, 0);
    assert_eq!(reopened.native.pending_headroom_bytes, 0);
    assert_eq!(reopened.native.checkpoint_generation, receipt.generation);
    assert_eq!(held_journal_bytes(&reopened.file).unwrap(), wal);
}
