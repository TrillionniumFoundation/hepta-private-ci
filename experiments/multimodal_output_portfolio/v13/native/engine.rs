//! Safe Rust interface for the fixed four-head V12 controller.
//! The offline pack is generated from version-pinned, trusted model data.
#[path = "encoder.rs"]
mod encoder;
use std::io::{self, ErrorKind::InvalidData, Result};

pub const D: usize = 208;
pub const N: usize = 64;
const HEAD: [usize; 5] = [0, 32, 64, 100, D];
const EXITS: usize = 81;
const STATES: usize = 459;
const QUEUES: usize = 285;
const SCALE: i64 = 1 << 52;
const GATE: i64 = 4_503_458_654_114_727;
pub type Step = fn([i64; 6]) -> i64;

fn check(ok: bool) -> Result<()> {
    if ok {
        Ok(())
    } else {
        Err(io::Error::new(InvalidData, "invalid V12 data or action"))
    }
}

pub struct Reader<'a>(pub &'a [u8]);
impl Reader<'_> {
    pub fn bytes<const L: usize>(&mut self) -> Result<[u8; L]> {
        check(self.0.len() >= L)?;
        let (v, remain) = self.0.split_at(L);
        self.0 = remain;
        Ok(v.try_into().unwrap())
    }
    fn byte(&mut self) -> Result<usize> {
        Ok(self.bytes::<1>()?[0] as usize)
    }
    fn index(&mut self) -> Result<usize> {
        Ok(u16::from_le_bytes(self.bytes()?) as usize)
    }
    fn real(&mut self) -> Result<f64> {
        let x = f64::from_le_bytes(self.bytes()?);
        check(x.is_finite())?;
        Ok(x)
    }
    fn array<const M: usize>(&mut self) -> Result<[f64; M]> {
        let mut a = [0.; M];
        for v in &mut a {
            *v = self.real()?;
        }
        Ok(a)
    }
    fn matrix<const A: usize, const B: usize>(&mut self) -> Result<[[f64; A]; B]> {
        let mut a = [[0.; A]; B];
        for row in &mut a {
            *row = self.array()?;
        }
        Ok(a)
    }
    fn rows<const A: usize>(&mut self, n: usize) -> Result<Vec<[f64; A]>> {
        (0..n).map(|_| self.array()).collect()
    }
    fn word(&mut self) -> Result<u64> {
        let w = u64::from_le_bytes(self.bytes()?);
        check(w < 1 << 45)?;
        Ok(w)
    }
}

struct Edge {
    yes: usize,
    no: usize,
    prob: f64,
    act: u8,
}
struct Node {
    exit: usize,
    start: usize,
    end: usize,
}
struct Queue {
    word: u64,
    exits: [usize; 5],
    weights: [f64; 5],
}

#[derive(Clone, Copy, PartialEq)]
pub enum Mode {
    Queue,          // best ordered retry at the MAP point mass
    Retry,          // best ordered retry at the full posterior
    CertifiedRetry, // same affine test relative to optimal ordered retry
    Static,         // V12 one-hot feedback, unchecked approximation
    Exact,          // full Bellman, strict improvement tie rule
    Legacy,         // V12 confidence gate with HIA step
    Certified,      // extra affine certificate, same HIA step
}

pub struct Controller {
    encoder: encoder::Encoder,
    packets: Vec<[u8; D]>,
    costs: Vec<[f64; EXITS]>,
    slack: Vec<[f64; N]>,
    retry_slack: Vec<[f64; N]>,
    words: [u64; N],
    frozen: [u64; N],
    nodes: Vec<Node>,
    edges: Vec<Edge>,
    queues: Vec<Queue>,
}

pub struct Selection {
    pub code: usize,
    pub word: u64,
    pub solved: bool,
    first: u8,
    mass: i64,
    ready: i64,
}

pub struct Response {
    pub selected: Selection,
    pub media: [f64; D],
    pub success: [u8; 4],
    pub expired: [u8; 4],
    pub actions: [u8; 4], // 255 = absent, 0 = STOP, 1..4 = attempted head
}

fn read_action(a: i64) -> Result<u8> {
    check((0..=4).contains(&a))?;
    Ok(a as u8)
}

