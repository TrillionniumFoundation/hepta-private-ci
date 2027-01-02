//! Synthetic boundary cases using four fixture keys and full artifact plans.
//! They test the original selector admission and exact-plan join, not real
//! longitudinal outcomes, model execution, task use or production authority.

use super::super::PreparedSelfEvolutionSelectionV1;
use super::super::SelfEvolutionSelectionReceiptV1;
use super::super::admit_self_evolution_selection_v1;
use super::super::selection_signing_payload_v1;
use super::super::tests::digest;
use super::super::tests::generation;
use super::super::tests::id;
use super::super::tests::principal;
use super::super::tests::receipt;
use super::super::tests::signed;
use super::*;

use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::LearningEvidenceTrustV1;
use codex_hepta_learning_ledger::TrustedLearningSignerV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use ed25519_dalek::SigningKey;
use pretty_assertions::assert_eq;
use std::time::Duration;

fn clock(micros: u64) -> SelfEvolutionSelectionClockV1 {
    SelfEvolutionSelectionClockV1::from_unix_duration(Duration::from_micros(micros))
        .expect("fixture microsecond clock")
}

fn pair() -> crate::ProductArtifactPairV1<'static> {
    let payload = |bytes: &'static [u8], version: u64| {
        crate::ProductArtifactPayloadV1::new(
            bytes,
            generation(version),
            digest("runtime"),
            digest("adapter"),
        )
        .expect("fixture artifact")
    };
    crate::ProductArtifactPairV1 {
        candidate: payload(b"candidate policy", /*version*/ 8),
        baseline: payload(b"baseline policy", /*version*/ 7),
    }
}

