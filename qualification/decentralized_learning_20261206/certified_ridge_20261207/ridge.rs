//! Bounded numerical experiment, not an authority or model publication API.
use crate::cell_head_ridge::CellHeadRidgeError as Error;
use crate::native_baseline::{self, RidgeSolution};

pub const Q: i64 = 1 << 24;

#[derive(Clone, Debug, PartialEq)]
pub struct Row {
    pub id: u64,
    pub source: u64,
    pub contract: u64,
    pub x: Vec<i64>,
    pub y: Vec<i64>,
}

#[derive(Clone)]
pub struct Prior {
    pub p: usize,
    pub k: usize,
    pub lambda: i64,
    pub w0: Vec<i64>,
    pub contract: u64,
}

impl Prior {
    pub fn fixture(p: usize) -> Self {
        let mut w0 = vec![0; 2 * p];
        w0[p - 1] = Q / 2;
        w0[2 * p - 1] = Q / 2;
        Self {
            p,
            k: 2,
            lambda: Q / 8,
            w0,
            contract: 1,
        }
    }

    fn validate(&self) -> Result<(), Error> {
        if !(1..=65).contains(&self.p)
            || !(1..=16).contains(&self.k)
            || !(1..=8 * Q).contains(&self.lambda)
            || self.w0.len() != self.p * self.k
            || self.w0.iter().any(|x| !(-8 * Q..=8 * Q).contains(x))
        {
            return Err(Error::Shape);
        }
        Ok(())
    }
}

#[derive(Clone)]
pub struct Stats {
    gram: Vec<i128>,
    rhs: Vec<i128>,
    p: usize,
    k: usize,
    lambda: i64,
    rows: usize,
}

impl Stats {
    pub fn new(prior: &Prior) -> Result<Self, Error> {
        prior.validate()?;
        let mut gram = vec![0; prior.p * prior.p];
        for i in 0..prior.p {
            gram[i * prior.p + i] = i128::from(prior.lambda) * i128::from(Q);
        }
        let rhs = prior
            .w0
            .iter()
            .map(|v| i128::from(prior.lambda) * i128::from(*v))
            .collect();
        Ok(Self {
            gram,
            rhs,
            p: prior.p,
            k: prior.k,
            lambda: prior.lambda,
            rows: 0,
        })
    }

    pub fn add(&mut self, row: &Row) -> Result<(), Error> {
        if self.rows >= 256 {
            return Err(Error::Capacity);
        }
        if row.x.len() != self.p
            || row.y.len() != self.k
            || row.x.last() != Some(&Q)
            || row
                .x
                .iter()
                .chain(&row.y)
                .any(|v| !(-8 * Q..=8 * Q).contains(v))
        {
            return Err(Error::Shape);
        }
        // At most 256 terms, each bounded by (8Q)^2; all sums fit i128.
        for i in 0..self.p {
            for j in 0..self.p {
                self.gram[i * self.p + j] += i128::from(row.x[i]) * i128::from(row.x[j]);
            }
            for a in 0..self.k {
                self.rhs[a * self.p + i] += i128::from(row.y[a]) * i128::from(row.x[i]);
            }
        }
        self.rows += 1;
        Ok(())
    }

    pub fn exact(&self) -> (usize, usize, i64, &[i128], &[i128]) {
        (self.p, self.k, self.lambda, &self.gram, &self.rhs)
    }

    pub fn floats(&self) -> (Vec<f64>, Vec<f64>) {
        let q2 = (Q as f64).powi(2);
        (
            self.gram.iter().map(|v| *v as f64 / q2).collect(),
            self.rhs.iter().map(|v| *v as f64 / q2).collect(),
        )
    }

    pub fn native(&self) -> Result<RidgeSolution, Error> {
        let (g, h) = self.floats();
        native_baseline::solve(g, h, self.p, self.k)
    }
}

#[derive(Clone)]
pub struct Qr {
    pub r: Vec<f64>,
    pub z: Vec<f64>,
    p: usize,
    k: usize,
}

impl Qr {
    pub fn new(prior: &Prior) -> Self {
        let root = (prior.lambda as f64 / Q as f64).sqrt();
        let mut r = vec![0.0; prior.p * prior.p];
        for i in 0..prior.p {
            r[i * prior.p + i] = root;
        }
        let z = prior
            .w0
            .iter()
            .map(|w| root * *w as f64 / Q as f64)
            .collect();
        Self {
            r,
            z,
            p: prior.p,
            k: prior.k,
        }
    }

    pub fn append(&mut self, row: &Row) -> Result<(), Error> {
        let mut x: Vec<_> = row.x.iter().map(|v| *v as f64 / Q as f64).collect();
        let mut y: Vec<_> = row.y.iter().map(|v| *v as f64 / Q as f64).collect();
        for j in 0..self.p {
            let diagonal = self.r[j * self.p + j];
            let next = diagonal.hypot(x[j]);
            if !next.is_finite() || next <= 0.0 {
                return Err(Error::Numerical);
            }
            let c = diagonal / next;
            let s = x[j] / next;
            self.r[j * self.p + j] = next;
            for h in j + 1..self.p {
                let old_r = self.r[j * self.p + h];
                let old_x = x[h];
                self.r[j * self.p + h] = c * old_r + s * old_x;
                x[h] = -s * old_r + c * old_x;
            }
            for a in 0..self.k {
                let old_z = self.z[a * self.p + j];
                let old_y = y[a];
                self.z[a * self.p + j] = c * old_z + s * old_y;
                y[a] = -s * old_z + c * old_y;
            }
        }
        Ok(())
    }

