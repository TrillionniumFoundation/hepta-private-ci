//! F64LE observed-only Prepared400 probe; no labels or target payloads are accepted.
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_PREPARED400_PROFILE_V1;
use codex_hepta_neuron::HcsnQviAllBoundaryControlBindingV2;
use codex_hepta_neuron::HcsnQviAllBoundaryControlModelV2;
use codex_hepta_neuron::HcsnQviBoundaryOutputModelV2;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_neuron::HcsnQviPrepared400BindingV1;
use codex_hepta_neuron::HcsnQviPrepared400RequestV1;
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

fn digest(bytes: &[u8]) -> Digest32 {
    let mut value = [0; 32];
    value.copy_from_slice(bytes);
    Digest32::from_array(value)
}

fn hex_digest(value: &Value) -> Result<Digest32, Box<dyn std::error::Error>> {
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
        .ok_or("expected output, control and binding paths")?;
    let control_path = args
        .next()
        .ok_or("expected output, control and binding paths")?;
    let binding_path = args
        .next()
        .ok_or("expected output, control and binding paths")?;
    if args.next().is_some() {
        return Err("expected exactly three artifact paths".into());
    }
    let mut output_bytes = Vec::new();
    std::fs::File::open(output_path)?
        .take(HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2 as u64 + 1)
        .read_to_end(&mut output_bytes)?;
    let output_model = HcsnQviBoundaryOutputModelV2::decode(&output_bytes)?;
    let mut control_bytes = Vec::new();
    std::fs::File::open(control_path)?
        .take(HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2 as u64 + 1)
        .read_to_end(&mut control_bytes)?;
    let mut binding_bytes = Vec::new();
    std::fs::File::open(binding_path)?
        .take(/*limit*/ 4097)
        .read_to_end(&mut binding_bytes)?;
    if binding_bytes.len() > 4096 {
        return Err("binding input exceeds limit".into());
    }
    let expected: Value = serde_json::from_slice(&binding_bytes)?;
    if expected.as_object().map(|object| object.len()) != Some(4) {
        return Err("binding needs four fields".into());
    }
    let binding = HcsnQviAllBoundaryControlBindingV2 {
        checkpoint_digest: hex_digest(&expected["checkpoint_digest"])?,
        previous_checkpoint_digest: hex_digest(&expected["previous_checkpoint_digest"])?,
        run_identity_digest: hex_digest(&expected["run_identity_digest"])?,
        output_model_digest: hex_digest(&expected["output_model_digest"])?,
    };
    let model = HcsnQviAllBoundaryControlModelV2::decode(output_model, &control_bytes, binding)?;
    if model.encode() != control_bytes || model.output_model().encode() != output_bytes {
        return Err("F64 model roundtrip differs".into());
    }
    let mut bytes = Vec::new();
    std::io::stdin()
        .take(/*limit*/ 801)
        .read_to_end(&mut bytes)?;
    if bytes.len() != 800 || &bytes[..8] != b"HCSNP400" || bytes[8..12] != 1_u32.to_be_bytes() {
        return Err("expected exact HCSNP400 version 1 request".into());
    }
    let mut integer = [0; 4];
    integer.copy_from_slice(&bytes[12..16]);
    let declared = u32::from_be_bytes(integer) as usize;
    integer.copy_from_slice(&bytes[16..20]);
    let count = u32::from_be_bytes(integer) as usize;
    if count > 2 || bytes[20 + count..24].iter().any(|byte| *byte != 0) {
        return Err("noncanonical refinement route or reserved request bytes".into());
    }
    let input = HcsnQviObservedImageV1 {
        source_digest: digest(&bytes[24..56]),
        pixels: std::array::from_fn(|i| word(&bytes[56 + 8 * i..64 + 8 * i])),
    };
    let plan = HcsnQviPrepared400RequestV1 {
        expected: HcsnQviPrepared400BindingV1 {
            control_digest: digest(&bytes[576..608]),
            model_binding: HcsnQviAllBoundaryControlBindingV2 {
                checkpoint_digest: digest(&bytes[608..640]),
                previous_checkpoint_digest: digest(&bytes[640..672]),
                run_identity_digest: digest(&bytes[672..704]),
                output_model_digest: digest(&bytes[704..736]),
            },
            source_digest: digest(&bytes[736..768]),
            input_digest: digest(&bytes[768..800]),
        },
        route_codes: bytes[20..20 + count].to_vec(),
        caller_declared_root_tests: declared,
        token_uniform: word(&bytes[568..576]),
    };
    let prepared = model.prepare_observed(&input)?;
    let root_features = *prepared.root_features();
    let result = prepared.finish(&plan)?;
    let output = &result.output;
    let record = json!({
        "schema": "hepta.hcsn.qvi.prepared400-native-probe.v1",
        "profile": HCSN_QVI_PREPARED400_PROFILE_V1,
        "request_digest": Digest32::of_bytes(&bytes).to_string(),
        "control_digest": result.binding.control_digest.to_string(), "model_binding": expected,
        "model_digest": output.model_digest.to_string(), "source_digest": output.source_digest.to_string(),
        "input_digest": output.input_digest.to_string(), "observed_pixels": input.pixels.as_slice(),
        "model_f64_roundtrip": true, "control_f64_roundtrip": true,
        "token_uniform": plan.token_uniform, "encoded": output.encoded,
        "root_features": root_features, "initial_state": state(&result.initial_state), "state": state(&output.state),
        "boundary_features": output.boundary_features, "logits": output.logits.as_slice(),
        "token_probabilities": output.token_probabilities, "sampled_token": result.token,
        "image": output.image.as_slice(), "image_u8": output.image_u8.as_slice(),
        "route": result.route.iter().map(|action| *action as u8).collect::<Vec<_>>(),
        "executed_ticks": output.executed_ticks, "inner_base_charged_units": output.charged_units,
        "caller_declared_root_tests": result.caller_declared_root_tests,
        "charged_units": result.charged_units, "remaining_units": result.remaining_units,
        "initialization_calls": result.initialization_calls, "paired_head_calls": result.paired_head_calls,
        "legacy_actor_calls": result.legacy_actor_calls, "linear_critic_calls": result.linear_critic_calls,
        "event_count": output.event_count, "maximum_mass_error": output.maximum_mass_error,
        "initial_state_digest": output.initial_identity.state_digest.to_string(),
        "initial_encoder_digest": output.initial_identity.encoder_digest.to_string(), "authority": "deny_all"
    });
    serde_json::to_writer(std::io::stdout().lock(), &record)?;
    Ok(())
}
