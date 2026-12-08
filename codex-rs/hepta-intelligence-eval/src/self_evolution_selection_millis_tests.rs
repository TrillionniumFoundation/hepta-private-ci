//! Cryptographic virtual-clock tests with a replayed ledger-core Dataset.
//! Fixture events/intervals are synthetic; they are not observed science or
//! production custody. They exercise the same projection and admission gates.
use super::*;
use codex_hepta_learning_ledger::AuthenticatedDecisionRecordV2;
use codex_hepta_learning_ledger::AuthenticatedOutcomeRecordV2;
use codex_hepta_learning_ledger::AuthenticatedOutcomeTerminality;
use codex_hepta_learning_ledger::DatasetFreezePlanV2;
use codex_hepta_learning_ledger::DatasetSnapshotReceiptV3;
use codex_hepta_learning_ledger::LearningLedger;
use codex_hepta_learning_ledger::LedgerEvent;
use codex_hepta_learning_ledger::LedgerSnapshot;
use codex_hepta_learning_ledger::SignedEvidenceError;
use codex_hepta_learning_ledger::freeze_dataset_from_ledger;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use pretty_assertions::assert_eq;

struct SelectionFixture {
    evaluation: Fixture,
    receipt: DatasetSnapshotReceiptV3,
    ledger: LedgerSnapshot,
    policy: SelfEvolutionSelectionPolicyV1,
    request: SelfEvolutionSelectionRequestV1,
    selector_key: SigningKey,
}

impl SelectionFixture {
    fn new() -> Self {
        let mut f = millisecond_fixture();
        let selector_key = SigningKey::from_bytes(&[44; 32]);
        let mut selector = actor("selector", "selector-chain", "selector-key");
        selector.scope_digest = digest("shared-scope");
        selector.signing_key_digest = Digest32::of_bytes(&selector_key.verifying_key().to_bytes());
        let roles = [LearningEvidenceRoleV1::Generator, LearningEvidenceRoleV1::Evaluator,
            LearningEvidenceRoleV1::Observer];
        let mut signers: Vec<_> = f.principals.iter().zip(&f.keys).zip(roles).map(
            |((principal, key), role)| TrustedLearningSignerV1 {
                principal: principal.clone(), controller_id: principal.principal_id.clone(),
                verifying_key: key.verifying_key().to_bytes(), roles: vec![role], revoked_at: None,
            },
        ).collect();
        signers.push(TrustedLearningSignerV1 {
            principal: selector, controller_id: id("selector-controller"),
            verifying_key: selector_key.verifying_key().to_bytes(),
            roles: vec![LearningEvidenceRoleV1::Selector], revoked_at: Some(70),
        });
        f.verifier = must(LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
            scope_digest: digest("shared-scope"), objective_digest: f.bundle.objective_digest,
            authority_epoch: 4, signers,
        }), "four distinct fixture authorities");
        let generator = &f.principals[0];
        let observer = &f.principals[2];
        let mut ledger = LearningLedger::new();
        must(ledger.append(LedgerEvent::AuthenticatedDecisionV2(AuthenticatedDecisionRecordV2 {
            record_id: id("fixture-decision"), episode_id: id("fixture-episode"),
            run_snapshot_digest: digest("run"), objective_digest: f.bundle.objective_digest,
            policy_digest: digest("policy"), generator_id: generator.principal_id.clone(),
            generator_controller_id: generator.principal_id.clone(),
            generator_credential_chain_digest: generator.credential_chain_digest,
            generator_signing_key_digest: generator.signing_key_digest,
            generator_scope_digest: generator.scope_digest, generator_authority_epoch: 4,
            candidate_ids: vec![id("candidate-1"), id("abstain")],
            selected_candidate_id: id("candidate-1"), selected_propensity: ProbabilityQ32::ONE,
            candidate_completeness_digest: digest("complete"), support_digest: digest("decision-support"),
            authentication_digest: digest("synthetic-decision-authentication"),
        })), "append fixture Decision");
        must(ledger.append(LedgerEvent::AuthenticatedOutcomeV2(AuthenticatedOutcomeRecordV2 {
            record_id: id("fixture-outcome-record"), outcome_id: id("fixture-outcome"),
            episode_id: id("fixture-episode"), observer_id: observer.principal_id.clone(),
            observer_controller_id: observer.principal_id.clone(),
            observer_credential_chain_digest: observer.credential_chain_digest,
            observer_signing_key_digest: observer.signing_key_digest,
            observer_scope_digest: observer.scope_digest, observer_authority_epoch: 4,
            observed_at: Some(35), value: Some(FixedQ32::ZERO),
            unit_profile_digest: digest("unit"), support_digest: digest("outcome-support"),
            latest_observable_at: 40, expected_delay_profile_digest: digest("delay"),
            terminality: AuthenticatedOutcomeTerminality::Terminal, censoring_reason: None,
            correction_predecessor: None, finalized_at: Some(35),
            authentication_digest: digest("synthetic-outcome-authentication"),
        })), "append fixture Outcome");
        let ledger = ledger.snapshot();
        let receipt = must(freeze_dataset_from_ledger(&ledger, DatasetFreezePlanV2 {
            snapshot_id: id("fixture-dataset"), objective_digest: f.bundle.objective_digest,
            inclusion_policy_digest: digest("inclusion"),
        }, f.principals[1].clone(), /*now*/ 50), "derive exact ledger Dataset");
        f.bundle.dataset_digest = receipt.snapshot.dataset_digest;
        let mut plan = plan();
        plan.dataset_digest = receipt.snapshot.dataset_digest;
        f.bundle.frozen_plan = must(freeze_cross_fold_plan_v2(plan, f.roles.clone()), "freeze bound plan");
        f.bundle.holdout_use = must(FinalHoldoutRegistry::new().consume(&f.bundle.frozen_plan), "holdout");
        Self {
            policy: SelfEvolutionSelectionPolicyV1 {
                no_change_baseline_id: f.bundle.baseline_id.clone(),
                no_change_baseline_digest: digest("baseline-bytes"), minimum_dataset_records: 2,
                minimum_future_window_micros: 10_000,
            },
            request: SelfEvolutionSelectionRequestV1 {
                selection_id: id("selection"), predecessor_id: f.bundle.baseline_id.clone(),
                predecessor_generation: must(Generation::new(7), "generation"),
                predecessor_artifact_digest: digest("baseline-bytes"),
                candidate_id: f.bundle.candidate_id.clone(),
                candidate_generation: must(Generation::new(8), "next generation"),
                candidate_artifact_digest: digest("candidate-bytes"),
            },
            evaluation: f, receipt, ledger, selector_key,
        }
    }

    fn prepare(&self, evidence: &SignedEvaluationEvidenceV1)
        -> Result<PreparedSelfEvolutionSelectionUnixMillisV2, SelfEvolutionSelectionError>
    {
        prepare_self_evolution_selection_v2_unix_millis(
            &self.policy, self.request.clone(), self.evaluation.bundle.clone(),
            self.evaluation.roles.clone(), evidence, &self.evaluation.timing,
            &self.receipt, &self.ledger, &self.evaluation.verifier, UnixMillisecondsV1(50),
        )
    }
}

