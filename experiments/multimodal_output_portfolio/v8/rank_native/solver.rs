//! Binary observation tree, scalar terminal moments. All rows are conditionally independent.
//! The state index is the original row number. Bit 0 is the earliest selected row.
use std::cmp::Ordering;

pub const TILES: [usize; 8] = [1, 65, 49, 113, 193, 257, 241, 305];
const MAX: usize = 16;
const MAX_H: usize = 8;
const CODES: usize = 1 << MAX_H;

#[derive(Clone, Default)]
pub struct Table {
    pub n: usize,
    pub h: usize,
    pub cap: usize,
    pub e: [f64; MAX],
    pub m: [[f64; 2]; MAX],
    pub l: [[[[f64; 8]; 2]; 2]; MAX],
    pub p: [f64; MAX],
    pub q: [[f64; 2]; MAX],
}

fn rows(mut mask: usize) -> impl Iterator<Item = usize> {
    std::iter::from_fn(move || {
        if mask == 0 {
            return None;
        }
        let j = mask.trailing_zeros() as usize;
        mask &= mask - 1;
        Some(j)
    })
}

pub fn combinations(n: usize, h: usize) -> Vec<usize> {
    fn visit(n: usize, h: usize, start: usize, prefix: usize, out: &mut Vec<usize>) {
        if h == 0 {
            out.push(prefix);
            return;
        }
        for j in start..=n - h {
            visit(n, h - 1, j + 1, prefix | (1 << j), out)
        }
    }
    let mut ans = Vec::new();
    visit(n, h, 0, 0, &mut ans);
    ans
}

/// Integrate the expected sum of k largest gains over arbitrary subsets.
/// Empty extreme intervals contribute zero, including when two endpoints coincide.
pub fn sweep(gain: &[[f64; 2]], p: &[f64], sets: &[usize], k: usize) -> Vec<f64> {
    let n = p.len();
    assert!(1 <= k && k <= n && n <= MAX && gain.len() == n);
    // E[min(j, successes(A))]. Column 0 is implicit. A single flat buffer
    // avoids imposing the 8-element limit of the complete solver on this routine.
    let mut tr = vec![0.; (1usize << n) * k];
    for i in 0..n {
        let u = if gain[i][1] >= gain[i][0] {
            p[i]
        } else {
            1. - p[i]
        };
        let offset = k << i;
        let (prev, next) = tr.split_at_mut(offset);
        for (a, b) in prev.chunks_exact(k).zip(next.chunks_exact_mut(k)) {
            b[0] = (1. - u) * a[0] + u;
            for j in 1..k {
                b[j] = (1. - u) * a[j] + u * (1. + a[j - 1]);
            }
        }
    }
    let at = |i: usize| gain[i / 2][i & 1];
    let mut order: Vec<usize> = (0..2 * n).collect();
    order.sort_by(|&i, &j| at(j).partial_cmp(&at(i)).unwrap());
    let mut ans = vec![k as f64 * at(order[2 * n - 1]); sets.len()];
    let (mut high, mut low, mut last) = (0usize, 0usize, at(order[0]));
    for i in order {
        let y = at(i);
        if y < last {
            for (v, &set) in ans.iter_mut().zip(sets) {
                let sure = (set & low).count_ones() as usize;
                let expected = if sure >= k {
                    k as f64
                } else {
                    let random = set & (high ^ low);
                    sure as f64 + tr[random * k + k - sure - 1]
                };
                *v += (last - y) * expected;
            }
            last = y;
        }
        let bit = 1usize << (i / 2);
        low |= high & bit;
        high |= bit;
    }
    ans
}

pub struct Bounds {
    pub sets: Vec<usize>,
    pub base: Vec<f64>,
    pub lower: Vec<f64>,
}

