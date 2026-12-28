//! Stable local evaluation of the full He--Xiong equity ODE, not a proxy call.
//!
//! In x=log(V/B), (sigma^2/2)E'' + a*sigma^2*E' - r*E + n(x)=0.
//! Matching/pasting give E(0)=E'(0)=0. Differentiating that ODE determines
//! the ten Taylor coefficients; all arithmetic retains physical-parameter AD.
//! A quintic blend matches the existing A7 evaluator through second order.
//! Accuracy is checked on the registered profile, not claimed globally.
use super::Hx;
use super::cdf;
use super::density;
use crate::dual::Dual;

fn hit_derivatives(model: &Hx, k: Dual, argument: Dual) -> [Dual; 9] {
    // T=exp(k*x)Phi(argument-x/s), T'=k*T-U/s, where
    // U=exp(k*x)phi(argument-x/s) and U'=(k+argument/s-x/s^2)U.
    // This recurrence avoids binomial coefficients and powers in high orders.
    let mut derivatives = [Dual::constant(0.0); 9];
    derivatives[0] = cdf(argument);
    let mut previous = Dual::constant(0.0);
    let mut current = density(argument);
    for order in 0..8 {
        derivatives[order + 1] = k * derivatives[order] - current / model.s;
        let next =
            (k + argument / model.s) * current - order as f64 * previous / (model.s * model.s);
        previous = current;
        current = next;
    }
    derivatives
}

fn taylor(model: &Hx, x: Dual, r: Dual, flow0: Dual) -> Dual {
    let f1 = hit_derivatives(model, Dual::constant(0.0), -model.a * model.s);
    let f2 = hit_derivatives(model, -2.0 * model.a, model.a * model.s);
    let g1 = hit_derivatives(model, -model.a + model.zt, -model.zt * model.s);
    let g2 = hit_derivatives(model, -model.a - model.zt, model.zt * model.s);
    let recovery = model.alpha * model.b / model.m - model.c / model.rate;
    let mut e = [Dual::constant(0.0); 11];
    for order in 0..9 {
        let flow = if order == 0 {
            flow0
        } else {
            model.delta * model.b - model.discount * model.q * (f1[order] + f2[order])
                + recovery * (g1[order] + g2[order])
        };
        e[order + 2] =
            2.0 * r / model.s2 * e[order] - 2.0 * model.a * e[order + 1] - 2.0 * flow / model.s2;
    }
    let mut value = Dual::constant(0.0);
    let mut factorial = 3_628_800.0; // 10!
    for order in (2..=10).rev() {
        value = value * x + e[order] / factorial;
        factorial /= order as f64;
    }
    x * x * value
}

pub(super) fn evaluate(model: &Hx, x: Dual, r: Dual, flow0: Dual) -> Dual {
    let abs_a = if model.a.v >= 0.0 { model.a } else { -model.a };
    let candidates = [
        // The registered box has s >= 0.15*sqrt(0.5), so x/s < 0.048
        // throughout this interval. A7 subtraction at smaller x can swamp
        // finite perturbations even while its AD tangent remains accurate.
        Dual::constant(0.005),
        0.05 * model.s,
        0.125 / (1.0 + abs_a + model.zt),
    ];
    let limit = candidates
        .into_iter()
        .min_by(|left, right| left.v.total_cmp(&right.v))
        .expect("three finite transition limits");
    if x.v <= 0.5 * limit.v {
        return taylor(model, x, r, flow0);
    }
    if x.v >= limit.v {
        return model.equity(x);
    }
    let u = 2.0 * x / limit - 1.0;
    let weight = u * u * u * (10.0 + u * (-15.0 + 6.0 * u));
    (1.0 - weight) * taylor(model, x, r, flow0) + weight * model.equity(x)
}
