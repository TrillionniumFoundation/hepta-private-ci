//! A certificate for the actual rounded, normalized native solver matrix A.
//! B=(exact Q48 data Gram / 2^48 + exact binary64 lambda I)/exact scale is SPD.
//! A=B+E; K>=||B^-1||inf and K||E||inf<1 bound A^-1 by the Neumann theorem.
//! This does not silently claim an exact original-data ridge solution.
use crate::interval::matrix_norm;
use crate::interval::Interval;
use crate::moments::Moments;
#[derive(Debug)]
pub struct Certificate {
    pub scale: f64,
    pub inverse_b_upper: f64,
    pub error_norm_upper: f64,
    pub alpha_upper: f64,
    pub inverse_a_upper: f64,
    pub norm_lower: f64,
    pub norm_upper: f64,
    pub condition_upper: f64,
    pub residual_upper: Vec<f64>,
    pub denominator_lower: Vec<f64>,
    pub relative_upper: Vec<f64>,
}
pub fn certify(
    moments: &Moments,
    lambda: f64,
    scale: f64,
    a: &[f64],
    h: &[f64],
    weights: &[f64],
) -> Option<Certificate> {
    let (p, k, g, _) = moments.exact();
    if !lambda.is_finite()
        || lambda <= 0.0
        || lambda > 1e6
        || !scale.is_finite()
        || scale <= 0.0
        || a.len() != p * p
        || h.len() != p * k
        || weights.len() != p * k
        || a.iter().chain(h).chain(weights).any(|v| !v.is_finite())
    {
        return None;
    }
    // All quantities are outwards. Overflow or an inconclusive bound is fallback.
    let inverse_b_upper = ((p as f64 * scale).next_up() / lambda).next_up();
    if !inverse_b_upper.is_finite() {
        return None;
    }
    let mut error_norm_upper: f64 = 0.0;
    for i in 0..p {
        let mut row: f64 = 0.0;
        for j in 0..p {
            let mut b = Interval::q48(g[i * p + j]);
            if i == j {
                b = b.add(Interval::point(lambda));
            }
            b = b.div_positive(scale);
            let error = b.sub(Interval::point(a[i * p + j]));
            if !error.finite() {
                return None;
            }
            row = (row + error.abs_upper()).next_up();
        }
        error_norm_upper = error_norm_upper.max(row);
    }
    let alpha_upper = (inverse_b_upper * error_norm_upper).next_up();
    let denominator = (1.0 - alpha_upper).next_down();
    if !alpha_upper.is_finite() || denominator <= 0.0 {
        return None;
    }
    let inverse_a_upper = (inverse_b_upper / denominator).next_up();
    let norm = matrix_norm(a, p);
    let condition_upper = (norm.hi * inverse_a_upper).next_up();
    if !norm.finite() || !condition_upper.is_finite() || condition_upper > 1e6 {
        return None;
    }
    let mut residual_upper = Vec::with_capacity(k);
    let mut denominator_lower = Vec::with_capacity(k);
    let mut relative_upper = Vec::with_capacity(k);
    for row in 0..k {
        let w = &weights[row * p..(row + 1) * p];
        let expected = &h[row * p..(row + 1) * p];
        let wnorm = w.iter().map(|x| x.abs()).fold(0.0, f64::max);
        let hnorm = expected.iter().map(|x| x.abs()).fold(0.0, f64::max);
        if wnorm == 0.0 && hnorm == 0.0 {
            residual_upper.push(0.0);
            denominator_lower.push(0.0);
            relative_upper.push(0.0);
            continue;
        }
        let mut numerator: f64 = 0.0;
        for i in 0..p {
            let mut dot = Interval::point(0.0);
            for j in 0..p {
                dot = dot.add(Interval::point(a[i * p + j]).mul(w[j]));
            }
            let defect = dot.sub(Interval::point(expected[i]));
            if !defect.finite() {
                return None;
            }
            numerator = numerator.max(defect.abs_upper());
        }
        let denom = norm.mul(wnorm).add(Interval::point(hnorm)).lo;
        if !denom.is_finite() || denom <= 0.0 {
            return None;
        }
        let relative = (numerator / denom).next_up();
        if !relative.is_finite() || (relative * 1e10).next_up() > 1.0 {
            return None;
        }
        residual_upper.push(numerator);
        denominator_lower.push(denom);
        relative_upper.push(relative);
    }
    Some(Certificate {
        scale,
        inverse_b_upper,
        error_norm_upper,
        alpha_upper,
        inverse_a_upper,
        norm_lower: norm.lo,
        norm_upper: norm.hi,
        condition_upper,
        residual_upper,
        denominator_lower,
        relative_upper,
    })
}
