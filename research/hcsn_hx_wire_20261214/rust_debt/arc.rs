//! Standalone HX arc kernel. No Python, BLAS, or external Rust dependencies.
use std::io::Write;
use std::io::{self};
pub mod edit;

pub const H: usize = 16;
pub const K: usize = 10;
const OUT: usize = 1456;
const BIAS: usize = OUT + 2 * H * K;
pub const N: usize = BIAS + K;
type Row = [f64; H];

#[derive(Clone, Copy)]
pub struct Layer {
    pub offset: usize,
    pub dim: usize,
}
pub const AUDIO: Layer = Layer { offset: 0, dim: 16 };
pub const DIGITS: Layer = Layer {
    offset: 528,
    dim: 8,
};
const TOP: Layer = Layer {
    offset: 928,
    dim: 16,
};

pub struct Table(Vec<f64>);
impl Table {
    pub fn new(v: Vec<f64>) -> Self {
        assert_eq!(v.len(), 8 + 5120 * 12);
        assert!(v.iter().all(|x| x.is_finite()));
        assert!(v[0] > v[1] && v[1] > 0.0);
        Self(v)
    }
    pub fn barrier(&self, m: f64) -> f64 {
        self.0[0] + self.0[1] * m
    }
    pub fn decode(&self, b: f64) -> f64 {
        (b - self.0[0]) / self.0[1]
    }
    pub fn contract(&self, m: f64) -> [f64; 3] {
        assert!(m.abs() <= 1.0);
        let b = self.barrier(m);
        [
            b,
            mix(self.0[4], self.0[5], m),
            mix(self.0[6], self.0[7], m) / b,
        ]
    }
    pub fn channels(&self, x: f64, m: f64) -> [f64; 5] {
        assert!(x.is_finite() && x <= 5.0 && m.abs() <= 1.0);
        let z = x.max(0.0);
        let i = ((z * 1024.0) as usize).min(5119);
        let r = z - i as f64 / 1024.0;
        let cubic = |k: usize| {
            let j = 8 + 12 * i + 4 * k;
            let a = self.0[j];
            let b = self.0[j + 1];
            let c = self.0[j + 2];
            let d = self.0[j + 3];
            (
                ((a * r + b) * r + c) * r + d,
                (3.0 * a * r + 2.0 * b) * r + c,
            )
        };
        let (u, du) = cubic(0);
        let (v, dv) = cubic(1);
        let (p, dp) = cubic(2);
        let b = self.barrier(m);
        let e = mix(u, v, m);
        let den = b + e;
        [
            e / den,
            p,
            b * mix(du, dv, m) / (den * den),
            dp,
            (0.5 * b * (u - v) - e * self.0[1]) / (den * den),
        ]
    }
}

fn mix(a: f64, b: f64, m: f64) -> f64 {
    0.5 * (a + b) + 0.5 * (a - b) * m
}

#[derive(Clone, Copy)]
struct State {
    x: Row,
    a: Row,
    m: Row,
    down: usize,
}
impl Default for State {
    fn default() -> Self {
        Self {
            x: [0.32; H],
            a: [0.0; H],
            m: [0.0; H],
            down: 0,
        }
    }
}

#[derive(Default, Clone, Copy)]
struct Tape {
    m: Row,
    v: Row,
    s: Row,
    cx: Row,
    rx: Row,
    cm: Row,
}
impl Layer {
    fn bias(self) -> usize {
        self.offset + self.dim * H
    }
    fn w(self) -> usize {
        self.bias() + H
    }
    fn advance(self, state: &mut State, input: &[f64], p: &[f64], tab: &Table) -> (Row, Tape) {
        assert_eq!(input.len(), self.dim);
        let mut t = Tape {
            m: state.m,
            ..Tape::default()
        };
        let mut wire = [0.0; H];
        for j in 0..H {
            let mut u = 0.0;
            for i in 0..self.dim {
                u += input[i] * p[self.offset + i * H + j];
            }
            u += p[self.bias() + j];
            let mut feedback = 0.0;
            for i in 0..H {
                feedback += t.m[i] * p[self.w() + i * H + j];
            }
            let v = (u + feedback).tanh();
            let x = state.x[j];
            let [c, r, cx, rx, cm] = tab.channels(x, t.m[j]);
            let risk = 0.65 * (r - tab.0[3]);
            let y = x + 0.38 * (-(x - 0.32) - 0.8 * (c - tab.0[2]) - risk + state.a[j] + 0.45 * v);
            state.a[j] += 0.152 * (risk - state.a[j]);
            let s = (4.0 * (y - 0.32)).tanh();
            state.m[j] = 0.35 * t.m[j] + 0.65 * s;
            if x > 0.0 && y <= 0.0 {
                state.down += 1;
            }
            state.x[j] = y;
            wire[j] = tab.barrier(state.m[j]);
            t.v[j] = v;
            t.s[j] = s;
            t.cx[j] = cx;
            t.rx[j] = rx;
            t.cm[j] = cm;
        }
        (wire, t)
    }
}

