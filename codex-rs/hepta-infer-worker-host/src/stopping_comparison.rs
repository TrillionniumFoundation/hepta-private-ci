//! Two real registered parameter payloads and one shared-owner comparison.
//! This is exact supplied-law advice, not a signed evaluation or selection.
use codex_hepta_agentd::HcsnStoppingComparisonV1;
use codex_hepta_agentd::HcsnThreeStepModelPredictionV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::decode_hcsn_lattice_manifest_v1;
use std::fs::File;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub struct RegisteredStoppingInputV1 {
    pub manifest_document: Vec<u8>,
    pub snapshot: File,
    pub payload: File,
}

pub async fn compare_registered_stopping_v1(
    handle: &SharedTerminalRuntimeHandleV1,
    candidate: RegisteredStoppingInputV1,
    baseline: RegisteredStoppingInputV1,
) -> Result<HcsnStoppingComparisonV1> {
    let c = decode_hcsn_lattice_manifest_v1(&candidate.manifest_document)?;
    let b = decode_hcsn_lattice_manifest_v1(&baseline.manifest_document)?;
    if c.objective_class_digest != b.objective_class_digest || c.bytes_digest == b.bytes_digest {
        return Err(
            "stopping comparison requires distinct payloads and the unchanged objective".into(),
        );
    }
    let Reply::Loaded(candidate_model) = handle
        .call(Request::LoadLattice {
            manifest: Box::new(c),
            snapshot: candidate.snapshot,
            payload: candidate.payload,
        })
        .await?
    else {
        return Err("candidate load reply".into());
    };
    let Reply::Loaded(baseline_model) = handle
        .call(Request::LoadThreeStep {
            manifest: Box::new(b),
            snapshot: baseline.snapshot,
            payload: baseline.payload,
        })
        .await?
    else {
        return Err("baseline load reply".into());
    };
    let Reply::StoppingComparison(output) = handle
        .call(Request::CompareStopping {
            candidate: candidate_model,
            baseline: baseline_model,
        })
        .await?
    else {
        return Err("stopping comparison reply".into());
    };
    Ok(*output)
}

pub fn three_step_query_json_v1(output: &HcsnThreeStepModelPredictionV1) -> serde_json::Value {
    let p = &output.prediction;
    serde_json::json!({
        "schema":"hepta.hcsn-three-step-query-result.v1", "artifact_id":output.artifact_id.as_str(),
        "manifest_digest":output.manifest_digest.to_string(), "head_digest":p.head_digest.to_string(),
        "input_digest":output.input_digest.to_string(), "validated_at_ms":output.validated_at_ms,
        "state":p.state, "belief":p.belief, "action":p.action, "value":p.value,
        "observation_count":p.observation_count, "remaining_observations":p.remaining_observations,
        "expected_steps":p.expected_steps, "success_probability":p.success_probability,
        "positive_observation":p.positive_observation, "children":p.children,
        "observation_clock":"count of observations", "authority":"deny_all"
    })
}

pub fn stopping_comparison_json_v1(output: &HcsnStoppingComparisonV1) -> serde_json::Value {
    serde_json::json!({
        "schema":"hepta.hcsn-stopping-comparison-result.v1",
        "candidate":crate::lattice_query::lattice_query_json_v1(&output.candidate),
        "baseline":three_step_query_json_v1(&output.baseline),
        "objective_digest":output.objective_digest.to_string(),
        "observation_cost":[1,64], "difference":output.difference,
        "claim_scope":"exact supplied-law values", "authority":"deny_all"
    })
}
