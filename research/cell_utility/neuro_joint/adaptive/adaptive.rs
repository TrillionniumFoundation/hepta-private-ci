//! Offline numeric ablation for paired Sparse tick profiles. Never publishes state.
use codex_hepta_neuron::{InhibitoryEdge, SparseConfig, SparseTick, sparse_tick};
use codex_hepta_types::{AuthorityPosture, Digest32, Generation};
use serde::Deserialize;
use std::collections::BTreeSet;
use std::error::Error;
use std::io::Read;

const Q: i64 = 1 << 24;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Episode {
    scope: String,
    features: Vec<Vec<u8>>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    encoder: String,
    episodes: Vec<Episode>,
    sources: Vec<Option<usize>>,
}

fn run(packet: &Packet, homeo: bool, graph: u8) -> Result<serde_json::Value, Box<dyn Error>> {
    if packet.sources.len() != 64 {
        return Err("wrong graph size".into());
    }
    let mut edges = Vec::new();
    for (target, src) in packet.sources.iter().enumerate() {
        if let Some(s) = *src {
            if s >= 64 || s == target {
                return Err("invalid inhibitory edge".into());
            }
            if graph != 0 {
                edges.push(InhibitoryEdge {
                    source: if graph == 1 { (target + 63) % 64 } else { s },
                    target,
                    weight_q24: Q,
                });
            }
        }
    }
    let config = SparseConfig {
        model_digest: packet.encoder.parse()?,
        normalization_digest: Digest32::of_bytes(b"prefix-binary-half-q24-v1"),
        generation: Generation::new(1)?,
        width: 64,
        top_k: 12,
        temporal_decay_q24: Q / 2,
        inhibition_gain_q24: if graph == 0 { 0 } else { Q / 2 },
        inhibition: edges,
        activity_decay_q24: if homeo { 3 * Q / 4 } else { 0 },
        target_activity_q24: if homeo { 12 * Q / 64 } else { 0 },
        threshold_rate_q24: if homeo { Q / 4 } else { 0 },
        threshold_min_q24: 0,
        threshold_max_q24: if homeo { Q } else { 0 },
        eligibility_decay_q24: 0,
    };
    let digest = config.digest()?;
    let mut activations = Vec::new();
    let mut terminal = Vec::new();
    let mut projections = Vec::new();
    let mut scopes = BTreeSet::new();
    for episode in &packet.episodes {
        let scope: Digest32 = episode.scope.parse()?;
        if !scopes.insert(scope.to_string()) || !(1..=512).contains(&episode.features.len()) {
            return Err("repeated scope or invalid episode length".into());
        }
        let mut previous = None;
        let mut before = Digest32::ZERO;
        for (index, row) in episode.features.iter().enumerate() {
            if row.len() != config.width || row.iter().any(|v| *v > 1) || activations.len() >= 16384
            {
                return Err("invalid or excessive feature rows".into());
            }
            let sequence = u64::try_from(index + 1)?;
            let input = SparseTick {
                scope_digest: scope,
                objective_digest: Digest32::of_bytes(b"prefix-next-action-v1"),
                ndu_digest: Digest32::of_bytes(b"offline-no-value-claim-v1"),
                body_digest: scope,
                input_digest: Digest32::of_bytes(row),
                sequence,
                monotonic_micros: sequence,
                drive_q24: row.iter().map(|v| i64::from(*v) * (Q / 2)).collect(),
                prediction_q24: vec![0; config.width],
            };
            let (next, receipt) = sparse_tick(&config, &input, previous.as_ref())?;
            if receipt.checkpoint_before != before
                || receipt.checkpoint_after != next.digest()
                || receipt.config_digest != digest
                || receipt.authority != AuthorityPosture::DENY_ALL
                || !receipt.requires_calibration
                || receipt.projection_count > 65
                || next.sequence() != sequence
            {
                return Err("sparse transition mismatch".into());
            }
            before = next.digest();
            previous = Some(next);
            projections.push(receipt.projection_count);
            activations.push(receipt.activation_q24);
        }
        terminal.push(before.to_string());
    }
    Ok(serde_json::json!({
        "activations":activations, "config":digest.to_string(), "terminal":terminal, "projections":projections
    }))
}

fn main() -> Result<(), Box<dyn Error>> {
    const CAP: u64 = 4 * 1024 * 1024;
    let mut bytes = Vec::new();
    std::io::stdin().take(CAP + 1).read_to_end(&mut bytes)?;
    if bytes.len() as u64 > CAP {
        return Err("excessive packet".into());
    }
    let input: Packet = serde_json::from_slice(&bytes)?;
    if !(1..=2048).contains(&input.episodes.len()) {
        return Err("invalid episode count".into());
    }
    let response = serde_json::json!({
        "trace":run(&input,false,0)?,
        "home":run(&input,true,0)?,
        "ring":run(&input,false,1)?,
        "learned":run(&input,false,2)?,
        "ring_home":run(&input,true,1)?,
        "learned_home":run(&input,true,2)?
    });
    serde_json::to_writer(std::io::stdout(), &response)?;
    Ok(())
}