#[derive(Clone, Copy)]
pub struct Frame {
    pub lower: Row,
    pub upper: Row,
}

pub struct Stream<'a> {
    p: &'a [f64],
    tab: &'a Table,
    source: Layer,
    mute: bool,
    low: State,
    high: State,
    count: usize,
    sum: Row,
    last: Row,
}
impl<'a> Stream<'a> {
    pub fn new(p: &'a [f64], tab: &'a Table, source: Layer, mute: bool) -> Self {
        assert_eq!(p.len(), N);
        Self {
            p,
            tab,
            source,
            mute,
            low: State::default(),
            high: State::default(),
            count: 0,
            sum: [0.0; H],
            last: [0.0; H],
        }
    }
    fn next(&mut self, x: &[f64]) -> (Frame, Tape, Tape) {
        let (lower, left) = self.source.advance(&mut self.low, x, self.p, self.tab);
        let received = lower.map(|b| if self.mute { 0.0 } else { self.tab.decode(b) });
        let (upper, right) = TOP.advance(&mut self.high, &received, self.p, self.tab);
        self.last = upper.map(|b| self.tab.decode(b));
        for i in 0..H {
            self.sum[i] += self.last[i];
        }
        self.count += 1;
        (Frame { lower, upper }, left, right)
    }
    pub fn push(&mut self, x: &[f64]) -> Frame {
        self.next(x).0
    }
    pub fn score(&self) -> [f64; K] {
        assert!(self.count > 0);
        let mut z = [0.0; K];
        for k in 0..K {
            for i in 0..H {
                z[k] += self.sum[i] / self.count as f64 * self.p[OUT + i * K + k];
            }
            for i in 0..H {
                z[k] += self.last[i] * self.p[OUT + (i + H) * K + k];
            }
            z[k] += self.p[BIAS + k];
        }
        z
    }
    pub fn crossings(&self) -> [usize; 2] {
        [self.low.down, self.high.down]
    }
}

#[derive(Default)]
struct Adjoint {
    x: Row,
    a: Row,
    m: Row,
}
impl Adjoint {
    fn back(
        &mut self,
        layer: Layer,
        p: &[f64],
        x: &[f64],
        t: &Tape,
        up: Row,
        g: &mut [f64],
    ) -> Row {
        let mut du = [0.0; H];
        let mut input = [0.0; H];
        for j in 0..H {
            let dm = self.m[j] + up[j];
            let z = self.x[j] + 2.6 * (1.0 - t.s[j] * t.s[j]) * dm;
            du[j] = 0.171 * (1.0 - t.v[j] * t.v[j]) * z;
            self.m[j] = 0.35 * dm - 0.38 * 0.8 * t.cm[j] * z;
            self.x[j] = z * (1.0 - 0.38 * (1.0 + 0.8 * t.cx[j] + 0.65 * t.rx[j]))
                + self.a[j] * 0.152 * 0.65 * t.rx[j];
            self.a[j] = 0.38 * z + 0.848 * self.a[j];
            g[layer.bias() + j] += du[j];
        }
        for i in 0..H {
            for j in 0..H {
                let ix = layer.w() + i * H + j;
                self.m[i] += du[j] * p[ix];
                g[ix] += t.m[i] * du[j];
            }
        }
        for i in 0..layer.dim {
            for j in 0..H {
                let ix = layer.offset + i * H + j;
                input[i] += p[ix] * du[j];
                g[ix] += x[i] * du[j];
            }
        }
        input
    }
}

