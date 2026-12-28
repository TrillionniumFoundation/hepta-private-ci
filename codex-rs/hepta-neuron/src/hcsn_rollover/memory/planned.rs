//! Fast 67-step reset from experiments/hcsn_rollover_flow/reset/plan_bound.py.
//! Only the two extreme targets require implicit solves during planning.
use super::B;
use super::Calibration;
use super::Error;
use super::State;

const LOW: f64 = -0.04;
const HIGH: f64 = 0.50;
const CAP: f64 = 0.528;
const NU: f64 = 2.0 * B / (1.0 + B);
const RHO: f64 = 1.0 - NU;
const ENTRY: usize = 10;

impl Calibration {
    fn approach(&self, mut estimate: State, target: f64) -> Result<[f64; ENTRY], Error> {
        let mut path = [target; ENTRY];
        for value in &mut path {
            let u = self.prescribe(estimate.s, estimate.h, target)?;
            // Reachable endpoints stay fixed for all remaining prefix steps.
            if (-CAP..=CAP).contains(&u) {
                return Ok(path);
            }
            estimate = self.step(estimate, u.clamp(-CAP, CAP))?;
            *value = estimate.s;
        }
        if (estimate.s - target).abs() > 1e-11 {
            return Err(Error::State);
        }
        path[ENTRY - 1] = target;
        Ok(path)
    }

    pub(super) fn plan(&self, s: f64, slow: f64) -> Result<[f64; 67], Error> {
        let start = State { s, h: slow };
        let lower = self.approach(start, LOW)?;
        let upper = self.approach(start, HIGH)?;
        for (&l, &u) in lower.iter().zip(&upper) {
            if !l.is_finite() || !u.is_finite() || l > u {
                return Err(Error::State);
            }
        }

        // Until a target becomes reachable it follows the corresponding
        // saturated trajectory. Once reached, every x in this band can be held.
        let prefix =
            |x: f64| -> [f64; ENTRY] { std::array::from_fn(|i| x.clamp(lower[i], upper[i])) };
        let retention = RHO.powi(55);
        let rest = self.channels(0.0)?.risk;
        // The derivative is only for proposing a shorter search. At a knot
        // either one-sided slope is usable. A verified bracket is kept.
        let residual = |x: f64| -> Result<(f64, f64), Error> {
            let (mut prior, mut h) = (s, slow);
            let (mut prior_slope, mut dh) = (0.0, 0.0);
            for (i, next) in prefix(x).into_iter().enumerate() {
                let slope = if lower[i] < x && x < upper[i] {
                    1.0
                } else {
                    0.0
                };
                let c = self.channels(0.5 * (prior + next))?;
                h = RHO * h + NU * c.risk;
                dh = RHO * dh + 0.5 * NU * c.risk_slope * (prior_slope + slope);
                prior = next;
                prior_slope = slope;
            }
            // Midpoints 11..=65 are x. The final targets are 0.4*x and 0.
            for (weight, scale) in [(retention, 1.0), (RHO, 0.7), (RHO, 0.2)] {
                let c = self.channels(scale * x)?;
                h = weight * h + (1.0 - weight) * c.risk;
                dh = weight * dh + (1.0 - weight) * scale * c.risk_slope;
            }
            Ok((h - rest, dh))
        };

        let (mut lo, mut hi) = (LOW, HIGH);
        if !(residual(lo)?.0 > 0.0 && residual(hi)?.0 < 0.0) {
            return Err(Error::State);
        }
        let mut x = 0.0;
        let mut solved = false;
        for i in 0..56 {
            let (error, slope) = residual(x)?;
            if error.abs() <= 1e-13 {
                solved = true;
                break;
            }
            if error > 0.0 {
                lo = x;
            } else {
                hi = x;
            }
            let proposal = x - error / slope;
            x = if i < 8 && lo < proposal && proposal < hi {
                proposal
            } else {
                0.5 * (lo + hi)
            };
        }
        if !solved {
            return Err(Error::State);
        }
        let mut targets = [x; 67];
        targets[..ENTRY].copy_from_slice(&prefix(x));
        targets[65] = 0.4 * x;
        targets[66] = 0.0;
        Ok(targets)
    }
}

#[cfg(test)]
#[path = "planned_tests.rs"]
mod tests;
