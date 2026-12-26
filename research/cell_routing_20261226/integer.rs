//! Integer shadow semantics for a fixed sequence of frozen-feature affine edits.
use super::*;
use std::time::Instant;

const DIM: usize = 257;
const HALF: i128 = 1_i128 << 23;
type V = Vec<i128>;

fn div_exact(x: i128, d: i128) -> i128 {
    assert!(d > 0 && x % d == 0);
    x / d
}

fn nearest(n: i128, d: i128, parity: i128) -> i128 {
    assert!(d > 0);
    let q = n.div_euclid(d);
    let r = n.rem_euclid(d);
    q + i128::from(r > d - r || (r == d - r && (q & 1) != (parity & 1)))
}

fn inverse(g: &[V]) -> (i128, Vec<V>) {
    let n = g.len();
    let mut a = g.to_vec();
    assert!(n > 0 && n <= 11);
    for (i, row) in a.iter_mut().enumerate() {
        assert_eq!(row.len(), n);
        row.extend((0..n).map(|j| i128::from(i == j)));
    }
    let mut prev = 1;
    for k in 0..n {
        let p = a[k][k];
        assert!(p > 0);
        let pivot = a[k].clone();
        for (i, row) in a.iter_mut().enumerate() {
            if i == k {
                continue;
            }
            let m = row[k];
            for (j, v) in row.iter_mut().enumerate() {
                if j != k {
                    *v = div_exact(p * (*v) - m * pivot[j], prev);
                }
            }
            row[k] = 0;
        }
        prev = p;
    }
    let adj: Vec<_> = a.iter().map(|r| r[n..].to_vec()).collect();
    for (i, row) in g.iter().enumerate() {
        for j in 0..n {
            let v: i128 = row.iter().zip(&adj).map(|(x, r)| x * r[j]).sum();
            assert_eq!(v, prev * i128::from(i == j));
        }
    }
    (prev, adj)
}

struct WordRow(Vec<(usize, i128)>);
impl WordRow {
    fn dot(&self, q: &[i128]) -> i128 {
        self.0.iter().map(|&(j, v)| v * q[j]).sum()
    }
}

struct Factor {
    labels: Labels,
    det: i128,
    adj: Vec<V>,
    targets: V,
}

struct Rounding {
    residue: V,
    parity: Vec<u8>,
}

enum Rule {
    NoResidue,
    Even,
    Parity,
}

impl Factor {
    fn new(f: &Features, labels: Labels) -> Self {
        let gram: Vec<V> = labels
            .ids
            .iter()
            .map(|&i| labels.ids.iter().map(|&j| f.gram[i][j] as i128).collect())
            .collect();
        let (det, adj) = inverse(&gram);
        let targets = labels
            .truth
            .iter()
            .map(|&y| (2 * i128::from(y) - 1) * HALF)
            .collect();
        Self {
            labels,
            det,
            adj,
            targets,
        }
    }

    fn back(&self, x: &[WordRow], s: &[i128]) -> V {
        let mut out = vec![0; DIM];
        for (row, &index) in self.adj.iter().zip(&self.labels.ids) {
            let y: i128 = row.iter().zip(s).map(|(v, w)| v * w).sum();
            for &(j, v) in &x[index].0 {
                out[j] += v * y;
            }
        }
        out
    }

    fn update(&self, x: &[WordRow], q: &mut [i128]) -> Rounding {
        let y: V = self
            .labels
            .ids
            .iter()
            .zip(&self.targets)
            .map(|(&i, t)| t - x[i].dot(q))
            .collect();
        let mut residue = self.back(x, &y);
        let mut parity = vec![0; DIM];
        for (j, (w, r)) in q.iter_mut().zip(&mut residue).enumerate() {
            let step = nearest(*r, self.det, *w);
            *w += step;
            *r = self.det * step - *r;
            parity[j] = (*w & 1) as u8;
            assert!(r.abs() <= self.det - r.abs());
            assert!((*w).abs() + HALF <= 16 * HALF);
        }
        Rounding { residue, parity }
    }

