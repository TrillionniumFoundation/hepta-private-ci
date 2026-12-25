//! Bounded JSON probe of the real native QVI initializer/step/readout kernel.
//! Qualification data only; no training, file mutation or external dispatch.

use std::io::Read;

use codex_hepta_neuron::HcsnQviInitialInputV1;
use codex_hepta_neuron::HcsnQviInitialLawV1;
use codex_hepta_neuron::HcsnQviInitialStateEncoderV1;
use codex_hepta_neuron::HcsnQviStateCotangentV1;
use codex_hepta_neuron::hcsn_qvi as qvi;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::json;

#[derive(Deserialize)]
#[serde(rename_all = "snake_case")]
enum Law {
    ResetDeposit,
    FullSimplex,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Request {
    model_parameters: Vec<f64>,
    encoder_parameters: Vec<f64>,
    law: Law,
    features: [f64; 5],
    inputs: Vec<[f64; 5]>,
    initial_cotangent: Option<Vec<f64>>,
}

fn array<const N: usize>(values: Vec<f64>) -> Result<[f64; N], Box<dyn std::error::Error>> {
    values
        .try_into()
        .map_err(|_| format!("expected {N} values").into())
}

fn state_json(state: &qvi::State) -> serde_json::Value {
    json!({"boundary": state.boundary,
           "active": state.active.map(|row| row.to_vec()),
           "age": state.age, "escape": state.escape})
}

fn main() -> Result<(), Box<dyn std::error::Error>> {
    let limit = 1_048_576_u64;
    let mut bytes = Vec::new();
    std::io::stdin().take(limit + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > limit {
        return Err("probe input exceeds one MiB".into());
    }
    let request: Request = serde_json::from_slice(&bytes)?;
    if !(1..=64).contains(&request.inputs.len()) {
        return Err("probe requires 1..64 time steps".into());
    }
    let model = qvi::Model::from_parameters(array(request.model_parameters)?)?;
    let law = match request.law {
        Law::ResetDeposit => HcsnQviInitialLawV1::ResetDeposit,
        Law::FullSimplex => HcsnQviInitialLawV1::FullSimplex,
    };
    let encoder =
        HcsnQviInitialStateEncoderV1::from_parameters(law, array(request.encoder_parameters)?)?;
    let initial = encoder.encode(
        &model,
        &HcsnQviInitialInputV1 {
            source_digest: Digest32::of_bytes(&bytes),
            features: request.features,
        },
    )?;
    let output =
        model.forward_from_state(initial.state(), &request.inputs, qvi::TraceMode::Retain)?;
    let pullback = match request.initial_cotangent {
        None => serde_json::Value::Null,
        Some(values) => {
            let values: [f64; 400] = array(values)?;
            let mut cotangent = HcsnQviStateCotangentV1::zero();
            for (target, value) in cotangent
                .boundary
                .iter_mut()
                .chain(cotangent.active.iter_mut().flatten())
                .chain(cotangent.age.iter_mut().flatten())
                .chain(cotangent.escape.iter_mut())
                .zip(values)
            {
                *target = value;
            }
            let gradient = encoder.pullback(&model, &initial, &cotangent)?;
            json!({"encoder_parameters": gradient.encoder_parameters.as_slice(),
                   "input_features": gradient.input_features,
                   "model_parameters": gradient.model_parameters.as_slice()})
        }
    };
    let trace: Vec<_> = output
        .trace
        .iter()
        .enumerate()
        .map(|(index, step)| {
            json!({"step": index + 1, "state": state_json(&step.state),
               "observations": step.observations, "drive": step.drive,
               "target": step.target, "velocity": step.velocity, "events": step.events})
        })
        .collect();
    let identity = initial.identity();
    let result = json!({
        "schema": "hepta.hcsn.qvi.initial-state-native-probe.v1",
        "model_parameters": model.parameters().as_slice(),
        "encoder_parameters": encoder.parameters().as_slice(),
        "features": request.features, "inputs": request.inputs,
        "law": format!("{law:?}"), "authority": "deny_all",
        "identity": {"model_digest": identity.model_digest.as_array(),
                     "encoder_digest": identity.encoder_digest.as_array(),
                     "source_digest": identity.source_digest.as_array(),
                     "features_digest": identity.features_digest.as_array(),
                     "state_digest": identity.state_digest.as_array()},
        "initial": state_json(initial.state()), "trace": trace,
        "output": {"state": state_json(&output.state), "features": output.features,
                   "logits": output.logits, "event_count": output.event_count,
                   "maximum_mass_error": output.maximum_mass_error,
                   "minimum_probability": output.minimum_probability},
        "initial_pullback": pullback,
    });
    serde_json::to_writer(std::io::stdout().lock(), &result)?;
    Ok(())
}
