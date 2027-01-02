use super::*;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;

// Reuse the original B two-owner fixture without changing its source or writers.
#[path = "retrieval_outcome_relation_test_support.rs"]
mod support;
use support::*;

fn signed_plan(writer: &LedgerWriter) -> (DatasetFreezePlanV2, SignedLearningEvidenceV1) {
    let plan = DatasetFreezePlanV2 {
        snapshot_id: id("retrieval-dataset"),
        objective_digest: digest("objective"),
        inclusion_policy_digest: digest("original-inclusion-policy"),
    };
    let payload = must(dataset_freeze_signing_payload_v2(
        &must(writer.snapshot()),
        &plan,
    ));
    let evidence = sign(
        writer.verifier(),
        "evaluator",
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    );
    (plan, evidence)
}

fn freeze(
    fixture: &RelationFixture,
) -> (
    crate::RetrievalDatasetLineageReceiptV1,
    SignedLearningEvidenceV1,
) {
    let (plan, evidence) = signed_plan(&fixture.learning);
    let receipt = must(fixture.learning.freeze_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        plan,
        &evidence,
        &[fixture.claims.request()],
        50,
    ));
    (receipt, evidence)
}

fn append_observation(fixture: &mut RelationFixture, suffix: &str) -> Claims {
    // The original owner permits only one Outcome lineage root per episode.
    // Each additional root therefore has its own authenticated Decision.
    let mut original = decision();
    original.record_id = id(&format!("decision-{suffix}"));
    original.episode_id = id(&format!("episode-{suffix}"));
    let decision_evidence = sign(
        fixture.learning.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&original)),
    );
    let before = must(fixture.learning.witness_frontier())
        .anchor
        .chain_digest;
    let decision_append = must(fixture.learning.append_decision(
        before,
        original.clone(),
        &decision_evidence,
        50,
    ));
    let mut capture = fixture.capture.clone();
    capture.native_use.native_request_id = format!("native-operation-{suffix}");
    capture.native_use.physical_record_digest = digest(&format!("physical-{suffix}")).to_string();
    capture.native_use.native_request_digest = digest(&format!("request-{suffix}")).to_string();
    capture.native_use.native_dispatch_digest = digest(&format!("dispatch-{suffix}")).to_string();
    // Preserve the original independent V1 fixture serializer's exact order,
    // replacing the new run/Decision and its actual append digest.
    let input = &capture.terminal_v1_bytes;
    let domain = b"hepta.agentd.native-terminal-capture.v1\0";
    assert_eq!(&input[..domain.len()], domain);
    let mut bytes = domain.to_vec();
    let mut offset = domain.len();
    for index in 0..12 {
        let size = u64::from_be_bytes(must(input[offset..offset + 8].try_into())) as usize;
        offset += 8;
        let existing = &input[offset..offset + size];
        let value = match index {
            1 => original.episode_id.as_str().as_bytes(),
            2 => capture.native_use.native_request_id.as_bytes(),
            7 => original.record_id.as_str().as_bytes(),
            _ => existing,
        };
        bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
        bytes.extend_from_slice(value);
        offset += size;
    }
    for index in 0..14 {
        let value = match index {
            8 => decision_append.event_digest.as_array(),
            9 => original.support_digest.as_array(),
            10 => original.run_snapshot_digest.as_array(),
            _ => &input[offset..offset + 32],
        };
        bytes.extend_from_slice(value);
        offset += 32;
    }
    bytes.extend_from_slice(&input[offset..]);
    capture.terminal_v1_bytes = bytes;
    let native = &capture.native_use;
    capture.native_use.selector_binding_digest = must(
        codex_hepta_cognitive_types::native_retrieval_selector_binding_digest_v1(
            &native.native_request_id,
            native.dispatch_revision,
            &native.native_request_digest,
            &native.native_dispatch_digest,
            &native.owner_context_digest,
            &capture.retrieval.selector,
        ),
    )
    .to_string();
    let mut capture_bytes = CAPTURE_DOMAIN.to_vec();
    capture_bytes.extend_from_slice(&must(serde_json::to_vec(&capture)));
    let mut observation = fixture.claims.outcome.clone();
    observation.record_id = id(&format!("outcome-record-{suffix}"));
    observation.outcome_id = id(&format!("outcome-{suffix}"));
    observation.episode_id = original.episode_id;
    observation.support_digest = Digest32::of_bytes(&capture_bytes);
    observation.watermark.correction_predecessor = None;
    let payload = outcome_signing_payload_v2(&observation);
    let evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let relation = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &relation_payload(
            Digest32::of_bytes(&capture_bytes),
            Digest32::of_bytes(&payload),
        ),
    );
    let predecessor = decision_append.chain_digest;
    must(
        fixture
            .learning
            .append_outcome(predecessor, observation.clone(), &evidence, 50),
    );
    Claims {
        capture: capture_bytes,
        outcome_predecessor: predecessor,
        outcome: observation,
        outcome_evidence: evidence,
        relation_evidence: relation,
    }
}

