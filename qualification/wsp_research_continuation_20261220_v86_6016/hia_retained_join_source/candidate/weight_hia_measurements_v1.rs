// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Exact, finite mapping from owner-authenticated HIA observations to F32 words.
//! Files are untrusted data until their full bytes match references authenticated
//! by hia_provider::weight_origin_v1. This module never executes a HIA worker.
use anyhow::{bail, Context, Result};
use rmcp::schemars;
use serde::{Deserialize, Serialize};
use serde_json::{json, Value};
use std::path::{Path, PathBuf};
use crate::mcp::hia_contract::sha256;
use crate::mcp::hia_provider::{canonical, weight_origin_v1};

const FUNCTION: &str = "wsp_f32_word_payload_v1";
// Exact reviewed Core for the 21-operation finite-word payload gate. This is
// not an optimizer, a model-quality proof or a universal refinement theorem.
const CORE_SHA256: &str = "54c2d8e8d0d84e98e46b0a1ca93c6943fd6d67e8f82d2cadeb690882e1dd447d";
const MAX_WORDS: usize = 3072;
const RECEIPT_BYTES: u64 = 64 * 1024;
const MEASUREMENT_BYTES: u64 = 16 * 1024 * 1024;
const COST_BYTES: u64 = 16 * 1024 * 1024;
const WORKLOAD_BYTES: u64 = 1024 * 1024;

#[derive(Clone, Debug, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct OriginRequest {
    /// Full, unchanged arguments of an already completed hia_evaluate owner.
    pub evaluation_arguments: Value,
    /// Already retained complete artifact bytes, beneath configured roots.
    /// These paths never select the expected artifact digest or a HIA host.
    pub evaluation_receipt_path: String,
    pub measurements_path: String,
    pub full_cost_ledger_path: String,
    pub workload_path: String,
}

#[derive(Clone, Debug, Deserialize, Serialize, PartialEq, Eq)]
#[serde(deny_unknown_fields)]
pub(crate) struct WordTarget {
    pub tensor_name: String,
    pub shape: Vec<u64>,
    pub index: u64,
    pub expected_hex: String,
    pub replacement_hex: String,
}

/// Only admit() constructs this type in a production build. It cannot be
/// deserialized, and no RPC input accepts an authentication boolean or record.
pub(crate) struct VerifiedWeightProposal { record: Value }
impl VerifiedWeightProposal {
    pub(crate) fn into_record(self) -> Value { self.record }
}

pub(crate) fn validate_request(request: &OriginRequest) -> Result<()> {
    if canonical(&request.evaluation_arguments)?.len() > 64 * 1024 {
        bail!("original HIA arguments exceed the 64 KiB join bound");
    }
    for path in [&request.evaluation_receipt_path, &request.measurements_path,
                 &request.full_cost_ledger_path, &request.workload_path] {
        if path.is_empty() || path.len() > 4096 || !Path::new(path).is_absolute() {
            bail!("HIA evidence requires bounded absolute paths inside configured roots");
        }
    }
    Ok(())
}

fn exact_ref(reference: &Value) -> Result<&str> {
    let object = reference.as_object().context("missing authenticated artifact reference")?;
    if object.len() != 3 || !object.contains_key("id") || !object.contains_key("sha256")
        || !object.contains_key("uri")
        || reference["id"].as_str().is_none_or(|s| s.is_empty() || s.len() > 192)
        || reference["uri"].as_str().is_none_or(|s| !s.starts_with("hia://artifacts/") || s.len() > 256)
    { bail!("unsupported authenticated HIA artifact reference"); }
    let digest = reference["sha256"].as_str().context("missing HIA artifact digest")?;
    if !crate::mcp::weight_config::valid_sha256(digest) { bail!("invalid HIA artifact digest"); }
    Ok(digest)
}

fn parse_bound(bytes: &[u8], reference: &Value, limit: u64) -> Result<Value> {
    if bytes.len() as u64 > limit || sha256(bytes) != exact_ref(reference)? {
        bail!("complete HIA evidence bytes differ from owner-authenticated reference or cap");
    }
    crate::mcp::rea_evidence::parse_unique_json(bytes)
}

async fn read_bound(path: &str, roots: &[PathBuf], reference: &Value, limit: u64) -> Result<Value> {
    // Existing descriptor-confined, regular private-file reader checks full
    // byte length and before/after identity. It never imports file content.
    let bytes = crate::mcp::rea_files::read_private_bounded(Path::new(path), roots, limit).await?;
    parse_bound(&bytes, reference, limit)
}

