//! Compact V10 inference. No third party crates, no access to labels or future targets.
//! Input is a fixed little-endian binary model followed by byte-prefix requests.
//! Only stage three receives the control decision and any purchased final readout.

use std::convert::TryInto;
use std::io::{self, Read, Write};
use std::time::Instant;

const H: usize = 32;
const D: usize = 54;
const OUT: usize = 1664;
const CUT: [usize; 5] = [0, 4, 964, 1064, 1664];
const REQUEST: usize = 1 + 20 * 40 + 5 * 100;

struct Reader<'a> {
    bytes: &'a [u8],
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> &'a [u8] {
        assert!(n <= self.bytes.len(), "short record");
        let (part, rest) = self.bytes.split_at(n);
        self.bytes = rest;
        part
    }
    fn u32(&mut self) -> usize {
        u32::from_le_bytes(self.take(4).try_into().unwrap()) as usize
    }
    fn floats(&mut self, n: usize) -> Vec<f64> {
        self.take(n * 8)
            .chunks_exact(8)
            .map(|b| {
                let x = f64::from_le_bytes(b.try_into().unwrap());
                assert!(x.is_finite());
                x
            })
            .collect()
    }
}

struct Block {
    mean: Vec<f64>,
    sd: Vec<f64>,
    w: Vec<f64>,
    b: Vec<f64>,
}

impl Block {
    fn from(r: &mut Reader, d: usize, h: usize) -> Self {
        let block = Self {
            mean: r.floats(d),
            sd: r.floats(d),
            w: r.floats(d * h),
            b: r.floats(h),
        };
        assert!(block.sd.iter().all(|s| *s > 0.));
        block
    }
}

struct Model {
    blocks: Vec<Block>,
    threshold: Vec<f64>,
    actor: Block,
    actor_w: Vec<f64>,
    variance: Vec<f64>,
    sound: Vec<f64>,
    head: Vec<f64>,
    bias: Vec<f64>,
}

impl Model {
    fn from(r: &mut Reader) -> Self {
        assert_eq!(r.take(8), b"HV10EV01");
        let blocks = (0..3).map(|_| Block::from(r, D, H)).collect();
        let threshold = r
            .floats(H)
            .into_iter()
            .map(|s| 0.20 + s.max(0.) + (-s.abs()).exp().ln_1p())
            .collect();
        let actor = Block::from(r, 24, 0);
        let actor_w = r.floats((H + 24) * 4);
        let prior = r.floats(4);
        let variance = r.floats(4);
        assert!(variance.iter().all(|v| *v > 0.));
        let sound = r.floats(960);
        let head = r.floats(H * OUT);
        let bias = r.floats(OUT);
        Self {
            blocks,
            threshold,
            actor: Block { b: prior, ..actor },
            actor_w,
            variance,
            sound,
            head,
            bias,
        }
    }
}

fn average(z: &[f64]) -> f64 {
    z.iter().sum::<f64>() / z.len() as f64
}

fn stddev(z: &[f64]) -> f64 {
    let m = average(z);
    (z.iter().map(|x| (x - m) * (x - m)).sum::<f64>() / z.len() as f64).sqrt()
}

fn prob(logits: &mut [f64]) {
    let m = logits.iter().copied().fold(f64::NEG_INFINITY, f64::max);
    let mut denom = 0.;
    for x in logits.iter_mut() {
        *x = (*x - m).exp();
        denom += *x;
    }
    for x in logits.iter_mut() {
        *x /= denom;
    }
}

fn write_f64s(buf: &mut Vec<u8>, v: &[f64]) {
    for x in v {
        buf.extend(x.to_le_bytes());
    }
}

struct Prefix {
    prompt: usize,
    sound: Vec<f64>,
    first: Vec<f64>,
    current: Vec<f64>,
    start_audio: [f64; 40],
    end_audio: [f64; 40],
}

