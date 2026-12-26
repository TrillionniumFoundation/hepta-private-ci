//! Admission and dispatch for the separately frozen hardware-cost qualification.
use codex_hepta_neuron::HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2;
use codex_hepta_neuron::HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2;
use codex_hepta_neuron::HcsnQviAllBoundaryControlBindingV2;
use codex_hepta_neuron::HcsnQviAllBoundaryControlModelV2;
use codex_hepta_neuron::HcsnQviAllBoundaryExecutionV2;
use codex_hepta_neuron::HcsnQviAllBoundaryRouteV2;
use codex_hepta_neuron::HcsnQviAllBoundarySelectionV2;
use codex_hepta_neuron::HcsnQviBoundaryOutputModelV2;
use codex_hepta_neuron::HcsnQviObservedImageV1;
use codex_hepta_types::Digest32;
use serde_json::Value;
use std::path::Component;
use std::path::Path;

mod record;
#[cfg(test)]
#[path = "cost_admission_tests.rs"]
mod tests;
pub use record::record;
pub type Error = Box<dyn std::error::Error>;
pub const CASES: usize = 2560;
const MODES: [u32; 5] = [2, 3, 5, 0, 1];

pub struct Model {
    pub owner: HcsnQviAllBoundaryControlModelV2,
    pub binding: Value,
}

pub struct Case {
    pub model: usize,
    pub row: usize,
    pub mode: u32,
    pub observed: HcsnQviObservedImageV1,
    pub token: f64,
    pub controls: [f64; 2],
    pub request_digest: Digest32,
}

pub fn sha(bytes: &[u8]) -> String {
    Digest32::of_bytes(bytes).to_string()
}

fn digest(value: &Value) -> Result<Digest32, Error> {
    let text = value.as_str().ok_or("expected digest string")?;
    if text.len() != 64 || !text.bytes().all(|b| b.is_ascii_hexdigit()) {
        return Err("expected exactly 64 hexadecimal digits".into());
    }
    let mut bytes = [0; 32];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&text[2 * index..2 * index + 2], /*radix*/ 16)?;
    }
    Ok(Digest32::from_array(bytes))
}

pub fn checked_file(root: &Path, manifest: &Value, name: &str) -> Result<Vec<u8>, Error> {
    let relative = Path::new(name);
    if relative
        .components()
        .any(|part| !matches!(part, Component::Normal(_)))
    {
        return Err("expected confined relative file".into());
    }
    let path = root.join(relative);
    let metadata = std::fs::symlink_metadata(&path)?;
    if !metadata.is_file() || metadata.len() > 8 * 1024 * 1024 {
        return Err("invalid input member type or size".into());
    }
    let bytes = std::fs::read(path)?;
    let expected = &manifest["files"][name];
    let actual = sha(&bytes);
    if expected["bytes"].as_u64() != Some(bytes.len() as u64)
        || expected["sha256"].as_str() != Some(actual.as_str())
    {
        return Err(format!("input identity differs: {name}").into());
    }
    Ok(bytes)
}

