//! Explicit local routing for a three-column affine module classifier.
//! Each call holds the existing journal lock. Every mutation is still a
//! separate v1 frame. Retry a partial write with the same operation and IDs.
//! The host supplies its own context and expected digest, never authority.

use crate::models::Context;
use crate::models::Head;
use crate::models::Population;
use crate::models::Result;
use crate::store::Command;
use crate::store::Store;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde_json::Value;
use serde_json::json;
use std::fs::File;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;

const WIDTH: usize = 64;
const PARTS: usize = 4;
const COLUMNS: [&str; 3] = ["M00", "M04", "M10"];
const FEATURES: usize = PARTS * WIDTH + 1;
const BYTES: usize = FEATURES * COLUMNS.len() * 2;
const SCHEMA: &str = "hepta.native-module-route.v1";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Input {
    schema: String,
    context: Context,
    request_id: String,
    command: Route,
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "snake_case", deny_unknown_fields)]
enum Route {
    InstallAndEvaluate {
        operation_id: String,
        expected_selection: Option<String>,
        model_directory: PathBuf,
        matrix_sha256: String,
        input_i8: Vec<i8>,
    },
    EvaluateCurrent {
        selection_digest: String,
        input_i8: Vec<i8>,
    },
    Reopen {
        selection_digest: String,
    },
}

fn cell(index: usize) -> String {
    format!("public-route-{index}")
}

// A little-endian, feature-major i16 matrix with the intercept in row 256.
// For Q24 affine computation (8 * weight) * (input << 21) / 2^24
// is exact. Each raw logit sum is bounded by 257 * 8 * 32768.
fn load(directory: &Path, expected: &str, context: &Context) -> Result<Population> {
    if !directory.is_absolute() || directory.canonicalize()? != directory {
        return Err("expected canonical absolute model directory".into());
    }
    let path = directory.join("current.i16le");
    let metadata = path.symlink_metadata()?;
    if !metadata.is_file() || metadata.len() != BYTES as u64 {
        return Err("expected a regular 257 x 3 i16le matrix".into());
    }
    let mut raw = Vec::new();
    File::open(path)?
        .take(BYTES as u64 + 1)
        .read_to_end(&mut raw)?;
    if raw.len() != BYTES || Digest32::of_bytes(&raw).to_string() != expected {
        return Err("matrix identity differs".into());
    }
    let weight = |row: usize, column: usize| {
        let k = 2 * (COLUMNS.len() * row + column);
        i64::from(i16::from_le_bytes([raw[k], raw[k + 1]])) * 8
    };
    let mut heads = Vec::new();
    for part in 0..PARTS {
        let mut weights = Vec::new();
        let mut bias = vec![0; COLUMNS.len() + 2];
        for (column, value) in bias.iter_mut().take(COLUMNS.len()).enumerate() {
            for i in 0..WIDTH {
                weights.push(weight(part * WIDTH + i, column));
            }
            if part == 0 {
                *value = weight(FEATURES - 1, column);
            }
        }
        weights.resize((COLUMNS.len() + 2) * WIDTH, 0);
        heads.push(Head {
            cell_id: cell(part),
            action_width: COLUMNS.len(),
            weights_q24: weights,
            bias_q24: bias,
            abstain_threshold_q24: 0,
        });
    }
    Ok(Population {
        context: context.clone(),
        encoder_generation: 1,
        input_width: WIDTH,
        heads,
    })
}

fn features(input: Vec<i8>) -> Result<Vec<i64>> {
    if input.len() != FEATURES
        || input.last() != Some(&8)
        || input.iter().any(|x| !(-8..=8).contains(x))
    {
        return Err("expected 256 features in [-8,8] and intercept 8".into());
    }
    Ok(input
        .into_iter()
        .take(FEATURES - 1)
        .map(|x| i64::from(x) << 21)
        .collect())
}

