//! Boundary-only communication for the fixed indexed contract with κ = .001.
//! Rates, indexing and the calibration of the equilibrium are specified in
//! experiments/hcsn_rollover_flow/moving/TRANSPORT.md. Callers supply normalized
//! quotes in matching base-load units, and control read times and initialization.
use super::Error;

// Q(x*) and Q(x*) - B on that contract, with x* = .05.
const REST: f64 = 63.584_798_781_859_67;
const UNIT: f64 = 3.972_625_579_992_836_7;
const THRESHOLD: f64 = 0.017;
const AMPLITUDE: f64 = 0.06;

/// Exponent on the RMS of the two normalized quote changes.
#[derive(Clone, Copy, Debug, PartialEq, Eq)]
pub enum Receiver {
    Eighth,
    Twelfth,
}

/// Smooth write amplitude and its derivatives with respect to the two
/// received quotes at the specified calibration, before network composition.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Write {
    pub amplitude: f64,
    pub gradient: [f64; 2],
}

/// Convert a log margin to Q = B(1 + κ b exp(x)). The permitted interval
/// covers the verified oscillator region and avoids unbounded exponentiation.
pub fn quote(margin: f64) -> Result<f64, Error> {
    if !(-8.0..=8.0).contains(&margin) {
        return Err(Error::Input);
    }
    Ok(REST + UNIT * (margin - 0.05).exp_m1())
}

impl Receiver {
    /// Evaluate a pair, including the exact zero at rest without an RMS
    /// square root. The upper input bound covers the entire sender domain
    /// with room for the stated relative read errors.
    pub fn write(self, quotes: [f64; 2]) -> Result<Write, Error> {
        if quotes
            .iter()
            .any(|q| !(0.0..=16_384.0).contains(q) || *q == 0.0)
        {
            return Err(Error::Input);
        }
        let [a, b] = quotes.map(|q| (q - REST) / UNIT);
        let p = match self {
            Self::Eighth => 4,
            Self::Twelfth => 6,
        };
        let t = (a * a + b * b) / (2.0 * THRESHOLD * THRESHOLD);
        let y = t.powi(p);
        let denom = 1.0 + y;
        let slope = AMPLITUDE * f64::from(p) * t.powi(p - 1)
            / (denom * denom * THRESHOLD * THRESHOLD * UNIT);
        Ok(Write {
            amplitude: AMPLITUDE * (y / denom),
            gradient: [a * slope, b * slope],
        })
    }
}
