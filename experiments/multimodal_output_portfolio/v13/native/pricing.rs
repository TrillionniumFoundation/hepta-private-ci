//! Pre-admitted FCFS requests. The optional price is utility per microsecond.
//! No estimates of future observations or service outcomes enter the gate.
use super::engine::{Controller, Mode, Reader, Response, Step, D, N};
use std::io::{Error, ErrorKind::InvalidData, Result};

pub struct PriceGate {
    pub model: Controller,
    bounds: Vec<([f64; N], [f64; N])>,
}

fn invalid() -> Error {
    Error::new(InvalidData, "invalid quote or bound")
}

impl PriceGate {
    pub fn load(pack: &[u8]) -> Result<Self> {
        let mut r = Reader(pack);
        if &r.bytes::<8>()? != b"HCBATCH1" {
            return Err(invalid());
        }
        let mut bounds = Vec::with_capacity(N);
        for _ in 0..N {
            let (mut lower, mut upper) = ([0.; N], [0.; N]);
            for v in lower.iter_mut().chain(upper.iter_mut()) {
                *v = f64::from_le_bytes(r.bytes()?);
                if !(0.135..=1.000000000001).contains(v) {
                    return Err(invalid());
                }
            }
            if (0..N).any(|i| lower[i] > upper[i] + 1e-12) {
                return Err(invalid());
            }
            bounds.push((lower, upper));
        }
        Ok(Self {
            model: Controller::load(r.0)?,
            bounds,
        })
    }

    pub fn needs_solve(&self, p: &[f64; N], pending: usize, premium: f64) -> Result<bool> {
        if !premium.is_finite() {
            return Err(invalid());
        }
        let (mut k, mut sum) = (0, 0.);
        for (i, &v) in p.iter().enumerate() {
            if !(0.0..=1.).contains(&v) {
                return Err(invalid());
            }
            if v > p[k] {
                k = i;
            }
            sum += v;
        }
        if (sum - 1.).abs() > 1e-12 {
            return Err(invalid());
        }
        if premium <= 0. {
            return Ok(true);
        }
        let (l, u) = &self.bounds[k];
        let lower: f64 = p.iter().zip(l).map(|(w, v)| w * v).sum();
        let upper: f64 = p.iter().zip(u).map(|(w, v)| w * v).sum();
        let external = pending as f64 * (-2.0f64).exp();
        let slack = lower - upper + (2. * premium).exp_m1() * (lower + external);
        Ok(slack < 1e-12)
    }

    pub fn run<F: FnMut(usize) -> bool>(
        &self,
        input: &[f32; D],
        pending: usize,
        premium: f64,
        step: Step,
        attempt: F,
    ) -> Result<Response> {
        let p = self.model.posterior(input)?;
        let mode = if self.needs_solve(&p, pending, premium)? {
            Mode::Exact
        } else {
            Mode::Static
        };
        let chosen = self.model.plan(&p, mode, step)?;
        self.model.deliver(chosen, step, attempt)
    }
}
