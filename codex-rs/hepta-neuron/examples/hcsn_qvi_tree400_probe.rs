#![recursion_limit = "256"]

//! Exact observed-only input and an admitted immutable threshold-tree artifact.
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_TREE400_PROFILE_V1;
use codex_hepta_neuron::HcsnQviAllBoundaryControlModelV2;
use codex_hepta_neuron::HcsnQviBoundaryOutputModelV2;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_neuron::HcsnQviRoot15TreeV1;
use codex_hepta_neuron::HcsnQviTree400CallCountV1;
use codex_hepta_neuron::hcsn_qvi;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::io::Read;

fn bounded(path: &std::ffi::OsStr, limit: usize) -> Result<Vec<u8>, Box<dyn std::error::Error>> {
    let mut bytes = Vec::new();
    std::fs::File::open(path)?
        .take(limit as u64 + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() > limit {
        return Err("artifact exceeds fixed bound".into());
    }
    Ok(bytes)
}

fn word(bytes: &[u8]) -> f64 {
    let mut value = [0; 8];
    value.copy_from_slice(bytes);
    f64::from_le_bytes(value)
}

fn state(value: &hcsn_qvi::State) -> Value {
    json!({"boundary": value.boundary, "active": value.active.map(|row| row.to_vec()),
        "age": value.age, "escape": value.escape})
}

fn count(value: HcsnQviTree400CallCountV1) -> Value {
    json!({"attempted": value.attempted, "completed": value.completed})
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    if args.len() != 3 {
        return Err("expected output, control and HCSNT400 tree paths".into());
    }
    let output_bytes = bounded(&args[0], HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2)?;
    let control_bytes = bounded(&args[1], HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2)?;
    let tree_bytes = bounded(&args[2], 928)?;
    let tree = HcsnQviRoot15TreeV1::decode(&tree_bytes)?;
    let binding = tree.parameters().model_binding;
    let model = HcsnQviAllBoundaryControlModelV2::decode(
        HcsnQviBoundaryOutputModelV2::decode(&output_bytes)?,
        &control_bytes,
        binding,
    )?;
    if model.encode() != control_bytes
        || model.output_model().encode() != output_bytes
        || tree.encode() != tree_bytes
    {
        return Err("exact artifact word roundtrip differs".into());
    }
    let mut request = Vec::new();
    std::io::stdin().take(569).read_to_end(&mut request)?;
    if request.len() != 568
        || &request[..8] != b"HCSNB400"
        || request[8..12] != 1_u32.to_be_bytes()
        || request[12..16] != [0; 4]
    {
        return Err("expected exact HCSNB400 version1 observed-only request".into());
    }
    let mut source = [0; 32];
    source.copy_from_slice(&request[16..48]);
    let observed = HcsnQviObservedImageV1 {
        source_digest: Digest32::from_array(source),
        pixels: std::array::from_fn(|i| word(&request[48 + 8 * i..56 + 8 * i])),
    };
    let token_uniform = word(&request[560..568]);
    let result = model
        .prepare_tree400(&observed, &tree)?
        .finish(token_uniform)?;
    let output = &result.output;
    let path: Vec<_> = result
        .path
        .iter()
        .map(|entry| {
            json!({
                "node_index": entry.node_index, "feature": entry.feature,
                "observed_bits": entry.observed_bits, "threshold_bits": entry.threshold_bits,
                "comparison_code": entry.comparison_code,
            })
        })
        .collect();
    let record = json!({
        "schema": "hepta.hcsn.qvi.tree400-native-probe.v1", "profile": HCSN_QVI_TREE400_PROFILE_V1,
        "comparison_backend": "rust-f64-finite-le-v1", "actual_hia_calls": 0,
        "request_digest": Digest32::of_bytes(&request).to_string(),
        "tree_digest": tree.digest().to_string(), "control_digest": model.digest().to_string(),
        "model_digest": output.model_digest.to_string(),
        "model_binding": {"checkpoint_digest": binding.checkpoint_digest.to_string(),
            "previous_checkpoint_digest": binding.previous_checkpoint_digest.to_string(),
            "run_identity_digest": binding.run_identity_digest.to_string(),
            "output_model_digest": binding.output_model_digest.to_string()},
        "source_digest": output.source_digest.to_string(), "input_digest": output.input_digest.to_string(),
        "model_f64_roundtrip": true, "control_f64_roundtrip": true, "tree_word_roundtrip": true,
        "observed_pixels": observed.pixels.as_slice(), "token_uniform": token_uniform,
        "root_features": result.root_features, "root_feature_words": result.root_features.map(f64::to_bits),
        "initial_state": state(&result.initial_state), "state": state(&output.state),
        "encoded": output.encoded, "boundary_features": output.boundary_features,
        "logits": output.logits.as_slice(), "token_probabilities": output.token_probabilities,
        "sampled_token": result.token, "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(),
        "path": path, "leaf_index": result.leaf_index, "route_index": result.route_index,
        "route": result.route.iter().map(|action| *action as u8).collect::<Vec<_>>(),
        "calls": {"initialization": count(result.calls.initialization()), "ticks": count(result.calls.ticks()),
            "paired_head": count(result.calls.paired_head()), "predicates": count(result.calls.predicates())},
        "attempted_units": result.calls.attempted_units(), "completed_units": result.calls.completed_units(),
        "executed_ticks": output.executed_ticks, "inner_base_charged_units": output.charged_units,
        "charged_units": result.charged_units, "remaining_units": result.remaining_units,
        "legacy_actor_calls": 0, "linear_critic_calls": 0,
        "event_count": output.event_count, "maximum_mass_error": output.maximum_mass_error,
        "initial_state_digest": output.initial_identity.state_digest.to_string(),
        "initial_encoder_digest": output.initial_identity.encoder_digest.to_string(), "authority": "deny_all",
    });
    serde_json::to_writer(std::io::stdout().lock(), &record)?;
    Ok(())
}