    fn upper_solve(&self, mut u: Vec<f64>) -> Vec<f64> {
        for i in (0..self.p).rev() {
            let inner: f64 = (i + 1..self.p).map(|j| self.r[i * self.p + j] * u[j]).sum();
            u[i] = (u[i] - inner) / self.r[i * self.p + i];
        }
        u
    }

    pub fn coefficients(&self) -> Vec<f64> {
        self.z
            .chunks_exact(self.p)
            .flat_map(|z| self.upper_solve(z.to_vec()))
            .collect()
    }

    pub fn checked(&self, stats: &Stats) -> Result<RidgeSolution, Error> {
        let (gram, rhs) = stats.floats();
        let norm = gram
            .chunks_exact(self.p)
            .map(|r| r.iter().map(|v| v.abs()).sum::<f64>())
            .fold(0.0, f64::max);
        let mut inverse_rows = vec![0.0; self.p];
        let mut residual_rows = vec![0.0; self.p];
        for column in 0..self.p {
            let mut u = vec![0.0; self.p];
            u[column] = 1.0;
            for i in 0..self.p {
                let inner: f64 = (0..i).map(|j| self.r[j * self.p + i] * u[j]).sum();
                u[i] = (u[i] - inner) / self.r[i * self.p + i];
            }
            let solution = self.upper_solve(u);
            if solution.iter().any(|v| !v.is_finite()) {
                return Err(Error::Numerical);
            }
            for row in 0..self.p {
                inverse_rows[row] += solution[row].abs();
                let product: f64 = (0..self.p)
                    .map(|i| gram[row * self.p + i] * solution[i])
                    .sum();
                residual_rows[row] += (product - if row == column { 1.0 } else { 0.0 }).abs();
            }
        }
        let inverse_residual = residual_rows.into_iter().fold(0.0, f64::max);
        if !inverse_residual.is_finite() || inverse_residual > 1e-8 {
            return Err(Error::Numerical);
        }
        let condition_estimate =
            norm * inverse_rows.into_iter().fold(0.0, f64::max) / (1.0 - inverse_residual);
        if !condition_estimate.is_finite() || condition_estimate > 1e6 {
            return Err(Error::Condition);
        }
        let coefficients = self.coefficients();
        let mut maximum_relative_residual: f64 = 0.0;
        for a in 0..self.k {
            let w = &coefficients[a * self.p..(a + 1) * self.p];
            let expected = &rhs[a * self.p..(a + 1) * self.p];
            let residual = (0..self.p)
                .map(|i| {
                    ((0..self.p)
                        .map(|j| gram[i * self.p + j] * w[j])
                        .sum::<f64>()
                        - expected[i])
                        .abs()
                })
                .fold(0.0, f64::max);
            let denominator = norm * w.iter().map(|v| v.abs()).fold(0.0, f64::max)
                + expected.iter().map(|v| v.abs()).fold(0.0, f64::max);
            let relative = if denominator == 0.0 {
                0.0
            } else {
                residual / denominator
            };
            if w.iter().any(|v| !v.is_finite()) || !relative.is_finite() || relative > 1e-10 {
                return Err(Error::Numerical);
            }
            maximum_relative_residual = maximum_relative_residual.max(relative);
        }
        Ok(RidgeSolution {
            coefficients,
            condition_estimate,
            maximum_relative_residual,
        })
    }
}

#[derive(Clone)]
pub struct Stream {
    prior: Prior,
    rows: Vec<Row>,
    pub stats: Stats,
    pub qr: Qr,
}

impl Stream {
    pub fn new(prior: Prior) -> Result<Self, Error> {
        prior.validate()?;
        Ok(Self {
            stats: Stats::new(&prior)?,
            qr: Qr::new(&prior),
            prior,
            rows: Vec::new(),
        })
    }

    pub fn append(&mut self, row: Row) -> Result<(), Error> {
        if self.rows.len() >= 256 {
            return Err(Error::Capacity);
        }
        if row.contract != self.prior.contract || self.rows.iter().any(|r| r.id == row.id) {
            return Err(Error::Identity);
        }
        if row.x.len() != self.prior.p
            || row.y.len() != self.prior.k
            || row.x.last() != Some(&Q)
            || row
                .x
                .iter()
                .chain(&row.y)
                .any(|v| !(-8 * Q..=8 * Q).contains(v))
        {
            return Err(Error::Shape);
        }
        // The qualification preserves its state if the arithmetic refuses an append.
        let mut candidate = self.qr.clone();
        candidate.append(&row)?;
        self.stats.add(&row)?;
        self.qr = candidate;
        self.rows.push(row);
        Ok(())
    }

    pub fn withdraw_source(&mut self, source: u64) -> Result<usize, Error> {
        let mut rebuilt = Self::new(self.prior.clone())?;
        for row in self.rows.iter().filter(|r| r.source != source) {
            rebuilt.append(row.clone())?;
        }
        let removed = self.rows.len() - rebuilt.rows.len();
        *self = rebuilt;
        Ok(removed)
    }
}