fn word(hex: &str) -> Result<u32> {
    if hex.len() != 8 { bail!("mapping requires exactly one F32 word"); }
    let bytes = crate::mcp::weight_tensor::unhex(hex)?;
    let value = u32::from_le_bytes(bytes.try_into().map_err(|_| anyhow::anyhow!("invalid F32 word"))?);
    if value & 0x7f80_0000 == 0x7f80_0000 { bail!("mapping refuses nonfinite F32 words"); }
    Ok(value)
}

fn mapping(source_sha256: &str, targets: &[WordTarget]) -> Result<Value> {
    if !crate::mcp::weight_config::valid_sha256(source_sha256)
        || targets.is_empty() || targets.len() > MAX_WORDS
    { bail!("HIA mapping requires an exact source and 1..3072 total words"); }
    let mut previous: Option<(&str, u64)> = None;
    for target in targets {
        let current = (target.tensor_name.as_str(), target.index);
        if target.tensor_name.is_empty() || target.tensor_name.len() > 256
            || previous.is_some_and(|p| p >= current)
            || target.shape.is_empty() || target.shape.len() > 8
        { bail!("HIA mapping must be sorted, unique and shape-explicit"); }
        let count = target.shape.iter().try_fold(1_u64, |n, d| {
            if *d == 0 { bail!("empty mapped tensor dimension"); }
            n.checked_mul(*d).context("mapped tensor extent overflow")
        })?;
        if target.index >= count { bail!("HIA mapping index exceeds tensor extent"); }
        word(&target.expected_hex)?; word(&target.replacement_hex)?;
        previous = Some(current);
    }
    Ok(json!({"schema":"hepta.weight.hia-word-map.v1",
        "source_sha256":source_sha256,"order":"tensor_name_then_flat_index",
        "words":targets}))
}

fn array<'a>(parent: &'a Value, field: &str, count: usize) -> Result<&'a [Value]> {
    let values = parent[field].as_array().context("HIA evidence omitted a complete array")?;
    if values.len() != count { bail!("HIA evidence has missing or extra cases"); }
    Ok(values)
}

fn returned_word(observation: &Value, expected: u32, native: bool) -> Result<()> {
    if observation["status"] != "returned"
        || (native && observation["mismatch"] != false)
    { bail!("HIA case did not return a matched word"); }
    let values = array(observation, "values", 1)?;
    if values[0].as_u64() != Some(u64::from(expected)) {
        // as_u64 rejects negatives, fractions, overflow and string coercions.
        // In particular the payload gate's >=2^32 refusal codes never edit.
        bail!("actual HIA return word differs from proposed F32 replacement");
    }
    Ok(())
}

fn complete_run<'a>(run: &'a Value, count: usize, artifact_sha256: &str, native: bool) -> Result<&'a [Value]> {
    if run["started"] != true || run["status"] != "returned" || run["returncode"] != 0
        || run["termination_confirmed"] != true
    { bail!("HIA measurement child did not terminate successfully"); }
    let report = &run["report"];
    let schema = if native { "hepta.hia.agent.native-observation.v1" }
        else { "hepta.hia.agent.reference-observation.v1" };
    if report["schema"] != schema || report["complete"] != true
        || report["artifact_sha256"] != artifact_sha256
        || report["planned_cases"].as_u64() != Some(count as u64)
        || report["completed_cases"].as_u64() != Some(count as u64)
        || report["repetitions"] != 1 || report["warmup"] != 0
        || (native && report["measured_calls"].as_u64() != Some(count as u64))
        || (!native && report["native_code_executed"] != false)
    { bail!("HIA original child report has a different scope or coverage"); }
    array(report, "observations", count)
}

