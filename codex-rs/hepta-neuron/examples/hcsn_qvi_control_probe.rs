//! Read-only binary control qualification. Inputs contain no targets or labels.
use std::io::Read;

use codex_hepta_neuron::HCSN_QVI_CONTROL_PROFILE_V1;
use codex_hepta_neuron::HCSN_QVI_OUTPUT_MODEL_BYTES_V1;
use codex_hepta_neuron::HCSN_QVI_OUTPUT_PROFILE_V1;
use codex_hepta_neuron::HCSN_QVI_OUTPUT_UNIT_PRICE_V1;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_neuron::HcsnQviOutputModelV1;
use codex_hepta_neuron::HcsnQviVisibleMomentPolicyV1;
use codex_hepta_types::Digest32;
use serde_json::json;

fn word(bytes: &[u8]) -> f64 {
    let mut value = [0; 8];
    value.copy_from_slice(bytes);
    f64::from_le_bytes(value)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut arguments = std::env::args_os().skip(/*n*/ 1);
    let model_path = arguments
        .next()
        .ok_or("expected model and policy envelope paths")?;
    let policy_path = arguments
        .next()
        .ok_or("expected model and policy envelope paths")?;
    if arguments.next().is_some() {
        return Err("expected exactly two paths".into());
    }
    let mut model_bytes = Vec::new();
    std::fs::File::open(model_path)?
        .take(HCSN_QVI_OUTPUT_MODEL_BYTES_V1 as u64 + 1)
        .read_to_end(&mut model_bytes)?;
    let model = HcsnQviOutputModelV1::decode(&model_bytes)?;
    let mut policy_bytes = Vec::new();
    std::fs::File::open(policy_path)?
        .take(/*limit*/ 65_537)
        .read_to_end(&mut policy_bytes)?;
    let policy = HcsnQviVisibleMomentPolicyV1::decode(&policy_bytes, &model)?;
    if model.encode() != model_bytes || policy.encode() != policy_bytes {
        return Err("binary F64 or identity roundtrip differs".into());
    }
    let mut bytes = Vec::new();
    std::io::stdin()
        .take(/*limit*/ 565)
        .read_to_end(&mut bytes)?;
    if bytes.len() != 564 || &bytes[..8] != b"HCSNI001" || bytes[8..12] != [0, 0, 0, 0] {
        return Err("dynamic control requires exact HCSNI001 input with depth field zero".into());
    }
    let mut source = [0; 32];
    source.copy_from_slice(&bytes[12..44]);
    let input = HcsnQviObservedImageV1 {
        source_digest: Digest32::from_array(source),
        pixels: std::array::from_fn(|i| word(&bytes[44 + 8 * i..52 + 8 * i])),
    };
    let unit_uniform = word(&bytes[556..564]);
    if !unit_uniform.is_finite() || !(0.0..1.0).contains(&unit_uniform) {
        return Err("invalid supplied token variate".into());
    }
    let controlled = policy.infer(&model, &input)?;
    let output = &controlled.output;
    let token = output.sample_token(unit_uniform)?;
    let initial = &output.initial_identity;
    let decisions: Vec<_> = controlled.decisions.iter().map(|d| json!({
        "depth": d.depth, "action": format!("{:?}", d.action),
        "visible_features": d.visible_features.as_slice(), "moments": d.moments,
        "values": d.values, "legal_actions": d.legal_actions,
        "charged_units": d.charged_units, "remaining_after": d.remaining_after,
        "target_policy_id": d.target_policy_id, "critic_digest": d.critic_digest.to_string(),
    })).collect();
    let result = json!({
        "schema": "hepta.hcsn.qvi.control-native-probe.v1", "profile": HCSN_QVI_CONTROL_PROFILE_V1,
        "output_profile": HCSN_QVI_OUTPUT_PROFILE_V1,
        "model_digest": output.model_digest.to_string(),
        "checkpoint_digest": output.checkpoint_digest.to_string(),
        "policy_digest": controlled.policy_digest.to_string(),
        "policy_checkpoint_digest": controlled.policy_checkpoint_digest.to_string(),
        "input_digest": output.input_digest.to_string(), "source_digest": output.source_digest.to_string(),
        "request_digest": Digest32::of_bytes(&bytes).to_string(),
        "model_f64_roundtrip": true, "policy_f64_roundtrip": true,
        "arm": format!("{:?}", model.parameters().arm), "authority": "deny_all",
        "initial_identity": {"model_digest": initial.model_digest.to_string(),
            "encoder_digest": initial.encoder_digest.to_string(), "state_digest": initial.state_digest.to_string(),
            "features_digest": initial.features_digest.to_string(), "source_digest": initial.source_digest.to_string()},
        "observed_pixels": input.pixels.as_slice(), "encoded": output.encoded,
        "state": {"boundary": output.state.boundary, "active": output.state.active.map(|row| row.to_vec()),
            "age": output.state.age, "escape": output.state.escape},
        "readout_sum": output.readout_sum, "features": output.features,
        "logits": output.logits.as_slice(), "token_probabilities": output.token_probabilities,
        "sampled_token": token, "unit_uniform": unit_uniform,
        "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(),
        "image_mode": "L", "image_size": [8, 8],
        "exit_depth": output.exit_depth, "executed_ticks": output.executed_ticks,
        "charged_units": output.charged_units, "controller_calls": controlled.controller_calls,
        "head_projection_calls": controlled.head_projection_calls, "decisions": decisions,
        "tariff_unit": "abstract_encoder_tick_controller_head", "unit_price": HCSN_QVI_OUTPUT_UNIT_PRICE_V1,
        "event_count": output.event_count, "maximum_mass_error": output.maximum_mass_error,
    });
    serde_json::to_writer(std::io::stdout().lock(), &result)?;
    Ok(())
}
