//! A fixed research profile. No raw messages, tools, signing, or activation.
use codex_hepta_neuron::{
    CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_cell_head_digest_v1,
    canonical_shared_encoder_feature_digest_v1, canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use std::error::Error;
use std::io::Read;
use std::time::Instant;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    profile: String,
    encoder: String,
    blocks: Vec<Block>,
    features: Vec<Vec<i64>>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Block {
    offset: usize,
    rows: Vec<Vec<i64>>,
}

struct Identity {
    calls: usize,
}

impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls += 1;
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
    let mut raw = Vec::new();
    std::io::stdin().take(LIMIT + 1).read_to_end(&mut raw)?;
    if raw.len() as u64 > LIMIT {
        return Err("packet too large".into());
    }
    let p: Packet = serde_json::from_slice(&raw)?;
    let (width, sizes): (usize, &[usize]) = match p.profile.as_str() {
        "service-gate-v1" => (320, &[2]),
        "service-combined-v1" => (1024, &[16, 14]),
        "service-staged-v1" => (1024, &[16, 16, 16, 5, 16, 14]),
        _ => return Err("unknown profile".into()),
    };
    if p.blocks.len() != sizes.len()
        || !(1..=2048).contains(&p.features.len())
        || p.features.iter().any(|x| x.len() != width)
    {
        return Err("wrong packet dimensions".into());
    }
    let generation = Generation::new(1)?;
    let enc: Digest32 = p.encoder.parse()?;
    let mut ids = Vec::new();
    let mut heads = Vec::new();
    let mut digests = Vec::new();
    let mut offset = 0;
    for (b, &n) in p.blocks.iter().zip(sizes) {
        if b.offset != offset || b.rows.len() != n || b.rows.iter().any(|w| w.len() != width + 1) {
            return Err("wrong cell partition".into());
        }
        let id = StableId::new(format!("service-{offset}"))?;
        let mut weight = vec![0; (n + 2) * width];
        let mut bias = vec![0; n + 2];
        for (i, row) in b.rows.iter().enumerate() {
            weight[i * width..(i + 1) * width].copy_from_slice(&row[..width]);
            bias[i] = row[width];
        }
        let digest =
            canonical_cell_head_digest_v1(&id, generation, enc, width, n, &weight, &bias, 0);
        heads.push(CellHeadV1::new(
            id.clone(),
            generation,
            enc,
            digest,
            width,
            n,
            weight,
            bias,
            0,
        )?);
        ids.push(id);
        digests.push(digest.to_string());
        offset += n;
    }
    let mut owner = SharedEncoderOwnerV1::new(enc, generation, Identity { calls: 0 })?;
    let mut result = Vec::with_capacity(p.features.len());
    let start = Instant::now();
    for (i, row) in p.features.into_iter().enumerate() {
        let request = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("decision-{i}"))?,
            generation,
            encoder_digest: enc,
            input_digest: canonical_shared_encoder_input_digest_v1(&row),
            input_features_q24: row,
        };
        let batch = owner.encode_for_cells(&request, &ids)?;
        let mut scores = Vec::with_capacity(offset);
        for cell in &heads {
            let out = cell.evaluate(&batch)?;
            if out.abstain || out.uncertainty_q24 != 0 || out.value_q24 != 0 {
                return Err("unexpected auxiliary output".into());
            }
            scores.extend_from_slice(&out.action_logits_q24);
        }
        result.push(scores);
    }
    let elapsed = start.elapsed().as_nanos();
    let calls = owner.into_driver().calls;
    if calls != result.len() {
        return Err("unexpected encoding count".into());
    }
    serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({
            "logits":result,"encodes":calls,"heads":digests,"elapsed_ns":elapsed,
        }),
    )?;
    Ok(())
}