fn train_one(
    p: &[f64],
    tab: &Table,
    layer: Layer,
    x: &[f64],
    target: usize,
    scale: f64,
    g: &mut [f64],
    record: bool,
    out: &mut Vec<f64>,
) {
    let mut s = Stream::new(p, tab, layer, false);
    let tape: Vec<_> = x.chunks_exact(layer.dim).map(|row| s.next(row)).collect();
    let logits = s.score();
    let peak = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let prob = logits.map(|z| (z - peak).exp());
    let total: f64 = prob.iter().sum();
    let mut mean = [0.0; H];
    let mut end = [0.0; H];
    for k in 0..K {
        let target_k = if k == target { 1.0 } else { 0.0 };
        let dz = scale * (prob[k] / total - target_k);
        g[BIAS + k] += dz;
        for j in 0..H {
            let ix = OUT + j * K + k;
            g[ix] += dz * s.sum[j] / s.count as f64;
            g[ix + H * K] += dz * s.last[j];
            mean[j] += dz * p[ix] / s.count as f64;
            end[j] += dz * p[ix + H * K];
        }
    }
    let mut right = Adjoint::default();
    let mut left = Adjoint::default();
    let begin = out.len();
    if record {
        out.resize(begin + s.count * (layer.dim + H), 0.0);
    }
    for i in (0..tape.len()).rev() {
        let (frame, l, r) = &tape[i];
        let mut up = mean;
        if i + 1 == tape.len() {
            for j in 0..H {
                up[j] += end[j];
            }
        }
        let decoded = frame.lower.map(|b| tab.decode(b));
        let dm = right.back(TOP, p, &decoded, r, up, g);
        let db = dm.map(|a| a / tab.0[1]);
        let through = db.map(|a| a * tab.0[1]);
        let dx = left.back(
            layer,
            p,
            &x[i * layer.dim..(i + 1) * layer.dim],
            l,
            through,
            g,
        );
        if record {
            let at = begin + i * (layer.dim + H);
            out[at..at + layer.dim].copy_from_slice(&dx[..layer.dim]);
            out[at + layer.dim..at + layer.dim + H].copy_from_slice(&db);
        }
    }
}

pub struct Optimizer {
    pub weights: Vec<f64>,
    mom: Vec<f64>,
    vel: Vec<f64>,
    step: i32,
}
impl Optimizer {
    pub fn new(weights: Vec<f64>) -> Self {
        assert_eq!(weights.len(), N);
        Self {
            weights,
            mom: vec![0.0; N],
            vel: vec![0.0; N],
            step: 0,
        }
    }
    pub fn apply(&mut self, g: &[f64]) {
        assert!(g.len() == N && g.iter().all(|x| x.is_finite()));
        self.step += 1;
        let lr = 0.005 / (1.0 - 0.9_f64.powi(self.step));
        let norm = 1.0 - 0.999_f64.powi(self.step);
        for j in 0..N {
            self.mom[j] = 0.9 * self.mom[j] + 0.1 * g[j];
            self.vel[j] = 0.999 * self.vel[j] + 0.001 * g[j] * g[j];
            self.weights[j] -= lr * self.mom[j] / ((self.vel[j] / norm).sqrt() + 1e-8);
        }
    }
}

fn read_vec(path: &str) -> Vec<f64> {
    let bytes = std::fs::read(path).expect("cannot read input");
    assert_eq!(bytes.len() % 8, 0);
    let v: Vec<_> = bytes
        .chunks_exact(8)
        .map(|b| f64::from_le_bytes(b.try_into().unwrap()))
        .collect();
    assert!(v.iter().all(|x| x.is_finite()));
    v
}
fn count(x: f64) -> usize {
    assert!(x >= 0.0 && x <= 10_000_000.0 && x.fract() == 0.0);
    x as usize
}

