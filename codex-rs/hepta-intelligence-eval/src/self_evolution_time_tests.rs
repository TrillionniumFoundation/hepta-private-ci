//! Synthetic ledger facts and keys qualify unit routing, not real outcomes.
use super::*;
use codex_hepta_learning_ledger as ledger;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;
use std::time::Duration;
use std::time::UNIX_EPOCH;

struct NativeLedgerFixture {
    evaluation: Fixture,
    dataset: ledger::DatasetSnapshotReceiptV3,
    ledger: ledger::LedgerSnapshot,
    policy: SelfEvolutionSelectionPolicyV1,
    request: SelfEvolutionSelectionRequestV1,
    evidence: SignedEvaluationEvidenceV1,
}

fn native_dataset() -> (ledger::LedgerSnapshot, ledger::DatasetSnapshotReceiptV3) {
    let mut ledger = ledger::LearningLedger::new();
    ledger
        .append(ledger::LedgerEvent::AuthenticatedDecisionV2(
            ledger::AuthenticatedDecisionRecordV2 {
                record_id: id("decision"),
                episode_id: id("episode"),
                run_snapshot_digest: digest("run"),
                objective_digest: digest("objective"),
                policy_digest: digest("policy"),
                generator_id: id("ledger-generator"),
                generator_controller_id: id("ledger-generator-controller"),
                generator_credential_chain_digest: digest("ledger-generator-credential"),
                generator_signing_key_digest: digest("ledger-generator-key"),
                generator_scope_digest: digest("ledger-scope"),
                generator_authority_epoch: 4,
                candidate_ids: vec![id("action"), id("abstain")],
                selected_candidate_id: id("action"),
                selected_propensity: ProbabilityQ32::ONE,
                candidate_completeness_digest: digest("completeness"),
                support_digest: digest("decision-support"),
                authentication_digest: digest("fixture-decision-authentication"),
            },
        ))
        .expect("synthetic typed decision");
    ledger
        .append(ledger::LedgerEvent::AuthenticatedOutcomeV2(
            ledger::AuthenticatedOutcomeRecordV2 {
                record_id: id("outcome-record"),
                outcome_id: id("outcome"),
                episode_id: id("episode"),
                observer_id: id("ledger-observer"),
                observer_controller_id: id("ledger-observer-controller"),
                observer_credential_chain_digest: digest("ledger-observer-credential"),
                observer_signing_key_digest: digest("ledger-observer-key"),
                observer_scope_digest: digest("ledger-scope"),
                observer_authority_epoch: 4,
                observed_at: Some(40),
                value: Some(FixedQ32::from_raw(1)),
                unit_profile_digest: digest("units"),
                support_digest: digest("outcome-support"),
                latest_observable_at: 40,
                expected_delay_profile_digest: digest("delay"),
                terminality: ledger::AuthenticatedOutcomeTerminality::Terminal,
                censoring_reason: None,
                correction_predecessor: None,
                finalized_at: Some(40),
                authentication_digest: digest("fixture-observer-authentication"),
            },
        ))
        .expect("synthetic typed outcome");
    let snapshot = ledger.snapshot();
    let mut producer = actor("dataset-producer", "dataset-credential", "dataset-key");
    producer.expires_at = 60;
    let dataset = ledger::freeze_dataset_from_ledger(
        &snapshot,
        ledger::DatasetFreezePlanV2 {
            snapshot_id: id("native-dataset"),
            objective_digest: digest("objective"),
            inclusion_policy_digest: digest("inclusion-policy"),
        },
        producer,
        /*now*/ 50,
    )
    .expect("ledger-derived millisecond receipt");
    (snapshot, dataset)
}

fn microsecond_signature(
    fixture: &Fixture,
    index: usize,
    role: LearningEvidenceRoleV1,
    payload: &[u8],
    issued_at: u64,
) -> SignedLearningEvidenceV1 {
    let mut evidence = fixture.sign(index, role, payload, issued_at);
    evidence.expires_at = 90_000;
    evidence.signature = fixture.keys[index]
        .sign(&evidence.signing_bytes())
        .to_bytes();
    evidence
}

