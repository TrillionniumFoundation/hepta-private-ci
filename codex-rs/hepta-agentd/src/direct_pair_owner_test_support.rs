//! Pure validation fixtures: every arm is NotStarted and every cost is unknown.
//! These records are not an execution, risk allocation, deployed Observer or reward.

use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

fn id(name: &str) -> StableId {
    StableId::new(name).expect("fixture id")
}
pub fn digest(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}

pub fn artifacts() -> ProductArtifactPairV1<'static> {
    ProductArtifactPairV1 {
        baseline: ProductArtifactPayloadV1::new(
            b"owner-validation-parent-not-executed",
            Generation::new(1).expect("generation"),
            digest("owner-validation-runtime"),
            digest("owner-validation-semantics"),
        )
        .expect("parent payload"),
        candidate: ProductArtifactPayloadV1::new(
            b"owner-validation-candidate-not-executed",
            Generation::new(2).expect("generation"),
            digest("owner-validation-runtime"),
            digest("owner-validation-semantics"),
        )
        .expect("candidate payload"),
    }
}

pub fn plan<T: DirectPairTrustOwnerV1>(host: &DirectPairMemoryHostV1<T>) -> DirectPairPlanV1 {
    let tasks = host
        .task_sources()
        .into_iter()
        .map(|(task_id, token, input_digest)| DirectPairTaskV1 {
            parent_call_id: id(&format!("{}:parent-not-started", task_id.as_str())),
            candidate_call_id: id(&format!("{}:candidate-not-started", task_id.as_str())),
            task_id,
            component_id: digest(&format!("owner-control-component:{token}")),
            input_digest,
            environment_digest: digest("owner-control-environment"),
            source_tokens: vec![token],
        })
        .collect();
    freeze_direct_pair_plan_v1(
        DirectPairPlanRequestV1 {
            plan_id: id("owner-control-plan"),
            trial_id: id("owner-control-trial"),
            parent_batch_call_id: id("owner-control-parent-batch"),
            candidate_batch_call_id: id("owner-control-candidate-batch"),
            contract_digest: digest("fixture-only-no-statistical-contract"),
            risk_reservation_digest: digest("fixture-only-no-actual-risk-reservation"),
            source_use_receipt_digest: host.source_use_binding(),
            rubric_digest: digest("fixture-only-no-quality-observation"),
            generator_id: id("generator"),
            evaluator_id: id("evaluator"),
            observer_id: id("observer"),
            failure_rule: DirectPairFailureRuleV1::NoNumericFailure,
            arm_order: [DirectPairRoleV1::Parent, DirectPairRoleV1::Candidate],
            arm_wall_budget_ns: 100_000_000,
            maximum_output_bytes: 1_024,
            tasks,
            cost_axes: vec![DirectPairCostAxisV1 {
                axis_id: id("owned-cpu"),
                unit_id: id("nanosecond"),
                measurement_scope_digest: digest("unmeasured-owner-control-arm"),
                maximum_batch_amount: 1_000_000_000,
            }],
        },
        artifacts(),
    )
    .expect("actual payload-bound fixture plan")
}

pub fn original(plan: &DirectPairPlanV1, observed_at_unix_seconds: u64) -> DirectPairOriginalV1 {
    let pending_arm = |task: &DirectPairTaskV1, role: DirectPairRoleV1| DirectPairArmV1 {
        call_id: match role {
            DirectPairRoleV1::Parent => task.parent_call_id.clone(),
            DirectPairRoleV1::Candidate => task.candidate_call_id.clone(),
        },
        input_digest: task.input_digest,
        environment_digest: task.environment_digest,
        artifact: match role {
            DirectPairRoleV1::Parent => plan.parent(),
            DirectPairRoleV1::Candidate => plan.candidate(),
        },
        physical: DirectPairPhysicalStateV1::NotStarted,
        original_run_digest: None,
        original_output_digest: None,
        quality: DirectPairQualityV1::Pending,
    };
    let unknown = || {
        plan.request()
            .cost_axes
            .iter()
            .map(|axis| DirectPairMeasuredCostV1 {
                axis_id: axis.axis_id.clone(),
                amount: None,
                scope_complete: false,
                original_receipt_digest: None,
            })
            .collect()
    };
    DirectPairOriginalV1 {
        plan_digest: plan.digest(),
        execution_claim_digest: digest("fixture-only-no-execution-claim"),
        observer_request_digest: digest("fixture-only-no-observer-call"),
        execution_manifest_digest: digest("fixture-only-no-executed-arm"),
        observed_at: observed_at_unix_seconds,
        parent_batch_call_id: plan.request().parent_batch_call_id.clone(),
        candidate_batch_call_id: plan.request().candidate_batch_call_id.clone(),
        parent_batch_receipt_digest: None,
        candidate_batch_receipt_digest: None,
        tasks: plan
            .request()
            .tasks
            .iter()
            .map(|task| DirectPairTaskResultV1 {
                task_id: task.task_id.clone(),
                parent: pending_arm(task, DirectPairRoleV1::Parent),
                candidate: pending_arm(task, DirectPairRoleV1::Candidate),
            })
            .collect(),
        parent_costs: unknown(),
        candidate_costs: unknown(),
        common_costs: unknown(),
    }
}

pub fn attest(
    plan: &DirectPairPlanV1,
    original: &DirectPairOriginalV1,
    sign: impl Fn(LearningEvidenceRoleV1, &[u8]) -> TestResult<SignedLearningEvidenceV1>,
) -> TestResult<DirectPairAttestationsV1> {
    let payload = direct_pair_plan_signing_payload_v1(plan)?;
    Ok(DirectPairAttestationsV1 {
        generator_plan: sign(LearningEvidenceRoleV1::Generator, &payload)?,
        evaluator_plan: sign(LearningEvidenceRoleV1::Evaluator, &payload)?,
        observer_outcomes: sign(
            LearningEvidenceRoleV1::Observer,
            &direct_pair_observer_signing_payload_v1(original)?,
        )?,
    })
}

pub fn compare<T: DirectPairTrustOwnerV1>(
    host: &DirectPairMemoryHostV1<T>,
    plan: &DirectPairPlanV1,
    original: &DirectPairOriginalV1,
    evidence: &DirectPairAttestationsV1,
) -> Result<DirectPairComparedV1, DirectPairErrorV1> {
    host.compare(
        plan,
        artifacts(),
        original.execution_claim_digest,
        original,
        evidence,
    )
}

pub fn original_input_readback(
    plan: &DirectPairPlanV1,
    original: &DirectPairOriginalV1,
    evidence: &DirectPairAttestationsV1,
) -> TestResult<serde_json::Value> {
    let signed = |value: &SignedLearningEvidenceV1| {
        serde_json::json!({
            "original_signing_bytes": value.signing_bytes(),
            "original_signature": value.signature.to_vec(),
        })
    };
    Ok(serde_json::json!({
        "plan_payload_bytes": direct_pair_plan_signing_payload_v1(plan)?,
        "original_outcome_bytes": direct_pair_original_bytes_v1(original)?,
        "generator": signed(&evidence.generator_plan),
        "evaluator": signed(&evidence.evaluator_plan),
        "observer": signed(&evidence.observer_outcomes),
        "all_arm_states": "NotStarted",
        "all_quality": "Pending",
        "all_cost_amounts": null,
        "execution_or_risk_allocation_claimed": false,
    }))
}