fn run(mode: &str, tab: &Table, p: Vec<f64>, data: &[f64]) -> Vec<f64> {
    if mode == "edit" {
        return edit::request(p, data);
    }
    let mut out = Vec::new();
    if mode == "probe" {
        assert_eq!(data.len() % 2, 0);
        for a in data.chunks_exact(2) {
            out.extend(tab.contract(a[1]));
            out.extend(tab.channels(a[0], a[1]));
        }
        return out;
    }
    assert!(matches!(mode, "eval" | "step" | "fit"));
    let batches = count(data[0]);
    assert!(batches > 0 && (mode == "fit" || batches == 1));
    let mut at = 1;
    let mut opt = Optimizer::new(p);
    for _ in 0..batches {
        let mut g = vec![0.0; N];
        for layer in [AUDIO, DIGITS] {
            let n = count(data[at]);
            let t = count(data[at + 1]);
            at += 2;
            assert!(n > 0 && t > 0);
            for _ in 0..n {
                let target = count(data[at]);
                at += 1;
                assert!(target < K);
                let x = &data[at..at + t * layer.dim];
                at += t * layer.dim;
                if mode == "eval" {
                    let mut stream = Stream::new(&opt.weights, tab, layer, false);
                    let mut mute = Stream::new(&opt.weights, tab, layer, true);
                    for row in x.chunks_exact(layer.dim) {
                        let frame = stream.push(row);
                        out.extend(frame.lower);
                        out.extend(frame.upper);
                        mute.push(row);
                    }
                    out.extend(stream.score());
                    out.extend(mute.score());
                    out.extend(stream.crossings().map(|n| n as f64));
                } else {
                    train_one(
                        &opt.weights,
                        tab,
                        layer,
                        x,
                        target,
                        0.5 / n as f64,
                        &mut g,
                        mode == "step",
                        &mut out,
                    );
                }
            }
        }
        if mode == "step" {
            out.extend_from_slice(&g);
        }
        if mode != "eval" {
            opt.apply(&g);
        }
    }
    assert_eq!(at, data.len());
    if mode != "eval" {
        out.extend_from_slice(&opt.weights);
    }
    assert!(out.iter().all(|a| a.is_finite()));
    out
}

fn main() {
    let args: Vec<_> = std::env::args().collect();
    assert_eq!(
        args.len(),
        5,
        "arc <probe|eval|step|fit|edit> table.bin params.bin samples.bin"
    );
    let tab = Table::new(read_vec(&args[2]));
    let y = run(&args[1], &tab, read_vec(&args[3]), &read_vec(&args[4]));
    let mut buffer = io::BufWriter::new(io::stdout().lock());
    for v in y {
        buffer.write_all(&v.to_le_bytes()).unwrap();
    }
    buffer.flush().unwrap();
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn layout() {
        assert_eq!(AUDIO.w() + H * H, DIGITS.offset);
        assert_eq!(DIGITS.w() + H * H, TOP.offset);
        assert_eq!(TOP.w() + H * H, OUT);
        assert_eq!(N, 1786);
    }
    #[test]
    fn optimizer_reuses_moments() {
        let mut o = Optimizer::new(vec![0.0; N]);
        o.apply(&[1.0; N]);
        let first = o.weights[0];
        assert!((first + 0.005 / (1.0 + 1e-8)).abs() < 1e-13);
        o.apply(&[0.0; N]);
        assert!(o.weights[0] < first);
    }
    #[test]
    fn patch_requires_matching_base_and_restores() {
        let mut p = vec![0.0; N];
        let mut keys = [0.0; 99];
        keys[0] = 1.0;
        keys[33 + 1] = 1.0;
        keys[66 + 2] = 1.0;
        let u = edit::propose(&p, 2, 0.1, 0.0, &keys, 1).unwrap();
        assert!(u.publish(&mut p));
        assert_eq!(p[OUT + 2], 0.1);
        assert!(!u.publish(&mut p));
        assert!(u.restore(&mut p));
        assert_eq!(p[OUT + 2], 0.0);
        assert!(!u.restore(&mut p));
        keys[33] = 1.0;
        keys[33 + 1] = 0.0;
        assert!(edit::propose(&p, 2, 0.1, 0.0, &keys, 1).is_none());
    }
    #[test]
    fn streamed_barrier_and_mute() {
        let mut raw = vec![0.0; 8 + 5120 * 12];
        raw[0] = 0.85;
        raw[1] = 0.05;
        let tab = Table::new(raw);
        let mut p = vec![0.0; N];
        p[0] = 1.0;
        p[TOP.offset] = 1.0;
        p[OUT] = 1.0;
        let mut s = Stream::new(&p, &tab, AUDIO, false);
        let mut muted = Stream::new(&p, &tab, AUDIO, true);
        for _ in 0..4 {
            assert!(s.push(&[1.0; H]).lower[0] > tab.barrier(0.0));
            muted.push(&[1.0; H]);
        }
        assert!(s.score()[0] > 0.0);
        assert_eq!(muted.score()[0], 0.0);
    }
    #[test]
    #[should_panic]
    fn rejects_bad_table() {
        Table::new(vec![0.0; 8 + 5120 * 12]);
    }
    #[test]
    #[should_panic]
    fn rejects_fractional_size() {
        count(0.5);
    }
}
