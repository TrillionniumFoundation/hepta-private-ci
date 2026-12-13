//! Actual durable ledger and witness files with one intentionally lagging ACK.
//! The crash image is reconstructed from two closed fixture owners. No test
//! mutates an open file or requires a legacy raw-event writer.
use super::*;

fn record_decision(
    owner: &mut LedgerWriter,
    state: &str,
    selected: &str,
) -> CandidateSetCompletenessReceiptV1 {
    let mut request = decision();
    let key = format!("{state}.{selected}");
    request.record_id = id(&format!("{key}.record"));
    request.episode_id = id(&format!("{key}.episode"));
    request.selected_candidate_id = id(selected);
    request.candidate_ids = vec![id("fast"), id("read"), id("abstain")];
    request.completeness.candidate_count = 3;
    request.completeness.set_id = id(&key);
    request.completeness.state_digest = digest(state);
    request.completeness.candidates_digest = candidate_ids_digest_v2(&request.candidate_ids);
    request.completeness.canonical_order_digest = candidate_order_digest_v2(&request.candidate_ids);
    let completeness = request.completeness.clone();
    let evidence = sign(
        owner.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request).unwrap(),
    );
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner.append_decision(head, request, &evidence, 50).unwrap();
    completeness
}

fn observed(
    owner: &LedgerWriter,
    state: &str,
    action: &str,
) -> (AuthenticatedOutcomeV1, SignedLearningEvidenceV1) {
    let key = format!("{state}.{action}");
    let mut result = outcome(
        &format!("{key}.observed"),
        &format!("{key}.result"),
        None,
        31,
    );
    result.episode_id = id(&format!("{key}.episode"));
    let evidence = sign(
        owner.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&result),
    );
    (result, evidence)
}

fn append_pair(
    owner: &mut LedgerWriter,
    state: &str,
    action: &str,
) -> CandidateSetCompletenessReceiptV1 {
    let receipt = record_decision(owner, state, action);
    let (result, evidence) = observed(owner, state, action);
    let head = owner.witness_frontier().unwrap().anchor.chain_digest;
    owner.append_outcome(head, result, &evidence, 50).unwrap();
    receipt
}

fn evaluator(owner: &LedgerWriter, data: &DatasetSnapshotReceiptV3) -> SignedLearningEvidenceV1 {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: data.snapshot.snapshot_id.clone(),
        objective_digest: data.snapshot.objective_digest,
        inclusion_policy_digest: data.inclusion_policy_digest,
    };
    let payload = dataset_freeze_signing_payload_v2(&owner.snapshot().unwrap(), &plan).unwrap();
    sign(
        owner.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    )
}

fn axis() -> TerminalCellProfileV1 {
    let mut plan = profile(1);
    plan.action_ids = vec![id("fast"), id("read")];
    plan
}

