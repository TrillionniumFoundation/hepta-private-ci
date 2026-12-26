//! Independent streaming replay of the learned continuation policy and four heads.
//! It returns a root decision before reading any paid input. A response can
//! only supply the requested channel. No target or reward is part of the ABI.
#![forbid(unsafe_code)]

use hcsn_qvi::LOW;
use hcsn_qvi::Model;
use hcsn_qvi::PARAMETERS;
use hcsn_qvi::SPAN;
use hcsn_qvi::State;
use std::io;
use std::io::Read;
use std::io::Write;

type Outcome<T> = Result<T, Box<dyn std::error::Error>>;
const COUNT: usize = 61660;
const CHANGE: f64 = 1.0 - 0.98125 * 0.98125 * 0.98125 * 0.98125;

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
    root: Layer<'a>,
    child: Layer<'a>,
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
        let a = Layer::load(&mut w, 260, 96);
        let b = Layer::load(&mut w, 96, 64);
        let norm = Layer::load(&mut w, 1, 64);
        let drive = Layer::load(&mut w, 64, 5);
        let root = Layer::load(&mut w, 8, 3);
        let child = Layer::load(&mut w, 18, 5);
        let predict = Layer::load(&mut w, 72, 64);
        let text = Layer::load(&mut w, 64, 1);
        let audio = Layer::load(&mut w, 64, 64);
        let visual = Layer::load(&mut w, 64, 320);
        let (p, adapter) = w.split_at(76);
        assert_eq!(adapter.len(), 48);
        Self {
            a,
            b,
            norm,
            drive,
            root,
            child,
            predict,
            text,
            audio,
            visual,
            p,
            adapter,
        }
    }
    fn encode(&self, mut x: Vec<f64>, grant: usize) -> Outcome<(Vec<f64>, [f64; 5])> {
        if x.len() != 257
            || x.iter().any(|u| u.abs() > 5.0)
            || ![-1.0, 0.0, 1.0].contains(&x[256])
            || grant > 2
        {
            return Err("observation domain".into());
        }
        x.extend((0..3).map(|i| f64::from(i == grant)));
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
    fn reply(
        &self,
        output: &mut impl Write,
        mut h: Vec<f64>,
        state: &State,
        scores: Vec<f64>,
    ) -> Outcome<usize> {
        h.extend(normalized(state));
        let latent: Vec<_> = self.predict.apply(&h).into_iter().map(silu).collect();
        let mut best = 0;
        for (i, v) in scores.iter().enumerate() {
            if *v > scores[best] {
                best = i;
            }
        }
        let mut out = Vec::with_capacity(791);
        out.extend(scores);
        out.push(best as f64);
        out.extend(self.text.apply(&latent));
        out.extend(
            self.audio.apply(&latent).into_iter().map(
                |v| {
                    if v > 20.0 { v } else { v.exp().ln_1p() }
                },
            ),
        );
        out.extend(
            self.visual
                .apply(&latent)
                .into_iter()
                .map(|v| 0.12 * v.tanh()),
        );
        out.extend(state.boundary);
        out.extend(state.active.iter().flatten().copied());
        out.extend(state.age.iter().flatten().copied());
        out.extend(state.escape);
        if out.iter().any(|x| !x.is_finite()) {
            return Err("nonfinite response".into());
        }
        for v in out {
            output.write_all(&v.to_le_bytes())?;
        }
        output.flush()?;
        Ok(best)
    }
}

#[cfg(not(shared_portfolio))]
fn main() -> Outcome<()> {
    let mut input = io::BufReader::new(io::stdin().lock());
    let mut output = io::BufWriter::new(io::stdout().lock());
    let mut magic = [0u8; 8];
    input.read_exact(&mut magic)?;
    if magic != *b"NDUJ0001" {
        return Err("wire version".into());
    }
    let mut count = [0u8; 4];
    input.read_exact(&mut count)?;
    let n = u32::from_le_bytes(count);
    if !(1..=4096).contains(&n) {
        return Err("count".into());
    }
    let w = vector(&mut input, COUNT)?;
    let net = Network::load(&w);
    for _ in 0..n {
        let x = vector(&mut input, 257)?;
        let letter = x[256];
        let (memory, drive) = net.encode(x, 0)?;
        let model = net.initial(drive)?;
        let state = advance(
            &model,
            model.initial_state().map_err(|_| "invalid initial law")?,
            drive,
        )?;
        let f = normalized(&state);
        let first = net.reply(&mut output, memory, &state, net.root.apply(&f))?;
        if first != 0 {
            let mut receipt = [0u8; 1];
            input.read_exact(&mut receipt)?;
            if receipt[0] as usize != first {
                return Err("incorrect paid channel".into());
            }
            let y = vector(&mut input, 257)?;
            if y[256] != letter {
                return Err("text disclosure changed".into());
            }
            let (h, delta) = net.encode(y, first)?;
            let after = advance(&model, state, delta)?;
            let mut fields = f.to_vec();
            fields.extend(
                normalized(&after)
                    .iter()
                    .zip(f)
                    .map(|(v, u)| (v - u) / CHANGE),
            );
            fields.extend([f64::from(first == 1), f64::from(first == 2)]);
            net.reply(&mut output, h, &after, net.child.apply(&fields))?;
        }
    }
    if input.read(&mut [0u8; 1])? != 0 {
        return Err("trailing input".into());
    }
    Ok(())
}

#[cfg(shared_portfolio)]
include!("shared/session.rs");
