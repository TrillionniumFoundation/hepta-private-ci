//! B=(exact Q48 Gram / 2^48 + exact binary64 ridge I)/exact scale is SPD.
//! For the actual rounded A=B+E, K>=||B^-1||inf and K||E||inf<1 give
//! ||A^-1||inf <= K/(1-K||E||inf). All bounds are rounded outwards.
//! The private MomentView, not a caller claim, establishes the Gram premise.

use super::super::core::MomentView;

#[path = "cell_head_ridge_interval_arithmetic.rs"]
mod arithmetic;
use arithmetic::Interval;
use arithmetic::matrix_norm;

pub(super) fn certify(
    moments: MomentView<'_>,
    ridge: f64,
    scale: f64,
    a: &[f64],
    h: &[f64],
    weights: &[f64],
) -> Option<(f64, f64)> {
    let p = moments.parent.input_width() + 1;
    let k = moments
        .objective
        .channels()
        .count(moments.parent.action_width());
    if !ridge.is_finite()
        || ridge <= 0.0
        || ridge > 1e6
        || !scale.is_finite()
        || scale <= 0.0
        || a.len() != p * p
        || h.len() != p * k
        || weights.len() != p * k
        || a.iter().chain(h).chain(weights).any(|v| !v.is_finite())
    {
        return None;
    }
    let inverse_b_upper = ((p as f64 * scale).next_up() / ridge).next_up();
    if !inverse_b_upper.is_finite() {
        return None;
    }
    let mut error_norm_upper: f64 = 0.0;
    for i in 0..p {
        let mut row: f64 = 0.0;
        for j in 0..p {
            let mut b = Interval::q48(moments.gram_q48[i * p + j]);
            if i == j {
                b = b.add(Interval::point(ridge));
            }
            let error = b.div_positive(scale).sub(Interval::point(a[i * p + j]));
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
    let mut maximum_relative: f64 = 0.0;
    for row in 0..k {
        let w = &weights[row * p..(row + 1) * p];
        let expected = &h[row * p..(row + 1) * p];
        let wnorm = w.iter().map(|x| x.abs()).fold(/*init*/ 0.0, f64::max);
        let hnorm = expected
            .iter()
            .map(|x| x.abs())
            .fold(/*init*/ 0.0, f64::max);
        if wnorm == 0.0 && hnorm == 0.0 {
            continue;
        }
        let mut numerator: f64 = 0.0;
        for i in 0..p {
            let mut dot = Interval::point(/*v*/ 0.0);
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
        maximum_relative = maximum_relative.max(relative);
    }
    Some((condition_upper, maximum_relative))
}
