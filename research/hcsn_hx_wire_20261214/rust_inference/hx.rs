//! FP64 inference for the 16-cell HX encoder, using only the Rust standard library.

use std::env;
use std::fs;
use std::io::Write;
use std::io::{self};

const H: usize = 16;
const K: usize = 10;
const INTERVALS: usize = 5120;
const REST: f64 = 0.32;

fn unpack(data: &[u8]) -> Result<Vec<f64>, String> {
    if data.len() % 8 != 0 {
        return Err("expected little-endian FP64 samples".into());
    }
    data.chunks_exact(8)
        .map(|chunk| {
            let v = f64::from_le_bytes(chunk.try_into().unwrap());
            if v.is_finite() {
                Ok(v)
            } else {
                Err("nonfinite FP64 value".into())
            }
        })
        .collect()
}

fn cubic(c: &[f64], u: f64) -> f64 {
    ((c[0] * u + c[1]) * u + c[2]) * u + c[3]
}

/// Precomputed dual-channel Hermite coefficients, shared by both encoders.
pub struct Table {
    c0: f64,
    p0: f64,
    coefficients: Vec<f64>,
}

impl Table {
    pub fn parse(bytes: &[u8]) -> Result<Self, String> {
        if bytes.len() != 24 + 64 * INTERVALS || !bytes.starts_with(b"HX16TAB1") {
            return Err("invalid HX table signature or length".into());
        }
        let offsets = unpack(&bytes[8..24])?;
        Ok(Self {
            c0: offsets[0],
            p0: offsets[1],
            coefficients: unpack(&bytes[24..])?,
        })
    }

    fn forces(&self, x: f64) -> Result<(f64, f64), String> {
        if !x.is_finite() || x > 5.0 {
            return Err("state outside HX lookup domain".into());
        }
        let z = x.max(0.0);
        let i = ((z * 1024.0) as usize).min(INTERVALS - 1);
        let u = z - i as f64 / 1024.0;
        let c = &self.coefficients[i * 8..i * 8 + 8];
        Ok((cubic(c, u) - self.c0, cubic(&c[4..], u) - self.p0))
    }
}

/// Row-major learned matrices and biases for a single HX model.
pub struct Model {
    width: usize,
    win: Vec<f64>,
    b: [f64; H],
    w: [[f64; H]; H],
    out: [[f64; K]; 2 * H],
    bias: [f64; K],
}

impl Model {
    pub fn parse(bytes: &[u8]) -> Result<Self, String> {
        if bytes.len() < 12 || !bytes.starts_with(b"HX16MOD1") {
            return Err("invalid HX checkpoint signature".into());
        }
        let width = u32::from_le_bytes(bytes[8..12].try_into().unwrap()) as usize;
        if !matches!(width, 8 | 16) {
            return Err("expected input width 8 or 16".into());
        }
        let count = (width + 1 + H) * H + (2 * H + 1) * K;
        if bytes.len() != 12 + 8 * count {
            return Err("invalid HX dimensions or checkpoint length".into());
        }
        let weights = unpack(&bytes[12..])?;
        let (input, rest) = weights.split_at(width * H);
        let (b, rest) = rest.split_at(H);
        let (w, rest) = rest.split_at(H * H);
        let (out, bias) = rest.split_at(2 * H * K);
        Ok(Self {
            width,
            win: input.to_vec(),
            b: b.try_into().unwrap(),
            w: std::array::from_fn(|j| w[j * H..(j + 1) * H].try_into().unwrap()),
            out: std::array::from_fn(|j| out[j * K..(j + 1) * K].try_into().unwrap()),
            bias: bias.try_into().unwrap(),
        })
    }

