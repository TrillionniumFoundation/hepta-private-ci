//! Offline exercise of the mainline Hepta router and selected child.
//! A per-run routing log is synchronized before child scoring. No effect API.
#[path = "../../codex-rs/hepta-intelligence/src/cell_circuit_route.rs"]
mod route;

use std::error::Error;
use std::fs::File;
use std::io::{Read, Write};
use std::time::Instant;

use codex_hepta_neuron::{
    CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, canonical_cell_head_digest_v1,
    canonical_shared_encoder_feature_digest_v1, canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use route::{CellCircuitBranchV1, CellCircuitRoutePolicyV1};
use serde::Deserialize;

type ResultOf<T> = Result<T, Box<dyn Error>>;
const Q: i64 = 1 << 24;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    encoder: String,
    inputs: String,
    outputs: String,
    router: Vec<Vec<i64>>,
    leaves: Vec<Vec<Vec<i64>>>,
    features: Vec<Vec<u8>>,
}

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

fn head(id: StableId, encoder: Digest32, rows: &[Vec<i64>]) -> ResultOf<CellHeadV1> {
    if !(1..=16).contains(&rows.len()) || rows.iter().any(|r| r.len() != 65) {
        return Err("invalid shape".into());
    }
    let mut weights = vec![0; (rows.len() + 2) * 64];
    let mut bias = vec![0; rows.len() + 2];
    for (i, row) in rows.iter().enumerate() {
        weights[i * 64..(i + 1) * 64].copy_from_slice(&row[..64]);
        bias[i] = row[64];
    }
    let gen_id = Generation::new(1)?;
    let digest =
        canonical_cell_head_digest_v1(&id, gen_id, encoder, 64, rows.len(), &weights, &bias, 0);
    Ok(CellHeadV1::new(
        id,
        gen_id,
        encoder,
        digest,
        64,
        rows.len(),
        weights,
        bias,
        0,
    )?)
}

fn main() -> ResultOf<()> {
    let mut bytes = Vec::new();
    std::io::stdin().take(16_777_217).read_to_end(&mut bytes)?;
    if bytes.len() > 16_777_216 {
        return Err("size bound".into());
    }
    let input: Packet = serde_json::from_slice(&bytes)?;
    if !(1..=4).contains(&input.leaves.len())
        || !(1..=16384).contains(&input.features.len())
        || input
            .features
            .iter()
            .any(|v| v.len() != 64 || v.iter().any(|&x| x > 1))
    {
        return Err("profile".into());
    }
    let encoder: Digest32 = input.encoder.parse()?;
    let generation = Generation::new(1)?;
    let mut ids = vec![StableId::new("router")?];
    let mut branches = Vec::new();
    for (i, rows) in input.leaves.iter().enumerate() {
        let id = StableId::new(format!("child-{i}"))?;
        ids.push(id.clone());
        branches.push(CellCircuitBranchV1 {
            edge_id: StableId::new(format!("edge-{i}"))?,
            head: head(id, encoder, rows)?,
        });
    }
    let policy = CellCircuitRoutePolicyV1::new(
        head(ids[0].clone(), encoder, &input.router)?,
        branches,
        StableId::new("abstain")?,
        input.inputs.parse()?,
        input.outputs.parse()?,
        Q,
    )?;
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, Identity)?;
    let path = std::env::args_os()
        .nth(1)
        .ok_or("fresh log path required")?;
    let mut log = File::create_new(path)?;
    let mut results = Vec::new();
    let mut elapsed = Vec::new();
    for (i, row) in input.features.into_iter().enumerate() {
        let start = Instant::now();
        let features = row
            .into_iter()
            .map(|x| i64::from(x) * Q)
            .collect::<Vec<_>>();
        let req = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("event-{i}"))?,
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&features),
            input_features_q24: features,
        };
        let batch = owner.encode_for_cells(&req, &ids)?;
        let decision = policy.evaluate_route(&batch)?;
        log.write_all(decision.decision_digest().as_array())?;
        log.sync_data()?;
        let output = policy
            .evaluate_selected(&decision, &batch)?
            .ok_or("router abstention")?;
        let values = &output.action_logits_q24;
        let best = values.iter().max().ok_or("empty output")?;
        if output.abstain || values.iter().filter(|&x| x == best).count() != 1 {
            return Err("ambiguous child action".into());
        }
        let action = values.iter().position(|x| x == best).ok_or("child")?;
        elapsed.push(start.elapsed().as_nanos());
        results.push((decision.selected_edge().as_str().to_owned(), action));
    }
    elapsed.sort_unstable();
    serde_json::to_writer(
        std::io::stdout(),
        &serde_json::json!({
            "policy":policy.policy_digest().to_string(), "results":results,
            "p95_ns":elapsed[(95 * elapsed.len()).div_ceil(100)-1],
            "p50_ns":elapsed[(50 * elapsed.len()).div_ceil(100)-1],
        }),
    )?;
    Ok(())
}