pub fn rust_step([word, pos, left, mask, mass, ready]: [i64; 6]) -> i64 {
    if !(0..(1 << 45)).contains(&word)
        || !(0..15).contains(&pos)
        || !(1..=4).contains(&left)
        || !(0..=15).contains(&mask)
        || !(0..=SCALE).contains(&mass)
        || !(0..=1).contains(&ready)
        || (pos + 1).ilog2() as i64 != 4 - left
    {
        return -1;
    }
    if mass < GATE && ready == 0 {
        return if pos == 0 { 5 } else { -1 };
    }
    let a = (word >> (3 * pos)) & 7;
    if a == 0 || mask & (1 << (a - 1)) != 0 {
        a
    } else {
        -1
    }
}

impl Controller {
    pub fn load(pack: &[u8]) -> Result<Self> {
        let mut r = Reader(pack);
        check(&r.bytes::<8>()? == b"HEPTA13\0")?;
        check(i64::from_le_bytes(r.bytes()?) == GATE)?;
        let encoder = encoder::Encoder::load(&mut r)?;
        let packets: Vec<[u8; D]> = (0..3 * N).map(|_| r.bytes()).collect::<Result<_>>()?;
        check(packets.iter().flatten().all(|&x| x < 4))?;
        let costs = r.rows(N * N)?;
        check(costs.iter().flatten().all(|v| (0.135..=1.).contains(v)))?;
        let slack = r.rows(N)?;
        let retry_slack = r.rows(N)?;
        let mut words = [0; N];
        let mut frozen = [0; N];
        for w in words.iter_mut().chain(frozen.iter_mut()) {
            *w = r.word()?;
        }
        let (mut nodes, mut edges) = (Vec::with_capacity(STATES), Vec::with_capacity(612));
        for i in 0..STATES {
            let (exit, n) = (r.byte()?, r.byte()?);
            check(exit < EXITS && n <= 4)?;
            let start = edges.len();
            for _ in 0..n {
                let (act, yes, no, prob) = (r.byte()?, r.index()?, r.index()?, r.real()?);
                check((1..=4).contains(&act) && yes < i && no < i && (0.0..=1.).contains(&prob))?;
                edges.push(Edge {
                    yes,
                    no,
                    prob,
                    act: act as u8,
                });
            }
            nodes.push(Node {
                exit,
                start,
                end: edges.len(),
            });
        }
        check(edges.len() == 612 && nodes[STATES - 1].exit == 0)?;
        let mut queues = Vec::with_capacity(QUEUES);
        for _ in 0..QUEUES {
            let word = r.word()?;
            let exits = r.bytes::<5>()?.map(usize::from);
            let weights = r.array()?;
            check(
                exits.iter().all(|&x| x < EXITS)
                    && weights.iter().all(|&x| x >= 0.)
                    && (weights.iter().sum::<f64>() - 1.).abs() < 1e-12,
            )?;
            queues.push(Queue {
                word,
                exits,
                weights,
            });
        }
        check(r.0.is_empty())?;
        Ok(Self {
            encoder,
            packets,
            costs,
            slack,
            retry_slack,
            words,
            frozen,
            nodes,
            edges,
            queues,
        })
    }

    pub fn posterior(&self, input: &[f32; D]) -> Result<[f64; N]> {
        check(input.iter().all(|x| x.is_finite()))?;
        Ok(self.encoder.posterior(input))
    }

    fn moments(&self, k: usize, p: &[f64; N]) -> [f64; EXITS] {
        let mut out = [0.; EXITS];
        for (cost, &mass) in self.costs[k * N..(k + 1) * N].iter().zip(p) {
            if mass > 0. {
                for (v, c) in out.iter_mut().zip(cost) {
                    *v += mass * c;
                }
            }
        }
        out
    }

    fn retry(&self, cost: &[f64; EXITS]) -> u64 {
        let (mut best, mut word) = (f64::INFINITY, 0);
        for q in &self.queues {
            let v: f64 = (0..5).map(|j| cost[q.exits[j]] * q.weights[j]).sum();
            if v < best {
                best = v;
                word = q.word;
            }
        }
        word
    }

    fn bellman(&self, cost: &[f64; EXITS]) -> u64 {
        let mut value = [0.; STATES];
        let mut choice = [usize::MAX; STATES];
        for (i, node) in self.nodes.iter().enumerate() {
            let mut best = cost[node.exit];
            for j in node.start..node.end {
                let e = &self.edges[j];
                let v = e.prob * value[e.yes] + (1. - e.prob) * value[e.no];
                if v < best {
                    best = v;
                    choice[i] = j;
                }
            }
            value[i] = best;
        }
        let mut nodes = [None; 15];
        nodes[0] = Some(STATES - 1);
        let mut word = 0;
        for pos in 0..15 {
            if let Some(i) = nodes[pos] {
                if let Some(e) = self.edges.get(choice[i]) {
                    word |= u64::from(e.act) << (3 * pos);
                    if pos < 7 {
                        nodes[2 * pos + 1] = Some(e.no);
                        nodes[2 * pos + 2] = Some(e.yes);
                    }
                }
            }
        }
        word
    }

