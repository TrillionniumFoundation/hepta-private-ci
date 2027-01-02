use super::*;

use crate::CandidateSetCompleteness;
use crate::verify_dataset_snapshot_receipt_against_ledger_v3;
use pretty_assertions::assert_eq;

#[path = "production_history_tests.rs"]
mod history;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn sign_current(
    writer: &LedgerWriter,
    name: &str,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
) -> SignedLearningEvidenceV1 {
    let mut evidence = sign(writer.verifier(), name, role, payload);
    evidence.objective_digest = writer.verifier().objective_digest();
    evidence.signature = SigningKey::from_bytes(&[seed(name); 32])
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

fn append_episode(
    writer: &mut LedgerWriter,
    name: &str,
) -> Result<[Digest32; 2], ProductionLedgerError> {
    let mut request = decision();
    request.record_id = id(&format!("decision-{name}"));
    request.episode_id = id(&format!("episode-{name}"));
    request.objective_digest = writer.verifier().objective_digest();
    request.completeness.set_id = id(&format!("candidates-{name}"));
    let evidence = sign_current(
        writer,
        "generator",
        LearningEvidenceRoleV1::Generator,
        &decision_signing_payload_v2(&request)?,
    );
    let first = writer.append_decision(
        writer.snapshot()?.head_digest,
        request,
        &evidence,
        /*now*/ 50,
    )?;

    let mut observed = outcome(
        &format!("outcome-record-{name}"),
        &format!("outcome-{name}"),
        /*predecessor*/ None,
        /*value*/ 120,
    );
    observed.episode_id = id(&format!("episode-{name}"));
    let evidence = sign_current(
        writer,
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&observed),
    );
    let second = writer.append_outcome(first.chain_digest, observed, &evidence, /*now*/ 50)?;
    Ok([first.event_digest, second.event_digest])
}

fn append_retrieval(writer: &mut LedgerWriter) -> Result<Digest32, ProductionLedgerError> {
    let receipt = writer.append_retrieval_assignment_current(RetrievalAssignmentFact {
        record_id: id("retrieval-record"),
        episode_id: id("retrieval-episode"),
        cue_digest: digest("cue"),
        policy_digest: digest("retrieval-policy"),
        source_completeness_digest: digest("source-completeness"),
        candidate_union_digest: digest("candidate-union"),
        recall_packet_digest: digest("recall-packet"),
        enumerated_candidate_digests: vec![digest("memory-candidate")],
        legal_candidate_indices: vec![0],
        selected_candidate_indices: vec![0],
        delivered_candidate_indices: Vec::new(),
        context_exposed: false,
        published_context_digest: None,
        omitted_by_policy_limits: 0,
        assignment_propensity: ProbabilityQ32::ONE,
        downstream_policy_digest: None,
        delivery_propensity: ProbabilityQ32::ONE,
        completeness: CandidateSetCompleteness::Complete,
        support_digest: digest("retrieval-support"),
    })?;
    Ok(receipt.event_digest)
}

fn freeze_current(
    writer: &LedgerWriter,
) -> Result<DatasetSnapshotReceiptV3, ProductionLedgerError> {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("dataset"),
        objective_digest: writer.verifier().objective_digest(),
        inclusion_policy_digest: digest("inclusion-policy"),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let evidence = sign_current(
        writer,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    writer.freeze_dataset(plan, &evidence, /*now*/ 50)
}

fn rotate_objective(writer: &mut LedgerWriter, objective_digest: Digest32) -> TestResult {
    let root_key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: root_key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut next = trust();
    next.objective_digest = objective_digest;
    let mut signed = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id(&format!(
                "trust-generation-{}",
                writer.trust_generation() + 1
            )),
            generation: writer.trust_generation() + 1,
            effective_at: 40,
            trust: next,
        },
        root_id: root.root_id.clone(),
        issued_at: 35,
        expires_at: 90,
        signature: [0; 64],
    };
    signed.signature = root_key.sign(&signed.signing_bytes()?).to_bytes();
    writer.rotate_trust(&root, signed, /*now*/ 50)?;
    Ok(())
}

