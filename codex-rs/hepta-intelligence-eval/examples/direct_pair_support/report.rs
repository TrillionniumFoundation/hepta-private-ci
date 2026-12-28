//! Source-bound readback of retained arm/Observer material; no propensity fields.
use std::collections::BTreeSet;
use std::fs::File;

use codex_hepta_intelligence_eval::*;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;

use super::execution;
use super::fixture::Loaded;
use super::wire::Result;
use super::wire::bytes;
use super::wire::canonical;
use super::wire::check;
use super::wire::digest;
use super::wire::rows;
use super::wire::{self};

pub const FALSE_FIELDS: [&str; 7] = [
    "end_to_end_cost_complete",
    "full_lifecycle_net_utility_established",
    "production_reward_authorized",
    "production_adoption_authorized",
    "source_independence_established",
    "prospective_registration_verified",
    "cross_partition_consensus_established",
];

pub fn binary_digest() -> Result<Digest32> {
    Ok(Digest32::of_reader(
        File::open(std::env::current_exe()?)?,
        256 * 1024 * 1024,
    )?)
}

pub fn current_wire(value: &DirectPairCurrentSourcesV1) -> Value {
    json!({"source_use_receipt_sha256": value.source_use_binding.to_string(),
        "source_event_sha256": value.source_event_sha256, "trust_distribution_sha256": value.trust_distribution_digest.to_string(),
        "finished_at_unix_seconds": value.finished_at_unix_seconds,
        "atomic_cross_owner_snapshot": false, "production_reward_authorized": false})
}

pub fn validate_request(loaded: &Loaded, request: &wire::Request) -> Result<()> {
    check(
        request.value["source_identities"] == loaded.source_identities(),
        "actual complete source identities",
    )?;
    check(
        request.plan.request().rubric_digest == loaded.rubric()?,
        "actual frozen independent rubric",
    )?;
    let axes = &request.plan.request().cost_axes;
    check(
        axes.len() == 2,
        "first profile has exactly two owned-process axes",
    )?;
    for (axis, (name, unit)) in axes
        .iter()
        .zip([("owned_cpu_ns", "reported_ns"), ("owned_wall_ns", "ns")])
    {
        check(
            axis.axis_id.as_str() == name
                && axis.unit_id.as_str() == unit
                && axis.measurement_scope_digest == super::fixture::scope(name),
            "actual named collector scope",
        )?;
    }
    Ok(())
}

fn bridge_payload(
    source: &execution::Process,
    operation: &str,
    request: &[u8],
    command: &[String],
) -> Result<Value> {
    check(
        source.complete && source.receipt["exit_code"] == 0 && source.receipt["timed_out"] == false,
        "complete original bridge process required",
    )?;
    let mut expected = command.to_vec();
    expected.push(operation.to_owned());
    check(
        source.command["command"] == json!(expected),
        "actual original bridge command differs",
    )?;
    let value = wire::parse(&source.stdout, 1024 * 1024)?;
    wire::closed(
        &value,
        &[
            "schema",
            "operation",
            "request_sha256",
            "actual_binary_sha256",
            "reply",
        ],
    )?;
    check(
        value["schema"] == "hepta-direct-pair-bridge-response-v1"
            && value["operation"] == operation
            && digest(&value["request_sha256"])? == Digest32::of_bytes(request)
            && digest(&value["actual_binary_sha256"])? == binary_digest()?,
        "actual original Rust bridge response",
    )?;
    Ok(value["reply"].clone())
}

fn original_invocation(
    source: &execution::Process,
    request: &[u8],
    claim: &[u8],
    registration: &[u8],
    operation: &str,
) -> Result<Value> {
    let row = wire::parse(&source.input, 64 * 1024 * 1024)?;
    wire::closed(
        &row,
        &[
            "schema",
            "operation",
            "request_b64",
            "claim_b64",
            "registration_b64",
            "original_b64",
            "execution",
        ],
    )?;
    check(
        row["schema"] == "hepta-direct-pair-bridge-request-v1"
            && row["operation"] == operation
            && bytes(&row["request_b64"], 1024 * 1024)? == request
            && bytes(&row["claim_b64"], 1024 * 1024)? == claim
            && bytes(&row["registration_b64"], 1024 * 1024)? == registration
            && row["original_b64"].is_null(),
        "exact original bridge invocation",
    )?;
    Ok(row)
}

fn declared_claim(claim: &[u8], request: &[u8], registration: &[u8]) -> Result<()> {
    let value = wire::parse(claim, 1024 * 1024)?;
    wire::closed(
        &value,
        &[
            "schema",
            "owner_sha256",
            "registration_sha256",
            "attempt_id",
            "call_id",
            "intent_sha256",
            "request_sha256",
        ],
    )?;
    check(
        value["schema"] == "hepta-direct-pair-execution-claim-v1"
            && digest(&value["registration_sha256"])? == Digest32::of_bytes(registration)
            && digest(&value["request_sha256"])? == Digest32::of_bytes(request),
        "actual original claim bytes",
    )?;
    for field in ["owner_sha256", "intent_sha256"] {
        check(!digest(&value[field])?.is_zero(), "nonzero claim identity")?;
    }
    // The trusted Python owner proves SQLite commit/uniqueness. This parser does
    // not turn an externally fabricated JSON claim into another execution permit.
    Ok(())
}

