//! Private bounded Q48 data moments; no authority, serialization or model use.
use crate::cell_head_ridge::CellHeadRidgeError as Error;
pub const Q: i64 = 1 << 24;
pub const Q48: f64 = 281474976710656.0;
#[derive(Clone)]
pub struct Row {
    pub x: Vec<i64>,
    pub y: Vec<i64>,
}
#[derive(Clone)]
pub struct Moments {
    p: usize,
    k: usize,
    gram: Vec<i128>,
    rhs: Vec<i128>,
    rows: usize,
}
impl Moments {
    pub fn new(p: usize, k: usize) -> Result<Self, Error> {
        if !(1..=65).contains(&p) || !(1..=17).contains(&k) {
            return Err(Error::Shape);
        }
        Ok(Self {
            p,
            k,
            gram: vec![0; p * p],
            rhs: vec![0; p * k],
            rows: 0,
        })
    }
    pub fn append(&mut self, row: &Row) -> Result<(), Error> {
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
    pub fn exact(&self) -> (usize, usize, &[i128], &[i128]) {
        (self.p, self.k, &self.gram, &self.rhs)
    }
    /// Same integer-moment conversion, diagonal addition and parent prior order
    /// as native MomentView::fit. This does not assert the rounded matrix is PSD.
    pub fn native_inputs(&self, lambda: f64, prior: &[i64]) -> Result<(Vec<f64>, Vec<f64>), Error> {
        if self.rows == 0
            || !lambda.is_finite()
            || lambda <= 0.0
            || lambda > 1e6
            || prior.len() != self.p * self.k
            || prior.iter().any(|x| !(-8 * Q..=8 * Q).contains(x))
        {
            return Err(Error::Shape);
        }
        let mut gram: Vec<f64> = self.gram.iter().map(|v| *v as f64 / Q48).collect();
        let mut rhs: Vec<f64> = self.rhs.iter().map(|v| *v as f64 / Q48).collect();
        for i in 0..self.p {
            gram[i * self.p + i] += lambda;
        }
        for a in 0..self.k {
            for j in 0..self.p {
                rhs[a * self.p + j] += lambda * (prior[a * self.p + j] as f64 / Q as f64);
            }
        }
        Ok((gram, rhs))
    }
}
