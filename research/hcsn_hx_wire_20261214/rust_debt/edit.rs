//! Reversible rank-one readout editing. All feature rows are [mean, last, 1].
use super::K;
use super::N;
use super::OUT;
const D: usize = 33;

fn dot(a: &[f64], b: &[f64]) -> f64 {
    a.iter().zip(b).map(|(x, y)| x * y).sum()
}

fn residual(input: &[f64], basis: &[Vec<f64>]) -> Vec<f64> {
    let mut v = input.to_vec();
    for _ in 0..2 {
        for row in basis {
            let c = dot(&v, row);
            for i in 0..D {
                v[i] -= c * row[i];
            }
        }
    }
    v
}

pub struct Patch {
    before: Vec<f64>,
    after: Vec<f64>,
}
impl Patch {
    pub fn publish(&self, p: &mut Vec<f64>) -> bool {
        if *p != self.before {
            return false;
        }
        p.clone_from(&self.after);
        true
    }
    pub fn restore(&self, p: &mut Vec<f64>) -> bool {
        if *p != self.after {
            return false;
        }
        p.clone_from(&self.before);
        true
    }
}

pub fn propose(
    p: &[f64],
    class: usize,
    shift: f64,
    cap: f64,
    rows: &[f64],
    keep: usize,
) -> Option<Patch> {
    if p.len() != N
        || class >= K
        || !shift.is_finite()
        || !cap.is_finite()
        || cap < 0.0
        || rows.len() % D != 0
        || rows.len() / D <= keep + 1
        || !rows.iter().all(|x| x.is_finite())
    {
        return None;
    }
    let inputs: Vec<_> = rows.chunks_exact(D).collect();
    let mut basis = Vec::new();
    for key in &inputs[1..1 + keep] {
        let mut v = residual(key, &basis);
        let norm = dot(&v, &v).sqrt();
        if norm > 1e-10 {
            for x in &mut v {
                *x /= norm;
            }
            basis.push(v);
        }
    }
    let target = inputs[0];
    let mut delta = residual(target, &basis);
    let norm = dot(&delta, &delta);
    if norm <= 1e-18 {
        return None;
    }
    for x in &mut delta {
        *x *= shift / norm;
    }
    if dot(&delta, &delta) > 1.0 {
        return None;
    }
    let mut next = p.to_vec();
    for i in 0..D {
        let j = OUT + i * K + class;
        next[j] += delta[i];
        delta[i] = next[j] - p[j];
    }
    if !next.iter().all(|x| x.is_finite())
        || (dot(target, &delta) - shift).abs() > 1e-9
        || inputs[1..1 + keep]
            .iter()
            .any(|r| dot(r, &delta).abs() > 1e-9)
        || inputs[1 + keep..]
            .iter()
            .any(|r| dot(r, &delta).abs() > cap)
    {
        None
    } else {
        Some(Patch {
            before: p.to_vec(),
            after: next,
        })
    }
}

pub(super) fn request(mut p: Vec<f64>, data: &[f64]) -> Vec<f64> {
    let update = propose(
        &p,
        super::count(data[0]),
        data[1],
        data[2],
        &data[4..],
        super::count(data[3]),
    );
    let mut answer = vec![if update.is_some() { 1.0 } else { 0.0 }];
    if let Some(ref u) = update {
        assert!(u.publish(&mut p));
    }
    answer.extend_from_slice(&p);
    if let Some(ref u) = update {
        assert!(u.restore(&mut p));
    }
    answer.extend_from_slice(&p);
    answer
}