/// Pure shape/word validation; it does not authenticate a caller's documents.
/// Production callers can reach it only after the retained-owner read above.
fn verify_documents(result: &Value, arguments: &Value, owner: &Value,
    receipt: &Value, measurements: &Value, cost: &Value, workload: &Value,
    source_sha256: &str, targets: &[WordTarget]) -> Result<Value> {
    let map = mapping(source_sha256, targets)?;
    let count = targets.len();
    if receipt["schema"] != "hepta.hia.agent.evaluation.v1"
        || receipt["report_complete"] != true || receipt["planned_workload_complete"] != true
        || receipt["termination_confirmed"] != true || receipt["adopted"] != false
        || receipt["outcome"] != result["outcome"]
        || receipt["installation"] != owner["installation"]
        || receipt["context"] != arguments["context"]
        || receipt["build_receipt"] != arguments["build_receipt"]
        || receipt["verification_receipts"] != arguments["verification_receipts"]
        || receipt["baseline_core_sha256"] != CORE_SHA256
        || receipt["candidate_core_sha256"] != CORE_SHA256
    { bail!("unsupported or mismatched HIA evaluation receipt"); }
    for name in ["baseline_artifact", "candidate_artifact", "measurements", "full_cost_ledger"] {
        exact_ref(&receipt[name])?;
        if receipt[name] != result[name] { bail!("evaluation receipt differs from original result reference"); }
    }
    exact_ref(&receipt["build_receipt"])?;
    let proofs = receipt["verification_receipts"].as_array().context("missing original HIA verification references")?;
    if proofs.is_empty() || proofs.len() > 16 { bail!("invalid original HIA verification reference scope"); }
    for proof in proofs { exact_ref(proof)?; }
    for name in ["baseline_artifact", "candidate_artifact"] {
        if result[name] != arguments[name] || measurements[name] != result[name] {
            bail!("HIA measured artifact differs from the exact original evaluation");
        }
    }
    if measurements["schema"] != "hepta.hia.agent.measurements.v1"
        || measurements["planned_cases"].as_u64() != Some(count as u64)
        || measurements["planned_workload_complete"] != true
        || measurements["outcome"] != receipt["outcome"]
        || measurements["context"] != receipt["context"]
        || cost["schema"] != "hepta.hia.agent.cost-ledger.v1"
        || cost["context"] != receipt["context"]
        || cost["entries_truncated"] != false
        || cost["failed_attempts_retained"] != true
        || workload["schema"] != "hepta.hia.agent.workload.v1"
        || workload["repetitions"] != 1 || workload["warmup_iterations"] != 0
    { bail!("HIA workload, measurement or retained-cost scope differs"); }
    let cases = array(workload, "cases", count)?;
    let observations = array(measurements, "observations", count)?;
    let mut original_native = Vec::new();
    let mut original_vm = Vec::new();
    for side in ["baseline", "candidate"] {
        let native = &measurements["native_runs"][side];
        if native["traps"].as_array().is_none_or(|x| !x.is_empty()) {
            bail!("HIA payload mapping refuses a trap or omitted native trap ledger");
        }
        original_native.push(complete_run(&native["normal"], count,
            exact_ref(&result[format!("{side}_artifact")])?, true)?);
        original_vm.push(complete_run(&measurements["reference_runs"][side], count, CORE_SHA256, false)?);
    }
    for (index, target) in targets.iter().enumerate() {
        let before = word(&target.expected_hex)?;
        let after = word(&target.replacement_hex)?;
        let expected_args = json!([before, before, after]);
        let case = &cases[index]; let observed = &observations[index];
        if case["function"] != FUNCTION || case["arguments"] != expected_args
            || observed["function"] != FUNCTION || observed["arguments"] != expected_args
            || observed["index"].as_u64() != Some(index as u64)
        { bail!("HIA case order, arguments or exact old-word mapping differs"); }
        returned_word(&case["expected"], after, false)?;
        for (side_index, side) in ["baseline", "candidate"].iter().enumerate() {
            let native = &observed[format!("{side}_native")];
            let vm = &observed[format!("{side}_vm")];
            returned_word(native, after, true)?; returned_word(vm, after, false)?;
            if native != &original_native[side_index][index]
                || vm != &original_vm[side_index][index]
                || vm["ledger"]["schema"] != "hepta.hia.program-execution.v1"
                || vm["ledger"]["function"] != FUNCTION
                || vm["ledger"]["program_sha256"] != CORE_SHA256
                || vm["ledger"]["input_sha256"] != CORE_SHA256
                || vm["ledger"]["source_used"] != false
                || vm["ledger"]["values"] != json!([after])
                || vm["ledger"]["status"] != "returned"
            { bail!("HIA combined observations differ from original native or VM reports"); }
        }
    }
    Ok(json!({
        "schema":"hepta.weight.hia-word-admission.v1",
        "kind":"authenticated_retained_hia_forward",
        "profile":"fixed_f32_word_payload_v1", "function":FUNCTION,
        "core_sha256":CORE_SHA256, "owner":owner,
        "evaluation_receipt":result["evaluation_receipt"],
        "measurements":result["measurements"],"full_cost_ledger":result["full_cost_ledger"],
        "workload":measurements["workload"],
        "source_sha256":source_sha256,"mapping_sha256":sha256(&canonical(&map)?),
        "mapped_words":count,"all_actual_return_words_match":true,
        "observed_at_admission":true,"new_hia_execution":false,
        "effective_parent_budget_verified":false,"behavior_quality_qualified":false,
        "full_search_cost_complete":cost["full_search_cost_complete"],
        "external_costs_complete":cost["external_costs_complete"],
        "net_optimization_benefit_proved":false,"production_eligible":false
    }))
}