fn costs_wire(values: &[DirectPairMeasuredCostV1], plan: &DirectPairPlanV1) -> Value {
    json!(
        values
            .iter()
            .zip(&plan.request().cost_axes)
            .map(|(value, axis)| json!({
                "name": axis.axis_id.as_str(), "unit": axis.unit_id.as_str(),
                "amount": value.amount.map(|amount| vec![amount.to_string(), "1".to_owned()]),
            }))
            .collect::<Vec<_>>()
    )
}

pub async fn verify(
    loaded: &Loaded,
    request: &wire::Request,
    request_raw: &[u8],
    claim: &[u8],
    registration: &[u8],
    original_raw: &[u8],
    bridge_command: &[String],
) -> Result<Value> {
    validate_request(loaded, request)?;
    declared_claim(claim, request_raw, registration)?;
    let envelope = wire::parse(original_raw, 32 * 1024 * 1024)?;
    let mut fields = vec![
        "schema",
        "request_sha256",
        "execution_claim_sha256",
        "arms",
        "common_processes",
        "observer",
        "failure",
        "observer_deployment",
    ];
    fields.extend(FALSE_FIELDS);
    wire::closed(&envelope, &fields)?;
    check(
        envelope["schema"] == "hepta-direct-pair-original-envelope-v1"
            && digest(&envelope["request_sha256"])? == Digest32::of_bytes(request_raw)
            && digest(&envelope["execution_claim_sha256"])? == Digest32::of_bytes(claim)
            && envelope["observer_deployment"] == "source-bound-test-domain-v1"
            && envelope["failure"].is_null(),
        "complete retained original envelope required",
    )?;
    for field in FALSE_FIELDS {
        check(envelope[field] == false, "authority/cost promotion refused")?;
    }
    wire::closed(&envelope["arms"], &["Parent", "Candidate"])?;
    let parent = execution::process(&envelope["arms"]["Parent"])?;
    let candidate = execution::process(&envelope["arms"]["Candidate"])?;
    execution::validate_arm_original(loaded, request, "Parent", &parent)?;
    execution::validate_arm_original(loaded, request, "Candidate", &candidate)?;
    let common = rows(&envelope["common_processes"], 3)?;
    check(
        common.len() == 3 && common[2] == envelope["observer"],
        "complete source/Observer process manifest",
    )?;
    let mut common_cpu = Some(0_u128);
    let mut common_wall = Some(0_u128);
    let mut cost_ids = BTreeSet::from([
        parent.receipt_digest.to_string(),
        candidate.receipt_digest.to_string(),
    ]);
    check(
        cost_ids.len() == 2,
        "two arms cannot reuse one cost receipt",
    )?;
    for (index, value) in common.iter().enumerate() {
        let source = execution::process(value)?;
        check(
            cost_ids.insert(source.receipt_digest.to_string()),
            "repeated primitive cost receipt",
        )?;
        common_cpu = match (common_cpu, source.cpu) {
            (Some(a), Some(b)) => Some(a.checked_add(b).ok_or("common CPU overflow")?),
            _ => None,
        };
        common_wall = match (common_wall, source.wall) {
            (Some(a), Some(b)) => Some(a.checked_add(b).ok_or("common wall overflow")?),
            _ => None,
        };
        if index < 2 {
            let input = original_invocation(&source, request_raw, claim, registration, "inputs")?;
            check(
                input["execution"].is_null(),
                "source read cannot contain an execution substitute",
            )?;
            let reply = bridge_payload(&source, "inputs", request_raw, bridge_command)?;
            wire::closed(&reply, &["inputs_b64", "input_manifest_sha256"])?;
            let raw = bytes(&reply["inputs_b64"], 1024 * 1024)?;
            check(
                raw == execution::input_manifest(loaded, request)?
                    && Digest32::of_bytes(&raw) == digest(&reply["input_manifest_sha256"])?,
                "original owner-returned input bytes",
            )?;
        }
    }
    let observer = execution::process(&envelope["observer"])?;
    let invocation = original_invocation(&observer, request_raw, claim, registration, "observe")?;
    let execution = &invocation["execution"];
    wire::closed(
        execution,
        &[
            "schema",
            "request_sha256",
            "execution_claim_sha256",
            "arms",
            "source_processes",
        ],
    )?;
    check(
        execution["schema"] == "hepta-direct-pair-execution-manifest-v1"
            && digest(&execution["request_sha256"])? == Digest32::of_bytes(request_raw)
            && digest(&execution["execution_claim_sha256"])? == Digest32::of_bytes(claim)
            && execution["arms"] == envelope["arms"]
            && execution["source_processes"] == json!(common[..2]),
        "same original observer execution inventory",
    )?;
    let reply = bridge_payload(&observer, "observe", request_raw, bridge_command)?;
    wire::closed(&reply, &["outcome", "observer_evidence"])?;
    let mut original = wire::outcome(&reply["outcome"])?;
    check(
        original.observer_request_digest == Digest32::of_bytes(&observer.input)
            && original.execution_manifest_digest == Digest32::of_bytes(&canonical(execution)?)
            && original.parent_batch_receipt_digest == Some(parent.receipt_digest)
            && original.candidate_batch_receipt_digest == Some(candidate.receipt_digest),
        "original observed execution and physical receipts differ",
    )?;
    execution::validate_observed_execution(request, &original, &parent, &candidate)?;
    original.parent_costs = execution::measured(&request.plan.request().cost_axes, &parent)?;
    original.candidate_costs = execution::measured(&request.plan.request().cost_axes, &candidate)?;
    let aggregate = Digest32::of_bytes(&canonical(&json!({
        "schema": "hepta-direct-common-owned-cost-v1",
        "process_receipt_sha256": common.iter().map(|row| row["receipt_sha256"].clone()).collect::<Vec<_>>(),
        "owned_cpu_ns": common_cpu.map(|value| value.to_string()),
        "owned_wall_ns": common_wall.map(|value| value.to_string()),
        "not_allocated_to_tasks_or_arms": true,
    }))?);
    cost_ids.insert(aggregate.to_string());
    original.common_costs = request
        .plan
        .request()
        .cost_axes
        .iter()
        .enumerate()
        .map(|(index, axis)| {
            let amount = if index == 0 { common_cpu } else { common_wall };
            DirectPairMeasuredCostV1 {
                axis_id: axis.axis_id.clone(),
                amount,
                scope_complete: amount.is_some(),
                original_receipt_digest: Some(aggregate),
            }
        })
        .collect();
    let evidence = DirectPairAttestationsV1 {
        generator_plan: request.generator.clone(),
        evaluator_plan: request.evaluator.clone(),
        observer_outcomes: wire::signed(&reply["observer_evidence"])?,
    };
    let compared = loaded.host.compare(
        &request.plan,
        loaded.artifacts()?,
        Digest32::of_bytes(claim),
        &original,
        &evidence,
    )?;
    if loaded.config["observer_fault"] == "revoke-before-final" {
        use std::io::Write;
        let path = std::path::Path::new(wire::text(&loaded.config["fleet_root"])?)
            .join("compared-before-real-revoke.json");
        let mut marker = std::fs::OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(path)?;
        marker.write_all(&canonical(&json!({
            "plan_sha256": compared.readback().plan_digest.to_string(),
            "typed_original_sha256": compared.readback().original_digest.to_string(),
            "observed_pairs": compared.readback().observed_pairs,
            "stage": "after-actual-compare-before-actual-owner-revoke-and-final-read",
            "production_reward_authorized": false,
        }))?)?;
        marker.sync_all()?;
        loaded.revoke_first().await?;
    }
    let current = loaded.host.revalidate_after_comparison(&compared).await?;
    let result = compared.readback();
    let mut identities = rows(&request.value["source_identities"], 255)?.to_vec();
    let observer_digest = Digest32::of_bytes(&observer.stdout);
    identities.push(json!([
        "outcome_receipt_sha256",
        observer_digest.to_string()
    ]));
    identities.sort_by(|left, right| {
        left[0]
            .as_str()
            .cmp(&right[0].as_str())
            .then_with(|| left[1].as_str().cmp(&right[1].as_str()))
    });
    let mut report = json!({
        "schema": "hepta-direct-pair-readback-v1",
        "plan_sha256": request.plan.digest().to_string(), "request_sha256": Digest32::of_bytes(request_raw).to_string(),
        "original_sha256": Digest32::of_bytes(original_raw).to_string(),
        "typed_original_sha256": result.original_digest.to_string(),
        "observer_response_sha256": observer_digest.to_string(),
        "usability": format!("{:?}", result.usability),
        "parent_sha256": request.plan.parent().payload_digest.to_string(),
        "candidate_sha256": request.plan.candidate().payload_digest.to_string(),
        "source_identities": identities, "cost_receipt_sha256": cost_ids.into_iter().collect::<Vec<_>>(),
        "components": result.components.iter().map(|row| json!({
            "component_sha256": row.component_id.to_string(), "tasks": row.tasks,
            "parent_accepted": row.parent_accepted, "candidate_accepted": row.candidate_accepted,
        })).collect::<Vec<_>>(),
        "parent_costs": costs_wire(&original.parent_costs, &request.plan),
        "candidate_costs": costs_wire(&original.candidate_costs, &request.plan),
        "common_costs": costs_wire(&original.common_costs, &request.plan),
        "planned_tasks": result.planned_tasks, "observed_pairs": result.observed_pairs, "missing_pairs": result.missing_pairs,
        "parent_physical": wire::counts(result.parent_physical), "candidate_physical": wire::counts(result.candidate_physical),
    });
    for field in FALSE_FIELDS {
        report[field] = Value::Bool(false);
    }
    Ok(json!({"report": report, "current_sources": current_wire(&current)}))
}