fn temporal_plan(name: &str) -> crate::TemporalEvaluationPlan {
    let mut plan = crate::TemporalEvaluationPlan {
        plan_digest: Digest32::ZERO,
        evaluation_id: id(name),
        objective_digest: digest("objective"),
        fold: crate::TemporalFoldPlan {
            plan_digest: digest(&format!("{name}-fold")),
            fold_id: id(&format!("{name}-fold")),
            training_watermark: 10,
            evaluation_start: 20,
            minimum_per_action: 2,
        },
        ope: crate::OpePlan {
            plan_digest: digest(&format!("{name}-ope")),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::ONE,
            maximum_weight: FixedQ32::from_raw(4_i64 << 32),
        },
        confidence: crate::ClusterConfidencePlan {
            plan_digest: digest(&format!("{name}-confidence")),
            assumptions_digest: digest("independent-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
    };
    plan.plan_digest = plan.canonical_digest().expect("canonical fixture plan");
    plan
}

fn artifact_plan(
    artifacts: crate::ProductArtifactPairV1<'_>,
    scope: EvaluationClaimScopeV1,
) -> ProductArtifactEvaluationPlanV1 {
    let folds = (0..2)
        .map(|index| crate::CrossFoldPartitionV1 {
            fold_id: id(&format!("fold-{index}")),
            training_principals: vec![id(&format!("train-principal-{index}"))],
            training_episodes: vec![id(&format!("train-episode-{index}"))],
            training_windows: vec![id(&format!("train-window-{index}"))],
            holdout_principals: vec![id(&format!("held-principal-{index}"))],
            holdout_episodes: vec![id(&format!("held-episode-{index}"))],
            holdout_windows: vec![id(&format!("held-window-{index}"))],
            model_digest: digest(&format!("nuisance-model-{index}")),
            predictions_digest: digest(&format!("nuisance-predictions-{index}")),
        })
        .collect();
    let plan = crate::CrossFoldPlanV1 {
        plan_id: id("artifact-selection-plan"),
        claim_scope: scope,
        candidate_id: id("candidate"),
        baseline_id: id("baseline"),
        objective_digest: digest("objective"),
        dataset_digest: digest("dataset"),
        estimand_digest: digest("full-cost-net-value"),
        metric_contracts: vec![crate::MetricContractV1 {
            metric_id: id("net-value"),
            direction: crate::EvaluationDirectionV1::Maximize,
            safety_floor: None,
        }],
        family_alpha_ppm: 50_000,
        simultaneous_comparisons: 1,
        folds,
        final_holdout_window_id: id("held-window-0"),
        final_holdout_digest: digest("held-out-content"),
    };
    crate::freeze_product_artifact_evaluation_plan_v1(
        plan,
        vec![crate::MetricRoleContractV2 {
            metric_id: id("net-value"),
            role: crate::MetricRoleV2::PrimarySuperiority {
                minimum_improvement: FixedQ32::ZERO,
            },
        }],
        vec![crate::ProductMetricSourceContractV1 {
            metric_id: id("net-value"),
            source: crate::ProductMetricSourceV1::DoublyRobust,
        }],
        &temporal_plan("candidate-temporal"),
        &temporal_plan("baseline-temporal"),
        artifacts,
    )
    .expect("frozen fixture artifact plan")
}

fn selected(
    plan: &ProductArtifactEvaluationPlanV1,
    change: impl FnOnce(&mut SelfEvolutionSelectionReceiptV1),
) -> (VerifiedSelfEvolutionSelectionV1, LearningEvidenceVerifierV1) {
    let roles = [
        ("generator", LearningEvidenceRoleV1::Generator, 11_u8),
        ("evaluator", LearningEvidenceRoleV1::Evaluator, 22_u8),
        ("observer", LearningEvidenceRoleV1::Observer, 33_u8),
        ("selector", LearningEvidenceRoleV1::Selector, 44_u8),
    ];
    let keys = roles.map(|(_, _, seed)| SigningKey::from_bytes(&[seed; 32]));
    let verifier = LearningEvidenceVerifierV1::new(LearningEvidenceTrustV1 {
        scope_digest: digest("selection-scope"),
        objective_digest: digest("objective"),
        authority_epoch: 7,
        signers: roles
            .iter()
            .zip(keys.iter())
            .map(|((name, role, _), key)| TrustedLearningSignerV1 {
                principal: principal(name, digest("selection-scope"), key),
                controller_id: id(&format!("controller-{name}")),
                verifying_key: key.verifying_key().to_bytes(),
                roles: vec![*role],
                revoked_at: None,
            })
            .collect(),
    })
    .expect("fixture independent trust");
    let actor = |index: usize| {
        let (name, role, _) = roles[index];
        verifier
            .verify(
                role,
                &signed(&verifier, &keys[index], name, role, name.as_bytes()),
                name.as_bytes(),
                /*now*/ 50,
            )
            .expect("fixture original actor")
    };
    let mut record = receipt();
    record.predecessor_artifact_digest = plan.baseline_identity().payload_digest;
    record.no_change_baseline_digest = plan.baseline_identity().payload_digest;
    record.candidate_artifact_digest = plan.candidate_identity().payload_digest;
    record.predecessor_generation = plan.baseline_identity().generation;
    record.candidate_generation = plan.candidate_identity().generation;
    record.frozen_plan_digest = plan.product_plan().frozen_plan.plan_digest;
    record.evaluation_trust_digest = verifier.trust_digest();
    change(&mut record);
    let prepared = PreparedSelfEvolutionSelectionV1 {
        receipt: record,
        generator: actor(/*index*/ 0),
        evaluator: actor(/*index*/ 1),
        observer: actor(/*index*/ 2),
        snapshot_ids: Vec::new(),
        timing: crate::LongitudinalTimeEvidenceV1 {
            frozen_unix_micros: 10,
            windows: Vec::new(),
            observer: signed(
                &verifier,
                &keys[2],
                "observer",
                LearningEvidenceRoleV1::Observer,
                b"fixture timing",
            ),
        },
    };
    let payload = selection_signing_payload_v1(prepared.receipt()).expect("selection payload");
    let evidence = signed(
        &verifier,
        &keys[3],
        "selector",
        LearningEvidenceRoleV1::Selector,
        &payload,
    );
    let selection =
        admit_self_evolution_selection_v1(prepared, &evidence, &verifier, /*now*/ 50)
            .expect("original selector admission");
    (selection, verifier)
}

#[test]
fn exact_artifact_join_preserves_the_original_selection_and_both_policy_identities() {
    let artifacts = pair();
    let plan = artifact_plan(artifacts, EvaluationClaimScopeV1::SystemLongitudinal);
    let (selection, verifier) = selected(&plan, |_| {});
    let receipt = selection.receipt().clone();
    let digest = selection.selection_digest();
    let bound = bind_self_evolution_artifacts_v1(selection, &plan, &verifier, clock(/*micros*/ 50))
        .expect("exact original artifact plan");
    assert_eq!(bound.selection().receipt(), &receipt);
    assert_eq!(bound.selection().selection_digest(), digest);
    assert_eq!(
        (bound.candidate_identity(), bound.baseline_identity()),
        (
            artifacts.candidate.identity(),
            artifacts.baseline.identity()
        )
    );
    assert!(!bound.selection().receipt().authority.grants_any());
}

#[test]
fn valid_selector_signatures_cannot_replace_the_evaluated_artifact_binding() {
    let plan = artifact_plan(pair(), EvaluationClaimScopeV1::SystemLongitudinal);
    let changes: [fn(&mut SelfEvolutionSelectionReceiptV1); 8] = [
        |r| r.candidate_artifact_digest = digest("other candidate bytes"),
        |r| {
            r.predecessor_artifact_digest = digest("other baseline bytes");
            r.no_change_baseline_digest = r.predecessor_artifact_digest;
        },
        |r| {
            r.predecessor_generation = generation(/*value*/ 8);
            r.candidate_generation = generation(/*value*/ 9);
        },
        |r| r.candidate_id = id("another-candidate"),
        |r| {
            r.predecessor_id = id("another-baseline");
            r.no_change_baseline_id = r.predecessor_id.clone();
        },
        |r| r.dataset_digest = digest("another dataset"),
        |r| r.objective_digest = digest("another objective"),
        |r| r.frozen_plan_digest = digest("another frozen plan"),
    ];
    for change in changes {
        let (selection, verifier) = selected(&plan, change);
        assert!(matches!(
            bind_self_evolution_artifacts_v1(selection, &plan, &verifier, clock(/*micros*/ 50)),
            Err(SelfEvolutionSelectionError::BindingMismatch)
        ));
    }
}

#[test]
fn changing_runtime_adapter_bytes_or_order_requires_the_original_new_plan() {
    let artifacts = pair();
    let plan = artifact_plan(artifacts, EvaluationClaimScopeV1::SystemLongitudinal);
    let (selection, verifier) = selected(&plan, |_| {});
    for (bytes, runtime, adapter) in [
        (b"candidate policy".as_slice(), "another runtime", "adapter"),
        (b"candidate policy".as_slice(), "runtime", "another adapter"),
        (b"changed candidate policy".as_slice(), "runtime", "adapter"),
    ] {
        let candidate = crate::ProductArtifactPayloadV1::new(
            bytes,
            generation(/*value*/ 8),
            digest(runtime),
            digest(adapter),
        )
        .expect("changed fixture artifact");
        let changed = artifact_plan(
            crate::ProductArtifactPairV1 {
                candidate,
                baseline: artifacts.baseline,
            },
            EvaluationClaimScopeV1::SystemLongitudinal,
        );
        assert!(matches!(
            bind_self_evolution_artifacts_v1(
                selection.clone(),
                &changed,
                &verifier,
                clock(/*micros*/ 50)
            ),
            Err(SelfEvolutionSelectionError::BindingMismatch)
        ));
    }
    let swapped = artifact_plan(
        crate::ProductArtifactPairV1 {
            candidate: artifacts.baseline,
            baseline: artifacts.candidate,
        },
        EvaluationClaimScopeV1::SystemLongitudinal,
    );
    assert!(matches!(
        bind_self_evolution_artifacts_v1(selection, &swapped, &verifier, clock(/*micros*/ 50)),
        Err(SelfEvolutionSelectionError::BindingMismatch)
    ));
}

#[test]
fn artifact_binding_keeps_the_original_expiry_and_monotonic_admission_checks() {
    let plan = artifact_plan(pair(), EvaluationClaimScopeV1::SystemLongitudinal);
    let (selection, verifier) = selected(&plan, |_| {});
    for micros in [49, 91] {
        assert!(
            bind_self_evolution_artifacts_v1(selection.clone(), &plan, &verifier, clock(micros))
                .is_err()
        );
    }
    let bound = bind_self_evolution_artifacts_v1(selection, &plan, &verifier, clock(/*micros*/ 50))
        .expect("live fixture selection");
    assert!(
        bound
            .revalidate_current(&verifier, clock(/*micros*/ 90))
            .is_ok()
    );
    assert!(
        bound
            .revalidate_current(&verifier, clock(/*micros*/ 91))
            .is_err()
    );
    assert!(
        bound
            .revalidate_current(&verifier, clock(/*micros*/ 49))
            .is_err()
    );
}

#[test]
fn qualification_scope_cannot_be_joined_as_longitudinal_adoption_evidence() {
    let plan = artifact_plan(pair(), EvaluationClaimScopeV1::Qualification);
    let (selection, verifier) = selected(&plan, |_| {});
    assert!(matches!(
        bind_self_evolution_artifacts_v1(selection, &plan, &verifier, clock(/*micros*/ 50)),
        Err(SelfEvolutionSelectionError::BindingMismatch)
    ));
}
