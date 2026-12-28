//! Offline scoring only. The supplied vectors already have their final semantics.
//! No raw dialogue, grant acquisition, installation or tool execution.
use std::error::Error;
use std::io::Read;

use codex_hepta_neuron::{
    CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_cell_head_digest_v1,
    canonical_shared_encoder_feature_digest_v1, canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    encoder: String,
    // Row major in action order. Each row ends with one bias.
    rows: Vec<Vec<i64>>,
    features: Vec<Vec<i64>>,
}

/// Identity is the declared numerical encoder of the already compiled prefix.
struct Identity;

impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&req.input_features_q24),
            feature_vector_q24: req.input_features_q24.clone(),
        })
    }
}

fn main() -> Result<(), Box<dyn Error>> {
    const LIMIT: u64 = 16 * 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > LIMIT {
        return Err("input byte cap".into());
    }
    let input: Packet = serde_json::from_slice(&bytes)?;
    let actions = input.rows.len();
    let width = input
        .rows
        .first()
        .ok_or("empty head")?
        .len()
        .checked_sub(1)
        .ok_or("no bias")?;
    if !(1..=64).contains(&width)
        || !(2..=16).contains(&actions)
        || input.rows.iter().any(|r| r.len() != width + 1)
        || !(1..=16384).contains(&input.features.len())
    {
        return Err("unsupported packet".into());
    }
    let mut weights = vec![0; (actions + 2) * width];
    let mut bias = vec![0; actions + 2];
    for (i, row) in input.rows.iter().enumerate() {
        weights[i * width..(i + 1) * width].copy_from_slice(&row[..width]);
        bias[i] = row[width];
    }
    let id = StableId::new("prefix-research")?;
    let generation = Generation::new(1)?;
    let encoder: Digest32 = input.encoder.parse()?;
    let digest = canonical_cell_head_digest_v1(
        &id, generation, encoder, width, actions, &weights, &bias, /*abstain_threshold_q24*/ 0,
    );
    let head = CellHeadV1::new(
        id.clone(),
        generation,
        encoder,
        digest,
        width,
        actions,
        weights,
        bias,
        /*abstain_threshold_q24*/ 0,
    )?;
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, Identity)?;
    let mut logits = Vec::with_capacity(input.features.len());
    for (i, features) in input.features.into_iter().enumerate() {
        let req = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("prefix-{i}"))?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let batch = owner.encode_for_cells(&req, std::slice::from_ref(&id))?;
        let result = head.evaluate(&batch)?;
        if result.abstain || result.value_q24 != 0 || result.uncertainty_q24 != 0 {
            return Err("invalid research readout".into());
        }
        logits.push(result.action_logits_q24.to_vec());
    }
    serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({
            "head":digest.to_string(), "logits":logits
        }),
    )?;
    Ok(())
}
