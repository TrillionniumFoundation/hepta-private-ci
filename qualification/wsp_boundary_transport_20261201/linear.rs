// Copyright 2026 TrillionniumFoundation
// SPDX-License-Identifier: Apache-2.0
//! Positive-inverse residual mathematics retained from reset certificate v1.
use crate::band::Band;
pub(super) type Answer<T> = Result<T, String>;
macro_rules! need {
    ($p:expr,$m:expr) => {
        if !$p {
            return Err($m.into());
        }
    };
}
pub(super) struct System {
    pub(super) n: usize,
    pub(super) m: Vec<f64>,
    pub(super) r: Vec<f64>,
    pub(super) w: Vec<f64>,
    pub(super) shift: Vec<f64>,
    pub(super) physical: [f64; 4],
}
pub(super) struct ValueProof {
    pub(super) approx: Vec<f64>,
    pub(super) e: Vec<Band>,
    pub(super) values: Vec<Band>,
}
pub(super) fn dot(row: &[f64], v: &[Band]) -> Answer<Band> {
    let mut out = Band::point(0.0);
    for (a, b) in row.iter().zip(v) {
        out = out.add(Band::point(*a).mul(*b)?)?;
    }
    Ok(out)
}
fn solve(s: &System) -> Answer<Vec<f64>> {
    let n = s.n;
    let mut a = s.m.clone();
    let mut b = s.r.clone();
    for k in 0..n {
        let pivot = (k..n)
            .max_by(|i, j| a[i * n + k].abs().total_cmp(&a[j * n + k].abs()))
            .ok_or("empty pivot")?;
        need!(
            a[pivot * n + k].abs() >= f64::MIN_POSITIVE,
            "singular numeric pivot"
        );
        for j in 0..n {
            a.swap(k * n + j, pivot * n + j);
        }
        b.swap(k, pivot);
        for i in k + 1..n {
            let factor = a[i * n + k] / a[k * n + k];
            for j in k + 1..n {
                a[i * n + j] -= factor * a[k * n + j];
            }
            a[i * n + k] = 0.0;
            b[i] -= factor * b[k];
        }
    }
    for i in (0..n).rev() {
        for j in i + 1..n {
            b[i] -= a[i * n + j] * b[j];
        }
        b[i] /= a[i * n + i];
    }
    for (v, shift) in b.iter_mut().zip(&s.shift) {
        *v += shift;
    }
    need!(
        b.iter().all(|x| x.is_finite()),
        "nonfinite numeric solution"
    );
    Ok(b)
}
fn proper(s: &System) -> Answer<Vec<Band>> {
    need!(s.w.iter().all(|x| *x > 0.0), "positive potential required");
    for i in 0..s.n {
        for j in 0..s.n {
            need!(
                if i == j {
                    s.m[i * s.n + j] > 0.0
                } else {
                    s.m[i * s.n + j] <= 0.0
                },
                "M must have positive diagonal and nonpositive off-diagonal"
            );
        }
    }
    let w: Vec<_> = s.w.iter().copied().map(Band::point).collect();
    let e: Vec<_> = (0..s.n)
        .map(|i| dot(&s.m[i * s.n..(i + 1) * s.n], &w))
        .collect::<Answer<_>>()?;
    need!(
        e.iter().all(|x| x.lo > 0.0),
        "positive inverse potential not certified"
    );
    Ok(e)
}
pub(super) fn enclose(s: &System, e: &[Band], rhs: &[Band], approx: &[f64]) -> Answer<Vec<Band>> {
    let point: Vec<_> = approx.iter().copied().map(Band::point).collect();
    let mut down = 0.0_f64;
    let mut up = 0.0_f64;
    for i in 0..s.n {
        let residual = rhs[i].sub(dot(&s.m[i * s.n..(i + 1) * s.n], &point)?)?;
        if residual.lo < 0.0 {
            down = down.max((-residual.lo / e[i].lo).next_up());
        }
        if residual.hi > 0.0 {
            up = up.max((residual.hi / e[i].lo).next_up());
        }
    }
    (0..s.n)
        .map(|i| {
            let error = Band::checked(-down, up)?.mul(Band::point(s.w[i]))?;
            let mut result = Band::point(approx[i]).add(error)?;
            if (0..s.n).all(|j| i == j || s.m[i * s.n + j] == 0.0) {
                result = result.intersect(rhs[i].positive_div(s.m[i * s.n + i])?)?;
            }
            Ok(result)
        })
        .collect()
}
pub(super) fn value(s: &System) -> Answer<ValueProof> {
    let e = proper(s)?;
    let approx = solve(s)?;
    let rhs: Vec<_> = s.r.iter().copied().map(Band::point).collect();
    let values = enclose(s, &e, &rhs, &approx)?;
    Ok(ValueProof { approx, e, values })
}