fn freeze_request(receipt: &DatasetSnapshotReceiptV3) -> DatasetFreezeRequestV1 {
    DatasetFreezeRequestV1 {
        snapshot_id: receipt.snapshot.snapshot_id.clone(),
        producer: receipt.producer.clone(),
        ledger_head_digest: receipt.snapshot.ledger_head_digest,
        objective_digest: receipt.snapshot.objective_digest,
        eligible_frontier: receipt.snapshot.eligible_frontier,
        outcome_watermark: receipt.snapshot.outcome_watermark,
        correction_cut_digest: receipt.correction_cut_digest,
        revocation_cut_digest: receipt.revocation_cut_digest,
        inclusion_policy_digest: receipt.inclusion_policy_digest,
        source_record_digests: receipt.snapshot.source_record_digests.clone(),
        pending_outcomes: receipt.snapshot.pending_outcomes,
        censored_outcomes: receipt.snapshot.censored_outcomes,
    }
}

#[test]
fn product_receipt_rebinds_to_its_causal_ledger() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut expected = append_episode(&mut writer, "target")?;
    expected.sort_unstable();
    let receipt = freeze_current(&writer)?;
    assert_eq!(receipt.snapshot.source_record_digests, expected);
    assert_eq!(receipt.snapshot.eligible_frontier, 2);
    assert_eq!(
        verify_dataset_snapshot_receipt_against_ledger_v3(
            &receipt,
            &writer.snapshot()?,
            /*now*/ 50
        ),
        Ok(())
    );
    append_retrieval(&mut writer)?;
    writer.revalidate_dataset_snapshot(&receipt, /*now*/ 50)?;
    Ok(())
}

#[test]
fn product_receipt_rebinds_with_a_retrieval_assignment_before_freeze() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let mut expected = append_episode(&mut writer, "target")?;
    append_retrieval(&mut writer)?;
    expected.sort_unstable();
    let receipt = freeze_current(&writer)?;
    let snapshot = writer.snapshot()?;
    assert_eq!(snapshot.records().len(), 3);
    assert_eq!(receipt.snapshot.ledger_head_digest, snapshot.head_digest);
    assert_eq!(receipt.snapshot.eligible_frontier, 3);
    assert_eq!(receipt.snapshot.source_record_digests, expected);
    writer.revalidate_dataset_snapshot(&receipt, /*now*/ 50)?;
    assert_eq!(
        verify_dataset_snapshot_receipt_against_ledger_v3(&receipt, &snapshot, /*now*/ 50),
        Ok(())
    );
    Ok(())
}

#[test]
fn product_receipts_rebind_each_objective_in_a_shared_ledger() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let original_objective = writer.verifier().objective_digest();
    let mut original_sources = append_episode(&mut writer, "original")?;
    rotate_objective(&mut writer, digest("other-objective"))?;
    let mut other_sources = append_episode(&mut writer, "other")?;
    original_sources.sort_unstable();
    other_sources.sort_unstable();

    let other = freeze_current(&writer)?;
    assert_eq!(other.snapshot.source_record_digests, other_sources);
    assert_eq!(other.snapshot.eligible_frontier, 4);
    let other_result = verify_dataset_snapshot_receipt_against_ledger_v3(
        &other,
        &writer.snapshot()?,
        /*now*/ 50,
    );

    rotate_objective(&mut writer, original_objective)?;
    assert!(matches!(
        writer.revalidate_dataset_snapshot(&other, /*now*/ 50),
        Err(ProductionLedgerError::Binding("dataset objective"))
    ));
    let original = freeze_current(&writer)?;
    assert_eq!(original.snapshot.source_record_digests, original_sources);
    assert_eq!(original.snapshot.eligible_frontier, 4);
    let original_result = verify_dataset_snapshot_receipt_against_ledger_v3(
        &original,
        &writer.snapshot()?,
        /*now*/ 50,
    );
    assert_eq!((other_result, original_result), (Ok(()), Ok(())));
    Ok(())
}

#[test]
fn ledger_binding_requires_exact_owner_sources() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let sources = append_episode(&mut writer, "target")?;
    let retrieval = append_retrieval(&mut writer)?;
    let receipt = freeze_current(&writer)?;
    let snapshot = writer.snapshot()?;
    let mut results = Vec::new();
    for source in sources {
        let mut request = freeze_request(&receipt);
        request
            .source_record_digests
            .retain(|digest| *digest != source);
        let changed = freeze_dataset_receipt_v3(request, /*now*/ 50)?;
        results.push(verify_dataset_snapshot_receipt_against_ledger_v3(
            &changed, &snapshot, /*now*/ 50,
        ));
    }
    let mut request = freeze_request(&receipt);
    request.source_record_digests.push(retrieval);
    let changed = freeze_dataset_receipt_v3(request, /*now*/ 50)?;
    results.push(verify_dataset_snapshot_receipt_against_ledger_v3(
        &changed, &snapshot, /*now*/ 50,
    ));
    assert_eq!(
        results,
        vec![Err(DatasetReceiptError::LedgerSourceSetMismatch); 3]
    );
    Ok(())
}

