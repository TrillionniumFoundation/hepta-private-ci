//! Closed test-domain bridge wire. Actual admission uses the production direct kernel.
use std::collections::BTreeSet;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use codex_hepta_intelligence_eval::*;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::SignedLearningEvidenceV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use serde_json::Value;
use serde_json::json;

pub type Result<T> = std::result::Result<T, Box<dyn std::error::Error>>;

pub fn check(condition: bool, message: &'static str) -> Result<()> {
    if !condition {
        return Err(message.into());
    }
    Ok(())
}

pub fn canonical(value: &Value) -> Result<Vec<u8>> {
    fn sorted(value: &Value) -> Value {
        match value {
            Value::Object(object) => {
                let ordered: std::collections::BTreeMap<_, _> = object
                    .iter()
                    .map(|(key, value)| (key.clone(), sorted(value)))
                    .collect();
                Value::Object(ordered.into_iter().collect())
            }
            Value::Array(rows) => Value::Array(rows.iter().map(sorted).collect()),
            value => value.clone(),
        }
    }
    let encoded = serde_json::to_string(&sorted(value))?;
    let mut ascii = String::with_capacity(encoded.len());
    for character in encoded.chars() {
        if character as u32 <= 0x7e {
            ascii.push(character);
        } else {
            for unit in character.encode_utf16(&mut [0; 2]).iter() {
                ascii.push_str(&format!("\\u{unit:04x}"));
            }
        }
    }
    Ok(ascii.into_bytes())
}

pub fn parse(raw: &[u8], maximum: usize) -> Result<Value> {
    check(
        !raw.is_empty() && raw.len() <= maximum,
        "bounded exact JSON",
    )?;
    let value: Value = serde_json::from_slice(raw)?;
    check(
        canonical(&value)? == raw,
        "canonical original JSON required",
    )?;
    Ok(value)
}

pub fn closed(value: &Value, names: &[&str]) -> Result<()> {
    let object = value.as_object().ok_or("closed object required")?;
    let actual: BTreeSet<_> = object.keys().map(String::as_str).collect();
    check(
        actual == names.iter().copied().collect(),
        "unknown or missing field",
    )
}

pub fn text(value: &Value) -> Result<&str> {
    let value = value.as_str().ok_or("string required")?;
    check(!value.is_empty() && value.len() <= 4096, "bounded string")?;
    Ok(value)
}

pub fn id(value: &Value) -> Result<StableId> {
    Ok(StableId::new(text(value)?)?)
}
pub fn digest(value: &Value) -> Result<Digest32> {
    Ok(text(value)?.parse()?)
}
pub fn integer(value: &Value) -> Result<u64> {
    value
        .as_u64()
        .ok_or_else(|| "unsigned integer required".into())
}
pub fn amount(value: &Value) -> Result<u128> {
    let raw = text(value)?;
    let amount = raw.parse::<u128>()?;
    check(
        amount.to_string() == raw,
        "canonical u128 measurement required",
    )?;
    Ok(amount)
}
pub fn rows(value: &Value, maximum: usize) -> Result<&[Value]> {
    let rows = value.as_array().ok_or("array required")?;
    check(rows.len() <= maximum, "row bound exceeded")?;
    Ok(rows)
}
pub fn bytes(value: &Value, maximum: usize) -> Result<Vec<u8>> {
    let value = value.as_str().ok_or("base64 required")?;
    check(value.len() <= 4 * maximum.div_ceil(3), "base64 bound")?;
    let raw = STANDARD.decode(value)?;
    check(
        raw.len() <= maximum && STANDARD.encode(&raw) == value,
        "canonical bounded bytes",
    )?;
    Ok(raw)
}
pub fn encoded(raw: &[u8]) -> Value {
    Value::String(STANDARD.encode(raw))
}
pub fn optional_digest(value: &Value) -> Result<Option<Digest32>> {
    if value.is_null() {
        Ok(None)
    } else {
        Ok(Some(digest(value)?))
    }
}

pub fn role(value: &Value) -> Result<DirectPairRoleV1> {
    match text(value)? {
        "Parent" => Ok(DirectPairRoleV1::Parent),
        "Candidate" => Ok(DirectPairRoleV1::Candidate),
        _ => Err("unknown arm role".into()),
    }
}

pub fn artifact(value: &Value) -> Result<ProductArtifactIdentityV1> {
    closed(
        value,
        &[
            "payload_sha256",
            "encoded_size_bytes",
            "generation",
            "runtime_sha256",
            "adapter_sha256",
        ],
    )?;
    Ok(ProductArtifactIdentityV1 {
        payload_digest: digest(&value["payload_sha256"])?,
        encoded_size_bytes: integer(&value["encoded_size_bytes"])?,
        generation: Generation::new(integer(&value["generation"])?)?,
        runtime_digest: digest(&value["runtime_sha256"])?,
        adapter_semantics_digest: digest(&value["adapter_sha256"])?,
    })
}