#[test]
fn millis_selection_joins_original_signatures_exact_dataset_and_independent_selector() {
    let mut f = SelectionFixture::new();
    let evidence = attest(&mut f.evaluation);
    let original = (evidence.clone(), f.evaluation.timing.clone());
    let prepared = must(f.prepare(&evidence), "V4 selection preparation");
    let receipt = prepared.receipt().clone();
    let payload = must(selection_signing_payload_v1(&receipt), "selection binding");
    let mut selector = SignedLearningEvidenceV1 {
        evidence_id: id("selection-original"), principal_id: id("selector"),
        role: LearningEvidenceRoleV1::Selector, trust_digest: f.evaluation.verifier.trust_digest(),
        scope_digest: digest("shared-scope"), objective_digest: f.evaluation.bundle.objective_digest,
        authority_epoch: 4, issued_at: 50, expires_at: 90,
        payload_digest: Digest32::of_bytes(&payload), signature: [0; 64],
    };
    selector.signature = f.selector_key.sign(&selector.signing_bytes()).to_bytes();
    let selected = must(admit_self_evolution_selection_v2_unix_millis(
        prepared, &selector, &f.evaluation.verifier, UnixMillisecondsV1(50),
    ), "distinct real selector signature");
    assert_eq!(selected.receipt(), &receipt);
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    assert_eq!((evidence, f.evaluation.timing.clone()), original);
    must(selected.revalidate_current(&f.evaluation.verifier, UnixMillisecondsV1(69)), "still current");
    assert_eq!(selected.revalidate_current(&f.evaluation.verifier, UnixMillisecondsV1(70)),
        Err(SelfEvolutionSelectionError::Evidence(SignedEvidenceError::Revoked)));
}

#[test]
fn millis_selection_keeps_dataset_future_and_formal_evidence_gates() {
    let mut f = SelectionFixture::new();
    let evidence = attest(&mut f.evaluation);
    f.ledger.head_digest = digest("wrong-owner-head");
    assert!(matches!(f.prepare(&evidence), Err(SelfEvolutionSelectionError::Dataset(_))));
    let mut f = SelectionFixture::new();
    f.evaluation.bundle.retention_receipt_digests.clear();
    let evidence = attest(&mut f.evaluation);
    assert!(matches!(f.prepare(&evidence), Err(SelfEvolutionSelectionError::EvaluationRejected)));
    let mut f = SelectionFixture::new();
    f.evaluation.timing.windows[1].ends_unix_micros = 46_000;
    let evidence = attest(&mut f.evaluation);
    assert!(matches!(f.prepare(&evidence), Err(SelfEvolutionSelectionError::Evaluation(
        SignedEvaluationError::Timing(_)))));
    let mut f = SelectionFixture::new();
    let mut evidence = attest(&mut f.evaluation);
    evidence.generator_plan.issued_at *= 1000;
    assert!(f.prepare(&evidence).is_err());
}

#[test]
fn original_v3_selection_stays_separate_from_v4_signed_payload() {
    let mut f = SelectionFixture::new();
    let v4 = attest(&mut f.evaluation);
    assert!(prepare_self_evolution_selection_v1(
        &f.policy, f.request.clone(), f.evaluation.bundle.clone(), f.evaluation.roles.clone(),
        &v4, &f.evaluation.timing, &f.receipt, &f.ledger, &f.evaluation.verifier, /*now*/ 50,
    ).is_err());
    f.policy.minimum_future_window_micros = 10;
    f.evaluation.timing.frozen_unix_micros /= 1000;
    for window in &mut f.evaluation.timing.windows {
        window.starts_unix_micros /= 1000;
        window.ends_unix_micros /= 1000;
    }
    let v3 = f.evaluation.attest();
    let prepared = must(prepare_self_evolution_selection_v1(
        &f.policy, f.request, f.evaluation.bundle, f.evaluation.roles, &v3,
        &f.evaluation.timing, &f.receipt, &f.ledger, &f.evaluation.verifier, /*now*/ 50,
    ), "unchanged original V3 selection");
    assert_eq!(prepared.receipt().dataset_digest, f.receipt.snapshot.dataset_digest);
}
