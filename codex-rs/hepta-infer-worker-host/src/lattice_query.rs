//! The ordinary worker's bounded registered-parameter query. No effect or task
//! outcome is inferred from an exact numerical answer.
use codex_hepta_agentd::HcsnLatticeModelPredictionV1;
use codex_hepta_agentd::SharedTerminalRuntimeHandleV1;
use codex_hepta_agentd::SharedTerminalRuntimeReplyV1 as Reply;
use codex_hepta_agentd::SharedTerminalRuntimeRequestV1 as Request;
use codex_hepta_agentd::decode_hcsn_lattice_manifest_v1;
use std::fs::File;

type Result<T> = std::result::Result<T, Box<dyn std::error::Error + Send + Sync>>;

pub async fn query_registered_lattice_v1(
    handle: &SharedTerminalRuntimeHandleV1,
    manifest_document: &[u8],
    snapshot: File,
    payload: File,
    state: u8,
) -> Result<HcsnLatticeModelPredictionV1> {
    if state >= 9 {
        return Err("belief state is outside the declared lattice".into());
    }
    let manifest = decode_hcsn_lattice_manifest_v1(manifest_document)?;
    let Reply::Loaded(model) = handle
        .call(Request::LoadLattice {
            manifest: Box::new(manifest),
            snapshot,
            payload,
        })
        .await?
    else {
        return Err("registered lattice load returned the wrong reply family".into());
    };
    let Reply::LatticePrediction(output) = handle
        .call(Request::PredictLattice {
            model,
            belief_state: state,
        })
        .await?
    else {
        return Err("registered lattice query returned the wrong reply family".into());
    };
    Ok(output)
}

pub fn lattice_query_json_v1(output: &HcsnLatticeModelPredictionV1) -> serde_json::Value {
    let p = &output.prediction;
    serde_json::json!({
        "schema":"hepta.hcsn-lattice-query-result.v1", "artifact_id":output.artifact_id.as_str(),
        "manifest_digest":output.manifest_digest.to_string(), "head_digest":p.head_digest.to_string(),
        "input_digest":output.input_digest.to_string(), "validated_at_ms":output.validated_at_ms,
        "state":p.state, "belief":p.belief, "action":p.action, "value":p.value,
        "expected_steps":p.expected_steps, "success_probability":p.success_probability,
        "positive_observation":p.positive_observation, "children":p.children,
        "observation_clock":"count of observations", "authority":"deny_all"
    })
}
