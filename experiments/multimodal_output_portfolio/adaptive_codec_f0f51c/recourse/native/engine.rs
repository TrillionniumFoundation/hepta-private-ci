//! Causal nine-sentence inference with two ordered grants and a common Hepta state.
//! The controller receives no candidate word or unpurchased channel in a decision.
#![forbid(unsafe_code)]

use hcsn_qvi::Model;
use hcsn_qvi::State;
use hcsn_qvi::LOW;
use hcsn_qvi::PARAMETERS;
use hcsn_qvi::SPAN;
use std::io;
use std::io::Read;
use std::io::Write;

type Outcome<T> = Result<T, Box<dyn std::error::Error>>;
const COUNT: usize = 62538;
fn vector(input: &mut impl Read, n: usize) -> Outcome<Vec<f64>> {
    let mut bytes = vec![0u8; 8 * n];
    input.read_exact(&mut bytes)?;
    let values: Vec<_> = bytes
        .chunks_exact(8)
        .map(|v| f64::from_le_bytes(v.try_into().expect("complete scalar")))
        .collect();
    if values.iter().any(|v| !v.is_finite() || v.abs() > 1.0e4) {
        return Err("invalid finite scalar".into());
    }
    Ok(values)
}

struct Layer<'a> {
    w: &'a [f64],
    b: &'a [f64],
}

impl<'a> Layer<'a> {
    fn load(rest: &mut &'a [f64], dim: usize, outputs: usize) -> Self {
        let (w, remain) = rest.split_at(dim * outputs);
        let (b, remain) = remain.split_at(outputs);
        *rest = remain;
        Self { w, b }
    }

    fn apply(&self, x: &[f64]) -> Vec<f64> {
        assert_eq!(self.w.len(), x.len() * self.b.len());
        self.w
            .chunks_exact(x.len())
            .zip(self.b)
            .map(|(row, b)| row.iter().zip(x).fold(*b, |s, (w, v)| s + w * v))
            .collect()
    }
}

struct Network<'a> {
    a: Layer<'a>,
    b: Layer<'a>,
    norm: Layer<'a>,
    drive: Layer<'a>,

    predict: Layer<'a>,
    text: Layer<'a>,
    audio: Layer<'a>,
    visual: Layer<'a>,
    p: &'a [f64],
    adapter: &'a [f64],
}

fn silu(v: f64) -> f64 {
    v / (1.0 + (-v).exp())
}

fn normalized(s: &State) -> [f64; 8] {
    s.boundary.map(|x| 2.0 * (x - LOW) / SPAN - 1.0)
}

fn advance(model: &Model, mut s: State, x: [f64; 5]) -> Outcome<State> {
    for _ in 0..4 {
        s = model.step(&s, x).map_err(|_| "QVI step")?.state;
    }
    Ok(s)
}

impl<'a> Network<'a> {
    fn load(mut w: &'a [f64]) -> Self {
        assert_eq!(w.len(), COUNT);
        let a = Layer::load(&mut w, 265, 96);
        let b = Layer::load(&mut w, 96, 64);
        let norm = Layer::load(&mut w, 1, 64);
        let drive = Layer::load(&mut w, 64, 5);

        let predict = Layer::load(&mut w, 72, 64);
        let text = Layer::load(&mut w, 64, 9);
        let audio = Layer::load(&mut w, 64, 64);
        let visual = Layer::load(&mut w, 64, 320);
        let (p, adapter) = w.split_at(76);
        assert_eq!(adapter.len(), 48);
        Self {
            a,
            b,
            norm,
            drive,

            predict,
            text,
            audio,
            visual,
            p,
            adapter,
        }
    }
    fn encode(&self, mut x: Vec<f64>, grant: u8, mask: u8) -> Outcome<(Vec<f64>, [f64; 5])> {
        if x.len() != 260
            || x.iter().any(|u| u.abs() > 5.0)
            || x[256..].iter().any(|v| ![0.0, 1.0].contains(v))
            || x[256..].iter().sum::<f64>() > 1.0
            || mask > 3
            || grant & mask != grant
            || grant > 2
        {
            return Err("observation domain".into());
        }
        x.extend((0..3).map(|i| f64::from(i == grant)));
        x.extend([f64::from(mask & 1), f64::from(mask >> 1)]);
        let first: Vec<_> = self.a.apply(&x).into_iter().map(silu).collect();
        let mut h = self.b.apply(&first);
        let mean = h.iter().sum::<f64>() / 64.0;
        let var = h.iter().map(|v| (v - mean).powi(2)).sum::<f64>() / 64.0;
        for (i, v) in h.iter_mut().enumerate() {
            *v = (*v - mean) / (var + 1.0e-5).sqrt() * self.norm.w[i] + self.norm.b[i];
        }
        let u: [f64; 5] = self.drive.apply(&h).try_into().expect("drive size");
        Ok((h, u.map(f64::tanh)))
    }
    fn initial(&self, x: [f64; 5]) -> Outcome<Model> {
        let mut p = [0.0; PARAMETERS];
        p[..76].copy_from_slice(self.p);
        for (i, q) in self.adapter.chunks_exact(6).enumerate() {
            p[68 + i] += q[..5].iter().zip(x).map(|(v, k)| v * k).sum::<f64>() + q[5];
        }
        Model::from_parameters(p).map_err(|_| "invalid QVI parameters".into())
    }
}

include!("owner.rs");