    fn carry(&self, x: &[WordRow], h: &mut [i128], log: &Rounding, rule: &Rule) -> usize {
        let a: V = self.labels.ids.iter().map(|&i| x[i].dot(h)).collect();
        let proj = self.back(x, &a);
        let mut ties = 0;
        for (j, v) in h.iter_mut().enumerate() {
            let (residual, parity) = match rule {
                Rule::NoResidue => (0, 0),
                Rule::Even => (log.residue[j], 0),
                Rule::Parity => (log.residue[j], i128::from(log.parity[j])),
            };
            let z = self.det * (*v) - proj[j] + residual;
            let rem = z.rem_euclid(self.det);
            ties += usize::from(rem == self.det - rem);
            *v = nearest(z, self.det, parity);
        }
        ties
    }
}

fn subtract(a: &[i128], b: &[i128]) -> V {
    a.iter().zip(b).map(|(v, w)| v - w).collect()
}

fn native(f: &Features, order: &[usize], factors: &[Factor]) -> ResultOf<(V, V)> {
    let mut w = vec![0.; 2 * DIM];
    w[DIM - 1] = 0.5;
    w[2 * DIM - 1] = 0.5;
    let mut ex = Experiment {
        features: f,
        jumps: Vec::new(),
        residuals: Vec::new(),
        ranks: Vec::new(),
    };
    for &i in order {
        w = quantized(&ex.edit(&w, &[], &factors[i].labels)?);
    }
    let q: V = w[DIM..]
        .iter()
        .enumerate()
        .map(|(j, t)| (t * ONE as f64) as i128 - i128::from(j == DIM - 1) * HALF)
        .collect();
    let neg: V = w[..DIM]
        .iter()
        .enumerate()
        .map(|(j, t)| i128::from(j == DIM - 1) * HALF - (t * ONE as f64) as i128)
        .collect();
    Ok((q, neg))
}

#[derive(Default, Serialize)]
struct Sample {
    order: usize,
    skip: usize,
    words: [usize; 4],
    worst_word: [i128; 4],
    flips: [usize; 4],
    later_flips: [usize; 4],
    ties: [usize; 3],
    asymmetric: usize,
}
#[derive(Default, Serialize)]
struct Stats {
    prepare: u128,
    record: u128,
    rebuild: u128,
    correction: [u128; 3],
    native: u128,
}
#[derive(Serialize)]
struct Report {
    samples: Vec<Sample>,
    determinants: Vec<i128>,
    reference: [u8; 32],
    history_changed: usize,
    ties: usize,
}

struct PanelData {
    f: Features,
    x: Vec<WordRow>,
    factors: Vec<Factor>,
    g: Vec<usize>,
}

impl PanelData {
    fn run(
        &self,
        id: usize,
        order: &[usize],
        stats: &mut Stats,
        r: &mut Report,
        bytes: &mut Vec<u8>,
    ) -> ResultOf<()> {
        let f = &self.f;
        let x = &self.x;
        let factors = &self.factors;
        let before = Instant::now();
        let mut q = vec![0_i128; DIM];
        let mut changes = Vec::new();
        let mut logs = Vec::new();
        for &i in order {
            let copy = q.clone();
            let log = factors[i].update(x, &mut q);
            let d = factors[i].det;
            r.ties += log
                .residue
                .iter()
                .filter(|v| v.abs() == d - v.abs())
                .count();
            changes.push(subtract(&q, &copy));
            logs.push(log);
        }
        stats.record += before.elapsed().as_nanos();
        let before = Instant::now();
        let (orig, other) = native(f, order, factors)?;
        r.history_changed += usize::from(q != orig || q != other);
        stats.native += before.elapsed().as_nanos();
        let later: Vec<_> = self.g.iter().map(|j| !order.contains(j)).collect();
        for (skip, change) in changes.iter().enumerate() {
            let mut sample = Sample {
                order: id,
                skip,
                ..Sample::default()
            };
            let retained: Vec<_> = order
                .iter()
                .enumerate()
                .filter_map(|(j, &i)| (j != skip).then_some(i))
                .collect();
            let now = Instant::now();
            let mut exact = vec![0_i128; DIM];
            for &i in &retained {
                factors[i].update(x, &mut exact);
            }
            stats.rebuild += now.elapsed().as_nanos();
            for &v in &exact {
                bytes.extend_from_slice(&i32::try_from(v)?.to_le_bytes());
            }
            let mut options = Vec::new();
            for (j, rule) in [Rule::NoResidue, Rule::Even, Rule::Parity]
                .iter()
                .enumerate()
            {
                let now = Instant::now();
                let mut h = change.clone();
                for k in skip + 1..order.len() {
                    sample.ties[j] += factors[order[k]].carry(x, &mut h, &logs[k], rule);
                }
                options.push(subtract(&q, &h));
                stats.correction[j] += now.elapsed().as_nanos();
            }
            let now = Instant::now();
            let (pos, neg) = native(f, &retained, factors)?;
            sample.asymmetric = pos.iter().zip(&neg).filter(|(a, b)| a != b).count();
            options.push(pos);
            stats.native += now.elapsed().as_nanos();
            for (j, p) in options.iter().enumerate() {
                let second = if j == 3 { &neg } else { p };
                for component in [p, second] {
                    for (&a, &b) in component.iter().zip(&exact) {
                        sample.words[j] += usize::from(a != b);
                        sample.worst_word[j] = sample.worst_word[j].max((a - b).abs());
                    }
                }
                for (row, &hold) in x.iter().zip(&later) {
                    let v = row.dot(&exact);
                    let a = row.dot(p);
                    let b = row.dot(second);
                    assert!(
                        v.abs() + HALF <= 16 * HALF && a.abs().max(b.abs()) + HALF <= 16 * HALF
                    );
                    let w = a + b;
                    let flip = (v >= 0) != (w >= 0);
                    sample.flips[j] += usize::from(flip);
                    sample.later_flips[j] += usize::from(flip && hold);
                }
            }
            r.samples.push(sample);
        }
        Ok(())
    }
}