#[test]
fn original_v3_and_signed_evaluator_payload_survive_lineage_and_complete_reopen() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let original = must(
        fixture
            .learning
            .freeze_dataset(plan.clone(), &evaluator, 50),
    );
    let bytes = fixture.bytes();
    let receipt = must(fixture.learning.freeze_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        plan,
        &evaluator,
        &[fixture.claims.request()],
        50,
    ));
    assert_eq!(receipt.dataset(), &original);
    assert_eq!(receipt.learning_ledger_binding_digest(), binding());
    assert_eq!(
        receipt.retrieval_ledger_binding_digest(),
        digest("retrieval-owner-ledger")
    );
    assert_ne!(
        receipt.learning_ledger_binding_digest(),
        receipt.retrieval_ledger_binding_digest()
    );
    assert!(!receipt.lineage_digest().is_zero());
    assert_eq!(receipt.source_footprint().len(), 1);
    assert_eq!(
        receipt.source_footprint()[0].assignment.record_id,
        fixture.assignment.record_id
    );
    let source = &receipt.source_footprint()[0];
    assert_eq!(
        source.decision.event_digest,
        fixture.decision_append.event_digest
    );
    assert_eq!(
        source.outcome.event_digest,
        fixture.outcome_append.event_digest
    );
    let view = must(fixture.learning.revalidate_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        &receipt,
        &evaluator,
        &[fixture.claims.request()],
        50,
    ));
    assert_eq!(view.dataset_records().len(), 2);
    assert_eq!(view.relations().len(), 1);
    assert_eq!(view.verified_at(), 50);
    assert_eq!(fixture.bytes(), bytes);
    drop(view);
    let fixture = fixture.reopen();
    let view = must(fixture.learning.revalidate_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        &receipt,
        &evaluator,
        &[fixture.claims.request()],
        50,
    ));
    assert_eq!(view.receipt(), &receipt);
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn every_included_decision_and_outcome_is_required_once() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let second = append_observation(&mut fixture, "second");
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let original = must(
        fixture
            .learning
            .freeze_dataset(plan.clone(), &evaluator, 50),
    );
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .freeze_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                plan.clone(),
                &evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    assert!(
        fixture
            .learning
            .freeze_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                plan.clone(),
                &evaluator,
                &[fixture.claims.request(), fixture.claims.request()],
                50,
            )
            .is_err()
    );
    let receipt = must(fixture.learning.freeze_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        plan,
        &evaluator,
        &[second.request(), fixture.claims.request()],
        50,
    ));
    assert_eq!(receipt.dataset(), &original);
    assert_eq!(receipt.source_footprint().len(), 2);
    assert_ne!(
        receipt.source_footprint()[0].decision,
        receipt.source_footprint()[1].decision
    );
    assert!(
        receipt.source_footprint()[0].outcome.sequence
            < receipt.source_footprint()[1].outcome.sequence
    );
    let current = must(fixture.learning.revalidate_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        &receipt,
        &evaluator,
        &[fixture.claims.request(), second.request()],
        50,
    ));
    assert_eq!(current.dataset_records().len(), 4);
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn an_included_decision_without_an_outcome_is_not_silently_filtered_or_rewarded() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let mut other = decision();
    other.record_id = id("uncovered-decision");
    other.episode_id = id("uncovered-episode");
    let evidence = sign(
        fixture.learning.verifier(),
        "generator",
        LearningEvidenceRoleV1::Generator,
        &must(decision_signing_payload_v2(&other)),
    );
    must(fixture.learning.append_decision(
        fixture.outcome_append.chain_digest,
        other,
        &evidence,
        50,
    ));
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let original = must(
        fixture
            .learning
            .freeze_dataset(plan.clone(), &evaluator, 50),
    );
    assert_eq!(original.snapshot.pending_outcomes, 1);
    assert_eq!(original.snapshot.source_record_digests.len(), 3);
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .freeze_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                plan,
                &evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn explicit_pending_and_censored_outcomes_keep_original_v3_counts_and_values() {
    for terminality in [
        OutcomeTerminalityV1::Pending,
        OutcomeTerminalityV1::Censored,
    ] {
        let fixture = RelationFixture::new(false, terminality, |_| {});
        let (plan, evaluator) = signed_plan(&fixture.learning);
        let original = must(
            fixture
                .learning
                .freeze_dataset(plan.clone(), &evaluator, 50),
        );
        let bytes = fixture.bytes();
        let receipt = must(fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan,
            &evaluator,
            &[fixture.claims.request()],
            50,
        ));
        assert_eq!(receipt.dataset(), &original);
        let view = must(fixture.learning.revalidate_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            &receipt,
            &evaluator,
            &[fixture.claims.request()],
            50,
        ));
        let LedgerEvent::AuthenticatedOutcomeV2(outcome) =
            &view.relations()[0].outcome_record().event
        else {
            panic!("original Outcome variant");
        };
        assert_eq!(outcome.value, None);
        assert!(!view.relations()[0].retrieval().assignment().context_exposed);
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn later_valid_foreign_outcome_cannot_replace_one_frozen_relation() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (receipt, evaluator) = freeze(&fixture);
    let later = append_observation(&mut fixture, "later");
    // The later relation is independently valid on the actual current owner.
    must(fixture.learning.current_retrieval_outcome_relation(
        &fixture.retrieval,
        later.request(),
        50,
    ));
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &evaluator,
                &[later.request()],
                50,
            )
            .is_err()
    );
    must(fixture.learning.revalidate_retrieval_dataset_lineage_v1(
        &fixture.retrieval,
        &receipt,
        &evaluator,
        &[fixture.claims.request()],
        50,
    ));
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn every_original_source_revocation_rejects_current_lineage_even_after_reopen() {
    for target in 0..3 {
        let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
        let (receipt, evaluator) = freeze(&fixture);
        let (owner, record_id) = match target {
            0 => (&mut fixture.retrieval, fixture.assignment.record_id.clone()),
            1 => (&mut fixture.learning, decision().record_id),
            2 => (
                &mut fixture.learning,
                fixture.claims.outcome.record_id.clone(),
            ),
            _ => unreachable!(),
        };
        let predecessor = must(owner.witness_frontier()).anchor.chain_digest;
        must(owner.commit(
            predecessor,
            LedgerEvent::Revocation(crate::Revocation {
                record_id: id("revoke-dataset-source"),
                target_record_id: record_id,
                authority_id: id("fixture-authority"),
                reason_digest: digest("withdrawn"),
            }),
        ));
        let bytes = fixture.bytes();
        assert!(
            fixture
                .learning
                .revalidate_retrieval_dataset_lineage_v1(
                    &fixture.retrieval,
                    &receipt,
                    &evaluator,
                    &[fixture.claims.request()],
                    50,
                )
                .is_err()
        );
        let fixture = fixture.reopen();
        assert!(
            fixture
                .learning
                .revalidate_retrieval_dataset_lineage_v1(
                    &fixture.retrieval,
                    &receipt,
                    &evaluator,
                    &[fixture.claims.request()],
                    50,
                )
                .is_err()
        );
        assert_eq!(fixture.bytes(), bytes);
    }
}

