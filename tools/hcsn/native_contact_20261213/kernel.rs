//! Endogenous recovery and equity/aggregate-debt contact on a separate local box.
//! Quadrature reference with forward-mode analytic derivatives in FP64.
//! Floating-point rounding remains; this is not a GPU/HIA kernel.
use crate::dual::Dual;
use crate::quadrature::cdf;
use crate::quadrature::integrate;
use crate::quadrature::tail_pair;

pub const LOWER: [f64; 8] = [0.0795, 0.0198, 0.268, 6.36, 61.5, 0.228, 0.0345, 0.995];
pub const UPPER: [f64; 8] = [0.0805, 0.0202, 0.272, 6.42, 61.86, 0.232, 0.0355, 1.005];

pub fn evaluate(values: [f64; 9]) -> Result<[Dual; 4], &'static str> {
    for index in 0..8 {
        if !values[index].is_finite() || !(LOWER[index]..=UPPER[index]).contains(&values[index]) {
            return Err("physical parameter outside dual-contact profile");
        }
    }
    if !values[8].is_finite() || !(-0.1..=0.3).contains(&values[8]) {
        return Err("log-margin outside dual-contact profile [-0.1, 0.3]");
    }
    let [
        r,
        delta,
        tax,
        coupon,
        principal,
        sigma,
        liquidity,
        maturity,
        x,
    ] = std::array::from_fn(|index| Dual::variable(values[index], index));
    let s2 = sigma * sigma;
    let rate = r + liquidity;
    let a = (r - delta - s2 / 2.0) / s2;
    let z = (a * a + 2.0 * r / s2).sqrt();
    let h = (a * a + 2.0 * rate / s2).sqrt();
    let gamma = z + a;
    let eta = 2.0 * r / (s2 * gamma);
    let scale = sigma * maturity.sqrt();
    let p = principal / maturity;
    let w = coupon / (maturity * rate);
    let discount = (-rate * maturity).exp();
    let d = discount * (p - w);
    let l = (1.0 - tax) * coupon - (-rate * maturity).exp_m1() * (p - w);
    let s_flow = coupon - (-rate * maturity).exp_m1() * (p - w);
    let ur = tail_pair(z, a, scale);
    let tr = tail_pair(z, h, scale);
    let uq = tail_pair(h, a, scale);
    let tq = tail_pair(h, h, scale);
    let recovery_value =
        (s_flow / (h - a) + d * uq + w * tq) / (0.5 * s2 * (1.0 + h + a) + tq / maturity);
    // (eta-1)/delta = 2/[sigma^2*(gamma+1)] avoids a nearly equal subtraction.
    let boundary =
        (l / eta + d * ur + (w - recovery_value / maturity) * tr) * 2.0 / (s2 * (gamma + 1.0));
    let alpha = recovery_value / boundary;
    let m_infinity = s_flow / rate;
    let margin = 64.0
        * f64::EPSILON
        * (1.0 + boundary.v.abs() + recovery_value.v.abs() + principal.v + coupon.v);
    let constraints = [
        boundary - recovery_value,
        recovery_value,
        m_infinity,
        p - recovery_value / maturity,
        w - recovery_value / maturity,
        p - recovery_value / maturity + (1.0 - tax) * coupon - delta * boundary,
        p - recovery_value / maturity + coupon - (liquidity + delta) * recovery_value,
    ];
    if constraints
        .iter()
        .any(|value| !value.v.is_finite() || value.v <= margin)
    {
        return Err("dual-contact sufficient inequalities failed");
    }
    let bond = |at: Dual| {
        let f = cdf(-at / scale - a * scale) + (-2.0 * a * at).exp() * cdf(-at / scale + a * scale);
        let g = ((-a + h) * at).exp() * cdf(-at / scale - h * scale)
            + ((-a - h) * at).exp() * cdf(-at / scale + h * scale);
        w + d * (1.0 - f) + (recovery_value / maturity - w) * g
    };
    let (equity, debt) = if x.v <= 0.0 {
        // Both values AND all first derivatives meet the continuation side.
        (Dual::constant(0.0), recovery_value * x.exp())
    } else {
        let equity = -x / (z * s2)
            * integrate(|u| {
                let at = x * u;
                let gap = x - at;
                let flow = delta * boundary * at.exp() - (1.0 - tax) * coupon + bond(at) - p;
                (-gamma * gap).exp() * (2.0 * z * gap).exp_m1() * flow
            });
        let gq = h + a;
        let decay = (-gq * x).exp();
        let debt = recovery_value * decay
            + recovery_value * (1.0 + gq) / (2.0 * h) * decay * (2.0 * h * x).exp_m1()
            - x / (h * s2)
                * integrate(|u| {
                    let at = x * u;
                    let gap = x - at;
                    (-gq * gap).exp() * (2.0 * h * gap).exp_m1() * (coupon + p - bond(at))
                });
        (equity, debt)
    };
    let outputs = [boundary, alpha, equity / boundary, 1.0 - debt / m_infinity];
    if outputs
        .iter()
        .any(|out| !out.v.is_finite() || out.g.iter().any(|v| !v.is_finite()))
    {
        return Err("nonfinite dual-contact output");
    }
    Ok(outputs)
}
