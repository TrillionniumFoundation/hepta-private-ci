//! Make only fixture plans, before the finite fixture's actual arm commands.
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_types::Digest32;
use serde_json::json;

use super::fixture::Loaded;
use super::fixture::sid;
use super::fixture::{self};
use super::wire::Result;
use super::wire::bytes;
use super::wire::canonical;
use super::wire::check;
use super::wire::digest;
use super::wire::integer;
use super::wire::rows;
use super::wire::text;
use super::wire::{self};

pub fn make_request(loaded: &Loaded, input: &[u8]) -> Result<Vec<u8>> {
    let seed = wire::parse(input, 1024 * 1024)?;
    wire::closed(
        &seed,
        &[
            "registration_b64",
            "attempt_id",
            "arm_wall_budget_ns",
            "maximum_output_bytes",
            "failure_rule",
            "task_ids",
        ],
    )?;
    let registration = wire::parse(&bytes(&seed["registration_b64"], 1024 * 1024)?, 1024 * 1024)?;
    check(
        registration["mode"] == "direct-paired-v1",
        "actual direct registration profile",
    )?;
    check(
        seed["task_ids"]
            == json!(
                loaded
                    .host
                    .task_sources()
                    .iter()
                    .map(|row| row.0.as_str().to_owned())
                    .collect::<Vec<_>>()
            ),
        "same predeclared task selection",
    )?;
    let trial = text(&registration["contract"]["trial_id"])?;
    let attempt = text(&seed["attempt_id"])?;
    let mut tasks = Vec::new();
    for (task_id, token, input_digest) in loaded.host.task_sources() {
        tasks.push(DirectPairTaskV1 {
            parent_call_id: sid(&format!("{attempt}:{}:parent", task_id.as_str()))?,
            candidate_call_id: sid(&format!("{attempt}:{}:candidate", task_id.as_str()))?,
            component_id: Digest32::of_bytes(format!("test-component:{token}").as_bytes()),
            input_digest,
            environment_digest: digest(&loaded.config["environment_sha256"])?,
            source_tokens: vec![token],
            task_id,
        });
    }
    let mut axes = Vec::new();
    for declared in rows(&registration["contract"]["costs"], 2)? {
        let maximum = rows(&declared["maximum"], 2)?;
        check(
            maximum.len() == 2 && maximum[1] == "1",
            "native finite measurement bound must be an integer",
        )?;
        let name = text(&declared["name"])?;
        axes.push(DirectPairCostAxisV1 {
            axis_id: sid(name)?,
            unit_id: wire::id(&declared["unit"])?,
            measurement_scope_digest: fixture::scope(name),
            maximum_batch_amount: wire::amount(&maximum[0])?,
        });
    }
    let request = DirectPairPlanRequestV1 {
        plan_id: sid(&format!("{attempt}:plan"))?,
        trial_id: sid(trial)?,
        parent_batch_call_id: sid(&format!("{attempt}:parent-batch"))?,
        candidate_batch_call_id: sid(&format!("{attempt}:candidate-batch"))?,
        contract_digest: digest(&registration["allocation"]["contract_sha256"])?,
        risk_reservation_digest: Digest32::of_bytes(&canonical(&registration["allocation"])?),
        source_use_receipt_digest: loaded.host.source_use_binding(),
        rubric_digest: loaded.rubric()?,
        generator_id: sid("direct-generator")?,
        evaluator_id: sid("direct-evaluator")?,
        observer_id: sid("direct-observer")?,
        failure_rule: match text(&seed["failure_rule"])? {
            "NoNumericFailure" => DirectPairFailureRuleV1::NoNumericFailure,
            "ObservedDeadlineFailureIsZero" => {
                DirectPairFailureRuleV1::ObservedDeadlineFailureIsZero
            }
            _ => return Err("unknown frozen failure rule".into()),
        },
        arm_order: [DirectPairRoleV1::Parent, DirectPairRoleV1::Candidate],
        arm_wall_budget_ns: integer(&seed["arm_wall_budget_ns"])?,
        maximum_output_bytes: u32::try_from(integer(&seed["maximum_output_bytes"])?)?,
        tasks,
        cost_axes: axes,
    };
    let plan = freeze_direct_pair_plan_v1(request, loaded.artifacts()?)?;
    let row = plan.request();
    let plan_wire = json!({
        "plan_id": row.plan_id.as_str(), "trial_id": row.trial_id.as_str(),
        "parent_batch_call_id": row.parent_batch_call_id.as_str(), "candidate_batch_call_id": row.candidate_batch_call_id.as_str(),
        "contract_sha256": row.contract_digest.to_string(), "risk_reservation_sha256": row.risk_reservation_digest.to_string(),
        "source_use_receipt_sha256": row.source_use_receipt_digest.to_string(), "rubric_sha256": row.rubric_digest.to_string(),
        "generator_id": row.generator_id.as_str(), "evaluator_id": row.evaluator_id.as_str(), "observer_id": row.observer_id.as_str(),
        "failure_rule": format!("{:?}", row.failure_rule), "arm_order": ["Parent", "Candidate"],
        "arm_wall_budget_ns": row.arm_wall_budget_ns, "maximum_output_bytes": row.maximum_output_bytes,
        "tasks": row.tasks.iter().map(|task| json!({
            "task_id": task.task_id.as_str(), "parent_call_id": task.parent_call_id.as_str(),
            "candidate_call_id": task.candidate_call_id.as_str(), "component_sha256": task.component_id.to_string(),
            "input_sha256": task.input_digest.to_string(), "environment_sha256": task.environment_digest.to_string(),
            "source_tokens": task.source_tokens.iter().map(ToString::to_string).collect::<Vec<_>>(),
        })).collect::<Vec<_>>(),
        "cost_axes": row.cost_axes.iter().map(|axis| json!({
            "axis_id": axis.axis_id.as_str(), "unit_id": axis.unit_id.as_str(),
            "measurement_scope_sha256": axis.measurement_scope_digest.to_string(),
            "maximum_batch_amount": axis.maximum_batch_amount.to_string(),
        })).collect::<Vec<_>>(),
    });
    let payload = direct_pair_plan_signing_payload_v1(&plan)?;
    let trust = loaded.trust.read().map_err(|_| "fixture trust poisoned")?;
    let generator = fixture::sign(
        &loaded.config,
        &trust,
        LearningEvidenceRoleV1::Generator,
        &payload,
    )?;
    let evaluator = fixture::sign(
        &loaded.config,
        &trust,
        LearningEvidenceRoleV1::Evaluator,
        &payload,
    )?;
    let mut calls = vec![
        row.parent_batch_call_id.as_str(),
        row.candidate_batch_call_id.as_str(),
    ];
    for task in &row.tasks {
        calls.push(task.parent_call_id.as_str());
        calls.push(task.candidate_call_id.as_str());
    }
    calls.sort();
    let value = json!({
        "schema": "hepta-direct-pair-request-v1", "plan": plan_wire, "plan_sha256": plan.digest().to_string(),
        "parent": wire::artifact_wire(plan.parent()), "candidate": wire::artifact_wire(plan.candidate()),
        "generator_plan": wire::signed_wire(&generator), "evaluator_plan": wire::signed_wire(&evaluator),
        "source_identities": loaded.source_identities(), "task_call_ids": calls,
    });
    let raw = canonical(&value)?;
    // The same closed reader/computed-artifact comparator must accept this producer.
    wire::request(&raw, loaded.artifacts()?)?;
    Ok(raw)
}