pub fn artifact_wire(value: ProductArtifactIdentityV1) -> Value {
    json!({"payload_sha256": value.payload_digest.to_string(), "encoded_size_bytes": value.encoded_size_bytes,
           "generation": value.generation.get(), "runtime_sha256": value.runtime_digest.to_string(),
           "adapter_sha256": value.adapter_semantics_digest.to_string()})
}

pub fn signed(value: &Value) -> Result<SignedLearningEvidenceV1> {
    closed(
        value,
        &[
            "evidence_id",
            "principal_id",
            "role",
            "trust_sha256",
            "scope_sha256",
            "objective_sha256",
            "authority_epoch",
            "issued_at",
            "expires_at",
            "payload_sha256",
            "signature_b64",
        ],
    )?;
    let role = match text(&value["role"])? {
        "Generator" => LearningEvidenceRoleV1::Generator,
        "Evaluator" => LearningEvidenceRoleV1::Evaluator,
        "Observer" => LearningEvidenceRoleV1::Observer,
        _ => return Err("unsupported direct evidence role".into()),
    };
    let signature = bytes(&value["signature_b64"], 64)?
        .try_into()
        .map_err(|_| "signature byte length")?;
    Ok(SignedLearningEvidenceV1 {
        evidence_id: id(&value["evidence_id"])?,
        principal_id: id(&value["principal_id"])?,
        role,
        trust_digest: digest(&value["trust_sha256"])?,
        scope_digest: digest(&value["scope_sha256"])?,
        objective_digest: digest(&value["objective_sha256"])?,
        authority_epoch: integer(&value["authority_epoch"])?,
        issued_at: integer(&value["issued_at"])?,
        expires_at: integer(&value["expires_at"])?,
        payload_digest: digest(&value["payload_sha256"])?,
        signature,
    })
}

pub fn signed_wire(value: &SignedLearningEvidenceV1) -> Value {
    json!({"evidence_id": value.evidence_id.as_str(), "principal_id": value.principal_id.as_str(),
        "role": format!("{:?}", value.role), "trust_sha256": value.trust_digest.to_string(),
        "scope_sha256": value.scope_digest.to_string(), "objective_sha256": value.objective_digest.to_string(),
        "authority_epoch": value.authority_epoch, "issued_at": value.issued_at, "expires_at": value.expires_at,
        "payload_sha256": value.payload_digest.to_string(), "signature_b64": encoded(&value.signature)})
}

pub struct Request {
    pub value: Value,
    pub plan: DirectPairPlanV1,
    pub generator: SignedLearningEvidenceV1,
    pub evaluator: SignedLearningEvidenceV1,
}