#[test]
fn ledger_binding_recomputes_cuts_watermark_and_outcome_counts() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "target")?;
    let receipt = freeze_current(&writer)?;
    let snapshot = writer.snapshot()?;
    type Mutation = (&'static str, fn(&mut DatasetFreezeRequestV1));
    let cases: &[Mutation] = &[
        ("correction cut", |request| {
            request.correction_cut_digest = digest("wrong-correction-cut")
        }),
        ("revocation cut", |request| {
            request.revocation_cut_digest = digest("wrong-revocation-cut")
        }),
        ("outcome watermark", |request| {
            request.outcome_watermark += 1
        }),
        ("pending outcomes", |request| request.pending_outcomes += 1),
        ("censored outcomes", |request| {
            request.censored_outcomes += 1
        }),
    ];
    let mut results = Vec::new();
    for (name, mutate) in cases {
        let mut request = freeze_request(&receipt);
        mutate(&mut request);
        let changed = freeze_dataset_receipt_v3(request, /*now*/ 50)?;
        verify_dataset_snapshot_receipt_v3(&changed, /*now*/ 50)?;
        results.push((
            name,
            verify_dataset_snapshot_receipt_against_ledger_v3(&changed, &snapshot, /*now*/ 50),
        ));
    }
    assert!(
        results.iter().all(|(_, result)| result.is_err()),
        "{results:?}"
    );
    Ok(())
}

#[test]
fn ledger_binding_rejects_a_truncated_frontier_and_matching_prefix() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let [decision, _] = append_episode(&mut writer, "target")?;
    let receipt = freeze_current(&writer)?;
    let mut request = freeze_request(&receipt);
    request.eligible_frontier = 1;
    request.source_record_digests = vec![decision];
    let changed = freeze_dataset_receipt_v3(request, /*now*/ 50)?;
    verify_dataset_snapshot_receipt_v3(&changed, /*now*/ 50)?;
    assert!(
        verify_dataset_snapshot_receipt_against_ledger_v3(
            &changed,
            &writer.snapshot()?,
            /*now*/ 50
        )
        .is_err()
    );
    Ok(())
}

type DatasetOwnerState = (Vec<u8>, Vec<u8>, LedgerSnapshot, LedgerWitnessFrontier);

fn dataset_owner_state(
    _fixture: &Fixture,
    writer: &LedgerWriter,
) -> Result<DatasetOwnerState, Box<dyn std::error::Error>> {
    let (ledger, witness) = writer.durable_bytes_for_test()?;
    Ok((
        ledger,
        witness,
        writer.snapshot()?,
        writer.witness_frontier()?,
    ))
}

#[test]
fn credit_batch_rejects_cross_objective_after_rotation_then_accepts_restored_objective()
-> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let original_objective = writer.verifier().objective_digest();
    append_episode(&mut writer, "original")?;
    let mut batch = credit_batch();
    batch.batch_id = id("cross-objective-credit");
    batch.episode_id = id("episode-original");
    batch.outcome_id = id("outcome-original");
    let finalized = finalize_credit_batch(batch.clone(), 50)?;
    let payload = credit_batch_signing_payload_v2(&batch, finalized.batch_digest);

    rotate_objective(&mut writer, digest("other-objective"))?;
    let before = dataset_owner_state(&fixture, &writer)?;
    let evidence = sign_current(
        &writer,
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &payload,
    );
    assert!(matches!(
        writer.append_credit_batch(before.2.head_digest, batch.clone(), &evidence, 50),
        Err(ProductionLedgerError::Binding("credit objective"))
    ));
    assert_eq!(dataset_owner_state(&fixture, &writer)?, before);

    rotate_objective(&mut writer, original_objective)?;
    let evidence = sign_current(
        &writer,
        "allocator",
        LearningEvidenceRoleV1::CreditAllocator,
        &payload,
    );
    writer.append_credit_batch(before.2.head_digest, batch, &evidence, 50)?;
    assert_eq!(
        (
            writer.snapshot()?.records().len(),
            writer.witness_frontier()?.anchor.sequence
        ),
        (3, 3)
    );
    Ok(())
}

