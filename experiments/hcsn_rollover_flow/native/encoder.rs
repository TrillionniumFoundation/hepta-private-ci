//! F64 streaming implementation of the two driven layers in flow/kernel.py.
//! Input is a versioned research fixture from replay.py. No global model state.
#![forbid(unsafe_code)]
use std::io::Read;
use std::io::Write;
use std::io::{self};
const WIDTH: usize = 24;
type Frame = [f64; WIDTH];
struct Layer<'a> {
    weights: &'a [f64],
    s: Frame,
    h: Frame,
    lag: Frame,
}
fn channels(table: &[f64], s: f64) -> (f64, f64) {
    let u = (s + 0.1 + 8.) * 256.;
    assert!((0.0..4096.).contains(&u));
    let idx = u.floor() as usize;
    let z = u - idx as f64;
    let eval = |offset: usize| {
        let i = idx * 8 + offset;
        table[i] + z * (table[i + 1] + z * (table[i + 2] + z * table[i + 3]))
    };
    (eval(0), 1.5 * eval(4))
}
impl<'a> Layer<'a> {
    fn new(weights: &'a [f64], table: &[f64]) -> Self {
        Self {
            weights,
            s: [0.; WIDTH],
            h: [channels(table, 0.).1; WIDTH],
            lag: [0.; WIDTH],
        }
    }
    fn advance(&mut self, table: &[f64], x: &[f64]) -> Frame {
        let n = x.len();
        assert_eq!(self.weights.len(), (2 * n + 1) * WIDTH);
        let mut drive = [0.; WIDTH];
        for (row, t) in self
            .weights
            .chunks_exact(WIDTH)
            .zip(x.iter().chain(&self.lag[..n]).chain([&1.0]))
        {
            for (v, w) in drive.iter_mut().zip(row) {
                *v += w * t;
            }
        }
        self.lag[..n].copy_from_slice(x);
        for (j, u) in drive.iter().enumerate() {
            let s = self.s[j];
            let h = self.h[j];
            let (k, r) = channels(table, s);
            self.s[j] = s + 0.45 * (-k * s - r + h + u);
            self.h[j] = h + 0.45 * 0.12 * (r - h);
        }
        self.s
    }
}
fn main() -> io::Result<()> {
    let mut raw = Vec::new();
    io::stdin().take(8_000_001).read_to_end(&mut raw)?;
    assert!(raw.len() >= 16 && raw.len() <= 8_000_000);
    assert_eq!(&raw[..8], b"HXENC001");
    let (d, t, c) = match raw[8] {
        0 => (20, 12, 4),
        1 => (12, 8, 6),
        _ => panic!("unknown task"),
    };
    assert_eq!(&raw[9..16], &[0; 7]);
    assert_eq!(raw.len() % 8, 0);
    let data: Vec<f64> = raw[16..]
        .chunks_exact(8)
        .map(|s| f64::from_le_bytes(s.try_into().unwrap()))
        .collect();
    assert!(data.iter().all(|a| a.is_finite()));
    let (table, left) = data.split_at(4096 * 8);
    let (wa, left) = left.split_at((2 * d + 1) * WIDTH);
    let (wb, left) = left.split_at((2 * WIDTH + 1) * WIDTH);
    let (wc, inputs) = left.split_at((3 * WIDTH + 1) * c);
    assert!(!inputs.is_empty() && inputs.len() % (d * t) == 0);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for sample in inputs.chunks_exact(d * t) {
        let mut a = Layer::new(wa, table);
        let mut b = Layer::new(wb, table);
        let mut mean = [0.; WIDTH];
        let mut second = [0.; WIDTH];
        for (i, x) in sample.chunks_exact(d).enumerate() {
            let h = a.advance(table, x);
            let y = b.advance(table, &h);
            for j in 0..WIDTH {
                let delta = y[j] - mean[j];
                mean[j] += delta / ((i + 1) as f64);
                second[j] += delta * (y[j] - mean[j]);
            }
        }
        let sd = second.map(|m| (1.0e-6 + m / t as f64).sqrt());
        for j in 0..c {
            let mut pred = wc[3 * WIDTH * c + j];
            for (i, v) in mean.iter().chain(&sd).chain(&b.s).enumerate() {
                pred += wc[i * c + j] * v;
            }
            assert!(pred.is_finite());
            out.write_all(&pred.to_le_bytes())?;
        }
    }
    out.flush()
}
