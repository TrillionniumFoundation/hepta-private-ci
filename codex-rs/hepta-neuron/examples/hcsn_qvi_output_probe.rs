//! Bounded binary model/input qualification. Weights never pass through JSON.
//! Stdout is a paired token law, one supplied-variate sample, and mode-L pixels.
use std::io::Read;

use codex_hepta_neuron::HCSN_QVI_OUTPUT_MODEL_BYTES_V1;
use codex_hepta_neuron::HCSN_QVI_OUTPUT_PROFILE_V1;
use codex_hepta_neuron::HCSN_QVI_OUTPUT_UNIT_PRICE_V1;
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
    let mut arguments = std::env::args_os().skip(/*n*/ 1);
    let path = arguments.next().ok_or("expected one model-envelope path")?;
    if arguments.next().is_some() {
        return Err("expected one model-envelope path".into());
    }
    let mut model_bytes = Vec::new();
    std::fs::File::open(path)?
        .take(HCSN_QVI_OUTPUT_MODEL_BYTES_V1 as u64 + 1)
        .read_to_end(&mut model_bytes)?;
    let model = HcsnQviOutputModelV1::decode(&model_bytes)?;
    if model.encode() != model_bytes {
        return Err("model F64 word roundtrip differs".into());
    }
    let mut bytes = Vec::new();
    let maximum_request_bytes = 564_u64;
    std::io::stdin()
        .take(maximum_request_bytes + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() != 564 || &bytes[..8] != b"HCSNI001" {
        return Err("expected exact HCSNI001 binary input".into());
    }
    let mut depth_bytes = [0; 4];
    depth_bytes.copy_from_slice(&bytes[8..12]);
    let depth = u32::from_be_bytes(depth_bytes) as usize;
    let mut source = [0; 32];
    source.copy_from_slice(&bytes[12..44]);
    let input = HcsnQviObservedImageV1 {
        source_digest: Digest32::from_array(source),
        pixels: std::array::from_fn(|i| word(&bytes[44 + 8 * i..52 + 8 * i])),
    };
    let unit_uniform = word(&bytes[556..564]);
    let output = model.infer_at_exit(&input, depth)?;
    let token = output.sample_token(unit_uniform)?;
    let initial = &output.initial_identity;
    let result = json!({
        "schema": "hepta.hcsn.qvi.output-native-probe.v1", "profile": HCSN_QVI_OUTPUT_PROFILE_V1,
        "model_digest": output.model_digest.to_string(),
        "checkpoint_digest": output.checkpoint_digest.to_string(),
        "input_digest": output.input_digest.to_string(), "source_digest": output.source_digest.to_string(),
        "request_digest": Digest32::of_bytes(&bytes).to_string(), "model_f64_roundtrip": true,
        "arm": format!("{:?}", model.parameters().arm), "authority": "deny_all",
        "initial_identity": {"model_digest": initial.model_digest.to_string(),
            "encoder_digest": initial.encoder_digest.to_string(), "state_digest": initial.state_digest.to_string(),
            "features_digest": initial.features_digest.to_string(), "source_digest": initial.source_digest.to_string()},
        "observed_pixels": input.pixels.as_slice(), "encoded": output.encoded,
        "state": {"boundary": output.state.boundary,
            "active": output.state.active.map(|row| row.to_vec()),
            "age": output.state.age, "escape": output.state.escape},
        "readout_sum": output.readout_sum, "features": output.features,
        "logits": output.logits.as_slice(), "token_probabilities": output.token_probabilities,
        "sampled_token": token, "unit_uniform": unit_uniform,
        "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(),
        "image_mode": "L", "image_size": [8, 8],
        "exit_depth": output.exit_depth, "executed_ticks": output.executed_ticks,
        "charged_units": output.charged_units, "controller_calls": 0,
        "tariff_unit": "abstract_encoder_tick_head", "unit_price": HCSN_QVI_OUTPUT_UNIT_PRICE_V1,
        "event_count": output.event_count, "maximum_mass_error": output.maximum_mass_error,
    });
    serde_json::to_writer(std::io::stdout().lock(), &result)?;
    Ok(())
}