impl Prefix {
    fn new(code: usize) -> Self {
        assert!(code < 4);
        Self {
            prompt: code,
            sound: Vec::with_capacity(800),
            first: Vec::new(),
            current: Vec::new(),
            start_audio: [0.; 40],
            end_audio: [0.; 40],
        }
    }
    fn observe(&mut self, frames: usize, r: &mut Reader) {
        self.sound
            .extend(r.take(frames * 160).iter().map(|&v| f64::from(v) / 255.));
        let seen = r.take(frames * 100);
        self.current = seen[seen.len() - 100..]
            .iter()
            .map(|&v| f64::from(v) / 255.)
            .collect();
        let z = &self.sound[self.sound.len() - 160..];
        for j in 0..40 {
            self.end_audio[j] = (z[j] + z[j + 40] + z[j + 80] + z[j + 120]) / 4.;
        }
        if self.first.is_empty() {
            self.first = self.current.clone();
            self.start_audio = self.end_audio;
        }
    }
    fn features(&self) -> [f64; D] {
        let mut x = [0.; D];
        x[self.prompt] = 1.;
        let n = self.sound.len() / 40;
        let mut level = [0.; 20];
        for t in 0..n {
            level[t] = average(&self.sound[t * 40..t * 40 + 40]);
        }
        for j in 0..10 {
            let mut band = [0.; 20];
            for t in 0..n {
                let index = t * 40 + 4 * j;
                band[t] = average(&self.sound[index..index + 4]);
            }
            x[4 + j] = average(&band[..n]);
            x[14 + j] = stddev(&band[..n]);
            x[24 + j] = average(&band[n - 4..n]);
            x[34 + j] = band[..n]
                .windows(2)
                .map(|w| (w[1] - w[0]).abs())
                .sum::<f64>()
                / (n - 1) as f64;
        }
        x[44] = average(&level[..n]);
        x[45] = stddev(&level[..n]);
        x[46] = level[..n].iter().copied().fold(f64::INFINITY, f64::min);
        x[47] = level[..n].iter().copied().fold(f64::NEG_INFINITY, f64::max);
        x[48] = level[n - 1] - level[0];
        x[49] = stddev(&self.sound);
        x[50] = average(&self.current);
        x[51] = stddev(&self.current);
        let mut delta = [0.; 100];
        for j in 0..100 {
            delta[j] = self.current[j] - self.first[j];
        }
        x[52] = average(&delta);
        x[53] = stddev(&delta);
        x
    }
    fn summary(&self) -> [f64; 24] {
        let mut x = [0.; 24];
        for (k, a, b) in [
            (0, &self.first[..], &self.current[..]),
            (6, &self.start_audio[..], &self.end_audio[..]),
        ] {
            x[k] = average(b);
            x[k + 1] = stddev(b);
            x[k + 2] = average(a);
            x[k + 3] = stddev(a);
            let (mut l1, mut sq) = (0., 0.);
            for (s, t) in a.iter().zip(b) {
                let e = s - t;
                l1 += e.abs();
                sq += e * e;
            }
            x[k + 4] = (sq / a.len() as f64).sqrt();
            x[k + 5] = l1 / a.len() as f64;
        }
        for j in 0..12 {
            x[j + 12] = x[j] * x[j];
        }
        x
    }
}

struct State {
    h: [f64; H],
    adapt: [f64; H],
    release: [f64; H],
    prediction: [f64; OUT],
    mac: usize,
    fired: usize,
}

