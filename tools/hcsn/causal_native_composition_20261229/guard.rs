//! Offline Q24 decision equivalence test. No registration, action, value learning or dispatch.
#[path = "../codex-rs/hepta-intelligence/src/cell_circuit_route.rs"]
#[allow(dead_code)]
mod route;

use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};

const Q: i64 = 1 << 24;
const M: i64 = (Q + 24) / 25;
const NONE: usize = 4;

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn hash(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn epoch() -> Generation {
    Generation::new(1).unwrap()
}
fn quant(x: f32) -> i64 {
    ((x as f64) * (Q as f64)).round_ties_even() as i64
}
#[derive(Debug, PartialEq)]
pub enum Refusal {
    Domain,
    Input,
    Native,
    Range,
}
type Check<T> = Result<T, Refusal>;
struct Echo;
impl SharedEncoderDriver for Echo {
    fn encode(
        &mut self,
        r: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: r.request_id.clone(),
            generation: r.generation,
            encoder_digest: r.encoder_digest,
            input_digest: r.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&r.input_features_q24),
            feature_vector_q24: r.input_features_q24.clone(),
        })
    }
}
fn batch(pin: Digest32, values: Vec<i64>, ids: &[StableId]) -> Check<SharedFeatureBatchV1> {
    let req = SharedEncoderRequestV1 {
        request_id: id("fixture"),
        generation: epoch(),
        encoder_digest: pin,
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_features_q24: values,
    };
    SharedEncoderOwnerV1::new(pin, epoch(), Echo)
        .map_err(|_| Refusal::Native)?
        .encode_for_cells(&req, ids)
        .map_err(|_| Refusal::Native)
}
fn head(
    pin: Digest32,
    name: &str,
    d: usize,
    w: Vec<i64>,
    b: [i64; 6],
    threshold: i64,
) -> Check<CellHeadV1> {
    let cell = id(name);
    let digest = canonical_cell_head_digest_v1(&cell, epoch(), pin, d, 4, &w, &b, threshold);
    CellHeadV1::new(cell, epoch(), pin, digest, d, 4, w, b.to_vec(), threshold)
        .map_err(|_| Refusal::Native)
}

pub struct Guard {
    preflight: CellHeadV1,
    policy: route::CellCircuitRoutePolicyV1,
    pin: Digest32,
    expanded: Digest32,
    roster: Vec<StableId>,
}
#[derive(Debug)]
pub struct Observation {
    pub raw: [i64; 4],
    pub routed: [i64; 4],
    pub v: i64,
    pub u: i64,
    pub selected: usize,
    pub stamp: Digest32,
}
impl Guard {
    pub fn from_dense(model: Digest32, d: usize, heads: &[f32]) -> Check<Self> {
        if heads.len() != 28 * (d + 1) {
            return Err(Refusal::Input);
        }
        let mut weights = Vec::new();
        let mut bias = [0; 4];
        for (i, row) in heads[20 * (d + 1)..24 * (d + 1)]
            .chunks_exact(d + 1)
            .enumerate()
        {
            weights.extend(row[..d].iter().copied().map(quant));
            bias[i] = quant(row[d]);
        }
        Self::new(model, d, weights, bias)
    }
    pub fn observe(&self, x: &[f32], mask: u8) -> Check<Observation> {
        if x.iter().any(|v| !v.is_finite()) {
            return Err(Refusal::Input);
        }
        self.apply(&x.iter().copied().map(quant).collect::<Vec<_>>(), mask)
    }
    fn new(pin: Digest32, d: usize, mut weights: Vec<i64>, bias: [i64; 4]) -> Check<Self> {
        if d == 0 || d > 4091 || weights.len() != 4 * d {
            return Err(Refusal::Input);
        }
        let mut b = [0; 6];
        b[..4].copy_from_slice(&bias);
        b[5] = Q;
        let e = d + 5;
        let mut ext = vec![0; 6 * e];
        for i in 0..4 {
            ext[i * e..i * e + d].copy_from_slice(&weights[i * d..(i + 1) * d]);
            ext[i * e + d + i] = -4 * Q;
        }
        ext[5 * e - 1] = Q;
        ext[6 * e - 1] = -Q;
        weights.resize(6 * d, 0);
        let preflight = head(pin, "router", d, weights, b, 0)?;
        let expanded = hash(&format!(
            "guard.q24.v1/{pin}/{}/q={Q}/m={M}/penalty=4",
            preflight.head_digest()
        ));
        let router = head(expanded, "router", e, ext, b, Q - M)?;
        let mut roster = vec![id("router")];
        let mut children = Vec::new();
        for i in 0..4 {
            let name = format!("inert-{i}");
            roster.push(id(&name));
            children.push(route::CellCircuitBranchV1 {
                edge_id: id(&format!("choice-{i}")),
                head: head(expanded, &name, e, vec![0; 6 * e], [0, 0, 0, 0, 0, Q], 0)?,
            });
        }
        let policy = route::CellCircuitRoutePolicyV1::new(
            router,
            children,
            id("abstain"),
            expanded,
            hash("numerical-choice-only"),
            M,
        )
        .map_err(|_| Refusal::Native)?;
        Ok(Self {
            preflight,
            policy,
            pin,
            expanded,
            roster,
        })
    }
    fn apply(&self, x: &[i64], mask: u8) -> Check<Observation> {
        if mask >= 16
            || x.len() != self.preflight.input_width()
            || x.iter().any(|z| !(-8 * Q..=8 * Q).contains(z))
        {
            return Err(Refusal::Input);
        }
        let original = batch(self.pin, x.to_vec(), &self.roster[..1])?;
        let out = self
            .preflight
            .evaluate(&original)
            .map_err(|_| Refusal::Range)?;
        if !out.abstain {
            return Err(Refusal::Native);
        }
        let raw: [i64; 4] = out.action_logits_q24.as_ref().try_into().unwrap();
        if raw.iter().any(|z| !(-4 * Q..=4 * Q).contains(z)) {
            return Err(Refusal::Domain);
        }
        let v = (0..4)
            .filter(|i| mask & (1 << i) != 0)
            .map(|i| raw[i])
            .max()
            .unwrap_or(0)
            .clamp(0, Q);
        let mut augmented = x.to_vec();
        for i in 0..4 {
            augmented.push(if mask & (1 << i) == 0 { Q } else { 0 });
        }
        augmented.push(v);
        let ready = batch(self.expanded, augmented, &self.roster)?;
        let decision = self
            .policy
            .evaluate_route(&ready)
            .map_err(|_| Refusal::Native)?;
        let selected = match decision.selected_edge().as_str() {
            "choice-0" => 0,
            "choice-1" => 1,
            "choice-2" => 2,
            "choice-3" => 3,
            "abstain" => NONE,
            _ => return Err(Refusal::Native),
        };
        let result = decision.router_output();
        let routed: [i64; 4] = result.action_logits_q24.as_ref().try_into().unwrap();
        if result.value_q24 != v
            || result.uncertainty_q24 != Q - v
            || result.abstain != (v < M)
            || (selected != NONE && mask & (1 << selected) == 0)
        {
            return Err(Refusal::Native);
        }
        for i in 0..4 {
            if (mask & (1 << i) == 0 && routed[i] > 0)
                || (mask & (1 << i) != 0 && routed[i] != raw[i])
            {
                return Err(Refusal::Native);
            }
        }
        Ok(Observation {
            raw,
            routed,
            v,
            u: result.uncertainty_q24,
            selected,
            stamp: decision.decision_digest(),
        })
    }
}
