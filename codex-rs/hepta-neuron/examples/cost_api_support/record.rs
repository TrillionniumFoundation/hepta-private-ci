use super::Case;
use super::Model;
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2;
use codex_hepta_neuron::HcsnQviAllBoundaryExecutionV2;
use codex_hepta_neuron::hcsn_qvi;
use serde_json::Value;
use serde_json::json;

fn state(value: &hcsn_qvi::State) -> Value {
    json!({"boundary": value.boundary, "active": value.active.map(|row| row.to_vec()),
           "age": value.age, "escape": value.escape})
}

pub fn record(model: &Model, case: &Case, result: &HcsnQviAllBoundaryExecutionV2) -> Value {
    let output = &result.output;
    let decisions: Vec<_> = result.decisions.iter().map(|d| json!({
        "generation": d.generation, "state_before": state(&d.state_before),
        "actor_features": d.actor_features, "logits": d.logits, "probabilities": d.probabilities,
        "action": d.action as u8, "budget_before_controller": d.budget_before_controller,
        "budget_after_action": d.budget_after_action, "refinement_ticks": d.refinement_ticks,
    })).collect();
    json!({
        "schema": "hepta.hcsn.qvi.all-boundary-control-native-probe.v2",
        "profile": HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2,
        "model_digest": output.model_digest.to_string(), "control_digest": result.control_digest.to_string(),
        "binding": model.binding, "source_digest": output.source_digest.to_string(),
        "input_digest": output.input_digest.to_string(), "request_digest": case.request_digest.to_string(),
        "model_f64_roundtrip": true, "control_f64_roundtrip": true, "mode": case.mode,
        "observed_pixels": case.observed.pixels.as_slice(), "token_uniform": case.token,
        "policy_uniforms": case.controls, "encoded": output.encoded, "state": state(&output.state),
        "boundary_features": output.boundary_features, "logits": output.logits.as_slice(),
        "token_probabilities": output.token_probabilities, "sampled_token": result.token,
        "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(), "decisions": decisions,
        "route": result.route.iter().map(|a| *a as u8).collect::<Vec<_>>(),
        "executed_ticks": output.executed_ticks, "inner_base_charged_units": output.charged_units,
        "charged_units": result.charged_units, "remaining_units": result.remaining_units,
        "controller_calls": result.controller_calls, "initialization_calls": result.initialization_calls,
        "paired_head_calls": result.paired_head_calls, "event_count": output.event_count,
        "maximum_mass_error": output.maximum_mass_error, "authority": "deny_all",
        "initial_state_digest": output.initial_identity.state_digest.to_string(),
        "initial_encoder_digest": output.initial_identity.encoder_digest.to_string(),
    })
}