pub fn request(raw: &[u8], artifacts: ProductArtifactPairV1<'_>) -> Result<Request> {
    let value = parse(raw, 1024 * 1024)?;
    closed(
        &value,
        &[
            "schema",
            "plan",
            "plan_sha256",
            "parent",
            "candidate",
            "generator_plan",
            "evaluator_plan",
            "source_identities",
            "task_call_ids",
        ],
    )?;
    check(
        value["schema"] == "hepta-direct-pair-request-v1",
        "direct request schema",
    )?;
    let row = &value["plan"];
    closed(
        row,
        &[
            "plan_id",
            "trial_id",
            "parent_batch_call_id",
            "candidate_batch_call_id",
            "contract_sha256",
            "risk_reservation_sha256",
            "source_use_receipt_sha256",
            "rubric_sha256",
            "generator_id",
            "evaluator_id",
            "observer_id",
            "failure_rule",
            "arm_order",
            "arm_wall_budget_ns",
            "maximum_output_bytes",
            "tasks",
            "cost_axes",
        ],
    )?;
    let mut tasks = Vec::new();
    for task in rows(&row["tasks"], 255)? {
        closed(
            task,
            &[
                "task_id",
                "parent_call_id",
                "candidate_call_id",
                "component_sha256",
                "input_sha256",
                "environment_sha256",
                "source_tokens",
            ],
        )?;
        tasks.push(DirectPairTaskV1 {
            task_id: id(&task["task_id"])?,
            parent_call_id: id(&task["parent_call_id"])?,
            candidate_call_id: id(&task["candidate_call_id"])?,
            component_id: digest(&task["component_sha256"])?,
            input_digest: digest(&task["input_sha256"])?,
            environment_digest: digest(&task["environment_sha256"])?,
            source_tokens: rows(&task["source_tokens"], 256)?
                .iter()
                .map(digest)
                .collect::<Result<_>>()?,
        });
    }
    let mut axes = Vec::new();
    for axis in rows(&row["cost_axes"], 8)? {
        closed(
            axis,
            &[
                "axis_id",
                "unit_id",
                "measurement_scope_sha256",
                "maximum_batch_amount",
            ],
        )?;
        axes.push(DirectPairCostAxisV1 {
            axis_id: id(&axis["axis_id"])?,
            unit_id: id(&axis["unit_id"])?,
            measurement_scope_digest: digest(&axis["measurement_scope_sha256"])?,
            maximum_batch_amount: amount(&axis["maximum_batch_amount"])?,
        });
    }
    let order = rows(&row["arm_order"], 2)?
        .iter()
        .map(role)
        .collect::<Result<Vec<_>>>()?;
    let order = order.try_into().map_err(|_| "exactly two ordered arms")?;
    let plan = freeze_direct_pair_plan_v1(
        DirectPairPlanRequestV1 {
            plan_id: id(&row["plan_id"])?,
            trial_id: id(&row["trial_id"])?,
            parent_batch_call_id: id(&row["parent_batch_call_id"])?,
            candidate_batch_call_id: id(&row["candidate_batch_call_id"])?,
            contract_digest: digest(&row["contract_sha256"])?,
            risk_reservation_digest: digest(&row["risk_reservation_sha256"])?,
            source_use_receipt_digest: digest(&row["source_use_receipt_sha256"])?,
            rubric_digest: digest(&row["rubric_sha256"])?,
            generator_id: id(&row["generator_id"])?,
            evaluator_id: id(&row["evaluator_id"])?,
            observer_id: id(&row["observer_id"])?,
            failure_rule: match text(&row["failure_rule"])? {
                "NoNumericFailure" => DirectPairFailureRuleV1::NoNumericFailure,
                "ObservedDeadlineFailureIsZero" => {
                    DirectPairFailureRuleV1::ObservedDeadlineFailureIsZero
                }
                _ => return Err("unregistered failure rule".into()),
            },
            arm_order: order,
            arm_wall_budget_ns: integer(&row["arm_wall_budget_ns"])?,
            maximum_output_bytes: u32::try_from(integer(&row["maximum_output_bytes"])?)?,
            tasks,
            cost_axes: axes,
        },
        artifacts,
    )?;
    check(
        plan.digest() == digest(&value["plan_sha256"])?
            && plan.parent() == artifact(&value["parent"])?
            && plan.candidate() == artifact(&value["candidate"])?,
        "actual artifact/plan identity",
    )?;
    let mut expected = vec![
        plan.request().parent_batch_call_id.as_str().to_owned(),
        plan.request().candidate_batch_call_id.as_str().to_owned(),
    ];
    for task in &plan.request().tasks {
        expected.push(task.parent_call_id.as_str().to_owned());
        expected.push(task.candidate_call_id.as_str().to_owned());
    }
    expected.sort();
    check(
        canonical(&json!(expected))? == canonical(&value["task_call_ids"])?,
        "frozen complete task/batch calls",
    )?;
    Ok(Request {
        generator: signed(&value["generator_plan"])?,
        evaluator: signed(&value["evaluator_plan"])?,
        value,
        plan,
    })
}

pub fn arm_wire(value: &DirectPairArmV1) -> Value {
    let quality = match &value.quality {
        DirectPairQualityV1::Observed { accepted } => {
            json!({"state": "Observed", "accepted": accepted})
        }
        DirectPairQualityV1::Pending => json!({"state": "Pending"}),
        DirectPairQualityV1::Censored { reason } => {
            json!({"state": "Censored", "reason": reason.as_str()})
        }
    };
    json!({"call_id": value.call_id.as_str(), "input_sha256": value.input_digest.to_string(),
        "environment_sha256": value.environment_digest.to_string(), "artifact": artifact_wire(value.artifact),
        "physical": format!("{:?}", value.physical),
        "original_run_sha256": value.original_run_digest.map(|digest| digest.to_string()),
        "original_output_sha256": value.original_output_digest.map(|digest| digest.to_string()), "quality": quality})
}

