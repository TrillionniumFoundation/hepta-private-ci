//! Exact HCSNO002 input with explicit all-boundary output metadata.
use std::io::Read;

use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_PROFILE_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_UNIT_PRICE_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_READOUT_PROFILE_V2;
use codex_hepta_neuron::HcsnQviBoundaryOutputModelV2;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_neuron::HcsnQviOutputModelV1;
use codex_hepta_types::Digest32;
use serde_json::json;

fn word(bytes: &[u8]) -> f64 {
    let mut value = [0; 8];
    value.copy_from_slice(bytes);
    f64::from_le_bytes(value)
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(/*n*/ 1);
    let path = args.next().ok_or("expected one HCSNO002 model path")?;
    if args.next().is_some() {
        return Err("expected one HCSNO002 model path".into());
    }
    let mut bytes = Vec::new();
    std::fs::File::open(path)?
        .take(HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2 as u64 + 1)
        .read_to_end(&mut bytes)?;
    let model = HcsnQviBoundaryOutputModelV2::decode(&bytes)?;
    if model.encode() != bytes || HcsnQviOutputModelV1::decode(&bytes).is_ok() {
        return Err("word roundtrip differs or legacy decoder accepted the new profile".into());
    }
    let mut request = Vec::new();
    std::io::stdin()
        .take(/*limit*/ 565)
        .read_to_end(&mut request)?;
    if request.len() != 564 || &request[..8] != b"HCSNI001" {
        return Err("expected exact observed-checkerboard HCSNI001 request".into());
    }
    let mut depth_bytes = [0; 4];
    depth_bytes.copy_from_slice(&request[8..12]);
    let depth = u32::from_be_bytes(depth_bytes) as usize;
    let mut source = [0; 32];
    source.copy_from_slice(&request[12..44]);
    let input = HcsnQviObservedImageV1 {
        source_digest: Digest32::from_array(source),
        pixels: std::array::from_fn(|i| word(&request[44 + 8 * i..52 + 8 * i])),
    };
    let unit_uniform = word(&request[556..564]);
    if !unit_uniform.is_finite() || !(0.0..1.0).contains(&unit_uniform) {
        return Err("invalid supplied token variate".into());
    }
    let output = model.infer_at_exit(&input, depth)?;
    let sampled_token = output.sample_token(unit_uniform)?;
    let initial = &output.initial_identity;
    let record = json!({
        "schema": "hepta.hcsn.qvi.boundary-output-native-probe.v2",
        "profile": HCSN_QVI_BOUNDARY_OUTPUT_PROFILE_V2,
        "readout_profile": HCSN_QVI_BOUNDARY_READOUT_PROFILE_V2,
        "model_digest": output.model_digest.to_string(),
        "checkpoint_digest": output.checkpoint_digest.to_string(),
        "source_checkpoint_digest": output.source_checkpoint_digest.to_string(),
        "source_digest": output.source_digest.to_string(), "input_digest": output.input_digest.to_string(),
        "request_digest": Digest32::of_bytes(&request).to_string(),
        "model_f64_roundtrip": true, "legacy_model_decoder_rejected": true, "authority": "deny_all",
        "initial_identity": {"model_digest": initial.model_digest.to_string(),
            "encoder_digest": initial.encoder_digest.to_string(), "state_digest": initial.state_digest.to_string(),
            "features_digest": initial.features_digest.to_string(), "source_digest": initial.source_digest.to_string()},
        "observed_pixels": input.pixels.as_slice(), "encoded": output.encoded,
        "state": {"boundary": output.state.boundary, "active": output.state.active.map(|row| row.to_vec()),
            "age": output.state.age, "escape": output.state.escape},
        "boundary_features": output.boundary_features, "logits": output.logits.as_slice(),
        "token_probabilities": output.token_probabilities, "sampled_token": sampled_token,
        "unit_uniform": unit_uniform, "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(),
        "image_mode": "L", "image_size": [8, 8],
        "exit_depth": output.exit_depth, "executed_ticks": output.executed_ticks,
        "charged_units": output.charged_units, "controller_calls": 0,
        "tariff_unit": "abstract_encoder_tick_head", "unit_price": HCSN_QVI_BOUNDARY_OUTPUT_UNIT_PRICE_V2,
        "event_count": output.event_count, "maximum_mass_error": output.maximum_mass_error,
    });
    serde_json::to_writer(std::io::stdout().lock(), &record)?;
    Ok(())
}