pub fn bounds(t: &Table, prices: &[f64]) -> Bounds {
    let sets = combinations(t.n, t.h);
    let initial = t.e[..t.n].iter().sum::<f64>();
    let delta: [f64; MAX] =
        std::array::from_fn(|i| t.m[i][0] + t.p[i] * (t.m[i][1] - t.m[i][0]) - t.e[i]);
    let base: Vec<f64> = sets
        .iter()
        .map(|&s| initial + rows(s).map(|i| delta[i]).sum::<f64>())
        .collect();
    let mut lower = vec![f64::NEG_INFINITY; sets.len()];
    for &mu in prices {
        let gain: Vec<[f64; 2]> = (0..t.n)
            .map(|i| {
                std::array::from_fn(|b| {
                    let a: [f64; 2] = std::array::from_fn(|c| {
                        t.l[i][b][c]
                            .iter()
                            .zip(TILES)
                            .map(|(&v, cost)| v + mu * (cost as f64))
                            .fold(f64::INFINITY, f64::min)
                    });
                    t.m[i][b] - a[0] - t.q[i][b] * (a[1] - a[0])
                })
            })
            .collect();
        let upper = sweep(&gain, &t.p[..t.n], &sets, 4);
        for (i, u) in upper.into_iter().enumerate() {
            lower[i] = lower[i].max(base[i] - (u + mu * (t.cap as f64)));
        }
    }
    Bounds { sets, base, lower }
}

// Every tile cost is 1+16*d. A pair of late actions uses 2+16*x, 0<=x<=38.
// Pair profiles cache minimal half sums. The raw inputs are retained because
// different half sums can become equal after the last binary64 addition.
const MAX_PAIR: usize = 38;
struct Pair<'a> {
    value: [f64; MAX_PAIR + 1],
    left: &'a [f64; 8],
    right: &'a [f64; 8],
}

fn cost(code: usize) -> usize {
    (TILES[code >> 3] + TILES[code & 7] - 2) / 16
}

impl<'a> Pair<'a> {
    fn sum(&self, code: usize) -> f64 {
        self.left[code >> 3] + self.right[code & 7]
    }

    fn make(left: &'a [f64; 8], right: &'a [f64; 8]) -> Self {
        let mut u = Self {
            value: [f64::INFINITY; MAX_PAIR + 1],
            left,
            right,
        };
        for k in 0..64 {
            let slot = cost(k);
            u.value[slot] = u.value[slot].min(u.sum(k));
        }
        for slot in 1..=MAX_PAIR {
            u.value[slot] = u.value[slot].min(u.value[slot - 1]);
        }
        u
    }
}

struct Pairs<'a> {
    map: Vec<usize>,
    cache: Vec<Pair<'a>>,
    slots: Vec<(usize, usize)>,
    limit: usize,
}

impl<'a> Pairs<'a> {
    fn new(t: &'a Table) -> Self {
        let limit = (t.cap - 4) / 16;
        let mut eligible = [false; MAX_PAIR + 1];
        for i in 0..64 {
            eligible[cost(i)] = true;
        }
        // Only thresholds where the left cost can change are relevant.
        let slots = (0..=limit.min(MAX_PAIR))
            .filter(|&j| eligible[j])
            .map(|j| (j, (limit - j).min(MAX_PAIR)))
            .collect();
        let mut map = vec![usize::MAX; 1 << t.n];
        let mut cache = Vec::with_capacity(t.n * (t.n - 1) * 8);
        for i in 0..t.n {
            for j in i + 1..t.n {
                map[(1 << i) | (1 << j)] = cache.len();
                for c in 0..16 {
                    cache.push(Pair::make(
                        &t.l[i][c & 1][(c >> 2) & 1],
                        &t.l[j][(c >> 1) & 1][c >> 3],
                    ));
                }
            }
        }
        Self {
            map,
            cache,
            slots,
            limit,
        }
    }

    fn profiles(&self, ab: usize, cd: usize, b: usize, c: usize) -> (&Pair<'a>, &Pair<'a>) {
        (
            &self.cache[ab + (b & 3) + ((c & 3) << 2)],
            &self.cache[cd + (b >> 2) + (c & 12)],
        )
    }

