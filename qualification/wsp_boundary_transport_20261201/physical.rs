// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Restricted coefficient construction matching pinned SmallHCSN physics.
//! This is a component law, not the six-tick network's closed-loop NDU objective.
const SIGMA: f64 = 0.55;
const RHO: f64 = 0.3;
const H: f64 = 2.0 / 6.0;
pub fn qvi(mu: f64, cost: f64, absolute: f64) -> Result<f64, String> {
    let root = (mu * mu + 2.0 * RHO * SIGMA * SIGMA).sqrt();
    let k = if mu >= 0.0 {
        (mu + root) / (SIGMA * SIGMA)
    } else {
        2.0 * RHO / (root - mu)
    };
    let slope = 0.8 / RHO;
    let intercept = 0.8 * mu / (RHO * RHO) - 0.25 / RHO;
    let amplitude = slope / k;
    let eta = (-3.0 * (RHO * 0.2 / 3.0).ln_1p()).exp();
    let residual = |b: f64| {
        slope * b + intercept + amplitude + cost
            - eta * (slope * absolute + intercept + amplitude * (-k * (absolute - b)).exp())
    };
    let (mut low, mut high) = (absolute - 8.0, absolute - 1e-4);
    if !(residual(low) < 0.0 && residual(high) > 0.0) {
        return Err("QVI bracket violation".into());
    }
    for _ in 0..56 {
        let mid = (low + high) / 2.0;
        if residual(mid) < 0.0 {
            low = mid;
        } else {
            high = mid;
        }
    }
    Ok((low + high) / 2.0)
}
pub fn coefficients(p: [f64; 4]) -> Result<(Vec<f64>, Vec<f64>), String> {
    let [mu, boundary, cost, absolute] = p;
    if p.iter().any(|x| !x.is_finite()) || mu.abs() > 2.0 || cost < 0.0 || cost > 2.0 {
        return Err("physical input outside component profile".into());
    }
    let centers: [f64; 6] = std::array::from_fn(|i| (i as f64 * H + (i + 1) as f64 * H) / 2.0);
    let margin = absolute - boundary;
    if !(margin > centers[0] && margin < centers[5]) {
        return Err("reset outside cell hull".into());
    }
    let diffusion = SIGMA * SIGMA / (2.0 * H * H);
    let mut left = [(-mu).max(0.0) / H + diffusion; 6];
    let mut right = [mu.max(0.0) / H + diffusion; 6];
    left[0] += diffusion;
    right[5] += diffusion;
    let mut g = vec![0.0; 100];
    for i in 0..6 {
        g[i * 10 + i] = -left[i] - right[i];
        if i > 0 {
            g[i * 10 + i - 1] = left[i];
        }
        if i < 5 {
            g[i * 10 + i + 1] = right[i];
        }
    }
    g[55] += right[5];
    g[6] = left[0];
    for i in 6..9 {
        g[i * 10 + i] = -15.0;
    }
    g[67] = 15.0;
    g[78] = 15.0;
    for j in 0..6 {
        g[80 + j] = 15.0 * (1.0 - (margin - centers[j]).abs() / H).clamp(0.0, 1.0);
    }
    if (0..10).any(|i| g[i * 10..i * 10 + 10].iter().sum::<f64>().abs() >= 1e-12) {
        return Err("source generator conservation gate".into());
    }
    let mut reward = vec![0.0; 10];
    for i in 0..6 {
        reward[i] = 0.8 * (boundary + centers[i]) - 0.25;
    }
    reward[0] -= cost * left[0];
    let matrix = (0..100)
        .map(|k| {
            if k / 10 == k % 10 {
                RHO + (-1.0) * g[k]
            } else {
                0.0 + (-1.0) * g[k]
            }
        })
        .collect();
    Ok((matrix, reward))
}