#[test]
fn v4_unacknowledged_last_outcome_refused_until_exact_replay() {
    let fixture = Fixture::new();
    let crash = Fixture::new();
    let mut owner = fixture.writer_with_limit(64);
    let receipts = [
        append_pair(&mut owner, "easy", "fast"),
        append_pair(&mut owner, "easy", "read"),
        append_pair(&mut owner, "hard", "fast"),
        record_decision(&mut owner, "hard", "read"),
    ];
    let seven = owner.witness_frontier().unwrap();
    assert_eq!(seven.anchor.sequence, 7);
    drop(owner);
    std::fs::copy(fixture.root.join("witness"), crash.root.join("witness")).unwrap();
    let mut owner = fixture.recover_writer(64, seven);
    let (result, evidence) = observed(&owner, "hard", "read");
    let last = owner
        .append_outcome(seven.anchor.chain_digest, result.clone(), &evidence, 50)
        .unwrap();
    let eight = owner.witness_frontier().unwrap();
    assert_eq!(eight.anchor.sequence, 8);
    let data = freeze(&owner, "v4.cut");
    let signed_cut = evaluator(&owner, &data);
    let frozen = freeze_executable_terminal_cell_from_owner_v4(
        &owner,
        &data,
        axis(),
        &receipts,
        &signed_cut,
        50,
    )
    .unwrap();
    let prefix = frozen.witnessed_prefix_v4().unwrap();
    assert_eq!(prefix.anchor(), eight.anchor);
    let expected = fit_terminal_cell_from_owner_v1(&owner, frozen.clone(), 50).unwrap();
    drop(owner);
    std::fs::copy(fixture.root.join("ledger"), crash.root.join("ledger")).unwrap();
    // The last Outcome exists, appears in the active frozen dataset and is
    // readable through the older source API, but only seven records are ACKed.
    let mut lagged = crash.recover_writer(64, seven);
    assert_eq!(freeze(&lagged, "v4.cut"), data);
    assert_eq!(lagged.read_dataset_records(&data, 50).unwrap().len(), 8);
    let historical = lagged
        .historical_outcome_receipt(seven.anchor.chain_digest, &result, &evidence)
        .unwrap()
        .unwrap();
    assert_eq!(
        historical.state,
        HistoricalAppendStateV1::LedgerCommittedUnacknowledged
    );
    assert_eq!(historical.append.event_digest, last.event_digest);
    assert!(matches!(
        freeze_executable_terminal_cell_from_owner_v4(
            &lagged,
            &data,
            axis(),
            &receipts,
            &signed_cut,
            50
        ),
        Err(TerminalCellError::Ledger(ProductionLedgerError::WitnessLag))
    ));
    assert!(matches!(
        fit_terminal_cell_from_owner_v1(&lagged, frozen.clone(), 50),
        Err(TerminalCellError::Ledger(ProductionLedgerError::WitnessLag))
    ));
    assert!(matches!(
        prefix.read_records(&lagged, &data, 50),
        Err(TerminalCellError::Ledger(ProductionLedgerError::WitnessLag))
    ));
    assert!(
        lagged
            .append_outcome(last.chain_digest, result.clone(), &evidence, 50)
            .is_err()
    );
    assert_eq!(lagged.witness_frontier().unwrap(), seven);
    let replay = lagged
        .append_outcome(seven.anchor.chain_digest, result, &evidence, 50)
        .unwrap();
    assert_eq!(replay.disposition, AppendDisposition::IdempotentReplay);
    assert_eq!(replay.sequence, last.sequence);
    assert_eq!(replay.event_digest, last.event_digest);
    assert_eq!(lagged.witness_frontier().unwrap(), eight);
    assert_eq!(prefix.read_records(&lagged, &data, 50).unwrap().len(), 8);
    assert_eq!(
        fit_terminal_cell_from_owner_v1(&lagged, frozen.clone(), 50).unwrap(),
        expected
    );
    // Prefix validation is not a blanket current-head equality check.
    append_pair(&mut lagged, "later", "read");
    let old_cut = freeze_executable_terminal_cell_from_owner_v4(
        &lagged,
        &data,
        axis(),
        &receipts,
        &signed_cut,
        50,
    )
    .unwrap();
    assert_eq!(
        fit_terminal_cell_from_owner_v1(&lagged, old_cut, 50).unwrap(),
        expected
    );
    assert_eq!(
        fit_terminal_cell_from_owner_v1(&lagged, frozen.clone(), 50).unwrap(),
        expected
    );
    // A current correction invalidates both the old freeze and final use.
    let mut correction = outcome(
        "corrected.record",
        "corrected.result",
        Some("hard.read.result"),
        15,
    );
    correction.episode_id = id("hard.read.episode");
    let signed = sign(
        lagged.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&correction),
    );
    let head = lagged.witness_frontier().unwrap().anchor.chain_digest;
    lagged
        .append_outcome(head, correction, &signed, 50)
        .unwrap();
    assert!(prefix.read_records(&lagged, &data, 50).is_err());
    assert!(fit_terminal_cell_from_owner_v1(&lagged, frozen, 50).is_err());
}

#[test]
fn v4_equal_active_event_set_different_order_is_not_same_witnessed_cut() {
    let a = Fixture::new();
    let b = Fixture::new();
    let mut first = a.writer_with_limit(64);
    let mut second = b.writer_with_limit(64);
    let mut receipts = Vec::new();
    for sensor in ["easy", "hard"] {
        receipts.push(append_pair(&mut first, sensor, "fast"));
        receipts.push(append_pair(&mut first, sensor, "read"));
        append_pair(&mut second, sensor, "read");
        append_pair(&mut second, sensor, "fast");
    }
    let data = freeze(&first, "v4.equal-set");
    let signed_cut = evaluator(&first, &data);
    let first_head = first.witness_frontier().unwrap().anchor;
    let second_head = second.witness_frontier().unwrap().anchor;
    assert_eq!(first_head.sequence, second_head.sequence);
    assert_ne!(first_head.chain_digest, second_head.chain_digest);
    assert_eq!(second.read_dataset_records(&data, 50).unwrap().len(), 8);
    let frozen = freeze_executable_terminal_cell_from_owner_v4(
        &first,
        &data,
        axis(),
        &receipts,
        &signed_cut,
        50,
    )
    .unwrap();
    assert!(matches!(
        fit_terminal_cell_from_owner_v1(&second, frozen, 50),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Binding(
            "source prefix changed"
        )))
    ));
    assert!(matches!(
        freeze_executable_terminal_cell_from_owner_v4(
            &second,
            &data,
            axis(),
            &receipts,
            &signed_cut,
            50
        ),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Binding(
            "source prefix changed"
        )))
    ));
    let own = freeze(&second, "v4.equal-set");
    let valid = freeze_executable_terminal_cell_from_owner_v4(
        &second,
        &own,
        axis(),
        &receipts,
        &evaluator(&second, &own),
        50,
    )
    .unwrap();
    assert_eq!(
        fit_terminal_cell_from_owner_v1(&second, valid, 50)
            .unwrap()
            .cells
            .len(),
        4
    );
}

