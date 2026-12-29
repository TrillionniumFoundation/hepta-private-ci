//! Offline Q24 decision equivalence test. No registration, action, value learning or dispatch.
#[path = "../../hepta-intelligence/src/cell_circuit_route.rs"]
#[allow(dead_code)]
mod route;

use codex_hepta_neuron::*;
use codex_hepta_types::{Digest32, Generation, StableId};
use serde_json::{Value, json};
use std::path::Path;

const Q: i64 = 1 << 24;
const M: i64 = (Q + 24) / 25;
const NONE: usize = 4;
const PINS: &str = include_str!("INPUTS.json");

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
fn q24_pick(a: &[i64; 4], mask: u8) -> usize {
    // Independent oracle, called only after the native decision.
    for i in 0..4 {
        if mask & (1 << i) == 0 {
            continue;
        }
        let competitor = (0..4)
            .filter(|j| i != *j && mask & (1 << j) != 0)
            .map(|j| a[j])
            .max()
            .unwrap_or(0)
            .max(0);
        if a[i] - competitor >= M {
            return i;
        }
    }
    NONE
}

#[derive(Debug, PartialEq)]
enum Refusal {
    Identity,
    Domain,
    Input,
    Native,
    Range,
}
type Check<T> = Result<T, Refusal>;
struct Fixture {
    keys: Vec<f32>,
    head: Vec<f32>,
    d: usize,
    pin: Digest32,
}
impl Fixture {
    fn open(data: &[u8], size: &str) -> Check<Self> {
        let pins: Value = serde_json::from_str(PINS).unwrap();
        let d = pins[size]["width"].as_u64().ok_or(Refusal::Identity)? as usize;
        let pin = Digest32::of_bytes(data);
        if data.len() != 16 * (2 * d + 1)
            || pins[size]["sha256"].as_str() != Some(pin.to_string().as_str())
        {
            return Err(Refusal::Identity);
        }
        let mut keys = data
            .chunks_exact(4)
            .map(|x| f32::from_le_bytes(x.try_into().unwrap()))
            .collect::<Vec<_>>();
        if keys.iter().any(|x| !x.is_finite() || x.abs() > 8.) {
            return Err(Refusal::Input);
        }
        let head = keys.split_off(4 * d);
        Ok(Self { keys, head, d, pin })
    }
    fn frozen(&self) -> Check<Guard> {
        let mut w = Vec::new();
        let mut b = [0; 4];
        for (i, row) in self.head.chunks_exact(self.d + 1).enumerate() {
            w.extend(row[..self.d].iter().copied().map(quant));
            b[i] = quant(row[self.d]);
        }
        Guard::new(self.pin, self.d, w, b)
    }
    fn key(&self, frame: usize) -> Check<Vec<i64>> {
        if frame >= 4 {
            return Err(Refusal::Input);
        }
        Ok(self.keys[frame * self.d..(frame + 1) * self.d]
            .iter()
            .copied()
            .map(quant)
            .collect())
    }
    fn fp32(&self, frame: usize) -> [f32; 4] {
        let key = &self.keys[frame * self.d..(frame + 1) * self.d];
        std::array::from_fn(|i| {
            let row = &self.head[i * (self.d + 1)..(i + 1) * (self.d + 1)];
            let mut y = 0_f32;
            for j in 0..self.d {
                y += row[j] * key[j];
            }
            y + row[self.d]
        })
    }
}
fn fp32_pick(values: &[f32; 4], mask: u8) -> usize {
    let mut order = (0..4)
        .filter(|i| mask & (1 << i) != 0)
        .collect::<Vec<usize>>();
    order.sort_by(|a, b| values[*b].total_cmp(&values[*a]));
    if order.is_empty() {
        return NONE;
    }
    let other = order.get(1).map(|i| values[*i]).unwrap_or(0.).max(0.);
    if values[order[0]] - other >= 0.04_f32 {
        order[0]
    } else {
        NONE
    }
}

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

struct Guard {
    preflight: CellHeadV1,
    policy: route::CellCircuitRoutePolicyV1,
    pin: Digest32,
    expanded: Digest32,
    roster: Vec<StableId>,
}
#[derive(Debug)]
struct Observation {
    raw: [i64; 4],
    routed: [i64; 4],
    v: i64,
    u: i64,
    selected: usize,
}
impl Guard {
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
        })
    }
}

