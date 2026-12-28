//! Boundary-inclusive, Linux/libm extension of the frozen R22 value channels.
//! The physical parameter box is unchanged; only log-distance extends to zero.
use crate::baseline;
use crate::dual::Dual;
use std::error::Error;

pub type Result<T> = std::result::Result<T, Box<dyn Error>>;
pub const INTERFACE: f64 = 0.005;
const NODES: [f64; 8] = [
    0.0950125098376374405,
    0.281603550779258915,
    0.458016777657227370,
    0.617876244402643771,
    0.755404408355002999,
    0.865631202387831755,
    0.944575023073232600,
    0.989400934991649939,
];
const WEIGHTS: [f64; 8] = [
    0.189450610455068641,
    0.182603415044923639,
    0.169156519395002647,
    0.149595988816576708,
    0.124628971255534071,
    0.0951585116824926053,
    0.0622535239386474565,
    0.0271524594117541762,
];
#[link(name = "m")]
unsafe extern "C" {
    fn erfc(value: f64) -> f64;
}

fn cdf(x: Dual) -> Dual {
    // Safety: erfc has the scalar C double ABI and no pointer arguments.
    let value = unsafe { erfc(-x.v / std::f64::consts::SQRT_2) / 2.0 };
    let density = (-0.5 * x.v * x.v).exp() / (2.0 * std::f64::consts::PI).sqrt();
    Dual {
        v: value,
        g: x.g.map(|t| density * t),
    }
}

struct Model {
    boundary: Dual,
    delta: Dual,
    diffusion: Dual,
    eta: Dual,
    gamma: Dual,
    a: Dual,
    zq: Dual,
    s: Dual,
    recovery: Dual,
    coupon_value: Dual,
    discounted_principal_gap: Dual,
    boundary_flow: Dual,
}
impl Model {
    fn first_hit(&self, x: Dual) -> (Dual, Dual) {
        let f = cdf(-x / self.s - self.a * self.s)
            + (-2.0 * self.a * x).exp() * cdf(-x / self.s + self.a * self.s);
        let g = ((-self.a + self.zq) * x).exp() * cdf(-x / self.s - self.zq * self.s)
            + ((-self.a - self.zq) * x).exp() * cdf(-x / self.s + self.zq * self.s);
        (f, g)
    }
    fn flow(&self, x: Dual) -> Dual {
        let (f, g) = self.first_hit(x);
        self.boundary_flow + self.delta * self.boundary * x.exp_m1()
            - self.discounted_principal_gap * (f - 1.0)
            + (self.recovery - self.coupon_value) * (g - 1.0)
    }
    fn equity(&self, x: Dual) -> Dual {
        let mut integral = Dual::constant(0.0);
        for (node, weight) in NODES.iter().zip(WEIGHTS) {
            for t in [(1.0 - node) / 2.0, (1.0 + node) / 2.0] {
                let distance = x * (1.0 - t);
                let kernel =
                    (-self.gamma * distance).exp() * ((self.eta + self.gamma) * distance).exp_m1();
                integral = integral + weight * kernel * self.flow(x * t);
            }
        }
        -x * integral / (2.0 * self.diffusion * (self.eta + self.gamma))
    }
}

/// Return boundary, equity, hit probability, discounted hit and debt, with the
/// same ten tangent coordinates as R22. Negative distances remain rejected.
pub fn evaluate(values: [f64; 10]) -> Result<[Dual; 5]> {
    let distance = values[9];
    if !distance.is_finite() || !(0.0..=0.6).contains(&distance) {
        return Err("log-distance outside boundary-inclusive profile".into());
    }
    if distance > INTERFACE {
        return baseline::evaluate(values);
    }
    // R22 validates every physical coordinate and the admissibility condition.
    // Its boundary is independent of the chosen continuation-state coordinate.
    let mut reference = values;
    reference[9] = INTERFACE;
    let boundary = baseline::evaluate(reference)?[0];
    let [
        r,
        delta,
        alpha,
        tax,
        coupon,
        principal,
        sigma,
        liquidity,
        maturity,
        x,
    ] = std::array::from_fn(|i| Dual::variable(values[i], i));
    let s2 = sigma * sigma;
    let diffusion = s2 / 2.0;
    let rate = r + liquidity;
    let a = (r - delta - diffusion) / s2;
    let z = (a * a + 2.0 * r / s2).sqrt();
    let eta = if a.v >= 0.0 {
        2.0 * r / (s2 * (z + a))
    } else {
        z - a
    };
    let gamma = 2.0 * r / (s2 * eta);
    let recovery = alpha * boundary / maturity;
    let coupon_value = coupon / maturity / rate;
    let model = Model {
        boundary,
        delta,
        diffusion,
        eta,
        gamma,
        a,
        zq: (a * a + 2.0 * rate / s2).sqrt(),
        s: sigma * maturity.sqrt(),
        recovery,
        coupon_value,
        discounted_principal_gap: (-rate * maturity).exp() * (principal / maturity - coupon_value),
        boundary_flow: delta * boundary - (1.0 - tax) * coupon + recovery - principal / maturity,
    };
    let (f, g) = model.first_hit(x);
    let debt = recovery
        + model.discounted_principal_gap * (1.0 - f)
        + (recovery - coupon_value) * (g - 1.0);
    let outputs = [boundary, model.equity(x), f, g, debt];
    if outputs
        .iter()
        .any(|output| !output.v.is_finite() || output.g.iter().any(|tangent| !tangent.is_finite()))
    {
        return Err("nonfinite boundary-inclusive value or tangent".into());
    }
    Ok(outputs)
}