#[test]
fn a_durable_outcome_correction_retires_the_frozen_lineage() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (receipt, evaluator) = freeze(&fixture);
    let mut corrected = fixture.claims.outcome.clone();
    corrected.record_id = id("corrected-dataset-outcome-record");
    corrected.outcome_id = id("corrected-dataset-outcome");
    corrected.watermark.correction_predecessor = Some(fixture.claims.outcome.outcome_id.clone());
    let evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &outcome_signing_payload_v2(&corrected),
    );
    must(fixture.learning.append_outcome(
        fixture.outcome_append.chain_digest,
        corrected,
        &evidence,
        50,
    ));
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn changed_signatures_expiry_and_wrong_configured_owner_cannot_reuse_the_envelope() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (receipt, evaluator) = freeze(&fixture);
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &evaluator,
                &[fixture.claims.request()],
                91,
            )
            .is_err()
    );
    let foreign_files = Fixture::new();
    let foreign = owner_writer(&foreign_files, digest("foreign-retrieval-ledger"), false);
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &foreign,
                &receipt,
                &evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    let mut wrong_evaluator = evaluator.clone();
    wrong_evaluator.signature[0] ^= 1;
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &wrong_evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    fixture.claims.relation_evidence.signature[0] ^= 1;
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &evaluator,
                &[fixture.claims.request()],
                50,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn relation_count_and_aggregate_capture_bytes_are_bounded_before_owner_freeze() {
    let fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let bytes = fixture.bytes();
    let too_many: Vec<_> = (0..4097).map(|_| fixture.claims.request()).collect();
    assert!(matches!(
        fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan.clone(),
            &evaluator,
            &too_many,
            50,
        ),
        Err(ProductionLedgerError::Binding(
            "retrieval dataset relation bound"
        ))
    ));
    let large = vec![0_u8; 32 * 1024];
    let requests: Vec<_> = (0..33)
        .map(|_| {
            let mut request = fixture.claims.request();
            request.capture_bytes = &large;
            request
        })
        .collect();
    assert!(matches!(
        fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan,
            &evaluator,
            &requests,
            50,
        ),
        Err(ProductionLedgerError::Binding(
            "retrieval dataset aggregate capture bound"
        ))
    ));
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn current_evaluator_trust_cannot_be_replaced_by_an_historical_envelope() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let (receipt, evaluator) = freeze(&fixture);
    let key = trust_root_key();
    let root = LearningTrustRootV1 {
        root_id: id("learning-root"),
        scope_digest: digest("scope"),
        verifying_key: key.verifying_key().to_bytes(),
        valid_from: 1,
        expires_at: 200,
        revoked_at: None,
    };
    let mut current = trust();
    for signer in &mut current.signers {
        if signer.principal.principal_id == id("evaluator") {
            signer.revoked_at = Some(60);
        }
    }
    let mut distribution = SignedLearningTrustDistributionV1 {
        distribution: LearningTrustDistributionV1 {
            distribution_id: id("dataset-rotated-distribution"),
            generation: 2,
            effective_at: 60,
            trust: current,
        },
        root_id: root.root_id.clone(),
        issued_at: 55,
        expires_at: 95,
        signature: [0; 64],
    };
    distribution.signature = key.sign(&must(distribution.signing_bytes())).to_bytes();
    must(fixture.learning.rotate_trust(&root, distribution, 60));
    let bytes = fixture.bytes();
    assert!(
        fixture
            .learning
            .revalidate_retrieval_dataset_lineage_v1(
                &fixture.retrieval,
                &receipt,
                &evaluator,
                &[fixture.claims.request()],
                60,
            )
            .is_err()
    );
    assert_eq!(fixture.bytes(), bytes);
}

