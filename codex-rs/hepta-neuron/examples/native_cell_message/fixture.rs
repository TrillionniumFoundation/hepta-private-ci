//! Fixed, authored mathematical inputs; labels never enter InputPair.
use std::path::Path;

use codex_hepta_types::Digest32;
use serde::Serialize;
use serde_json::Value;
use serde_json::json;

use super::contract::Q;
use super::contract::Result;
use super::contract::write_json;

#[derive(Clone, Copy, Debug, Serialize)]
pub struct InputPair {
    pub index: usize,
    pub a_q24: i64,
    pub b_q24: i64,
}
impl InputPair {
    pub fn digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            b"hepta.native-cell-message.input.v1",
            &(self.index as u64).to_be_bytes(),
            &self.a_q24.to_be_bytes(),
            &self.b_q24.to_be_bytes(),
        ])
    }
}

pub enum Split {
    Training,
    Heldout,
}

pub fn sender_inputs() -> Vec<InputPair> {
    [-7, -5, -3, -1, 1, 3, 5, 7]
        .into_iter()
        .enumerate()
        .map(|(index, a)| InputPair {
            index,
            a_q24: a * Q / 8,
            b_q24: 0,
        })
        .collect()
}

pub fn receiver_inputs(split: Split) -> Vec<InputPair> {
    let (values, divisor): (&[i64], i64) = match split {
        Split::Training => (&[-4, -3, -2, -1, 0, 1, 2, 3, 4], 4),
        Split::Heldout => (&[-13, -9, -5, -1, 1, 5, 9, 13], 16),
    };
    let mut rows = Vec::with_capacity(values.len() * values.len());
    for a in values {
        for b in values {
            rows.push(InputPair {
                index: rows.len(),
                a_q24: a * Q / divisor,
                b_q24: b * Q / divisor,
            });
        }
    }
    rows
}

pub fn target(input: &InputPair) -> i64 {
    (input.a_q24 - input.b_q24).abs()
}

pub fn write_datasets(directory: &Path) -> Result<Value> {
    let sender: Vec<_> = sender_inputs()
        .iter()
        .map(|input| json!({"input": input, "sender_target_q24": input.a_q24}))
        .collect();
    let training: Vec<_> = receiver_inputs(Split::Training)
        .iter()
        .map(|input| json!({"input": input, "receiver_target_q24": target(input)}))
        .collect();
    let heldout: Vec<_> = receiver_inputs(Split::Heldout)
        .iter()
        .map(|input| json!({"input": input, "receiver_target_q24": target(input)}))
        .collect();
    Ok(json!({
        "sender_train": write_json(&directory.join("sender-train.json"), &sender)?.to_string(),
        "receiver_train": write_json(&directory.join("receiver-train.json"), &training)?.to_string(),
        "heldout": write_json(&directory.join("heldout.json"), &heldout)?.to_string(),
        "scope": "Fixed formula generated before fitting; known mathematical task, not blind data"
    }))
}