pub(crate) async fn admit(request: &OriginRequest, source_sha256: &str,
    targets: &[WordTarget], roots: &[PathBuf]) -> Result<VerifiedWeightProposal> {
    validate_request(request)?;
    // Shape/finite/total validation occurs before even read-only provider I/O.
    mapping(source_sha256, targets)?;
    let authenticated = weight_origin_v1::observe_existing_evaluation(&request.evaluation_arguments).await?;
    let result = authenticated.result();
    let receipt = read_bound(&request.evaluation_receipt_path, roots,
        &result["evaluation_receipt"], RECEIPT_BYTES).await?;
    let measurements = read_bound(&request.measurements_path, roots,
        &result["measurements"], MEASUREMENT_BYTES).await?;
    let cost = read_bound(&request.full_cost_ledger_path, roots,
        &result["full_cost_ledger"], COST_BYTES).await?;
    let workload = read_bound(&request.workload_path, roots,
        &measurements["workload"], WORKLOAD_BYTES).await?;
    let record = verify_documents(result, authenticated.arguments(), authenticated.binding(),
        &receipt, &measurements, &cost, &workload, source_sha256, targets)?;
    Ok(VerifiedWeightProposal { record })
}

/// Recheck a record written by this module in a private immutable transaction.
/// This does not create an AuthenticatedEvaluation or re-observe the HIA owner.
pub(crate) fn validate_retained(record: &Value, request: &OriginRequest,
    source_sha256: &str, targets: &[WordTarget]) -> Result<()> {
    let map = mapping(source_sha256, targets)?;
    let owner_key = crate::mcp::hia_provider::mutation_owner_key("hia_evaluate", &request.evaluation_arguments)?
        .context("retained join lost its original HIA request_key")?;
    if record["schema"] != "hepta.weight.hia-word-admission.v1"
        || record["kind"] != "authenticated_retained_hia_forward"
        || record["profile"] != "fixed_f32_word_payload_v1" || record["function"] != FUNCTION
        || record["core_sha256"] != CORE_SHA256 || record["source_sha256"] != source_sha256
        || record["mapping_sha256"] != sha256(&canonical(&map)?)
        || record["mapped_words"].as_u64() != Some(targets.len() as u64)
        || record["owner"]["transport_arguments_sha256"] != sha256(&canonical(&request.evaluation_arguments)?)
        || record["owner"]["owner_key"] != owner_key
        || record["owner"]["schema"] != "hepta.weight.retained-hia-owner.v1"
        || record["owner"]["observation_only"] != true
        || record["owner"]["new_dispatch_authorized"] != false
        || record["owner"]["terminal_lease_consumed"] != false
        || record["all_actual_return_words_match"] != true
        || record["observed_at_admission"] != true || record["new_hia_execution"] != false
        || record["effective_parent_budget_verified"] != false
        || record["behavior_quality_qualified"] != false
        || record["net_optimization_benefit_proved"] != false || record["production_eligible"] != false
    { bail!("retained HIA word admission differs from this exact cohort request"); }
    for name in ["evaluation_receipt", "measurements", "full_cost_ledger", "workload"] {
        exact_ref(&record[name])?;
    }
    for name in ["owner_sha256", "native_request_digest", "worker_request_sha256",
                 "profile_sha256", "transport_arguments_sha256", "response_sha256"] {
        if record["owner"][name].as_str().is_none_or(|s| !crate::mcp::weight_config::valid_sha256(s)) {
            bail!("invalid retained HIA owner identity");
        }
    }
    for name in ["catalog_sha256", "worker_sha256", "backend_sha256"] {
        if record["owner"]["installation"][name].as_str().is_none_or(|s| !crate::mcp::weight_config::valid_sha256(s)) {
            bail!("invalid retained HIA installation identity");
        }
    }
    Ok(())
}

#[cfg(test)]
#[path = "weight_hia_measurements_v1_tests.rs"]
mod tests;
