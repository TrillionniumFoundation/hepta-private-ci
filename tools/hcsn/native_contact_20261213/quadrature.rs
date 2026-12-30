//! Bounded FP64 primitives for a 16-point Gauss-Legendre reference evaluator.
use crate::dual::Dual;

#[link(name = "m")]
unsafe extern "C" {
    fn erfc(value: f64) -> f64;
}

const NODES: [f64; 8] = [
    0.09501250983763744,
    0.2816035507792589,
    0.45801677765722737,
    0.6178762444026438,
    0.755404408355003,
    0.8656312023878318,
    0.9445750230732326,
    0.9894009349916499,
];
const WEIGHTS: [f64; 8] = [
    0.1894506104550685,
    0.1826034150449236,
    0.16915651939500254,
    0.14959598881657673,
    0.12462897125553403,
    0.09515851168249279,
    0.06225352393864789,
    0.027152459411754095,
];

pub fn integrate(f: impl Fn(f64) -> Dual) -> Dual {
    let mut sum = Dual::constant(0.0);
    for (node, weight) in NODES.iter().zip(WEIGHTS) {
        sum = sum + weight * (f((1.0 - node) / 2.0) + f((1.0 + node) / 2.0));
    }
    sum / 2.0
}

pub fn density(x: Dual) -> Dual {
    (-0.5 * x * x).exp() / (2.0 * std::f64::consts::PI).sqrt()
}

pub fn cdf(x: Dual) -> Dual {
    if !x.v.is_finite() || x.v.abs() > 12.0 {
        return Dual {
            v: f64::NAN,
            g: [f64::NAN; 10],
        };
    }
    // Safety: libm's scalar erfc ABI accepts finite doubles and transfers no pointers.
    let value = unsafe { erfc(-x.v / std::f64::consts::SQRT_2) / 2.0 };
    let slope = (-0.5 * x.v * x.v).exp() / (2.0 * std::f64::consts::PI).sqrt();
    Dual {
        v: value,
        g: x.g.map(|tangent| slope * tangent),
    }
}

pub fn tail_pair(root: Dual, y: Dual, scale: Dual) -> Dual {
    let tail = cdf(-root * scale);
    [y, -y]
        .into_iter()
        .fold(Dual::constant(0.0), |sum, endpoint| {
            // Divided difference with its removable singularity integrated out.
            sum + integrate(|t| {
                let at = -root + t * (root + endpoint);
                scale * density(at * scale)
                    + at * scale
                        * scale
                        * (0.5 * (root - at) * (root + at) * scale * scale).exp()
                        * tail
            })
        })
}