#[test]
fn dataset_freeze_rejects_another_objective_without_changing_owner_state() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    let original_objective = writer.verifier().objective_digest();
    append_episode(&mut writer, "original")?;
    rotate_objective(&mut writer, digest("other-objective"))?;
    append_episode(&mut writer, "other")?;
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("original-objective-dataset"),
        objective_digest: original_objective,
        inclusion_policy_digest: digest("inclusion-policy"),
    };
    let payload = dataset_freeze_signing_payload_v2(&writer.snapshot()?, &plan)?;
    let evidence = sign_current(
        &writer,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    let before = dataset_owner_state(&fixture, &writer)?;
    assert!(matches!(
        writer.freeze_dataset(plan.clone(), &evidence, 50),
        Err(ProductionLedgerError::Binding("dataset objective"))
    ));
    assert_eq!(dataset_owner_state(&fixture, &writer)?, before);
    writer.revalidate_dataset_snapshot(&freeze_current(&writer)?, 50)?;

    rotate_objective(&mut writer, original_objective)?;
    let evidence = sign_current(
        &writer,
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    let receipt = writer.freeze_dataset(plan, &evidence, 50)?;
    writer.revalidate_dataset_snapshot(&receipt, 50)?;
    assert_eq!(dataset_owner_state(&fixture, &writer)?, before);
    Ok(())
}

#[test]
fn dataset_revalidation_checks_receipt_before_rotated_objective() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "original")?;
    let mut receipt = freeze_current(&writer)?;
    receipt.snapshot.dataset_digest = digest("changed-dataset-identity");
    assert!(verify_dataset_snapshot_receipt_v3(&receipt, 50).is_err());
    rotate_objective(&mut writer, digest("other-objective"))?;
    let before = dataset_owner_state(&fixture, &writer)?;
    assert!(matches!(
        writer.revalidate_dataset_snapshot(&receipt, 50),
        Err(ProductionLedgerError::Dataset(_))
    ));
    assert_eq!(dataset_owner_state(&fixture, &writer)?, before);
    Ok(())
}

#[test]
fn dataset_revalidation_rejects_unwitnessed_frontier_and_wrong_prefix_head() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "original")?;
    let receipt = freeze_current(&writer)?;
    let before = dataset_owner_state(&fixture, &writer)?;
    let mut future = freeze_request(&receipt);
    future.eligible_frontier = 3;
    let mut wrong_head = freeze_request(&receipt);
    wrong_head.ledger_head_digest = digest("another-ledger-prefix");
    for request in [future, wrong_head] {
        let changed = freeze_dataset_receipt_v3(request, 50)?;
        verify_dataset_snapshot_receipt_v3(&changed, 50)?;
        assert!(matches!(
            writer.revalidate_dataset_snapshot(&changed, 50),
            Err(ProductionLedgerError::Binding(
                "dataset unwitnessed or invalid prefix"
            ))
        ));
        assert_eq!(dataset_owner_state(&fixture, &writer)?, before);
    }
    Ok(())
}

#[test]
fn dataset_revalidation_rejects_active_source_after_its_frozen_frontier() -> TestResult {
    let fixture = Fixture::new();
    let mut writer = fixture.writer();
    append_episode(&mut writer, "original")?;
    let receipt = freeze_current(&writer)?;
    let later = append_episode(&mut writer, "later")?;
    writer.revalidate_dataset_snapshot(&receipt, 50)?;
    let mut request = freeze_request(&receipt);
    request.source_record_digests = vec![later[1]];
    let changed = freeze_dataset_receipt_v3(request, 50)?;
    verify_dataset_snapshot_receipt_v3(&changed, 50)?;
    let before = dataset_owner_state(&fixture, &writer)?;
    assert!(matches!(
        writer.revalidate_dataset_snapshot(&changed, 50),
        Err(ProductionLedgerError::Binding(
            "dataset source revoked, corrected or unavailable"
        ))
    ));
    assert_eq!(dataset_owner_state(&fixture, &writer)?, before);
    Ok(())
}

#[path = "feedback_projection_tests.rs"]
mod feedback_projection_tests;
