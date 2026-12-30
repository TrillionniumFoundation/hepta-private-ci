//! Synthetic, no-authority Cell readout. Input is an already bounded local
//! observation. Never use numerical success as permission or a user identity.
#![forbid(unsafe_code)]
use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::json;
use std::io::{self, Read};
const Q: i64 = 1 << 24;
fn id(s: &str) -> StableId {
    StableId::new(s).unwrap_or_else(|_| unreachable!("fixed fixture id"))
}
fn tag(b: &[u8]) -> Digest32 {
    Digest32::of_bytes(b)
}
struct Flags;
impl SharedEncoderDriver for Flags {
    fn encode(
        &mut self,
        q: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        let f = &q.input_features_q24;
        if f.len() != 7 || f.iter().any(|&x| x != 0 && x != Q) {
            return Err(SharedEncoderDriverError::Rejected);
        }
        Ok(SharedEncoderOutputV1 {
            request_id: q.request_id.clone(),
            generation: q.generation,
            encoder_digest: q.encoder_digest,
            input_digest: q.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(f),
            feature_vector_q24: f.clone(),
        })
    }
}
fn run(g: u8, mask: u8, reference: &[u8]) -> Option<(bool, i64, i64)> {
    if !(1..=32).contains(&g) || mask > 127 || reference.len() != 32 {
        return None;
    }
    let generation = Generation::new(u64::from(g)).ok()?;
    let scope = CellScopeV1 {
        agent_id: id("synthetic-fixture"),
        cell_id: id("offline-draft-reader"),
        run_id: id("private-preview-v1"),
        principal_digest: tag(b"no principal capability; offline experiment only"),
    };
    let enc = tag(b"seven boolean predicates to 0 or 1 in Q24; order defined by av_life.py");
    // action and value: sum(x)-6.5. Uncertainty: 7-sum(x).
    let mut w = vec![Q; 14];
    w.extend([-Q; 7]);
    let b = vec![-13 * Q / 2, -13 * Q / 2, 7 * Q];
    let h = canonical_cell_head_digest_v1(&scope.cell_id, generation, enc, 7, 1, &w, &b, 0);
    let head = CellHeadV1::new(scope.cell_id.clone(), generation, enc, h, 7, 1, w, b, 0).ok()?;
    let mut owner = SharedEncoderOwnerV1::new(enc, generation, Flags).ok()?;
    let s = scope.digest();
    let op = tag(&[
        s.as_array().as_slice(),
        h.as_array().as_slice(),
        reference,
        &[g, mask],
    ]
    .concat());
    let f: Vec<i64> = (0..7)
        .map(|j| if mask & (1 << j) != 0 { Q } else { 0 })
        .collect();
    let req = SharedEncoderRequestV1 {
        request_id: StableId::new(format!("preview:{op}")).ok()?,
        generation,
        encoder_digest: enc,
        input_digest: canonical_shared_encoder_input_digest_v1(&f),
        input_features_q24: f,
    };
    let features = owner
        .encode_for_cells(&req, std::slice::from_ref(&scope.cell_id))
        .ok()?;
    let out = head.evaluate(&features).ok()?;
    if out.head_digest != h
        || out.action_logits_q24.len() != 1
        || out.value_q24 != out.action_logits_q24[0]
    {
        return None;
    }
    Some((
        !out.abstain && out.value_q24 > 0,
        out.value_q24,
        out.uncertainty_q24,
    ))
}
fn fixture() -> Option<serde_json::Value> {
    let args: Vec<_> = std::env::args().collect();
    if args.len() != 2 {
        return None;
    }
    if args[1] == "--exhaustive" {
        let mut total = 0;
        let mut passed = 0;
        for g in 1..=32 {
            for m in 0_u8..128 {
                let (ok, v, u) = run(g, m, &[42; 32])?;
                let count = i64::from(m.count_ones());
                if ok != (m == 127) || v != Q * count - 13 * Q / 2 || u != Q * (7 - count) {
                    return None;
                }
                total += 1;
                passed += u32::from(ok);
            }
        }
        return Some(json!({"vectors":total,"positive":passed,"negative":total-passed}));
    }
    if args[1] != "--numeric-synthetic-only" {
        return None;
    }
    let mut raw = Vec::new();
    io::stdin().lock().take(35).read_to_end(&mut raw).ok()?;
    if raw.len() != 34 {
        return None;
    }
    let (ok, _, _) = run(raw[0], raw[1], &raw[2..])?;
    Some(json!({"numeric_gate":ok}))
}
fn main() {
    match fixture() {
        Some(x) => println!("{x}"),
        None => std::process::exit(2),
    }
}
