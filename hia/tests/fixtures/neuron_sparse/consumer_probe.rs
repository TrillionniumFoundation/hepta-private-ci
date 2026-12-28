//! Identical test-only child harness for the complete original/current sparse module.
//! Private mutations exercise frontier rejection; successful state uses real sparse_tick.

use super::*;
use codex_hepta_types::StableId;
use serde_json::json;
use serde_json::Value;

fn unsigned(value: &Value, name: &str, fallback: u64) -> u64 {
    value.get(name).and_then(Value::as_u64).unwrap_or(fallback)
}
fn signed(value: &Value, name: &str, fallback: i64) -> i64 {
    value.get(name).and_then(Value::as_i64).unwrap_or(fallback)
}
fn flag(value: &Value, name: &str) -> bool {
    value.get(name).and_then(Value::as_bool).unwrap_or(false)
}
fn digest(value: &Value, name: &str, label: &str) -> Digest32 {
    match value.get(name).and_then(Value::as_str) {
        Some("zero") => Digest32::ZERO,
        Some(text) => Digest32::of_bytes(text.as_bytes()),
        None => Digest32::of_bytes(label.as_bytes()),
    }
}
fn vector(value: &Value, name: &str, fallback: &[i64]) -> Vec<i64> {
    value
        .get(name)
        .map(|v| {
            v.as_array()
                .unwrap()
                .iter()
                .map(|x| x.as_i64().unwrap())
                .collect()
        })
        .unwrap_or_else(|| fallback.to_vec())
}
fn config(case: &Value) -> SparseConfig {
    let width = unsigned(case, "width", 5) as usize;
    let rates = case["rates"].as_array().unwrap();
    SparseConfig {
        model_digest: digest(case, "model", "frozen-head"),
        normalization_digest: digest(case, "normalization", "normalization"),
        generation: Generation::new(unsigned(case, "generation", 1)).unwrap(),
        width,
        top_k: unsigned(case, "top_k", 1) as usize,
        temporal_decay_q24: rates[0].as_i64().unwrap(),
        inhibition_gain_q24: rates[1].as_i64().unwrap(),
        activity_decay_q24: rates[2].as_i64().unwrap(),
        target_activity_q24: rates[3].as_i64().unwrap(),
        threshold_rate_q24: rates[4].as_i64().unwrap(),
        eligibility_decay_q24: rates[5].as_i64().unwrap(),
        threshold_min_q24: signed(case, "minimum", -H),
        threshold_max_q24: signed(case, "maximum", H),
        inhibition: case["edges"]
            .as_array()
            .unwrap()
            .iter()
            .map(|row| {
                let row = row.as_array().unwrap();
                InhibitoryEdge {
                    source: row[0].as_u64().unwrap() as usize,
                    target: row[1].as_u64().unwrap() as usize,
                    weight_q24: row[2].as_i64().unwrap(),
                }
            })
            .collect(),
    }
}
fn mutate_config(config: &mut SparseConfig, value: &Value) {
    config.model_digest = digest(value, "model", "frozen-head");
    config.normalization_digest = digest(value, "normalization", "normalization");
    if let Some(v) = value.get("generation").and_then(Value::as_u64) {
        config.generation = Generation::new(v).unwrap();
    }
    if let Some(v) = value.get("width").and_then(Value::as_u64) {
        config.width = v as usize;
    }
    if let Some(v) = value.get("top_k").and_then(Value::as_u64) {
        config.top_k = v as usize;
    }
    for (name, slot) in [
        ("temporal_decay", &mut config.temporal_decay_q24),
        ("inhibition_gain", &mut config.inhibition_gain_q24),
        ("activity_decay", &mut config.activity_decay_q24),
        ("target_activity", &mut config.target_activity_q24),
        ("threshold_rate", &mut config.threshold_rate_q24),
        ("eligibility_decay", &mut config.eligibility_decay_q24),
        ("minimum", &mut config.threshold_min_q24),
        ("maximum", &mut config.threshold_max_q24),
    ] {
        if let Some(v) = value.get(name).and_then(Value::as_i64) {
            *slot = v;
        }
    }
    if let Some(edges) = value.get("edges") {
        config.inhibition = edges
            .as_array()
            .unwrap()
            .iter()
            .map(|row| {
                let row = row.as_array().unwrap();
                InhibitoryEdge {
                    source: row[0].as_u64().unwrap() as usize,
                    target: row[1].as_u64().unwrap() as usize,
                    weight_q24: row[2].as_i64().unwrap(),
                }
            })
            .collect();
    }
}
fn split(state: &SparseCheckpoint, config: &SparseConfig) -> String {
    let candidate = match config.generation.next() {
        Ok(value) => value,
        Err(error) => return format!("{error:?}"),
    };
    let plan = CellStateSplitPlanV1::shared_partition(
        StableId::new("parent").unwrap(),
        vec![
            StableId::new("child-a").unwrap(),
            StableId::new("child-b").unwrap(),
        ],
        vec![
            Digest32::of_bytes(b"child-scope-a"),
            Digest32::of_bytes(b"child-scope-b"),
        ],
        config.generation,
        candidate,
        vec![
            (0..config.width).filter(|i| i % 2 == 0).collect(),
            (0..config.width).filter(|i| i % 2 == 1).collect(),
        ],
    );
    match plan {
        Ok(plan) => format!("{:?}", state.split_state_v1(&plan)),
        Err(error) => format!("{error:?}"),
    }
}
pub fn evaluate(case: &Value) -> Value {
    let mut cfg = config(case);
    let width = cfg.width;
    let steps = unsigned(case, "steps", 3);
    let mut previous: Option<SparseCheckpoint> = None;
    let mut results = Vec::new();
    for step in 0..steps {
        let mut drive = vector(case, "drive", &vec![0; width]);
        let mut prediction = vector(case, "prediction", &vec![0; width]);
        if !drive.is_empty() {
            let n = drive.len();
            drive.rotate_left(step as usize % n);
        }
        if step % 2 != 0 {
            prediction.reverse();
        }
        let mutation = if step + 1 == steps {
            &case["mutation"]
        } else {
            &Value::Null
        };
        if let Some(value) = mutation.get("config") {
            mutate_config(&mut cfg, value);
        }
        if let Some(prior) = previous.as_mut() {
            if flag(mutation, "corrupt_prior") {
                prior.eligibility[0] ^= 1;
            }
            if flag(mutation, "prior_sequence_max") {
                prior.sequence = u64::MAX;
                prior.digest = prior.calculate_digest();
            }
        }
        let tick_patch = &mutation["tick"];
        let clock = case
            .get("clocks")
            .map(|values| values[step as usize].as_u64().unwrap())
            .unwrap_or((step + 1) * 1000);
        let tick = SparseTick {
            scope_digest: digest(tick_patch, "scope", "principal/run"),
            objective_digest: digest(tick_patch, "objective", "objective"),
            ndu_digest: digest(tick_patch, "ndu", "ndu"),
            body_digest: digest(tick_patch, "body", "body"),
            input_digest: digest(tick_patch, "input", "features"),
            sequence: unsigned(tick_patch, "sequence", step + 1),
            monotonic_micros: unsigned(tick_patch, "clock", clock),
            drive_q24: vector(tick_patch, "drive", &drive),
            prediction_q24: vector(tick_patch, "prediction", &prediction),
        };
        let snapshot = (cfg.clone(), tick.clone(), previous.clone());
        let result = sparse_tick(&cfg, &tick, previous.as_ref());
        assert_eq!((cfg.clone(), tick.clone(), previous.clone()), snapshot);
        match result {
            Ok((next, receipt)) => {
                assert!(!receipt.authority.grants_any());
                assert!(receipt.requires_calibration);
                let value = json!({
                    "checkpoint": format!("{next:?}"), "receipt": format!("{receipt:?}"),
                    "derived": [
                        format!("{:?}", next.digest()),
                        format!("{:?}", next.temporal_state_digest()),
                        format!("{:?}", next.activation_digest()),
                        format!("{:?}", next.threshold_digest()),
                        format!("{:?}", next.eligibility_digest()),
                        format!("{:?}", next.body_digest()),
                    ],
                    "encoded_bound": next.bounded_encoded_bytes(),
                    "sequence": next.sequence(), "clock": next.monotonic_micros(),
                    "segment_context": next.matches_segment_context(
                        receipt.config_digest, tick.scope_digest, tick.objective_digest),
                    "runtime_context": next.matches_runtime_context(
                        receipt.config_digest, receipt.checkpoint_before, receipt.projection_count),
                    "split": split(&next, &cfg),
                });
                results.push(value);
                previous = Some(next);
            }
            Err(error) => {
                results.push(json!({"error": format!("{error:?}")}));
                break;
            }
        }
    }
    json!({"name": case["name"], "steps": results})
}
