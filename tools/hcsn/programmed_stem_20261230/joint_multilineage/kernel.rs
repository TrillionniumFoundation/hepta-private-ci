use crate::drive::Page;
use crate::{B, H, Input, Q, generation, hash, id, rank, tag};
use codex_hepta_neuron::*;

pub type State = PopulationSparseCheckpointV2;
pub type Cfg = PopulationSparseConfigV2;
#[derive(Clone, Debug, PartialEq, Eq, Default)]
pub struct Leaf {
    pub time: [i64; 16],
    pub act: [i64; 8],
    pub rate: [i64; 8],
    pub threshold: [i64; 8],
    pub trace: [i64; 8],
}
pub type State4 = [Leaf; 4];
#[derive(Clone, Copy, PartialEq, Eq)]
pub enum Scheme {
    Tree,
    Quota,
    NoRing,
    LocalScale,
}
pub fn config(page: &Page, board: bool) -> Cfg {
    let g = if board { 0 } else { Q / 2 };
    Cfg {
        model_digest: page.model,
        normalization_digest: tag("ten.balanced.Q24"),
        generation: generation(1),
        temporal_width: 64,
        activation_width: 32,
        global_top_k: 5,
        temporal_decay_q24: g,
        projection: (0..64)
            .map(|k| TemporalProjectionEdgeV2 {
                source_temporal: k,
                target_activation: k % 32,
                weight_q24: Q / 2,
            })
            .collect(),
        inhibition_gain_q24: g,
        inhibition: if board {
            vec![]
        } else {
            (0..32)
                .map(|k| InhibitoryEdge {
                    source: k,
                    target: (k + 8) % 32,
                    weight_q24: Q,
                })
                .collect()
        },
        populations: (0..4)
            .map(|j| ActivationPopulationV2 {
                start: 8 * j,
                len: 8,
                top_k: 2,
            })
            .collect(),
        activity_decay_q24: Q / 2,
        target_activity_q24: Q / 4,
        threshold_rate_q24: g / 16,
        threshold_min_q24: 0,
        threshold_max_q24: Q,
        eligibility_decay_q24: Q / 2,
    }
}
pub fn tick(c: &Cfg, old: Option<&State>, x: &Input, age: usize, duration: u64) -> State {
    let bytes = x.iter().flat_map(|i| i.to_le_bytes()).collect::<Vec<_>>();
    let event = PopulationSparseTickV2 {
        scope_digest: tag("tree"),
        objective_digest: tag("allocation"),
        ndu_digest: tag("projection"),
        body_digest: c.digest().unwrap(),
        input_digest: hash(&bytes),
        sequence: age as u64 + 1,
        monotonic_micros: (age as u64 + 1) * duration,
        temporal_drive_q24: x.to_vec(),
        prediction_q24: vec![0; 32],
    };
    let (next, r) = population_sparse_tick_v2(c, &event, old).unwrap();
    assert!(!r.authority.grants_any());
    assert_eq!(r.checkpoint_after, next.digest());
    next
}
fn plan(arity: usize) -> CellStateSplitPlanV1 {
    let width = 32 / arity;
    let ids = (0..arity).map(|k| id(&format!("leaf-{k}"))).collect();
    let scopes = (0..arity).map(|k| tag(&format!("target-{k}"))).collect();
    let t = (0..arity)
        .map(|k| (0..64).filter(|j| (j % 32) / width == k).collect())
        .collect();
    let a = (0..arity)
        .map(|k| (k * width..k * width + width).collect())
        .collect();
    CellStateSplitPlanV1::new(id("tree"), ids, scopes, generation(1), generation(2), t, a).unwrap()
}
pub fn snapshots(s: &State, arity: usize) -> State4 {
    assert!(arity == 2 || arity == 4);
    let parts = s.split_state_v1(&plan(arity)).unwrap();
    let n = 4 / arity;
    std::array::from_fn(|i| {
        let owner = &parts[i / n];
        assert!(owner.verify_digest());
        assert_eq!(owner.parent_checkpoint_digest, s.digest());
        let start = (i % n) * 8;
        let span = start..start + 8;
        Leaf {
            time: std::array::from_fn(|j| owner.temporal_q24[(j / 8) * 8 * n + start + j % 8]),
            act: owner.activation_q24[span.clone()].try_into().unwrap(),
            rate: owner.activity_q24[span.clone()].try_into().unwrap(),
            threshold: owner.threshold_q24[span.clone()].try_into().unwrap(),
            trace: owner.eligibility_q24[span].try_into().unwrap(),
        }
    })
}
pub fn diff(x: &State4, y: &State4) -> [usize; 5] {
    let mut out = [0; 5];
    for (a, b) in x.iter().zip(y) {
        for (z, (p, q)) in out.iter_mut().zip([
            (&a.time[..], &b.time[..]),
            (&a.act[..], &b.act[..]),
            (&a.rate[..], &b.rate[..]),
            (&a.threshold[..], &b.threshold[..]),
            (&a.trace[..], &b.trace[..]),
        ]) {
            *z += p.iter().zip(q).filter(|&(u, v)| u != v).count();
        }
    }
    out
}
pub fn winners(v: &State4) -> Vec<(usize, i64)> {
    let mut selected = vec![];
    for (i, b) in v.iter().enumerate() {
        for (j, &score) in b.act.iter().enumerate() {
            if score > 0 {
                selected.push((8 * i + j, score));
            }
        }
    }
    selected.sort_by_key(|&(idx, s)| (-s, idx));
    selected
}
fn mul(x: i64, y: i64) -> i64 {
    let z = x as i128 * y as i128;
    let q = z.abs() >> 24;
    let m = z.abs() & ((Q - 1) as i128);
    ((q + i128::from(m > Q as i128 / 2 || (m == Q as i128 / 2 && q % 2 != 0))) * z.signum()) as i64
}
#[derive(Debug, Default)]
pub struct Traffic {
    pub full_steps: usize,
    pub core_bits: usize,
    pub ring_bits: usize,
    pub scaled: usize,
    pub routed: usize,
}
struct Candidate {
    local: Leaf,
    projected: [i64; 8],
    shortlist: Vec<(i64, usize)>,
}
fn propose(c: &Cfg, prev: &Leaf, peer: [i64; 8], input: [i64; 16]) -> Candidate {
    let mut local = prev.clone();
    let mut projected = [0; 8];
    let mut shortlist = vec![];
    for k in 0..16 {
        local.time[k] = (mul(prev.time[k], c.temporal_decay_q24) + input[k]).clamp(-H, H);
    }
    for j in 0..8 {
        let p = (mul(local.time[j], Q / 2) + mul(local.time[j + 8], Q / 2)).clamp(-H, H);
        let score = p - mul(c.inhibition_gain_q24, peer[j]) - prev.threshold[j];
        projected[j] = p;
        if score > 0 {
            shortlist.push((score, j));
        }
    }
    shortlist.sort_by_key(|&(s, i)| (-s, i));
    shortlist.truncate(2);
    Candidate {
        local,
        projected,
        shortlist,
    }
}
fn update(c: &Cfg, x: &mut Candidate, n: usize) -> u32 {
    let v = &mut x.local;
    v.act = [0; 8];
    for &(s, i) in x.shortlist.iter().take(n) {
        v.act[i] = s.min(H);
    }
    for j in 0..8 {
        let active = if v.act[j] > 0 { Q } else { 0 };
        v.rate[j] = mul(v.rate[j], Q / 2) + mul(active, Q / 2);
        v.threshold[j] =
            (v.threshold[j] + mul(c.threshold_rate_q24, v.rate[j] - Q / 4)).clamp(0, Q);
        v.trace[j] = mul(Q / 2, v.trace[j]) + mul(x.projected[j], v.act[j]);
    }
    u32::try_from(v.trace.iter().map(|s| s.abs()).sum::<i64>()).unwrap()
}
fn ring(v: &Leaf, io: &mut Traffic) -> [i64; 8] {
    let mut packet = 0_u64;
    let mut count = 0;
    for (i, &x) in v.act.iter().enumerate() {
        if x > 0 {
            assert!(x <= H && count < 2);
            packet |= ((i as u64) | (((x - 1) as u64) << 3)) << (2 + 30 * count);
            count += 1;
        }
    }
    packet |= count;
    io.ring_bits += 2 + count as usize * 30;
    let mut a = [0; 8];
    for j in 0..(packet & 3) {
        let val = packet >> (2 + j * 30);
        a[(val & 7) as usize] = ((val >> 3) & ((1 << 27) - 1)) as i64 + 1;
    }
    assert_eq!(v.act, a);
    a
}
pub fn advance(
    c: &Cfg,
    blocks: &State4,
    raw: &Input,
    mode: Scheme,
    io: &mut Traffic,
    owners: usize,
) -> State4 {
    let mut draft: [Candidate; 4] = std::array::from_fn(|i| {
        let prev = (i + 3) % 4;
        let peer = if c.inhibition_gain_q24 != 0 && mode != Scheme::NoRing {
            if i * owners / 4 != prev * owners / 4 {
                ring(&blocks[prev], io)
            } else {
                blocks[prev].act
            }
        } else {
            [0; 8]
        };
        propose(
            c,
            &blocks[i],
            peer,
            std::array::from_fn(|j| raw[32 * (j / 8) + 8 * i + j % 8]),
        )
    });
    let mut votes = [[0; 2]; 4];
    for (i, d) in draft.iter().enumerate() {
        for (k, &(s, _)) in d.shortlist.iter().enumerate() {
            votes[i][k] = s;
        }
    }
    let take = if mode == Scheme::Quota {
        [2, 1, 1, 1]
    } else {
        rank::distribute(votes, owners)
    };
    let mut totals = [0i64; 4];
    for (i, leaf) in draft.iter_mut().enumerate() {
        let n = update(c, leaf, take[i]).to_le_bytes();
        totals[i] = u32::from_le_bytes(n) as i64;
    }
    let code = |v: i64| {
        assert!((0..1 << 33).contains(&v));
        let b = v.to_le_bytes();
        assert!(b[4] < 2);
        i64::from_le_bytes([b[0], b[1], b[2], b[3], b[4], 0, 0, 0])
    };
    let h0 = totals[0] + totals[1];
    let h1 = totals[2] + totals[3];
    let mut received = [h0 + h1; 4];
    if owners != 1 && mode != Scheme::LocalScale {
        let pair = [h0 + code(h1), h1 + code(h0)];
        received = std::array::from_fn(|i| {
            if owners == 4 {
                code(pair[i / 2])
            } else {
                pair[i / 2]
            }
        });
    }
    assert_eq!(received, [h0 + h1; 4]);
    let sum = received[0];
    if mode == Scheme::Tree {
        io.full_steps += 1;
        io.core_bits += match owners {
            1 => 0,
            2 => 2 * 79 + 2 * 33,
            4 => 4 * 54 + 2 * 79 + 4 * 2 + 4 * 32 + 2 * 33 + 4 * 33,
            _ => unreachable!(),
        };
        io.routed += take.iter().sum::<usize>();
        io.scaled += usize::from(sum > B);
    }
    std::array::from_fn(|i| {
        let denom = if mode == Scheme::LocalScale {
            totals[i]
        } else {
            received[i]
        };
        let mut v = draft[i].local.clone();
        if denom > B {
            for w in &mut v.trace {
                *w = (*w as i128 * B as i128 / denom as i128) as i64;
            }
        }
        v
    })
}