    fn solve(&self, ab: usize, cd: usize, b: usize, c: usize) -> f64 {
        let (a, d) = self.profiles(ab, cd, b, c);
        self.slots
            .iter()
            .map(|&(x, y)| a.value[x] + d.value[y])
            .fold(f64::INFINITY, f64::min)
    }

    fn action(&self, ab: usize, cd: usize, b: usize, c: usize) -> u16 {
        // Match argmin on the final rounded (A+B)+(C+D), not on each half
        // separately. Addition is monotone. The first left pair which can tie
        // using its best affordable partner must start the first optimum.
        let best = self.solve(ab, cd, b, c);
        let (a, d) = self.profiles(ab, cd, b, c);
        let i = (0..64)
            .find(|&i| {
                let x = cost(i);
                x <= self.limit && a.sum(i) + d.value[(self.limit - x).min(MAX_PAIR)] == best
            })
            .expect("at least one feasible left pair");
        // A second independent pass suffices, never a Cartesian product.
        let available = self.limit - cost(i);
        let left = a.sum(i);
        let j = (0..64)
            .find(|&j| cost(j) <= available && left + d.sum(j) == best)
            .expect("at least one feasible partner");
        ((i << 6) | j) as u16
    }
    fn pair_ids(&self, t: usize) -> (usize, usize) {
        let rows4: Vec<usize> = rows(t).collect();
        (
            self.map[(1 << rows4[0]) | (1 << rows4[1])],
            self.map[(1 << rows4[2]) | (1 << rows4[3])],
        )
    }
}

fn probabilities(p: impl Iterator<Item = f64>, out: &mut [f64]) {
    out[0] = 1.;
    for (j, x) in p.enumerate() {
        let mid = 1 << j;
        for k in 0..mid {
            out[k + mid] = out[k] * x;
            out[k] *= 1. - x;
        }
    }
}

struct Restriction {
    loc: [usize; 4],
    codes: [u8; CODES],
}

impl Restriction {
    fn new(group: usize, h: usize) -> Self {
        let loc: [usize; 4] = rows(group).collect::<Vec<_>>().try_into().unwrap();
        let mut codes = [0; CODES];
        for (code, v) in codes.iter_mut().enumerate().take(1 << h) {
            for (i, k) in loc.iter().enumerate() {
                *v |= (((code >> k) & 1) << i) as u8;
            }
        }
        Self { loc, codes }
    }
    fn key(&self, s: &[usize]) -> usize {
        self.loc.iter().fold(0, |m, &j| m | (1 << s[j]))
    }
}

struct Cache<'a> {
    t: &'a Table,
    pairs: Pairs<'a>,
    local: Vec<Restriction>,
    keys: Vec<usize>,
    tables: Vec<[f64; 16]>,
}

impl<'a> Cache<'a> {
    fn new(t: &'a Table) -> Self {
        Self {
            t,
            pairs: Pairs::new(t),
            local: combinations(t.h, 4)
                .into_iter()
                .map(|s| Restriction::new(s, t.h))
                .collect(),
            keys: vec![usize::MAX; 1 << t.n],
            tables: Vec::new(),
        }
    }

    fn compute(&self, s: usize) -> [f64; 16] {
        let (ab, cd) = self.pairs.pair_ids(s);
        let ix: Vec<usize> = rows(s).collect();
        std::array::from_fn(|b| {
            let mut mass = [0.; 16];
            probabilities(
                ix.iter()
                    .enumerate()
                    .map(|(j, &i)| self.t.q[i][(b >> j) & 1]),
                &mut mass,
            );
            let old = ix
                .iter()
                .enumerate()
                .map(|(j, &i)| self.t.m[i][(b >> j) & 1])
                .sum::<f64>();
            let cost: f64 = mass
                .into_iter()
                .enumerate()
                .map(|(c, w)| w * self.pairs.solve(ab, cd, b, c))
                .sum();
            old - cost
        })
    }