#[test]
fn v4_rejects_self_consistent_subset_and_changed_freeze_policy() {
    let fixture = Fixture::new();
    let mut owner = fixture.writer_with_limit(64);
    let receipts = [
        append_pair(&mut owner, "easy", "fast"),
        append_pair(&mut owner, "easy", "read"),
        append_pair(&mut owner, "hard", "fast"),
        append_pair(&mut owner, "hard", "read"),
    ];
    // Keep a complete 2 x 2 grid but omit another active episode of this
    // objective. Its signed capture is terminal and cannot be silently dropped.
    let initial = freeze(&owner, "prior");
    let more = append_pair(&mut owner, "later", "read");
    let data = freeze(&owner, "v4.complete");
    let evidence = evaluator(&owner, &data);
    let original = DatasetFreezeRequestV1 {
        snapshot_id: data.snapshot.snapshot_id.clone(),
        producer: data.producer.clone(),
        ledger_head_digest: data.snapshot.ledger_head_digest,
        objective_digest: data.snapshot.objective_digest,
        eligible_frontier: data.snapshot.eligible_frontier,
        outcome_watermark: data.snapshot.outcome_watermark,
        correction_cut_digest: data.correction_cut_digest,
        revocation_cut_digest: data.revocation_cut_digest,
        inclusion_policy_digest: data.inclusion_policy_digest,
        source_record_digests: data.snapshot.source_record_digests.clone(),
        pending_outcomes: data.snapshot.pending_outcomes,
        censored_outcomes: data.snapshot.censored_outcomes,
    };
    let mut smaller = original.clone();
    smaller.source_record_digests = initial.snapshot.source_record_digests;
    let subset = freeze_dataset_receipt_v3(smaller, 50).unwrap();
    assert_eq!(owner.read_dataset_records(&subset, 50).unwrap().len(), 8);
    assert!(matches!(
        freeze_executable_terminal_cell_from_owner_v4(
            &owner,
            &subset,
            axis(),
            &receipts,
            &evidence,
            50
        ),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Dataset(
            DatasetReceiptError::LedgerSourceSetMismatch
        )))
    ));
    let mut full = receipts.to_vec();
    full.push(more);
    let mut changed = original.clone();
    changed.inclusion_policy_digest = digest("changed-inclusion");
    let changed = freeze_dataset_receipt_v3(changed, 50).unwrap();
    assert!(matches!(
        freeze_executable_terminal_cell_from_owner_v4(
            &owner,
            &changed,
            axis(),
            &full,
            &evidence,
            50
        ),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Evidence(
            _
        )))
    ));
    let mut replaced = original;
    replaced.producer.principal_id = id("alternate-evaluator");
    let replaced = freeze_dataset_receipt_v3(replaced, 50).unwrap();
    assert!(matches!(
        freeze_executable_terminal_cell_from_owner_v4(
            &owner,
            &replaced,
            axis(),
            &full,
            &evidence,
            50
        ),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Binding(
            "terminal projection producer"
        )))
    ));
    let frozen =
        freeze_executable_terminal_cell_from_owner_v4(&owner, &data, axis(), &full, &evidence, 50)
            .unwrap();
    let prefix = frozen.witnessed_prefix_v4().unwrap();
    assert_eq!(prefix.read_records(&owner, &data, 50).unwrap().len(), 10);
    assert!(prefix.read_records(&owner, &subset, 50).is_err());
    // Evaluator evidence expires at 90 before its principal expires at 100.
    assert!(matches!(
        prefix.read_records(&owner, &data, 91),
        Err(TerminalCellError::Ledger(ProductionLedgerError::Evidence(
            _
        )))
    ));
}
