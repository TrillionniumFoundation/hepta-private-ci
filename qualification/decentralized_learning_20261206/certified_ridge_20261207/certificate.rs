//! Conservative certificate for statistics built by the private bounded builder.
use crate::cell_head_ridge::CellHeadRidgeError as Error;
use crate::native_baseline::RidgeSolution;
use crate::ridge::{Q, Stats};

#[derive(Clone, Copy, Debug)]
pub struct Interval {
    pub lo: f64,
    pub hi: f64,
}

impl Interval {
    pub fn point(value: f64) -> Self {
        Self {
            lo: value,
            hi: value,
        }
    }

    pub fn q48(value: i128) -> Self {
        // Builder bounds are far below i128 saturation. Division by 2^48
        // is exact here: all nonzero endpoints remain finite and normal.
        let rounded = value as f64;
        let back = rounded as i128;
        const Q48_SCALE: f64 = 281474976710656.0;
        let scale = Q48_SCALE;
        let (lo, hi) = if back == value {
            (rounded, rounded)
        } else if back < value {
            (rounded, rounded.next_up())
        } else {
            (rounded.next_down(), rounded)
        };
        Self {
            lo: lo / scale,
            hi: hi / scale,
        }
    }

    pub fn add(self, rhs: Self) -> Self {
        Self {
            lo: (self.lo + rhs.lo).next_down(),
            hi: (self.hi + rhs.hi).next_up(),
        }
    }

    pub fn sub(self, rhs: Self) -> Self {
        Self {
            lo: (self.lo - rhs.hi).next_down(),
            hi: (self.hi - rhs.lo).next_up(),
        }
    }

    pub fn mul_point(self, value: f64) -> Self {
        // Only an exactly-zero operand permits this shortcut. A nonzero
        // multiplication that rounds to zero must retain outward endpoints.
        if value == 0.0 {
            return Self::point(0.0);
        }
        let (lo, hi) = if value > 0.0 {
            (self.lo * value, self.hi * value)
        } else {
            (self.hi * value, self.lo * value)
        };
        Self {
            lo: lo.next_down(),
            hi: hi.next_up(),
        }
    }

    pub fn absolute_upper(self) -> f64 {
        self.lo.abs().max(self.hi.abs())
    }
}

pub struct Certified {
    pub solution: RidgeSolution,
    pub numerator_bounds: Vec<f64>,
    pub denominator_lower_bounds: Vec<f64>,
    pub relative_bounds: Vec<f64>,
}

pub fn certify(stats: &Stats, weights: &[f64]) -> Result<Option<Certified>, Error> {
    let (p, k, lambda, gram, rhs) = stats.exact();
    if weights.len() != p * k || weights.iter().any(|v| !v.is_finite()) {
        return Err(Error::Numerical);
    }
    let norm_q48 = gram
        .chunks_exact(p)
        .map(|r| r.iter().map(|v| v.abs()).sum::<i128>())
        .max()
        .unwrap();
    let prior_q48 = i128::from(lambda) * i128::from(Q);
    // G=lambda I+sum xx^T is SPD by construction. ||G^-1||inf <= p/lambda.
    // The bounded builder also makes these products safely fit in i128.
    if p as i128 * norm_q48 > 1_000_000 * prior_q48 {
        return Ok(None);
    }
    let norm = Interval::q48(norm_q48);
    let condition_upper = (norm.mul_point(p as f64).hi / (lambda as f64 / Q as f64))
        .next_up()
        .min(1e6);
    let matrix: Vec<_> = gram.iter().map(|v| Interval::q48(*v)).collect();
    let mut numerator_bounds = Vec::with_capacity(k);
    let mut denominator_lower_bounds = Vec::with_capacity(k);
    let mut relative_bounds = Vec::with_capacity(k);
    for a in 0..k {
        let w = &weights[a * p..(a + 1) * p];
        let h = &rhs[a * p..(a + 1) * p];
        let mut numerator: f64 = 0.0;
        for i in 0..p {
            let mut dot = Interval::point(0.0);
            for j in 0..p {
                dot = dot.add(matrix[i * p + j].mul_point(w[j]));
            }
            let defect = dot.sub(Interval::q48(h[i]));
            if !defect.lo.is_finite() || !defect.hi.is_finite() {
                return Err(Error::Numerical);
            }
            numerator = numerator.max(defect.absolute_upper());
        }
        let w_norm = w.iter().map(|v| v.abs()).fold(0.0, f64::max);
        let h_norm = h.iter().map(|v| v.abs()).max().unwrap();
        // When the exact objective column is zero, no interval cancellation
        // or rounded zero is used as evidence: inspect original coefficients/H.
        let (denominator, relative) = if w_norm == 0.0 && h_norm == 0 {
            numerator = 0.0;
            (0.0, 0.0)
        } else {
            let denominator = norm.mul_point(w_norm).add(Interval::q48(h_norm)).lo;
            if !denominator.is_finite() || denominator <= 0.0 {
                return Err(Error::Numerical);
            }
            let relative = (numerator / denominator).next_up();
            // 10^10 is exact in binary64; outward multiplication compares
            // with the exact decimal threshold, not its rounded surrogate.
            if !relative.is_finite() || (relative * 1e10).next_up() > 1.0 {
                return Err(Error::Numerical);
            }
            (denominator, relative)
        };
        numerator_bounds.push(numerator);
        denominator_lower_bounds.push(denominator);
        relative_bounds.push(relative);
    }
    let maximum_relative_residual = relative_bounds.iter().copied().fold(0.0, f64::max);
    Ok(Some(Certified {
        solution: RidgeSolution {
            coefficients: weights.to_vec(),
            condition_estimate: condition_upper,
            maximum_relative_residual,
        },
        numerator_bounds,
        denominator_lower_bounds,
        relative_bounds,
    }))
}

pub fn trace(stats: &Stats, weights: &[f64], certificate: &Certified) -> String {
    let (p, k, lambda, gram, rhs) = stats.exact();
    let integers = |v: &[i128]| v.iter().map(|x| x.to_string()).collect::<Vec<_>>();
    let bits = |v: &[f64]| {
        v.iter()
            .map(|x| format!("{:016x}", x.to_bits()))
            .collect::<Vec<_>>()
    };
    format!(
        "{{\"schema\":\"hepta.ridge-certificate.trace.v1\",\"p\":{p},\"k\":{k},\"lambda_q24\":\"{lambda}\",\"gram_q48\":{:?},\"rhs_q48\":{:?},\"weight_bits\":{:?},\"numerator_upper_bits\":{:?},\"denominator_lower_bits\":{:?},\"relative_upper_bits\":{:?}}}\n",
        integers(gram),
        integers(rhs),
        bits(weights),
        bits(&certificate.numerator_bounds),
        bits(&certificate.denominator_lower_bounds),
        bits(&certificate.relative_bounds)
    )
}
