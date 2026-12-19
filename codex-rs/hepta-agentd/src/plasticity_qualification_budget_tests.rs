//! Admission metering uses a real sealed qualification, before any worker runs.
use super::super::*;
use super::*;
use codex_hepta_intelligence::CandidateEvaluationAdmissionV1;
use codex_hepta_intelligence_eval::*;

#[path = "plasticity_qualification_test_support.rs"]
mod qualification_support;

fn request_with_qualification() -> ParameterPlasticityProductRequestV1 {
    let root = tempfile::tempdir().expect("budget fixture");
    let objective = digest("plasticity-objective");
    let mut ledger = DurableLedger::create(
        new_file(&root.path().join("ledger")),
        digest("budget-ledger-binding"),
        32,
    )
    .expect("ledger");
    ledger
        .append_qualification(Digest32::ZERO, ledger_decision(objective))
        .expect("ledger decision");
    let sources = build_owner_sources(root.path(), &ledger, objective, digest("budget-model"));
    let signing = SigningFixture::new();
    let verifier = signing.verifier(objective);
    let mut request = signed_request(&sources, &ledger, &signing, &verifier);
    let roles = vec![MetricRoleContractV2 {
        metric_id: id("budget-metric"),
        role: MetricRoleV2::PrimarySuperiority {
            minimum_improvement: FixedQ32::ZERO,
        },
    }];
    let (runner, temporal) = qualification_support::evaluate(
        CrossFoldPlanV1 {
            plan_id: id("budget-plan"),
            claim_scope: EvaluationClaimScopeV1::Qualification,
            candidate_id: id("budget-candidate"),
            baseline_id: request.admission.baseline_id.clone(),
            objective_digest: objective,
            dataset_digest: request.admission.dataset_digest,
            estimand_digest: digest("budget-estimand"),
            metric_contracts: vec![MetricContractV1 {
                metric_id: id("budget-metric"),
                direction: EvaluationDirectionV1::Maximize,
                safety_floor: None,
            }],
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            folds: (0..2)
                .map(|index| CrossFoldPartitionV1 {
                    fold_id: id(&format!("budget-fold-{index}")),
                    training_principals: vec![id("training-principal")],
                    training_episodes: vec![id("training-episode")],
                    training_windows: vec![id("training-window")],
                    holdout_principals: vec![id(&format!("holdout-principal-{index}"))],
                    holdout_episodes: vec![id(&format!("holdout-episode-{index}"))],
                    holdout_windows: vec![id(&format!("holdout-window-{index}"))],
                    model_digest: digest("fold-model"),
                    predictions_digest: digest("fold-predictions"),
                })
                .collect(),
            final_holdout_window_id: id("holdout-window-1"),
            final_holdout_digest: digest("budget-final-holdout"),
        },
        roles.clone(),
        vec![id("budget-snapshot")],
        vec![id("holdout-window-1")],
    );
    let context = ProductQualificationContextV1 {
        generator: signing.principals[0].clone(),
        evaluator: signing.principals[2].clone(),
        retention_receipt_digests: Vec::new(),
        unlearning_receipt_digest: Digest32::ZERO,
    };
    let bundle = runner
        .qualification_bundle(&temporal, &context)
        .expect("canonical qualification bundle");
    let evidence = SignedEvaluationEvidenceV1 {
        generator_plan: signing.sign(
            &verifier,
            objective,
            0,
            LearningEvidenceRoleV1::Generator,
            bundle.frozen_plan.plan_digest.as_array(),
        ),
        evaluator_bundle: signing.sign(
            &verifier,
            objective,
            2,
            LearningEvidenceRoleV1::Evaluator,
            &evaluation_signing_payload_v2(&bundle, &roles).expect("evaluation payload"),
        ),
    };
    let qualification = runner
        .qualify_and_persist(
            &temporal,
            &context,
            &evidence,
            ProductTimingEvidenceV1::Qualification,
            &verifier,
            50,
            &mut qualification_support::Sink(digest("budget-publication")),
        )
        .expect("sealed qualification");
    qualification
        .validate_integrity()
        .expect("real receipt seal");
    // Meter every supplied evaluation before product validation, including a
    // changed public receipt. This fixture installs no product worker.
    request.evaluations.push(CandidateEvaluationAdmissionV1 {
        bundle,
        qualification,
        metric_roles: roles,
        evidence,
    });
    request
}

fn closed_handle(limits: PlasticityRuntimeLimitsV1) -> PlasticityRuntimeHandleV1 {
    let limits = limits.validate().expect("bounded fixture limits");
    let (parameter_sender, _parameter_receiver) = mpsc::channel(1);
    let (topology_sender, _topology_receiver) = mpsc::channel(1);
    PlasticityRuntimeHandleV1 {
        parameter_sender,
        topology_sender,
        byte_budget: Arc::new(Semaphore::new(limits.maximum_inflight_accounted_bytes)),
        work_budget: Arc::new(Semaphore::new(limits.maximum_inflight_work_units)),
        limits,
        metrics: Arc::new(PlasticityRuntimeMetricsInnerV1::default()),
    }
}

#[tokio::test]
async fn qualification_collections_are_metered_before_queue_admission() {
    let original = request_with_qualification();
    let (bytes, work) = estimate_parameter_request(&original).expect("original estimate");
    for snapshot in [true, false] {
        for limit_bytes in [true, false] {
            let handle = closed_handle(PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: 1,
                maximum_inflight_accounted_bytes: if limit_bytes {
                    bytes
                } else {
                    DEFAULT_INFLIGHT_BYTES
                },
                maximum_inflight_work_units: if limit_bytes {
                    DEFAULT_INFLIGHT_WORK_UNITS
                } else {
                    work
                },
                ..PlasticityRuntimeLimitsV1::default()
            });
            // A request at the limit reaches the closed channel; the extra item
            // alone must trigger a budget refusal before touching that channel.
            assert!(matches!(
                handle
                    .propose_parameter_until(original.clone(), 50, 55)
                    .await,
                Err(PlasticityRuntimeCallErrorV1::Closed)
            ));
            let mut larger = original.clone();
            let qualification = &mut larger.evaluations[0].qualification;
            if snapshot {
                qualification.snapshot_ids.push(id("extra-snapshot"));
            } else {
                qualification
                    .decision
                    .decision
                    .failed_metrics
                    .push(id("extra-metric"));
            }
            let result = handle.propose_parameter_until(larger, 50, 55).await;
            if limit_bytes {
                assert!(matches!(
                    result,
                    Err(PlasticityRuntimeCallErrorV1::RequestTooLarge)
                ));
            } else {
                assert!(matches!(
                    result,
                    Err(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)
                ));
            }
            assert_eq!(
                handle.byte_budget.available_permits(),
                handle.limits.maximum_inflight_accounted_bytes
            );
            assert_eq!(
                handle.work_budget.available_permits(),
                handle.limits.maximum_inflight_work_units
            );
            let metrics = handle.metrics();
            assert_eq!(metrics.byte_budget_rejected, u64::from(limit_bytes));
            assert_eq!(metrics.work_budget_rejected, u64::from(!limit_bytes));
            assert_eq!(metrics.parameter_enqueued, 0);
            assert_eq!(metrics.topology_enqueued, 0);
        }
    }
}