    pub fn plan(&self, p: &[f64; N], mode: Mode, step: Step) -> Result<Selection> {
        let (mut k, mut sum) = (0, 0.);
        for (i, &v) in p.iter().enumerate() {
            check((0.0..=1.).contains(&v))?;
            if v > p[k] {
                k = i;
            }
            sum += v;
        }
        check((sum - 1.).abs() <= 1e-12)?;
        let mass = (p[k] * SCALE as f64) as i64;
        let mut solved = false;
        let mut ready = 1;
        let mut word = match mode {
            Mode::Queue => self.frozen[k],
            Mode::Retry => {
                solved = true;
                self.retry(&self.moments(k, p))
            }
            Mode::CertifiedRetry => {
                ready = 0;
                if mass < GATE {
                    let slack: f64 = self.retry_slack[k].iter().zip(p).map(|(c, w)| c * w).sum();
                    if slack >= 1e-12 {
                        ready = 1;
                    }
                }
                self.frozen[k]
            }
            Mode::Exact => {
                solved = true;
                self.bellman(&self.moments(k, p))
            }
            Mode::Static => self.words[k],
            Mode::Legacy | Mode::Certified => {
                ready = 0;
                if mode == Mode::Certified && mass < GATE {
                    let slack: f64 = self.slack[k].iter().zip(p).map(|(c, w)| c * w).sum();
                    if slack >= 1e-12 {
                        ready = 1;
                    }
                }
                self.words[k]
            }
        };
        let mut first = step([word as i64, 0, 4, 15, mass, ready]);
        if first == 5 && ready == 0 {
            let cost = self.moments(k, p);
            word = if mode == Mode::CertifiedRetry {
                self.retry(&cost)
            } else {
                self.bellman(&cost)
            };
            solved = true;
            ready = 1;
            first = step([word as i64, 0, 4, 15, mass, ready]);
        }
        Ok(Selection {
            code: k,
            word,
            solved,
            first: read_action(first)?,
            mass,
            ready,
        })
    }

    pub fn deliver<F: FnMut(usize) -> bool>(
        &self,
        s: Selection,
        step: Step,
        mut attempt: F,
    ) -> Result<Response> {
        let (mut pos, mut mask) = (0, 15);
        let (mut success, mut expired, mut actions) = ([0u8; 4], [0u8; 4], [255; 4]);
        let mut prefix = self.packets[s.code];
        for (j, slot) in actions.iter_mut().enumerate() {
            let a = if j == 0 {
                s.first
            } else {
                read_action(step([
                    s.word as i64,
                    pos,
                    4 - j as i64,
                    mask,
                    s.mass,
                    s.ready,
                ]))?
            };
            *slot = a;
            if a == 0 {
                break;
            }
            let m = usize::from(a - 1);
            check(success[m] < 2)?;
            let ok = attempt(m);
            pos = 2 * pos + 1 + i64::from(ok);
            if ok {
                success[m] += 1;
                let tail = &self.packets[usize::from(success[m]) * N + s.code];
                for i in HEAD[m]..HEAD[m + 1] {
                    prefix[i] = 4 * prefix[i] + tail[i];
                }
                if success[m] == 2 {
                    mask &= !(1 << m);
                }
            } else {
                expired[m] += 1;
            }
        }
        let mut media = [0.; D];
        for m in 0..4 {
            let den = [3., 15., 63.][usize::from(success[m])];
            let low = if m == 1 { -1. } else { 0. };
            for i in HEAD[m]..HEAD[m + 1] {
                media[i] = low + (1. - low) * f64::from(prefix[i]) / den;
            }
        }
        for block in media[..32].chunks_exact_mut(8) {
            for v in block.iter_mut() {
                *v += 1e-6;
            }
            let sum = block.iter().sum::<f64>();
            for v in block.iter_mut() {
                *v /= sum;
            }
        }
        Ok(Response {
            selected: s,
            media,
            success,
            expired,
            actions,
        })
    }

    pub fn run<F: FnMut(usize) -> bool>(
        &self,
        input: &[f32; D],
        mode: Mode,
        step: Step,
        attempt: F,
    ) -> Result<Response> {
        let p = self.posterior(input)?;
        let s = self.plan(&p, mode, step)?;
        self.deliver(s, step, attempt)
    }
}