    /// Consume standardized row-major frames. Send each log-boundary vector to
    /// the callback. Internal sequence state is reset for each call.
    pub fn infer(
        &self,
        table: &Table,
        frames: &[f64],
        mut emit: impl FnMut(&[f64; H]),
    ) -> Result<[f64; K], String> {
        if frames.is_empty() || frames.len() % self.width != 0 {
            return Err("expected a nonempty sequence of complete frames".into());
        }
        let mut x = [REST; H];
        let mut a = [0.0; H];
        let mut m = [0.0; H];
        let mut sum = [0.0; H];
        for frame in frames.chunks_exact(self.width) {
            let mut next = [0.0; H];
            for q in 0..H {
                let input = frame
                    .iter()
                    .enumerate()
                    .map(|(i, v)| v * self.win[i * H + q])
                    .sum::<f64>();
                let rec = m
                    .iter()
                    .enumerate()
                    .map(|(i, v)| v * self.w[i][q])
                    .sum::<f64>();
                let drive = input + self.b[q] + rec;
                if !drive.is_finite() {
                    return Err("nonfinite drive".into());
                }
                let (call, panic) = table.forces(x[q])?;
                let regen = 0.65 * panic;
                x[q] = x[q]
                    + 0.38 * (-(x[q] - REST) - 0.8 * call - regen + a[q] + 0.45 * drive.tanh());
                a[q] = a[q] + 0.38 * 0.4 * (regen - a[q]);
                next[q] = (1.0 - 0.65) * m[q] + 0.65 * (x[q] - REST) / 0.25;
                if !next[q].is_finite() {
                    return Err("nonfinite boundary".into());
                }
                sum[q] += next[q];
            }
            m = next;
            emit(&m);
        }
        let steps = (frames.len() / self.width) as f64;
        let mut logits = self.bias;
        for (j, z) in logits.iter_mut().enumerate() {
            for i in 0..H {
                *z += (sum[i] / steps) * self.out[i][j] + m[i] * self.out[i + H][j];
            }
            if !z.is_finite() {
                return Err("nonfinite logit".into());
            }
        }
        Ok(logits)
    }
}

fn main() -> Result<(), String> {
    let args: Vec<_> = env::args_os().skip(1).collect();
    if args.len() != 3 {
        return Err("usage: hx TABLE.bin MODEL.bin STANDARDIZED_FRAMES.bin".into());
    }
    let read = |i: usize| fs::read(&args[i]).map_err(|e| e.to_string());
    let table = Table::parse(&read(0)?)?;
    let model = Model::parse(&read(1)?)?;
    let input = unpack(&read(2)?)?;
    let mut result = Vec::new();
    let logits = model.infer(&table, &input, |msg| result.extend_from_slice(msg))?;
    result.extend_from_slice(&logits);
    let mut out = io::BufWriter::new(io::stdout().lock());
    for v in result {
        out.write_all(&v.to_le_bytes()).map_err(|e| e.to_string())?;
    }
    out.flush().map_err(|e| e.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn zeros(header: &[u8], width: u32, count: usize) -> Vec<u8> {
        let mut bytes = header.to_vec();
        bytes.extend_from_slice(&width.to_le_bytes());
        bytes.resize(12 + 8 * count, 0);
        bytes
    }

    fn dummy_table() -> Table {
        let mut bytes = b"HX16TAB1".to_vec();
        bytes.resize(24 + 64 * INTERVALS, 0);
        Table::parse(&bytes).unwrap()
    }

    #[test]
    fn checks_binary_layout_and_finiteness() {
        let mut good = zeros(b"HX16MOD1", 8, 730);
        assert!(Model::parse(&good).is_ok());
        assert!(Model::parse(&good[1..]).is_err());
        assert!(Model::parse(&good[..good.len() - 1]).is_err());
        good[12..20].copy_from_slice(&f64::NAN.to_le_bytes());
        assert!(Model::parse(&good).is_err());
        assert!(Table::parse(&good).is_err());
        assert!(unpack(&[0, 1]).is_err());
    }

    #[test]
    fn checks_boundary_domain_and_frames() {
        let table = dummy_table();
        assert_eq!(table.forces(-1.0), table.forces(0.0));
        assert!(table.forces(5.0).is_ok());
        assert!(table.forces(5.0001).is_err());
        let model = Model::parse(&zeros(b"HX16MOD1", 16, 858)).unwrap();
        for frames in [vec![], vec![0.0; 15], vec![f64::NAN; 16]] {
            assert!(model.infer(&table, &frames, |_| {}).is_err());
        }
    }

    #[test]
    fn transmits_one_step_later_and_resets() {
        let table = dummy_table();
        let mut model = Model::parse(&zeros(b"HX16MOD1", 8, 730)).unwrap();
        model.win[0] = 1.0;
        model.w[0][1] = 0.5;
        model.out[H + 1][0] = 1.0;
        let mut frames = [0.0; 16];
        frames[0] = 1.0;
        let mut wire = Vec::new();
        let z = model.infer(&table, &frames, |m| wire.push(*m)).unwrap();
        assert_eq!(wire.len(), 2);
        assert!(wire[0][0] > 0.0 && wire[0][1] == 0.0);
        assert!(wire[1][1] > 0.0 && z[0] == wire[1][1]);
        assert_eq!(model.infer(&table, &[0.0; 8], |_| {}).unwrap(), [0.0; K]);
    }
}
