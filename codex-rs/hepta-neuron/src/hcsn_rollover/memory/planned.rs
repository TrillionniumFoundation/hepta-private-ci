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
        let mut path = [0.0; ENTRY];
        for value in &mut path {
            let u = self.prescribe(estimate.s, estimate.h, target)?;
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
        let residual = |x: f64| -> Result<f64, Error> {
            let (mut prior, mut h) = (s, slow);
            for next in prefix(x) {
                h = RHO * h + NU * self.channels(0.5 * (prior + next))?.risk;
                prior = next;
            }
            // Midpoints 11..=65 are x. The final targets are 0.4*x and 0.
            let h65 = retention * h + (1.0 - retention) * self.channels(x)?.risk;
            let h66 = RHO * h65 + NU * self.channels(0.7 * x)?.risk;
            Ok(RHO * h66 + NU * self.channels(0.2 * x)?.risk - rest)
        };

        let (mut lo, mut hi) = (LOW, HIGH);
        if !(residual(lo)? > 0.0 && residual(hi)? < 0.0) {
            return Err(Error::State);
        }
        for _ in 0..27 {
            let mid = 0.5 * (lo + hi);
            if residual(mid)? > 0.0 {
                lo = mid;
            } else {
                hi = mid;
            }
        }
        let x = 0.5 * (lo + hi);
        if !(-1e-8..=1e-8).contains(&residual(x)?) {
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