pub fn arm(value: &Value) -> Result<DirectPairArmV1> {
    closed(
        value,
        &[
            "call_id",
            "input_sha256",
            "environment_sha256",
            "artifact",
            "physical",
            "original_run_sha256",
            "original_output_sha256",
            "quality",
        ],
    )?;
    let quality = &value["quality"];
    let quality = match text(&quality["state"])? {
        "Observed" => {
            closed(quality, &["state", "accepted"])?;
            DirectPairQualityV1::Observed {
                accepted: quality["accepted"].as_bool().ok_or("observed bool")?,
            }
        }
        "Pending" => {
            closed(quality, &["state"])?;
            DirectPairQualityV1::Pending
        }
        "Censored" => {
            closed(quality, &["state", "reason"])?;
            DirectPairQualityV1::Censored {
                reason: id(&quality["reason"])?,
            }
        }
        _ => return Err("unknown observation state".into()),
    };
    Ok(DirectPairArmV1 {
        call_id: id(&value["call_id"])?,
        input_digest: digest(&value["input_sha256"])?,
        environment_digest: digest(&value["environment_sha256"])?,
        artifact: artifact(&value["artifact"])?,
        physical: match text(&value["physical"])? {
            "NotStarted" => DirectPairPhysicalStateV1::NotStarted,
            "Completed" => DirectPairPhysicalStateV1::Completed,
            "Failed" => DirectPairPhysicalStateV1::Failed,
            "TimedOut" => DirectPairPhysicalStateV1::TimedOut,
            "Cancelled" => DirectPairPhysicalStateV1::Cancelled,
            "Indeterminate" => DirectPairPhysicalStateV1::Indeterminate,
            _ => return Err("unknown physical state".into()),
        },
        original_run_digest: optional_digest(&value["original_run_sha256"])?,
        original_output_digest: optional_digest(&value["original_output_sha256"])?,
        quality,
    })
}

pub fn outcome_wire(original: &DirectPairOriginalV1) -> Value {
    json!({"plan_sha256": original.plan_digest.to_string(),
        "execution_claim_sha256": original.execution_claim_digest.to_string(),
        "observer_request_sha256": original.observer_request_digest.to_string(),
        "execution_manifest_sha256": original.execution_manifest_digest.to_string(),
        "observed_at": original.observed_at,
        "parent_batch_call_id": original.parent_batch_call_id.as_str(),
        "candidate_batch_call_id": original.candidate_batch_call_id.as_str(),
        "parent_batch_receipt_sha256": original.parent_batch_receipt_digest.map(|digest| digest.to_string()),
        "candidate_batch_receipt_sha256": original.candidate_batch_receipt_digest.map(|digest| digest.to_string()),
        "tasks": original.tasks.iter().map(|row| json!({"task_id": row.task_id.as_str(),
            "parent": arm_wire(&row.parent), "candidate": arm_wire(&row.candidate)})).collect::<Vec<_>>()})
}

pub fn outcome(value: &Value) -> Result<DirectPairOriginalV1> {
    closed(
        value,
        &[
            "plan_sha256",
            "execution_claim_sha256",
            "observer_request_sha256",
            "execution_manifest_sha256",
            "observed_at",
            "parent_batch_call_id",
            "candidate_batch_call_id",
            "parent_batch_receipt_sha256",
            "candidate_batch_receipt_sha256",
            "tasks",
        ],
    )?;
    let mut tasks = Vec::new();
    for row in rows(&value["tasks"], 256)? {
        closed(row, &["task_id", "parent", "candidate"])?;
        tasks.push(DirectPairTaskResultV1 {
            task_id: id(&row["task_id"])?,
            parent: arm(&row["parent"])?,
            candidate: arm(&row["candidate"])?,
        });
    }
    Ok(DirectPairOriginalV1 {
        plan_digest: digest(&value["plan_sha256"])?,
        execution_claim_digest: digest(&value["execution_claim_sha256"])?,
        observer_request_digest: digest(&value["observer_request_sha256"])?,
        execution_manifest_digest: digest(&value["execution_manifest_sha256"])?,
        observed_at: integer(&value["observed_at"])?,
        parent_batch_call_id: id(&value["parent_batch_call_id"])?,
        candidate_batch_call_id: id(&value["candidate_batch_call_id"])?,
        parent_batch_receipt_digest: optional_digest(&value["parent_batch_receipt_sha256"])?,
        candidate_batch_receipt_digest: optional_digest(&value["candidate_batch_receipt_sha256"])?,
        tasks,
        parent_costs: Vec::new(),
        candidate_costs: Vec::new(),
        common_costs: Vec::new(),
    })
}

pub fn counts(value: DirectPairPhysicalCountsV1) -> Value {
    json!({"not_started": value.not_started, "completed": value.completed, "failed": value.failed,
        "timed_out": value.timed_out, "cancelled": value.cancelled, "indeterminate": value.indeterminate})
}