#[test]
fn an_unacknowledged_original_outcome_never_becomes_a_dataset_by_reading() {
    let mut fixture = RelationFixture::new(true, OutcomeTerminalityV1::Terminal, |_| {});
    let LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    } = fixture.learning;
    drop(witness);
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.learning_files.file("witness"),
        binding(),
    ));
    // Recovery must first synchronize the real owner. Inject only the later append.
    witness.use_append_file_for_test(must(File::open(
        fixture.learning_files.root.join("witness"),
    )));
    fixture.learning = LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    };
    let mut original = fixture.claims.outcome.clone();
    original.record_id = id("unacknowledged-dataset-outcome-record");
    original.outcome_id = id("unacknowledged-dataset-outcome");
    original.watermark.correction_predecessor = Some(fixture.claims.outcome.outcome_id.clone());
    let payload = outcome_signing_payload_v2(&original);
    let evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &payload,
    );
    let predecessor = fixture.outcome_append.chain_digest;
    assert!(matches!(
        fixture
            .learning
            .append_outcome(predecessor, original.clone(), &evidence, 50),
        Err(ProductionLedgerError::IndeterminateAfterLedgerCommit { .. })
    ));
    fixture.claims.relation_evidence = sign(
        fixture.learning.verifier(),
        "observer",
        LearningEvidenceRoleV1::Observer,
        &relation_payload(
            Digest32::of_bytes(&fixture.claims.capture),
            Digest32::of_bytes(&payload),
        ),
    );
    fixture.claims.outcome = original;
    fixture.claims.outcome_evidence = evidence;
    fixture.claims.outcome_predecessor = predecessor;
    let (plan, evaluator) = signed_plan(&fixture.learning);
    let bytes = fixture.bytes();
    assert!(matches!(
        fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan,
            &evaluator,
            &[fixture.claims.request()],
            50,
        ),
        Err(ProductionLedgerError::Durable(DurableLedgerError::Poisoned))
    ));
    assert_eq!(fixture.bytes(), bytes);
    // Recover only the independently witnessed prefix, without any append.
    // The fresh witness is no longer poisoned but remains one record behind.
    let LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    } = fixture.learning;
    drop(witness);
    let mut witness = must(LedgerWitnessStore::recover(
        fixture.learning_files.file("witness"),
        binding(),
    ));
    // Preserve recovery sync and make every later witness append fail physically.
    witness.use_append_file_for_test(must(File::open(
        fixture.learning_files.root.join("witness"),
    )));
    fixture.learning = LedgerWriter {
        backend,
        witness,
        trust,
        outcome_clock,
        procedure_profiles,
    };
    let (plan, evaluator) = signed_plan(&fixture.learning);
    assert!(matches!(
        fixture.learning.freeze_retrieval_dataset_lineage_v1(
            &fixture.retrieval,
            plan,
            &evaluator,
            &[fixture.claims.request()],
            50,
        ),
        Err(ProductionLedgerError::WitnessLag)
    ));
    assert_eq!(fixture.bytes(), bytes);
}

#[path = "retrieval_dataset_history_tests.rs"]
mod historical;
