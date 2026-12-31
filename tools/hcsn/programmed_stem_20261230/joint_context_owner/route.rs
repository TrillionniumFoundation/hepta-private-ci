//! Fixed-share and no-transition controls. Every expert is causal and observes the same bytes.
use crate::kn::Law;
use std::collections::VecDeque;
pub const K: usize = 10;
pub const M: usize = 18;
pub const RATE: f64 = 1. / 8192.;
pub const WINDOW: usize = 128;
pub type Weights = [f64; K];

pub fn top(x: &[f64]) -> usize {
    let mut j = 0;
    for i in 1..x.len() {
        if x[i] > x[j] {
            j = i;
        }
    }
    j
}
pub fn update<const N: usize>(prior: &mut [f64; N], experts: &[Law], y: usize) {
    let mut z = 0.;
    for i in 0..N {
        prior[i] *= experts[i][y];
        z += prior[i];
    }
    for v in prior {
        *v = (1. - RATE) * (*v / z) + RATE / N as f64;
    }
}

pub fn mix(experts: &[Law], prior: &[f64]) -> Law {
    let mut sum = [0.; 256];
    for (p, &w) in experts.iter().zip(prior) {
        for j in 0..256 {
            sum[j] += w * p[j];
        }
    }
    sum
}

#[derive(Clone, Debug, PartialEq)]
pub struct Route {
    fast: [f64; 8],
    pub primary: Weights,
    logw: Weights,
    recent: VecDeque<Weights>,
}

pub struct Choice {
    pub map: usize,
    pub near: usize,
}

impl Route {
    pub fn new() -> Self {
        Self {
            fast: [1. / 8.; 8],
            primary: [1. / 10.; 10],
            logw: [0.; K],
            recent: VecDeque::new(),
        }
    }
    pub fn issue(&self, p: &mut [Law; M]) -> Choice {
        let mut prior = self.logw;
        let m = prior[top(&prior)];
        for w in &mut prior {
            *w = (*w - m).exp();
        }
        let z = prior.iter().sum::<f64>();
        for w in &mut prior {
            *w /= z;
        }
        let mut score = [0.; K];
        for row in &self.recent {
            for j in 0..K {
                score[j] += row[j];
            }
        }
        let near = top(&score);
        let map = top(&self.primary);
        p[10] = mix(&p[1..7], &[1. / 6.; 6]);
        p[11] = mix(&p[..8], &[1. / 8.; 8]);
        p[12] = mix(&p[..K], &[1. / 10.; K]);
        p[13] = mix(&p[..8], &self.fast);
        p[14] = p[near];
        p[15] = mix(&p[..K], &prior);
        p[16] = p[map];
        p[17] = mix(&p[..K], &self.primary);
        Choice { map, near }
    }
    pub fn observe(&mut self, p: &[Law; M], y: usize) {
        update(&mut self.fast, p, y);
        update(&mut self.primary, p, y);
        let logp = std::array::from_fn(|j| p[j][y].ln());
        for i in 0..K {
            self.logw[i] += logp[i];
        }
        self.recent.push_back(logp);
        if self.recent.len() > WINDOW {
            self.recent.pop_front();
        }
    }
}

pub fn metric(p: &Law, y: usize) -> (f64, f64, bool) {
    let mut sum = 0.;
    let mut sq = 0.;
    for &q in p {
        sum += q;
        sq += q * q;
    }
    assert!(p[y] > 0. && (sum - 1.).abs() < 1e-10);
    (-p[y].ln(), sq + 1. - 2. * p[y], top(p) == y)
}
