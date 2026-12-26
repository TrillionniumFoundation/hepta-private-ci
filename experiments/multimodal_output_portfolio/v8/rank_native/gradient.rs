//! Reverse accumulation on a fixed active policy. No division by a probability.
use crate::solver::{ResultPlan, Table};

fn atom(p: f64, b: usize) -> f64 {
    if b & 1 == 1 { p } else { 1. - p }
}

fn weights(prob: &[f64], bits: usize) -> (f64, [f64; 8]) {
    let mut pre = [1.; 9];
    for (j, &v) in prob.iter().enumerate() {
        pre[j + 1] = pre[j] * atom(v, bits >> j);
    }
    let mut d = [0.; 8];
    let mut suffix = 1.;
    for (j, &v) in prob.iter().enumerate().rev() {
        d[j] = pre[j] * suffix * if (bits >> j) & 1 == 1 { 1. } else { -1. };
        suffix *= atom(v, bits >> j);
    }
    (pre[prob.len()], d)
}

pub fn active(t: &Table, policy: &ResultPlan) -> Table {
    let s = &policy.first;
    let prob: Vec<f64> = s.iter().map(|&i| t.p[i]).collect();
    let mut g = Table {
        n: t.n,
        h: t.h,
        cap: t.cap,
        ..Default::default()
    };
    g.e[..t.n].fill(1.);
    for &i in s {
        g.e[i] = 0.;
    }
    for (b, &set) in policy.middle.iter().enumerate() {
        let (mass, dp) = weights(&prob, b);
        let mut choice = [(0usize, 0usize); 4];
        let mut conditional = [0.; 4];
        let mut short = 0.;
        let mut take = 0;
        for (j, &i) in s.iter().enumerate() {
            let u = (b >> j) & 1;
            if set & (1 << i) == 0 {
                g.m[i][u] += mass;
                short += t.m[i][u];
            } else {
                choice[take] = (i, u);
                conditional[take] = t.q[i][u];
                take += 1;
            }
        }
        assert_eq!(take, 4);
        let mut before = short;
        for c in 0..16 {
            let code = policy.actions[b * 16 + c];
            let (w, dq) = weights(&conditional, c);
            let mut late = 0.;
            for (j, &(i, u)) in choice.iter().enumerate() {
                let v = (c >> j) & 1;
                let a = ((code >> (9 - 3 * j)) & 7) as usize;
                g.l[i][u][v][a] += mass * w;
                late += t.l[i][u][v][a];
            }
            for (j, &(i, u)) in choice.iter().enumerate() {
                g.q[i][u] += mass * dq[j] * late;
            }
            before += w * late;
        }
        for (j, &i) in s.iter().enumerate() {
            g.p[i] += dp[j] * before;
        }
    }
    g
}
