//! One normalized, regenerative loss channel and a marked last-event expectation.
//! The caller supplies a conditional hazard and the continuous boundary message per frame.
//! All derivatives are exact real-arithmetic derivatives of the stated smooth expressions.
#![forbid(unsafe_code)]

#[derive(Clone, Copy, Debug)]
pub struct Contact {
    pub value: f64,
    pub d_gap: f64,
    pub d_alpha: f64,
    pub d_beta: f64,
}

// (1-exp(-z))/z and its derivative on the positive half-line.
fn ratio(z: f64) -> (f64, f64) {
    if z < 0.125 {
        let mut r = 1.0;
        let mut dr = 0.0;
        let mut v = 1.0;
        for k in 1..=14 {
            let h = -v / (k + 1) as f64;
            dr += (k as f64) * h;
            v = h * z;
            r += v;
        }
        (r, dr)
    } else {
        let r = -(-z).exp_m1() / z;
        (r, ((-z).exp() - r) / z)
    }
}

pub fn loss_channel(gap: f64, alpha: f64, beta: f64) -> Option<Contact> {
    if !gap.is_finite() || !alpha.is_finite() || !beta.is_finite() || alpha <= 0.0 || beta <= 0.0 {
        return None;
    }
    if gap <= 0.0 {
        return Some(Contact {
            value: 1.0,
            d_gap: 0.0,
            d_alpha: 0.0,
            d_beta: 0.0,
        });
    }
    let (a, b) = (alpha.min(beta), alpha.max(beta));
    let z = (b - a) * gap;
    let (r, dr) = ratio(z);
    let t = a * gap;
    let e = (-t).exp();
    let value = e * (1.0 + t * r);
    let da = e * gap * (r - 1.0 - t * (r + dr));
    let db = e * gap * t * dr;
    let dx = -e * t * b * r;
    if ![value, da, db, dx].iter().all(|v| v.is_finite()) {
        return None;
    }
    let (d_alpha, d_beta) = if alpha <= beta { (da, db) } else { (db, da) };
    Some(Contact {
        value,
        d_gap: dx,
        d_alpha,
        d_beta,
    })
}

#[derive(Debug, Clone, Copy, Default)]
pub struct Message {
    pub pulse: f64,
    pub moment: f64,
}

pub fn forward(frames: &[(f64, f64)]) -> Option<Vec<Message>> {
    let mut out = Vec::with_capacity(frames.len());
    let (mut p, mut h, mut q) = (0.0, 0.0, 0.0);
    for &(f, y) in frames {
        if !(0.0..=1.0).contains(&f) || !y.is_finite() {
            return None;
        }
        p = f * (1.0 - p);
        h = (1.0 - f) * h + f * q + p * y;
        q = p * y;
        if !h.is_finite() {
            return None;
        }
        out.push(Message {
            pulse: p,
            moment: h,
        });
    }
    Some(out)
}

pub fn pullback(frames: &[(f64, f64)], weights: &[Message]) -> Option<Vec<(f64, f64)>> {
    if frames.len() != weights.len() {
        return None;
    }
    let trace = forward(frames)?;
    let mut grad = vec![(0.0, 0.0); frames.len()];
    let (mut extra, mut next_p, mut next_h) = (0.0, 0.0, 0.0);
    for i in (0..frames.len()).rev() {
        let (f, y) = frames[i];
        let (p0, h0, q0) = if i == 0 {
            (0.0, 0.0, 0.0)
        } else {
            let v = trace[i - 1];
            (v.pulse, v.moment, v.pulse * frames[i - 1].1)
        };
        let h = weights[i].moment + next_h;
        let q = h + extra;
        let p = weights[i].pulse + next_p + y * q;
        let (df, dy) = ((1.0 - p0) * p + (q0 - h0) * h, trace[i].pulse * q);
        if !(df.is_finite() && dy.is_finite()) {
            return None;
        }
        grad[i] = (df, dy);
        next_p = -f * p;
        next_h = (1.0 - f) * h;
        extra = f * h;
    }
    Some(grad)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn smooth_limit_and_derivatives() {
        let near = f64::from_bits(1.5_f64.to_bits() + 1);
        assert!(
            (loss_channel(0.09, 1.5, near).unwrap().value - 1.135 * (-0.135_f64).exp()).abs()
                < 1e-15
        );
        for &(x, a, b) in &[
            (0.01, 1.5, 6.0),
            (0.09, 1.5, near),
            (1.0, 1.5, 1.5),
            (1.1, 5.6, 0.6),
        ] {
            let c = loss_channel(x, a, b).unwrap();
            for (i, deriv) in [c.d_gap, c.d_alpha, c.d_beta].into_iter().enumerate() {
                let v = |ds| {
                    let mut z = [x, a, b];
                    z[i] += ds;
                    loss_channel(z[0], z[1], z[2]).unwrap().value
                };
                assert!(((v(1e-5) - v(-1e-5)) / 2e-5 - deriv).abs() < 2e-8);
            }
        }
        assert_eq!(loss_channel(-1.0, 1.5, 6.0).unwrap().value, 1.0);
        assert!(loss_channel(0.1, -1.0, 1.5).is_none());
    }
    #[test]
    fn exact_moments_and_gradients() {
        let x = [(0.21, 0.65), (0.46, -0.96), (0.91, 0.81), (0.11, 0.04)];
        let w = [Message {
            pulse: -0.84,
            moment: 0.32,
        }; 4];
        let d = pullback(&x, &w).unwrap();
        let v = |z: &[(f64, f64)]| {
            forward(z)
                .unwrap()
                .iter()
                .zip(w)
                .map(|(a, b)| a.pulse * b.pulse + a.moment * b.moment)
                .sum::<f64>()
        };
        for i in 0..4 {
            for k in 0..2 {
                let delta = |s| {
                    let mut z = x;
                    if k == 0 {
                        z[i].0 += s;
                    } else {
                        z[i].1 += s;
                    }
                    v(&z)
                };
                let g = if k == 0 { d[i].0 } else { d[i].1 };
                assert!(((delta(1e-6) - delta(-1e-6)) / 2e-6 - g).abs() < 1e-8);
            }
        }
        let y = forward(&[(1., 0.7), (1., 0.2), (1., -0.6)]).unwrap();
        assert_eq!((y[1].pulse, y[1].moment), (0., 0.7));
        assert!((y[2].moment + 0.6).abs() < 1e-15);
        assert!(forward(&[(1.001, 0.)]).is_none());
        assert!(pullback(&[], &w).is_none());
    }
}
