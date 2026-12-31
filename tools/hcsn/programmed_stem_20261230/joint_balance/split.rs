//! Extension. No writes into upstream checkpoint internals.
use crate::bank::Q;
use crate::protocol::*;
use crate::reference::*;
use codex_hepta_types::Digest32;
use std::cmp::Reverse;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Method {
    Quota,
    Quota12,
    BoundaryOnly,
    NoScale,
    Coarse,
    Clipped,
    Boundary,
    Checked,
    Confirmed,
    Sparse,
}
use Method::*;
pub const ARMS: [Method; 10] = [
    Quota,
    Quota12,
    BoundaryOnly,
    NoScale,
    Coarse,
    Clipped,
    Boundary,
    Checked,
    Confirmed,
    Sparse,
];
#[derive(Clone, PartialEq, Eq, Debug)]
pub struct Run {
    pub blocks: [Block; 2],
    peer: [[i64; 8]; 2],
    pub seq: u64,
    pub epoch: u64,
    pub model: Digest32,
    pub job: u64,
}
#[derive(Clone, Debug)]
struct Entry {
    index: usize,
    score: i64,
    delta: i64,
}
struct Proposed {
    block: Block,
    entries: Vec<Entry>,
    base: i64,
    projected: [i64; 8],
}
pub fn mul(x: i64, y: i64) -> i64 {
    let product = x as i128 * y as i128;
    let (v, w) = (product.abs() >> 24, product.abs() & ((Q - 1) as i128));
    let nearest = v + i128::from(w > Q as i128 / 2 || (w == Q as i128 / 2 && v & 1 != 0));
    (nearest * product.signum()) as i64
}
fn l1(v: &[i64]) -> i64 {
    v.iter().map(|x| x.abs()).sum()
}
fn candidates(
    c: &Config,
    last: &Block,
    peer: &[i64; 8],
    drive: &[i64; 16],
    start: bool,
) -> Proposed {
    let mut block = last.clone();
    for i in 0..16 {
        let v = mul(c.temporal_decay_q24, last.time[i]) + drive[i];
        block.time[i] = v.clamp(-H, H);
    }
    block.fire = [0; 8];
    let mut projected = [0; 8];
    let mut entries = vec![];
    for i in 0..8 {
        if start {
            block.threshold[i] = 0_i64.clamp(c.threshold_min_q24, c.threshold_max_q24);
        }
        let p = (mul(Q / 2, block.time[i]) + mul(Q / 2, block.time[i + 8])).clamp(-H, H);
        projected[i] = p;
        let score = p - mul(c.inhibition_gain_q24, peer[i]) - block.threshold[i];
        let old = mul(c.eligibility_decay_q24, last.eligibility[i]);
        block.eligibility[i] = old;
        if score > 0 {
            let delta = (old + mul(p, score.min(H))).abs() - old.abs();
            entries.push(Entry {
                index: i,
                score,
                delta,
            });
        }
    }
    entries.sort_by_key(|e| (Reverse(e.score), e.index));
    entries.truncate(2);
    let base = l1(&block.eligibility);
    assert!(base <= B);
    Proposed {
        block,
        entries,
        base,
        projected,
    }
}
fn apply(c: &Config, p: &mut Proposed, n: usize) {
    let b = &mut p.block;
    for e in p.entries.iter().take(n) {
        b.fire[e.index] = e.score.min(H);
        b.eligibility[e.index] += mul(p.projected[e.index], b.fire[e.index]);
    }
    for i in 0..8 {
        let activity = if b.fire[i] != 0 { Q } else { 0 };
        b.activity[i] =
            mul(c.activity_decay_q24, b.activity[i]) + mul(Q - c.activity_decay_q24, activity);
        let threshold =
            b.threshold[i] + mul(c.threshold_rate_q24, b.activity[i] - c.target_activity_q24);
        b.threshold[i] = threshold.clamp(c.threshold_min_q24, c.threshold_max_q24);
    }
}
fn normalize(b: &mut Block, n: i64) {
    if n > B {
        for x in &mut b.eligibility {
            *x = (*x as i128 * B as i128 / n as i128) as i64;
        }
    }
}
fn boundary(p: &Proposed, method: Method) -> i64 {
    let value = p.entries.get(1).map_or(0, |e| e.score);
    if method == Coarse {
        (value + 4095) >> 12
    } else if method == Clipped {
        value.min(H)
    } else {
        value
    }
}
fn rank_format(c: &Config, method: Method) -> (usize, i64) {
    let nonnegative = c.threshold_min_q24 >= 0 || method == Clipped;
    let bound = if nonnegative { H } else { 2 * H };
    let size = if nonnegative { 28 } else { 29 };
    if method == Coarse {
        (size - 12, bound >> 12)
    } else {
        (size, bound)
    }
}
fn first_round(c: &Config, p: &Proposed, method: Method, mode: Fault, lane: usize) -> Bits {
    let mut wire = Bits::default();
    if method == Sparse {
        wire.put(p.entries.len() as i64, 2);
        wire.put(p.base, 27);
        for item in &p.entries {
            wire.put(item.index as i64, 3);
            wire.put(item.score - 1, 28);
            wire.put(item.delta + B, 31);
        }
    } else {
        let mut x = boundary(p, method);
        let (width, upper) = rank_format(c, method);
        if lane == 0 {
            if mode == Fault::Range {
                x = upper + 1;
            }
            wire.put(x, width);
        } else {
            if mode == Fault::CommonError {
                x = 0;
            }
            // To an earlier lane, a missing second and a one-unit second are indistinguishable.
            wire.put(x.max(1) - 1, width - 1);
        }
    }
    wire
}
fn sparse_result(p: &Proposed, mut wire: Bits, lane: usize, k: usize) -> R<(usize, i64, [i64; 8])> {
    let count = wire.get(2)? as usize;
    let mut remote = wire.get(27)?;
    check(count <= 2 && remote <= B, "count")?;
    let mut all = vec![];
    let mut used = [false; 8];
    for _ in 0..count {
        let idx = wire.get(3)? as usize;
        let score = wire.get(28)? + 1;
        let delta = wire.get(31)? - B;
        check(!used[idx] && delta <= 64 * Q, "entry")?;
        used[idx] = true;
        all.push((Reverse(score), 8 * (1 - lane) + idx, delta));
    }
    wire.end()?;
    for e in &p.entries {
        all.push((Reverse(e.score), 8 * lane + e.index, e.delta));
    }
    all.sort();
    let mut peer = [0; 8];
    let mut n = 0;
    for (Reverse(x), i, delta) in all.into_iter().take(k) {
        if i / 8 == lane {
            n += 1;
        } else {
            remote += delta;
            peer[i % 8] = x.min(H);
        }
    }
    check((0..=132 * Q).contains(&remote), "mass")?;
    Ok((n, remote, peer))
}
fn second_round(
    b: &Block,
    cross: bool,
    norm: bool,
    check_bit: Option<bool>,
    bad: bool,
    shared_error: bool,
) -> Bits {
    let mut w = Bits::default();
    if let Some(bit) = check_bit {
        w.put(i64::from(bit), 1);
    }
    if norm {
        w.put(
            if bad {
                0
            } else if shared_error {
                l1(&b.eligibility) + Q
            } else {
                l1(&b.eligibility)
            },
            32,
        );
    }
    if cross {
        w.put(b.fire.iter().filter(|&&v| v > 0).count() as i64, 2);
        for (i, &x) in b.fire.iter().enumerate() {
            if x > 0 {
                w.put(i as i64, 3);
                w.put(x - 1, 27);
            }
        }
    }
    w
}
fn read_second(
    mut w: Bits,
    cross: bool,
    norm: bool,
    check_bit: Option<bool>,
) -> R<(i64, [i64; 8])> {
    if let Some(bit) = check_bit {
        check(w.get(1)? == i64::from(bit), "rank disagreement")?;
    }
    let mut peer = [0; 8];
    let total = if norm { w.get(32)? } else { 0 };
    check(total <= 132 * Q, "mass")?;
    if cross {
        let n = w.get(2)?;
        check(n <= 2, "count")?;
        for _ in 0..n {
            let i = w.get(3)? as usize;
            check(peer[i] == 0, "duplicate index")?;
            peer[i] = w.get(27)? + 1;
        }
    }
    w.end()?;
    Ok((total, peer))
}
impl Run {
    pub fn start(c: &Config, blocks: [Block; 2], seq: u64, job: u64) -> R<Self> {
        let mut expected = config(!c.inhibition.is_empty());
        expected.threshold_min_q24 = c.threshold_min_q24;
        expected.threshold_max_q24 = c.threshold_max_q24;
        expected.global_top_k = c.global_top_k;
        expected.temporal_decay_q24 = c.temporal_decay_q24;
        expected.threshold_rate_q24 = c.threshold_rate_q24;
        check(c == &expected && [2, 3].contains(&c.global_top_k), "layout")?;
        let model = c.digest().map_err(|_| "config")?;
        let peer = [blocks[1].fire, blocks[0].fire];
        Ok(Self {
            blocks,
            peer,
            model,
            seq,
            epoch: 2,
            job,
        })
    }
    pub fn key(&self) -> Key {
        Key {
            model: self.model,
            job: self.job,
            epoch: self.epoch,
            seq: self.seq + 1,
            request: self.seq + 1000,
            expires: (self.seq + 1) * 100 + 50,
        }
    }
    pub fn step(
        &mut self,
        c: &Config,
        input: &Input,
        key: Key,
        clock: u64,
        m: Method,
        f: Fault,
    ) -> R<Bus> {
        check(self.key() == key, "stale key")?;
        check(clock >= key.seq * 100 && clock <= key.expires, "window")?;
        check(c.digest().map_err(|_| "config")? == self.model, "config")?;
        check(input.iter().all(|v| (-H..=H).contains(v)), "input")?;
        check(c.global_top_k == 3 || m == Sparse, "budget")?;
        let cross = !c.inhibition.is_empty() && m != BoundaryOnly;
        let mut bus = Bus::default();
        let mut proposal: [Proposed; 2] = std::array::from_fn(|i| {
            let old = if cross { self.peer[i] } else { [0; 8] };
            candidates(c, &self.blocks[i], &old, &cut(input, i), self.seq == 0)
        });
        let mut take = if m == Quota12 { [1, 2] } else { [2, 1] };
        let mut incoming = [[0; 8]; 2];
        let mut remote = [0; 2];
        if m != Quota && m != Quota12 {
            let msgs = std::array::from_fn(|i| first_round(c, &proposal[i], m, f, i));
            let data = bus.exchange(key, clock, if m == Sparse { 3 } else { 1 }, msgs, f)?;
            for i in 0..2 {
                let mut other = data[1 - i].clone();
                if m == Sparse {
                    (take[i], remote[i], incoming[i]) =
                        sparse_result(&proposal[i], other, i, c.global_top_k)?;
                } else {
                    let own = boundary(&proposal[i], m).max(i as i64);
                    let (width, upper) = rank_format(c, m);
                    let peer = if i == 0 {
                        other.get(width - 1)? + 1
                    } else {
                        other.get(width)?
                    };
                    check(peer <= upper, "boundary")?;
                    other.end()?;
                    take[i] = if peer > own || (peer == own && i == 1) {
                        1
                    } else {
                        2
                    };
                }
            }
        }
        for i in 0..2 {
            apply(c, &mut proposal[i], take[i]);
        }
        let norm = m != NoScale;
        if m != Sparse && (cross || norm) {
            let decision = |i: usize| (m == Checked || m == Confirmed).then_some(take[i] == 2 - i);
            let msgs = std::array::from_fn(|i| {
                second_round(
                    &proposal[i].block,
                    cross,
                    norm,
                    decision(i),
                    f == Fault::WrongMass && i == 1,
                    f == Fault::SameOffset,
                )
            });
            let data = bus.exchange(key, clock, 2, msgs, f)?;
            for i in 0..2 {
                (remote[i], incoming[i]) =
                    read_second(data[1 - i].clone(), cross, norm, decision(i))?;
            }
        }
        let totals: [i64; 2] =
            std::array::from_fn(|i| l1(&proposal[i].block.eligibility) + remote[i]);
        if m == Confirmed {
            let msgs = std::array::from_fn(|i| {
                let mut message = Bits::default();
                message.put(totals[i], 33);
                message
            });
            let data = bus.exchange(key, clock, 4, msgs, f)?;
            for i in 0..2 {
                let mut peer = data[1 - i].clone();
                check(peer.get(33)? == totals[i], "mass disagreement")?;
                peer.end()?;
            }
        }
        for i in 0..2 {
            normalize(&mut proposal[i].block, totals[i]);
        }
        // A single local publish point. No durable distributed transaction is implied.
        self.blocks = proposal.map(|v| v.block);
        self.peer = incoming;
        self.seq = key.seq;
        Ok(bus)
    }
}
