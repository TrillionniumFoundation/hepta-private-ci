//! Fused two-step Hepta encoder for the fixed V12 checkpoint.
//! Float32 observations and trained parameters, widened before accumulation.
use super::{Reader, D, HEAD, N};
use std::io::Result;

const H: usize = 12;
type Hidden = [f64; H];

#[link(name = "m")]
extern "C" {
    fn erfc(x: f64) -> f64;
}

fn sigmoid(x: f64) -> f64 {
    (1.0 + (-x).exp()).recip()
}

fn linear<const A: usize, const B: usize>(
    weights: &[[f64; A]; B],
    x: &[f64; A],
    bias: &[f64; B],
) -> [f64; B] {
    std::array::from_fn(|j| weights[j].iter().zip(x).map(|(w, v)| w * v).sum::<f64>() + bias[j])
}

struct State {
    context: Hidden,
    voltage: Hidden,
    adaptation: Hidden,
    event: Hidden,
}

pub(super) struct Encoder {
    tables: Vec<[f64; N]>,
    embed: [[f64; 16]; H],
    embed_bias: Hidden,
    // Export folds softplus, epsilon and the fixed half-step into static terms.
    diffusion: Hidden,
    recovery: Hidden,
    regeneration: Hidden,
    adaptation: Hidden,
    retain: Hidden,
    keep: Hidden,
    boundary: Hidden,
    bias: Hidden,
    drift: [Hidden; H],
    gates: [[f64; 2 * H]; 2 * H],
    gates_bias: [f64; 2 * H],
    cin: [Hidden; H],
    cin_bias: Hidden,
    cs: [Hidden; H],
    out: [Hidden; H],
    norm: Hidden,
    norm_bias: Hidden,
    scale: [Hidden; 4],
    scale_bias: [f64; 4],
}

impl Encoder {
    pub(super) fn load(r: &mut Reader) -> Result<Self> {
        Ok(Self {
            tables: r.rows(D)?,
            embed: r.matrix()?,
            embed_bias: r.array()?,
            diffusion: r.array()?,
            recovery: r.array()?,
            regeneration: r.array()?,
            adaptation: r.array()?,
            retain: r.array()?,
            keep: r.array()?,
            boundary: r.array()?,
            bias: r.array()?,
            drift: r.matrix()?,
            gates: r.matrix()?,
            gates_bias: r.array()?,
            cin: r.matrix()?,
            cin_bias: r.array()?,
            cs: r.matrix()?,
            out: r.matrix()?,
            norm: r.array()?,
            norm_bias: r.array()?,
            scale: r.matrix()?,
            scale_bias: r.array()?,
        })
    }

    fn step(&self, h: &mut Hidden, state: &mut State) {
        let mean = h.iter().sum::<f64>() / H as f64;
        let var = h.iter().map(|x| (x - mean).powi(2)).sum::<f64>() / H as f64;
        let inv_std = (var + 1e-5).sqrt().recip();
        let signal: Hidden =
            std::array::from_fn(|i| (h[i] - mean) * inv_std * self.norm[i] + self.norm_bias[i]);
        let mut cat = [0.; 2 * H];
        cat[..H].copy_from_slice(&signal);
        cat[H..].copy_from_slice(&state.context);
        let gates = linear(&self.gates, &cat, &self.gates_bias).map(sigmoid);
        let drift = linear(&self.drift, &signal, &[0.; H]);
        let candidate = linear(&self.cin, &signal, &self.cin_bias);
        let recurrent = linear(&self.cs, &state.context, &[0.; H]);
        for i in 0..H {
            let v = state.voltage[i];
            let mu = self.bias[i] + drift[i].tanh() - self.recovery[i] * gates[i] * v
                + self.regeneration[i] * gates[i + H] * state.event[i]
                - state.adaptation[i];
            let d = self.boundary[i] - v;
            let sig = self.diffusion[i];
            // sqrt(2*dt) = 1. Direct reflection formula is safe in this
            // checkpoint's two-step range. This is not the general log-CDF kernel.
            let (event, image) = if d > 0.0 {
                // SAFETY: C libm erfc is total on f64, no pointers.
                let (base, reflected) = unsafe {
                    (
                        0.5 * erfc((d - 0.5 * mu) / sig),
                        0.5 * erfc((d + 0.5 * mu) / sig),
                    )
                };
                let image = reflected * (2.0 * mu * d / (sig * sig)).exp();
                ((base + image).min(1.), image)
            } else {
                (1., 0.)
            };
            state.voltage[i] = (v + 0.5 * mu) * (1. - event) - 2. * d.max(0.) * image;
            state.adaptation[i] = state.adaptation[i] * self.retain[i] + self.adaptation[i] * event;
            state.event[i] = event;
            let keep = (1. - event) * self.keep[i];
            state.context[i] =
                keep * state.context[i] + (1. - keep) * (candidate[i] + recurrent[i]).tanh();
        }
        *h = linear(&self.out, &state.context, h);
    }

    pub(super) fn posterior(&self, input: &[f32; D]) -> [f64; N] {
        let mut evidence = [[0.; N]; 4];
        let mut features = [0.; 16];
        for m in 0..4 {
            let n = (HEAD[m + 1] - HEAD[m]) as f64;
            let mut length = 0.;
            let d = &mut evidence[m];
            for i in HEAD[m]..HEAD[m + 1] {
                let x = f64::from(input[i]);
                length += x * x;
                for (dst, z) in d.iter_mut().zip(&self.tables[i]) {
                    *dst += (x - z) * (x - z);
                }
            }
            let (mut best, mut next) = (f64::INFINITY, f64::INFINITY);
            for &x in d.iter() {
                next = next.min(x.max(best));
                best = best.min(x);
            }
            features[4 * m..4 * m + 4].copy_from_slice(&[
                f64::from(length > 0.),
                (best / n).sqrt(),
                (next / n).sqrt(),
                (length / n).sqrt(),
            ]);
            // A dropped channel carries presence features but no likelihood.
            if length > 0. {
                let base = (best / n + 0.002).ln();
                for v in d.iter_mut() {
                    *v = -0.5 * n * ((*v / n + 0.002).ln() - base);
                }
            } else {
                d.fill(0.);
            }
        }
        let mut h = linear(&self.embed, &features, &self.embed_bias).map(f64::tanh);
        let mut state = State {
            context: h,
            voltage: [0.; H],
            adaptation: [0.; H],
            event: [0.; H],
        };
        self.step(&mut h, &mut state);
        self.step(&mut h, &mut state);
        let w = linear(&self.scale, &h, &self.scale_bias).map(|x| 0.1 + 1.8 * sigmoid(x));
        let mut p: [f64; N] = std::array::from_fn(|k| (0..4).map(|m| w[m] * evidence[m][k]).sum());
        let best = p.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        for v in &mut p {
            *v = (*v - best).exp();
        }
        let total = p.iter().sum::<f64>();
        p.map(|v| v / total)
    }
}