    fn best_value(&mut self, s: usize) -> f64 {
        let selected: Vec<usize> = rows(s).collect();
        let n = 1 << self.t.h;
        let mut best = [f64::NEG_INFINITY; CODES];
        for r in &self.local {
            let k = r.key(&selected);
            if self.keys[k] == usize::MAX {
                self.keys[k] = self.tables.len();
                self.tables.push(self.compute(k));
            }
            let v = &self.tables[self.keys[k]];
            for (dst, &b) in best[..n].iter_mut().zip(&r.codes) {
                *dst = dst.max(v[b as usize]);
            }
        }
        let mut prob = [0.; CODES];
        probabilities(selected.iter().map(|&i| self.t.p[i]), &mut prob);
        best[..n].iter().zip(prob).map(|(v, w)| v * w).sum()
    }

    fn trace(&self, s: usize) -> (Vec<usize>, Vec<u16>) {
        let selected: Vec<usize> = rows(s).collect();
        let mut subsets = Vec::new();
        let mut actions = Vec::new();
        for b in 0..1 << self.t.h {
            let mut winner = 0;
            let mut reduced = 0;
            let mut best = f64::NEG_INFINITY;
            for r in &self.local {
                let k = r.key(&selected);
                let t = r.codes[b] as usize;
                let gain = self.tables[self.keys[k]][t];
                if gain > best {
                    winner = k;
                    best = gain;
                    reduced = t;
                }
            }
            subsets.push(winner);
            let (ab, cd) = self.pairs.pair_ids(winner);
            for c in 0..16 {
                actions.push(self.pairs.action(ab, cd, reduced, c));
            }
        }
        (subsets, actions)
    }
}

#[derive(Debug)]
pub struct ResultPlan {
    pub first: Vec<usize>,
    pub value: f64,
    pub lower: f64,
    pub first_bound: f64,
    pub considered: usize,
    pub computed: usize,
    pub finished: bool,
    pub tol: f64,
    pub middle: Vec<usize>,
    pub actions: Vec<u16>,
}

pub fn screen(t: &Table, prices: &[f64], limit: usize, exhaustive: bool) -> ResultPlan {
    let tab = bounds(t, prices);
    let mut order: Vec<usize> = (0..tab.sets.len()).collect();
    order.sort_by(|&i, &j| {
        tab.lower[i]
            .partial_cmp(&tab.lower[j])
            .unwrap_or(Ordering::Equal)
    });
    let mut best = (f64::INFINITY, usize::MAX);
    let mut cache = Cache::new(t);
    let mut used = 0;
    let mut size = 1;
    let max = limit.min(order.len());
    let scale =
        t.e.iter()
            .chain(t.m.iter().flatten())
            .chain(t.l.iter().flatten().flatten().flatten())
            .map(|v| v.abs())
            .fold(1., f64::max)
            .max(prices.iter().copied().fold(0., f64::max) * 1220.);
    let tol = 1e-10_f64.max(4096. * f64::EPSILON * scale);
    while used < max {
        let cutoff = best.0 + tol;
        let mut end = used;
        while end < (used + size).min(max) && (exhaustive || tab.lower[order[end]] <= cutoff) {
            end += 1;
        }
        if end == used {
            break;
        }
        for &i in &order[used..end] {
            let val = tab.base[i] - cache.best_value(tab.sets[i]);
            assert!(val + tol >= tab.lower[i], "inconsistent lower bound");
            if (val, i) < best {
                best = (val, i)
            }
        }
        used = end;
        size = (size * 4).min(64);
    }
    let finished = used == order.len() || tab.lower[order[used]] > best.0 + tol;
    let lower = if finished {
        best.0
    } else {
        best.0.min(tab.lower[order[used]])
    };
    let s = tab.sets[best.1];
    let (middle, actions) = cache.trace(s);
    ResultPlan {
        first: rows(s).collect(),
        value: best.0,
        lower,
        first_bound: tab.lower[order[0]],
        considered: used,
        computed: cache.tables.len(),
        finished,
        tol,
        middle,
        actions,
    }
}
