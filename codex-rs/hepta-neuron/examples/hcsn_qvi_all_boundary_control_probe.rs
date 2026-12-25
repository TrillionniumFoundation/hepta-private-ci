//! Exact observed-only HCSNI002 requests for the separate trained HCSNC002 owner.
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
use codex_hepta_neuron::HcsnQviAllBoundaryControlBindingV2;
use codex_hepta_neuron::HcsnQviAllBoundaryControlModelV2;
use codex_hepta_neuron::HcsnQviAllBoundaryRouteV2;
use codex_hepta_neuron::HcsnQviAllBoundarySelectionV2;
use codex_hepta_neuron::HcsnQviBoundaryOutputModelV2;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_neuron::hcsn_qvi;
use codex_hepta_types::Digest32;
use serde_json::Value;
use serde_json::json;
use std::io::Read;

fn word(bytes: &[u8]) -> f64 {
    let mut value = [0; 8];
    value.copy_from_slice(bytes);
    f64::from_le_bytes(value)
}

fn digest(value: &Value) -> Result<Digest32, Box<dyn std::error::Error>> {
    let text = value.as_str().ok_or("expected digest string")?;
    if text.len() != 64 || !text.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err("expected exactly 64 hexadecimal digits".into());
    }
    let mut bytes = [0; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16)?;
    }
    Ok(Digest32::from_array(bytes))
}

fn state(value: &hcsn_qvi::State) -> Value {
    json!({"boundary": value.boundary, "active": value.active.map(|row| row.to_vec()),
           "age": value.age, "escape": value.escape})
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let mut args = std::env::args_os().skip(/*n*/ 1);
    let output_path = args
        .next()
        .ok_or("expected output, control and expected binding paths")?;
    let control_path = args
        .next()
        .ok_or("expected output, control and expected binding paths")?;
    let expected_path = args
        .next()
        .ok_or("expected output, control and expected binding paths")?;
    if args.next().is_some() {
        return Err("expected exactly three artifact paths".into());
    }
    let mut output_bytes = Vec::new();
    std::fs::File::open(output_path)?
        .take(HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2 as u64 + 1)
        .read_to_end(&mut output_bytes)?;
    let output = HcsnQviBoundaryOutputModelV2::decode(&output_bytes)?;
    let mut control_bytes = Vec::new();
    std::fs::File::open(control_path)?
        .take(HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2 as u64 + 1)
        .read_to_end(&mut control_bytes)?;
    let mut expected_bytes = Vec::new();
    std::fs::File::open(expected_path)?
        .take(/*limit*/ 4097)
        .read_to_end(&mut expected_bytes)?;
    if expected_bytes.len() > 4096 {
        return Err("binding input exceeds limit".into());
    }
    let expected: Value = serde_json::from_slice(&expected_bytes)?;
    if expected.as_object().map(|object| object.len()) != Some(4) {
        return Err("binding needs four fields".into());
    }
    let binding = HcsnQviAllBoundaryControlBindingV2 {
        checkpoint_digest: digest(&expected["checkpoint_digest"])?,
        previous_checkpoint_digest: digest(&expected["previous_checkpoint_digest"])?,
        run_identity_digest: digest(&expected["run_identity_digest"])?,
        output_model_digest: digest(&expected["output_model_digest"])?,
    };
    let model = HcsnQviAllBoundaryControlModelV2::decode(output, &control_bytes, binding)?;
    if model.output_model().encode() != output_bytes || model.encode() != control_bytes {
        return Err("binary F64 or binding roundtrip differs".into());
    }
    let mut request = Vec::new();
    std::io::stdin()
        .take(/*limit*/ 581)
        .read_to_end(&mut request)?;
    if request.len() != 580 || &request[..8] != b"HCSNI002" {
        return Err("expected exact HCSNI002 request".into());
    }
    let mut tag = [0; 4];
    tag.copy_from_slice(&request[8..12]);
    let mode = u32::from_be_bytes(tag);
    let mut source = [0; 32];
    source.copy_from_slice(&request[12..44]);
    let input = HcsnQviObservedImageV1 {
        source_digest: Digest32::from_array(source),
        pixels: std::array::from_fn(|i| word(&request[44 + 8 * i..52 + 8 * i])),
    };
    let token_uniform = word(&request[556..564]);
    let policy_uniforms = [word(&request[564..572]), word(&request[572..580])];
    if mode != 0 && policy_uniforms != [0.0, 0.0] {
        return Err("non-sampled mode must omit policy draws".into());
    }
    let result = match mode {
        0 => model.infer_controlled(
            &input,
            HcsnQviAllBoundarySelectionV2::Sampled { policy_uniforms },
            token_uniform,
        )?,
        1 => {
            model.infer_controlled(&input, HcsnQviAllBoundarySelectionV2::Greedy, token_uniform)?
        }
        2..=8 => {
            use HcsnQviAllBoundaryRouteV2::A;
            use HcsnQviAllBoundaryRouteV2::AA;
            use HcsnQviAllBoundaryRouteV2::AB;
            use HcsnQviAllBoundaryRouteV2::B;
            use HcsnQviAllBoundaryRouteV2::BA;
            use HcsnQviAllBoundaryRouteV2::BB;
            use HcsnQviAllBoundaryRouteV2::Emit;
            model.infer_static(
                &input,
                [Emit, A, B, AA, AB, BA, BB][mode as usize - 2],
                token_uniform,
            )?
        }
        _ => return Err("undeclared control mode".into()),
    };
    let output = &result.output;
    let decisions: Vec<_> = result.decisions.iter().map(|d| json!({
        "generation": d.generation, "state_before": state(&d.state_before),
        "actor_features": d.actor_features, "logits": d.logits, "probabilities": d.probabilities,
        "action": d.action as u8, "budget_before_controller": d.budget_before_controller,
        "budget_after_action": d.budget_after_action, "refinement_ticks": d.refinement_ticks,
    })).collect();
    let record = json!({
        "schema": "hepta.hcsn.qvi.all-boundary-control-native-probe.v2", "profile": HCSN_QVI_ALL_BOUNDARY_CONTROL_PROFILE_V2,
        "model_digest": output.model_digest.to_string(), "control_digest": result.control_digest.to_string(),
        "binding": expected, "source_digest": output.source_digest.to_string(), "input_digest": output.input_digest.to_string(),
        "request_digest": Digest32::of_bytes(&request).to_string(), "model_f64_roundtrip": true, "control_f64_roundtrip": true,
        "mode": mode, "observed_pixels": input.pixels.as_slice(), "token_uniform": token_uniform,
        "policy_uniforms": policy_uniforms, "encoded": output.encoded, "state": state(&output.state),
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
    });
    serde_json::to_writer(std::io::stdout().lock(), &record)?;
    Ok(())
}