fn route(
    store: &mut Store,
    context: Context,
    request: &str,
    expected: &str,
    input: Option<&[i64]>,
) -> Result<Value> {
    if input.is_some()
        && store.execute(Command::Current)?["selection"]["selection_digest"].as_str()
            != Some(expected)
    {
        return Err("expected current selection".into());
    }
    let mut parts = Vec::new();
    let mut scores = [0_i64; COLUMNS.len()];
    for part in 0..PARTS {
        let request_id = format!("{request}-{part}");
        let cell_id = cell(part);
        let session = store.execute(match input {
            Some(x) => Command::Open {
                request_id: request_id.clone(),
                context: context.clone(),
                input_q24: x[part * WIDTH..(part + 1) * WIDTH].to_vec(),
            },
            None => Command::Session {
                request_id: request_id.clone(),
                context: context.clone(),
            },
        })?;
        if session["selection"]["selection_digest"].as_str() != Some(expected)
            || session["versions"].as_object().map(serde_json::Map::len) != Some(PARTS)
            || session["input_q24"].as_array().map(Vec::len) != Some(WIDTH)
        {
            return Err("expected pinned module session".into());
        }
        let response = store.execute(Command::Evaluate {
            request_id,
            context: context.clone(),
            cell_id: cell_id.clone(),
        })?;
        let output = &response["output"];
        if response["session"] != session
            || output["head_digest"] != session["versions"][cell_id.as_str()]
            || output["cell_id"].as_str() != Some(cell_id.as_str())
            || output["abstain"] != false
            || output["value_q24"] != 0
            || output["uncertainty_q24"] != 0
        {
            return Err("unexpected module head output".into());
        }
        let logits: [i64; COLUMNS.len()] =
            serde_json::from_value(output["action_logits_q24"].clone())?;
        for (score, logit) in scores.iter_mut().zip(logits) {
            *score = score.checked_add(logit).ok_or("logit overflow")?;
        }
        parts.push(response);
    }
    let mut best = 0;
    for i in 1..COLUMNS.len() {
        if scores[i] > scores[best] {
            best = i;
        }
    }
    Ok(
        json!({"schema":SCHEMA,"selection":parts[0]["session"]["selection"],
        "column_order":COLUMNS,"scores":scores,"choice":COLUMNS[best],"parts":parts}),
    )
}

pub(super) fn run(path: &Path, bytes: &[u8], grouped: bool) -> Result<Value> {
    let schema = if grouped {
        "hepta.native-module-route.v2"
    } else {
        SCHEMA
    };
    let input: Input = serde_json::from_slice(bytes)?;
    if input.schema != schema {
        return Err("unknown module route schema".into());
    }
    StableId::new(input.request_id.clone())?;
    StableId::new(format!("{}-3", input.request_id))?;
    let request = input.request_id.as_str();
    let context = input.context;
    let mut result = match input.command {
        Route::InstallAndEvaluate {
            operation_id,
            expected_selection,
            model_directory,
            matrix_sha256,
            input_i8,
        } => {
            let x = features(input_i8)?;
            let population = load(&model_directory, &matrix_sha256, &context)?;
            Store::module_call(path, grouped, |store| {
                let receipt = store.execute(Command::Install {
                    operation_id,
                    expected_selection,
                    population,
                })?;
                let expected = receipt["selection"]["selection_digest"]
                    .as_str()
                    .ok_or("missing installed selection")?;
                route(store, context, request, expected, Some(&x))
            })
        }
        Route::EvaluateCurrent {
            selection_digest,
            input_i8,
        } => {
            let x = features(input_i8)?;
            Store::module_call(path, grouped, |store| {
                route(store, context, request, &selection_digest, Some(&x))
            })
        }
        Route::Reopen { selection_digest } => {
            if !path.is_file() {
                return Err("missing route journal".into());
            }
            Store::module_call(path, grouped, |store| {
                route(store, context, request, &selection_digest, None)
            })
        }
    }?;
    result["schema"] = json!(schema);
    Ok(result)
}
