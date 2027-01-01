// Copyright 2026 Muvon Un Limited
// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Old-frame pullback from the source's moving-boundary finite-volume map.
//! Immediate reset cost is explicit in the one-time switch objective.
pub(super) fn build(
    old_boundary: f64,
    new_boundary: f64,
    cost: f64,
) -> Result<(Vec<f64>, Vec<f64>), String> {
    let shift = (new_boundary - old_boundary) / (2.0 / 6.0);
    if !shift.is_finite() || !cost.is_finite() || cost < 0.0 {
        return Err("invalid transport input".into());
    }
    let mut k = vec![0.0; 100];
    let mut charge = vec![0.0; 10];
    for i in 0..6 {
        let cdf = |j: usize| (shift + j as f64 - i as f64).clamp(0.0, 1.0);
        let jump = cdf(0);
        let upper = 1.0 - cdf(6);
        for j in 0..6 {
            k[i * 10 + j] = cdf(j + 1) - cdf(j);
        }
        k[i * 10 + 5] += upper;
        k[i * 10 + 6] = jump;
        charge[i] = cost * jump;
    }
    for i in 6..10 {
        k[i * 10 + i] = 1.0;
    }
    if k.iter().any(|x| !x.is_finite() || *x < 0.0)
        || charge.iter().any(|x| !x.is_finite())
        || (0..10).any(|i| (k[i * 10..i * 10 + 10].iter().sum::<f64>() - 1.0).abs() > 1e-12)
    {
        return Err("invalid source transport coefficients".into());
    }
    Ok((k, charge))
}