pub(crate) fn run() -> ResultOf<()> {
    assert_eq!(nearest(/*n*/ -1, /*d*/ 2, /*parity*/ 0), 0);
    assert_eq!(nearest(/*n*/ -1, /*d*/ 2, /*parity*/ 1), -1);
    assert_eq!(nearest(/*n*/ 1, /*d*/ 2, /*parity*/ 1), 1);
    assert_eq!(nearest(/*n*/ 3, /*d*/ 2, /*parity*/ 0), 2);
    let mut panel: Panel = serde_json::from_reader(io::stdin().lock())?;
    assert_eq!(panel.orders.len(), 128);
    assert_eq!(panel.x.len(), 2);
    assert_eq!(panel.g.len(), 230);
    assert_eq!(panel.y.len(), 230);
    assert!(panel.g.iter().all(|&g| g < 78));
    assert!(panel.y.iter().all(|&y| y <= 1));
    let mut stats = Stats::default();
    let f = Features::new(panel.x.remove(1), /*dim*/ DIM - 1);
    let now = Instant::now();
    let x =
        f.x.iter()
            .map(|row| {
                WordRow(
                    row.iter()
                        .enumerate()
                        .filter_map(|(i, &v)| (v != 0.).then_some((i, v as i128)))
                        .collect(),
                )
            })
            .collect();
    let factors: Vec<Factor> = (0..78)
        .map(|g| {
            let ids: Vec<_> = panel
                .g
                .iter()
                .enumerate()
                .filter_map(|(i, &v)| (v == g).then_some(i))
                .collect();
            let truth = ids.iter().map(|&i| panel.y[i]).collect();
            Factor::new(&f, Labels { ids, truth })
        })
        .collect();
    stats.prepare += now.elapsed().as_nanos();
    let mut report = Report {
        samples: Vec::new(),
        determinants: factors.iter().map(|t| t.det).collect(),
        reference: [0; 32],
        ties: 0,
        history_changed: 0,
    };
    let data = PanelData {
        f,
        x,
        factors,
        g: panel.g,
    };
    let mut bytes = Vec::new();
    for (i, order) in panel.orders.iter().enumerate() {
        let mut check = order.clone();
        check.sort_unstable();
        assert!(check.into_iter().eq(0..78));
        data.run(i, &order[..32], &mut stats, &mut report, &mut bytes)?;
    }
    report.reference = *Digest32::of_bytes(&bytes).as_array();
    serde_json::to_writer(io::stdout().lock(), &report)?;
    eprintln!("{}", serde_json::to_string(&stats)?);
    Ok(())
}