impl NativeLedgerFixture {
    fn new() -> Self {
        let (ledger, dataset) = native_dataset();
        let mut evaluation = Fixture::new();
        for principal in &mut evaluation.principals {
            principal.authenticated_at *= 1_000;
            principal.expires_at *= 1_000;
        }
        let roles = [
            LearningEvidenceRoleV1::Generator,
            LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Observer,
        ];
        evaluation.verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest("shared-scope"),
            objective_digest: digest("objective"),
            authority_epoch: 4,
            signers: (0..3)
                .map(|index| TrustedLearningSignerV1 {
                    principal: evaluation.principals[index].clone(),
                    controller_id: evaluation.principals[index].principal_id.clone(),
                    verifying_key: evaluation.keys[index].verifying_key().to_bytes(),
                    roles: vec![roles[index]],
                    revoked_at: None,
                })
                .collect(),
        })
        .expect("microsecond evaluation trust");
        evaluation.bundle.generator = evaluation.principals[0].clone();
        evaluation.bundle.evaluator = evaluation.principals[1].clone();
        evaluation.bundle.dataset_digest = dataset.snapshot.dataset_digest;
        let mut plan = super::super::plan();
        plan.dataset_digest = dataset.snapshot.dataset_digest;
        evaluation.bundle.frozen_plan = freeze_cross_fold_plan_v2(plan, evaluation.roles.clone())
            .expect("same-objective frozen plan");
        evaluation.bundle.holdout_use = FinalHoldoutRegistry::new()
            .consume(&evaluation.bundle.frozen_plan)
            .expect("held-out use");
        evaluation.timing.frozen_unix_micros *= 1_000;
        evaluation.timing.observer.issued_at *= 1_000;
        for window in &mut evaluation.timing.windows {
            window.starts_unix_micros *= 1_000;
            window.ends_unix_micros *= 1_000;
        }
        let evidence = SignedEvaluationEvidenceV1 {
            generator_plan: evaluation.timing.observer.clone(),
            evaluator_bundle: evaluation.timing.observer.clone(),
        };
        let mut fixture = Self {
            evaluation,
            dataset,
            ledger,
            evidence,
            policy: SelfEvolutionSelectionPolicyV1 {
                no_change_baseline_id: id("baseline-1"),
                no_change_baseline_digest: digest("baseline-bytes"),
                minimum_dataset_records: 2,
                minimum_future_window_micros: 10_000,
            },
            request: SelfEvolutionSelectionRequestV1 {
                selection_id: id("native-selection"),
                predecessor_id: id("baseline-1"),
                predecessor_generation: Generation::new(1).expect("generation"),
                predecessor_artifact_digest: digest("baseline-bytes"),
                candidate_id: id("candidate-1"),
                candidate_generation: Generation::new(2).expect("generation"),
                candidate_artifact_digest: digest("candidate-bytes"),
            },
        };
        fixture.attest();
        fixture
    }

    fn attest(&mut self) {
        let f = &mut self.evaluation;
        let payload = future_window_signing_payload_v1(
            &f.bundle,
            &f.timing,
            self.policy.minimum_future_window_micros,
        )
        .expect("observer payload");
        f.timing.observer = microsecond_signature(
            f,
            2,
            LearningEvidenceRoleV1::Observer,
            &payload,
            f.timing.observer.issued_at,
        );
        let payload = longitudinal_evaluation_signing_payload_v3(
            &f.bundle,
            &f.roles,
            &f.timing,
            self.policy.minimum_future_window_micros,
        )
        .expect("evaluator payload");
        self.evidence = SignedEvaluationEvidenceV1 {
            generator_plan: microsecond_signature(
                f,
                0,
                LearningEvidenceRoleV1::Generator,
                f.bundle.frozen_plan.plan_digest.as_array(),
                f.timing.frozen_unix_micros,
            ),
            evaluator_bundle: microsecond_signature(
                f,
                1,
                LearningEvidenceRoleV1::Evaluator,
                &payload,
                /*issued_at*/ 50_000,
            ),
        };
    }

    fn prepare(
        &self,
        time: SelfEvolutionUnixTimeV1,
    ) -> Result<PreparedSelfEvolutionSelectionV1, SelfEvolutionSelectionError> {
        let f = &self.evaluation;
        prepare_self_evolution_selection_from_millisecond_ledger_v1(
            &self.policy,
            self.request.clone(),
            f.bundle.clone(),
            f.roles.clone(),
            &self.evidence,
            &f.timing,
            &self.dataset,
            &self.ledger,
            &f.verifier,
            time,
        )
    }
}