fn reference(r: [i128; 4], mask: u8) -> ([i64; 4], [i64; 4], usize) {
    let q = Q as i128;
    let raw = r.map(|z| (z / q) as i64);
    let routed = std::array::from_fn(|i| {
        ((r[i] - if mask & (1 << i) == 0 { 4 * q * q } else { 0 }) / q) as i64
    });
    let target = q24_pick(&raw, mask);
    (raw, routed, target)
}
fn synthetic() -> Value {
    let mut native = 0usize;
    let mut crossed = 0usize;
    let levels = [
        -4 * Q,
        -M,
        -1,
        0,
        1,
        M - 1,
        M,
        M + 1,
        Q - 1,
        Q,
        Q + 1,
        4 * Q - 1,
        4 * Q,
    ];
    let mut grid = 0usize;
    for a in levels {
        for b in levels {
            for c in levels {
                for d in levels {
                    let raw = [a, b, c, d];
                    let r =
                        raw.map(|n| n as i128 * Q as i128 + n.signum() as i128 * (Q - 1) as i128);
                    for mask in 0..16u8 {
                        let (actual, mut routed, expected) = reference(r, mask);
                        assert_eq!(actual, raw);
                        let v = (0..4)
                            .filter(|i| mask & (1 << i) != 0)
                            .map(|i| raw[i])
                            .max()
                            .unwrap_or(0)
                            .clamp(0, Q);
                        let i = (0..4)
                            .max_by_key(|i| (routed[*i], std::cmp::Reverse(*i)))
                            .unwrap();
                        routed.sort();
                        let selected = if Q - v <= Q - M && routed[3] - routed[2] >= M {
                            i
                        } else {
                            NONE
                        };
                        assert_eq!(selected, expected);
                        grid += 1;
                    }
                }
            }
        }
    }
    // Actual native heads, with a one-unit feature to expose signed Q48 low bits.
    for a in levels {
        for b in levels {
            let bias = [a, b, 0, -M];
            let rem = [a.signum() * (Q - 1), b.signum() * (Q - 1), -1, -Q / 2];
            let guard = Guard::new(hash("synthetic"), 1, rem.to_vec(), bias).unwrap();
            let r = std::array::from_fn(|i| bias[i] as i128 * Q as i128 + rem[i] as i128);
            for mask in 0..16u8 {
                let result = guard.apply(&[1], mask).unwrap();
                let (raw, routed, pick) = reference(r, mask);
                assert_eq!(
                    (result.raw, result.routed, result.selected),
                    (raw, routed, pick)
                );
                for i in 0..4 {
                    if mask & (1 << i) == 0 {
                        let extra = routed[i] - (raw[i] - 4 * Q);
                        assert!((0..=1).contains(&extra));
                        crossed += usize::from(extra == 1);
                        assert!(routed[i] <= 0);
                    }
                }
                native += 1;
            }
        }
    }
    assert!(crossed > 0);
    let mut denied = 0;
    for n in [4 * Q + 1, -4 * Q - 1, 8 * Q, -8 * Q] {
        let guard = Guard::new(hash("domain"), 1, vec![0; 4], [M, 0, 0, n]).unwrap();
        for mask in 0..16 {
            assert_eq!(guard.apply(&[0], mask).unwrap_err(), Refusal::Domain);
            denied += 1;
        }
    }
    let guard = Guard::new(hash("range"), 1, vec![8 * Q, 0, 0, 0], [0; 4]).unwrap();
    assert_eq!(guard.apply(&[2 * Q], 1).unwrap_err(), Refusal::Range);
    assert_eq!(guard.apply(&[8 * Q + 1], 1).unwrap_err(), Refusal::Input);
    assert_eq!(guard.apply(&[Q], 16).unwrap_err(), Refusal::Input);
    assert_eq!(guard.apply(&[], 1).unwrap_err(), Refusal::Input);
    let fp = f32::from_bits(0.04_f32.to_bits() - 1);
    assert_eq!(quant(fp), M);
    let boundary = Guard::new(hash("below-fp32"), 1, vec![0; 4], [quant(fp), 0, 0, 0]).unwrap();
    let q = boundary.apply(&[0], 15).unwrap();
    assert_eq!(q.selected, 0);
    assert_eq!(fp32_pick(&[fp, 0., 0., 0.], 15), NONE);
    json!({"level_set":levels,"arithmetic_cases":grid,"native_cases":native,"positive_one_lsb_corrections":crossed,
  "all_mask_domain_refusals":denied,"invalid_input_or_range":4,
  "boundary":{"fp32_bits":fp.to_bits(),"fp32":fp,"fp32_selected":4,"q24":q.raw[0],"q24_selected":0}})
}

fn main() {
    let dir = std::env::args_os().nth(1).unwrap();
    let mut cases = Vec::new();
    let mut floats = Vec::new();
    let mut diffs = 0usize;
    let mut identities = 0usize;
    for name in ["0.1B", "0.5B", "1B"] {
        let data = std::fs::read(Path::new(&dir).join(format!("{name}.f32"))).unwrap();
        let fixture = Fixture::open(&data, name).unwrap();
        let guard = fixture.frozen().unwrap();
        for j in [0, fixture.d * 16, data.len() - 1] {
            let mut bad = data.clone();
            bad[j] ^= 1;
            assert!(matches!(Fixture::open(&bad, name), Err(Refusal::Identity)));
            identities += 1;
        }
        assert!(matches!(
            Fixture::open(&data[..data.len() - 1], name),
            Err(Refusal::Identity)
        ));
        assert!(matches!(
            Fixture::open(&data, "other"),
            Err(Refusal::Identity)
        ));
        identities += 2;
        for frame in 0..4usize {
            let key = fixture.key(frame).unwrap();
            let fp = fixture.fp32(frame);
            let mut picks = vec![];
            for mask in 0u8..16 {
                let obs = guard.apply(&key, mask).unwrap();
                let d = fixture.d;
                let r = std::array::from_fn(|i| {
                    let row = &fixture.head[(d + 1) * i..(d + 1) * (i + 1)];
                    let base = Q as i128 * quant(row[d]) as i128;
                    base + row[..d]
                        .iter()
                        .zip(&key)
                        .map(|(w, x)| quant(*w) as i128 * (*x as i128))
                        .sum::<i128>()
                });
                let (raw, routed, want) = reference(r, mask);
                assert_eq!((obs.raw, obs.routed, obs.selected), (raw, routed, want));
                let picked = fp32_pick(&fp, mask);
                picks.push(picked);
                diffs += usize::from(picked != obs.selected);
                cases.push(
                    json!({"size":name,"frame":frame,"mask":mask,"raw_q24":obs.raw,
       "routed_q24":obs.routed,"v_q24":obs.v,"u_q24":obs.u,"selected":obs.selected}),
                );
            }
            floats.push(json!({"size":name,"frame":frame,"scores":fp,"selected":picks}));
        }
    }
    let negative = synthetic();
    println!(
        "{}",
        json!({"rows":cases,"fp32":floats,"changed":diffs,"synthetic":negative,"identity_refused":identities})
    );
}