pub fn load(root: &Path, manifest: &Value) -> Result<(Vec<Model>, Vec<Case>), Error> {
    if manifest["schema"] != "hepta.cost.inputs.v2" {
        return Err("unknown cost input schema".into());
    }
    let mut models = Vec::new();
    for name in ["cold", "warm"] {
        let output_bytes = checked_file(root, manifest, &format!("models/{name}/model.hcsno"))?;
        let control_bytes = checked_file(root, manifest, &format!("models/{name}/control.hcsnc"))?;
        let binding: Value = serde_json::from_slice(&checked_file(
            root,
            manifest,
            &format!("models/{name}/expected_binding.json"),
        )?)?;
        if output_bytes.len() != HCSN_QVI_BOUNDARY_OUTPUT_MODEL_BYTES_V2
            || control_bytes.len() != HCSN_QVI_ALL_BOUNDARY_CONTROL_BYTES_V2
            || binding.as_object().map(serde_json::Map::len) != Some(4)
        {
            return Err("invalid binary or binding length".into());
        }
        let expected = HcsnQviAllBoundaryControlBindingV2 {
            checkpoint_digest: digest(&binding["checkpoint_digest"])?,
            previous_checkpoint_digest: digest(&binding["previous_checkpoint_digest"])?,
            run_identity_digest: digest(&binding["run_identity_digest"])?,
            output_model_digest: digest(&binding["output_model_digest"])?,
        };
        let output = HcsnQviBoundaryOutputModelV2::decode(&output_bytes)?;
        let owner = HcsnQviAllBoundaryControlModelV2::decode(output, &control_bytes, expected)?;
        if owner.output_model().encode() != output_bytes || owner.encode() != control_bytes {
            return Err("binary word roundtrip changed".into());
        }
        models.push(Model { owner, binding });
    }
    let mut cases = Vec::with_capacity(CASES);
    for model in 0..2 {
        for row in 0..256 {
            for mode in MODES {
                let request = checked_file(
                    root,
                    manifest,
                    &format!("requests/case{row:03}_mode{mode}.hcsni"),
                )?;
                if request.len() != 580
                    || &request[..8] != b"HCSNI002"
                    || u32::from_be_bytes(request[8..12].try_into()?) != mode
                {
                    return Err("invalid HCSNI002 request".into());
                }
                let word = |offset: usize| -> Result<f64, Error> {
                    Ok(f64::from_le_bytes(request[offset..offset + 8].try_into()?))
                };
                let mut pixels = [0.0; 64];
                for (i, value) in pixels.iter_mut().enumerate() {
                    *value = word(44 + 8 * i)?;
                }
                let controls = [word(/*offset*/ 564)?, word(/*offset*/ 572)?];
                if mode != 0 && controls != [0.0, 0.0] {
                    return Err("non-sampled mode contains policy draws".into());
                }
                cases.push(Case {
                    model,
                    row,
                    mode,
                    observed: HcsnQviObservedImageV1 {
                        source_digest: Digest32::from_array(request[12..44].try_into()?),
                        pixels,
                    },
                    token: word(/*offset*/ 556)?,
                    controls,
                    request_digest: Digest32::of_bytes(&request),
                });
            }
        }
    }
    Ok((models, cases))
}

pub fn invoke(model: &Model, case: &Case) -> Result<HcsnQviAllBoundaryExecutionV2, Error> {
    let result = match case.mode {
        0 => model.owner.infer_controlled(
            &case.observed,
            HcsnQviAllBoundarySelectionV2::Sampled {
                policy_uniforms: case.controls,
            },
            case.token,
        )?,
        1 => model.owner.infer_controlled(
            &case.observed,
            HcsnQviAllBoundarySelectionV2::Greedy,
            case.token,
        )?,
        2 => {
            model
                .owner
                .infer_static(&case.observed, HcsnQviAllBoundaryRouteV2::Emit, case.token)?
        }
        3 => model
            .owner
            .infer_static(&case.observed, HcsnQviAllBoundaryRouteV2::A, case.token)?,
        5 => model
            .owner
            .infer_static(&case.observed, HcsnQviAllBoundaryRouteV2::AA, case.token)?,
        _ => return Err("undeclared cost mode".into()),
    };
    Ok(result)
}

pub fn schedules(value: &Value) -> Result<Vec<Vec<usize>>, Error> {
    let sweeps = value["native_sweeps"]
        .as_array()
        .ok_or("missing sweep schedule")?;
    if sweeps.len() != 22 {
        return Err("expected two warmup and twenty measured sweeps".into());
    }
    sweeps
        .iter()
        .map(|sweep| {
            let order: Vec<usize> = sweep
                .as_array()
                .ok_or("invalid sweep")?
                .iter()
                .map(|v| {
                    v.as_u64()
                        .and_then(|n| usize::try_from(n).ok())
                        .ok_or("invalid case index")
                })
                .collect::<Result<_, _>>()?;
            let mut sorted = order.clone();
            sorted.sort_unstable();
            if sorted != (0..CASES).collect::<Vec<_>>() {
                return Err("sweep is not a full permutation".into());
            }
            Ok(order)
        })
        .collect()
}