#[test]
fn one_unix_sample_preserves_microsecond_phase_and_boundary() {
    for nanos in [999_000, 999_999, 1_000_000, 1_000_001] {
        let duration = Duration::new(/*secs*/ 1_700_000_000, nanos);
        let time = SelfEvolutionUnixTimeV1::from_system_time(UNIX_EPOCH + duration)
            .expect("one host sample");
        assert_eq!(
            (time.unix_millis(), time.unix_micros()),
            (duration.as_millis() as u64, duration.as_micros() as u64)
        );
        assert_eq!(time.unix_micros() / 1_000, time.unix_millis());
    }
    let before_epoch = UNIX_EPOCH
        .checked_sub(Duration::from_micros(1))
        .expect("representable time before Unix epoch");
    assert!(before_epoch.duration_since(UNIX_EPOCH).is_err());
    assert!(SelfEvolutionUnixTimeV1::from_system_time(before_epoch).is_err());
}

#[test]
fn native_dataset_and_microsecond_evidence_admit_without_rescaling() {
    let fixture = NativeLedgerFixture::new();
    let original_dataset = fixture.dataset.clone();
    let original_evidence = fixture.evidence.clone();
    let time =
        SelfEvolutionUnixTimeV1::from_system_time(UNIX_EPOCH + Duration::from_micros(50_999))
            .expect("time");
    let prepared = fixture.prepare(time).expect("separate clocks");
    assert_eq!(
        prepared.receipt().dataset_digest,
        original_dataset.snapshot.dataset_digest
    );
    assert_eq!(fixture.dataset, original_dataset);
    assert_eq!(fixture.evidence, original_evidence);
    let f = &fixture.evaluation;
    for wrong_domain in [time.unix_millis(), time.unix_micros()] {
        assert!(
            prepare_self_evolution_selection_v1(
                &fixture.policy,
                fixture.request.clone(),
                f.bundle.clone(),
                f.roles.clone(),
                &fixture.evidence,
                &f.timing,
                &fixture.dataset,
                &fixture.ledger,
                &f.verifier,
                wrong_domain,
            )
            .is_err()
        );
    }
}

#[test]
fn dataset_expiry_and_signed_receipt_bytes_keep_the_millisecond_domain() {
    let mut fixture = NativeLedgerFixture::new();
    let before =
        SelfEvolutionUnixTimeV1::from_system_time(UNIX_EPOCH + Duration::from_micros(60_999))
            .expect("last valid millisecond");
    assert!(fixture.prepare(before).is_ok());
    let after =
        SelfEvolutionUnixTimeV1::from_system_time(UNIX_EPOCH + Duration::from_micros(61_000))
            .expect("first expired millisecond");
    assert!(matches!(
        fixture.prepare(after),
        Err(SelfEvolutionSelectionError::Dataset(_))
    ));
    fixture.dataset.producer.expires_at *= 1_000;
    assert!(matches!(
        fixture.prepare(before),
        Err(SelfEvolutionSelectionError::Dataset(
            ledger::DatasetReceiptError::DigestMismatch
        ))
    ));
}

#[test]
fn observed_windows_and_observer_signatures_cannot_use_milliseconds() {
    for mutate_observer in [false, true] {
        let mut fixture = NativeLedgerFixture::new();
        if mutate_observer {
            fixture.evaluation.timing.observer.issued_at /= 1_000;
        } else {
            fixture.evaluation.timing.windows[0].starts_unix_micros /= 1_000;
        }
        fixture.attest();
        let time =
            SelfEvolutionUnixTimeV1::from_system_time(UNIX_EPOCH + Duration::from_micros(50_999))
                .expect("time");
        assert!(matches!(
            fixture.prepare(time),
            Err(SelfEvolutionSelectionError::Evaluation(_))
        ));
    }
}
