//! Fixed dataset bridge for the real PEN point/portfolio helper; no owner or labels.
#[path = "pen_pair_support/mod.rs"]
mod policy;
use codex_hepta_neuron::{HcsnPenPointViewV1, HcsnPenPortfolioViewV1};
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde_json::{Value, json};
use std::io::{Read, Write};
use policy::{FixedPenV1, PairCriticV1, PairPolicyV1, PairReceiptV1, PrefixReceiptV1};

const INPUT_CAP: usize = 262144;
const LINE_CAP: usize = 16384;
const SCHEMA: &str = "hepta.pen-pair.native-input.v1";
const CONT_SCHEMA: &str = "hepta.pen-pair.continuation-input.v1";
const CONT_DATA_SHA: &str = "8f6569b68329e2540a22d519b27245fe597f337d5a79379ba7d0d07711eb0c85";
const CONT_INFERENCE_SHA: &str = "e1bc03bfca52b5fdbc0b468490214cd9e1d56f760f4fc08ef9146fbbbe53d96b";

#[derive(Deserialize)]
#[serde(tag = "phase", deny_unknown_fields)]
enum Request {
    #[serde(rename = "teacher")]
    Teacher { schema: String, data_sha256: String, model: Vec<u8>, inputs: Vec<[u8; 16]> },
    #[serde(rename = "test")]
    Test { schema: String, data_sha256: String, model: Vec<u8>,
        inputs: Vec<[[u8; 16]; 2]>, critic: Vec<u8>, critic_sha256: String },
    #[serde(rename = "continuation")]
    Continuation { schema: String, data_sha256: String, inference_sha256: String,
        model: Vec<u8>, fit_pair_indices: [usize;2], inputs: [[[u8;16];2];2],
        teacher_shard_sha256: String, teacher_row_sha256: [String;4], teacher_rows: [String;4] },
}
fn digest(s: &str) -> Result<Digest32, String> {
    if s.len() != 64 || !s.bytes().all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b)) {
        return Err("canonical_digest".into());
    }
    let d: Digest32 = s.parse().map_err(|e| format!("{e}"))?;
    if d.is_zero() { return Err("nonzero_digest".into()); }
    Ok(d)
}
fn parse(raw: &[u8], expected: &str) -> Result<Request, String> {
    if raw.is_empty() || raw.len() > INPUT_CAP || Digest32::of_bytes(raw) != digest(expected)? {
        return Err("whole_owner_stdin_pin_and_bound".into());
    }
    let r: Request = serde_json::from_slice(raw).map_err(|e| format!("input_schema:{e}"))?;
    let expected_schema=if matches!(&r,Request::Continuation {..}) {CONT_SCHEMA} else {SCHEMA};
    let (schema, data, model, valid) = match &r {
        Request::Teacher { schema, data_sha256, model, inputs } =>
            (schema, data_sha256, model, inputs.len() == 1280 && inputs.iter().flatten().all(|&x| x <= 100)),
        Request::Test { schema, data_sha256, model, inputs, critic, critic_sha256 } => {
            if critic.len() != policy::CRITIC_BYTES || Digest32::of_bytes(critic) != digest(critic_sha256)? {
                return Err("exact_fitted_critic_pin".into());
            }
            (schema, data_sha256, model, inputs.len() == 256 &&
                inputs.iter().flatten().flatten().all(|&x| x <= 100))
        }
        Request::Continuation {schema,data_sha256,inference_sha256,model,fit_pair_indices,
            inputs,teacher_shard_sha256,teacher_row_sha256,teacher_rows} => {
            digest(teacher_shard_sha256)?;
            for i in 0..4 {