impl State {
    fn new() -> Self {
        Self {
            h: [0.; H],
            adapt: [0.; H],
            release: [0.; H],
            prediction: [0.; OUT],
            mac: 0,
            fired: 0,
        }
    }
    fn advance(&mut self, m: &Model, p: &Prefix, t: usize) {
        let x = p.features();
        let block = &m.blocks[t];
        let mut z = [0.; H];
        for i in 0..D {
            let y = (x[i] - block.mean[i]) / (block.sd[i] * (D as f64).sqrt());
            for j in 0..H {
                z[j] += y * block.w[i * H + j];
            }
        }
        self.mac += D * H;
        for j in 0..H {
            let voltage = 0.7 * self.h[j] + z[j] + block.b[j];
            let level = m.threshold[j] + 0.15 * self.adapt[j];
            let excess = voltage.signum() * (voltage.abs() - level).max(0.);
            self.h[j] = voltage - 0.75 * excess;
            self.adapt[j] = 0.8 * self.adapt[j] + excess.abs();
            self.release[j] = excess;
            if excess != 0. {
                self.fired += 1;
            }
        }
    }
    fn choose(&mut self, m: &Model, p: &Prefix) -> ([f64; 4], usize) {
        let mut q = [0.; 4];
        let summary = p.summary();
        for i in 0..H + 24 {
            let y = if i < H {
                self.h[i] / (H as f64).sqrt()
            } else {
                (summary[i - H] - m.actor.mean[i - H]) / (m.actor.sd[i - H] * (24_f64).sqrt())
            };
            for j in 0..4 {
                q[j] += y * m.actor_w[4 * i + j];
            }
        }
        self.mac += 4 * (H + 24);
        for j in 0..4 {
            q[j] += m.actor.b[j];
        }
        prob(&mut q);
        let mut selected = 0;
        for j in 1..4 {
            if q[j] > q[selected] {
                selected = j;
            }
        }
        (q, selected)
    }
    fn emit(&mut self, m: &Model, p: &Prefix, lane: usize) {
        let (a, b) = (CUT[lane], CUT[lane + 1]);
        let dest = &mut self.prediction[a..b];
        dest.fill(0.);
        for i in 0..H {
            let z = self.h[i] / (H as f64).sqrt();
            for (v, w) in dest.iter_mut().zip(&m.head[i * OUT + a..i * OUT + b]) {
                *v += z * w;
            }
        }
        self.mac += H * (b - a);
        for (j, r) in dest.iter_mut().enumerate() {
            *r += m.bias[a + j];
            if lane != 0 {
                let offset = if lane == 1 {
                    m.sound[j]
                } else {
                    p.current[j % 100]
                };
                *r = offset + m.variance[lane].sqrt() * (*r);
            }
        }
        if lane == 0 {
            prob(dest);
        }
    }
}

fn run(m: &Model, request: &[u8], full: bool, buf: &mut Vec<u8>) -> (u64, u64) {
    let mut reader = Reader { bytes: request };
    let mut state = State::new();
    let mut prefix = Prefix::new(reader.take(1)[0] as usize);
    for t in 0..3 {
        prefix.observe([1, 2, 2][t], &mut reader);
        state.advance(m, &prefix, t);
        write_f64s(buf, &state.h);
        write_f64s(buf, &state.release);
        if t == 0 {
            for j in 1..4 {
                state.emit(m, &prefix, j);
            }
        }
        if t == 1 {
            state.emit(m, &prefix, 0);
        }
    }
    assert!(reader.bytes.is_empty());
    let (pi, action) = state.choose(m, &prefix);
    if full {
        let draft = state.prediction;
        for lane in 0..4 {
            state.emit(m, &prefix, lane);
        }
        let chosen = CUT[action]..CUT[action + 1];
        let branch = &mut state.prediction;
        branch[..chosen.start].copy_from_slice(&draft[..chosen.start]);
        branch[chosen.end..].copy_from_slice(&draft[chosen.end..]);
    } else {
        state.emit(m, &prefix, action);
    }
    buf.push(action as u8);
    write_f64s(buf, &pi);
    write_f64s(buf, &state.prediction[..4]);
    for &x in &state.prediction[4..] {
        buf.push((x.clamp(0., 1.) * 255.).round_ties_even() as u8);
    }
    (state.mac as u64, state.fired as u64)
}

fn main() {
    let mut stream = Vec::new();
    io::stdin().read_to_end(&mut stream).unwrap();
    let mut reader = Reader { bytes: &stream };
    let model = Model::from(&mut reader);
    let n = reader.u32();
    assert!(n > 0 && n <= 4096 && reader.bytes.len() == n * REQUEST);
    let mut result = Vec::new();
    let mut scratch = Vec::with_capacity(n * 3261);
    // Identical requests and outputs for each paired timing. Warm-up both paths.
    let mut timings = [0u64; 10];
    for (j, &full) in [
        false, true, false, true, true, false, true, false, false, true,
    ]
    .iter()
    .enumerate()
    {
        scratch.clear();
        let mut total = 0u64;
        let mut fired = 0u64;
        let now = Instant::now();
        for request in reader.bytes.chunks_exact(REQUEST) {
            let (mac, k) = run(&model, request, full, &mut scratch);
            total += mac;
            fired += k;
        }
        timings[j] = now.elapsed().as_nanos() as u64;
        if j == 0 {
            result = scratch.clone();
        }
        assert!(result == scratch);
        if j < 2 {
            eprintln!(
                "{} {} {}",
                if full { "dense" } else { "sparse" },
                total,
                fired
            );
        }
    }
    eprint!("ns");
    for x in &timings {
        eprint!(" {}", x);
    }
    eprintln!();
    io::stdout().write_all(&result).unwrap();
}
