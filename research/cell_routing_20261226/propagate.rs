//! Propagate the actual discarded update through the remaining fixed blocks.
use super::*;
use std::time::Instant;

const D: usize = 257;

#[derive(Clone, Copy, Serialize)]
enum Storage {
    Continuous,
    PerStep,
}

#[derive(Default, Serialize)]
struct Times {
    prepare: u128,
    original: u128,
    rebuild: u128,
    propagate: u128,
    subtract: u128,
    score: u128,
}

#[derive(Serialize)]
struct Case {
    index: usize,
    storage: Storage,
    rows: usize,
    deleted: usize,
    steps_left: usize,
    words: [usize; 2],
    word_linf: [i64; 2],
    norm: [f64; 2],
    flips: [usize; 2],
    hold_flips: [usize; 2],
    max_gap: [i64; 2],
    minimum_margin: i64,
    near: usize,
    certified_disagreements: usize,
    typed_residual: f64,
}

struct Block {
    data: Labels,
    basis: Vec<Vec<f64>>,
}

fn peel(w: &mut [f64], basis: &[Vec<f64>]) {
    for q in basis {
        let projection = dot(q, w);
        for (x, z) in w.iter_mut().zip(q) {
            *x -= z * projection;
        }
    }
}

impl Block {
    fn new(f: &Features, data: Labels) -> Self {
        let mut basis = Vec::new();
        for &i in &data.ids {
            let mut x = f.x[i].clone();
            peel(&mut x, &basis);
            peel(&mut x, &basis);
            let norm = dot(&x, &x).sqrt();
            assert!(norm > 1e-10);
            for v in &mut x {
                *v /= norm;
            }
            basis.push(x);
        }
        assert_eq!(basis.len(), data.ids.len());
        Self { data, basis }
    }
}

fn apply(f: &Features, w: &[f64], b: &Block, mode: Storage) -> ResultOf<(Vec<f64>, f64)> {
    let mut pipeline = Experiment {
        features: f,
        jumps: Vec::new(),
        residuals: Vec::new(),
        ranks: Vec::new(),
    };
    let next = pipeline.edit(w, &[], &b.data)?;
    assert_eq!(pipeline.ranks, [b.basis.len()]);
    let result = match mode {
        Storage::Continuous => next,
        Storage::PerStep => quantized(&next),
    };
    assert!(result.iter().all(|v| v.is_finite() && v.abs() <= 8.));
    Ok((result, pipeline.residuals[0]))
}

fn difference(a: &[f64], b: &[f64]) -> Vec<f64> {
    a.iter().zip(b).map(|(x, y)| x - y).collect()
}

fn transport(history: &[Vec<f64>], blocks: &[Block], skip: usize) -> Vec<f64> {
    let mut d = difference(&history[skip + 1], &history[skip]);
    for b in &blocks[skip + 1..] {
        for row in d.chunks_exact_mut(D) {
            peel(row, &b.basis);
        }
    }
    difference(&history[blocks.len()], &d)
}

fn qwords(v: &[f64]) -> Vec<i64> {
    v.iter()
        .map(|x| {
            let n = (x * ONE as f64).round_ties_even() as i64;
            assert!(n.abs() <= 8 * ONE);
            n
        })
        .collect()
}

struct Sparse {
    terms: Vec<(usize, i64)>,
    norm: f64,
}
impl Sparse {
    fn new(x: &[f64]) -> Self {
        assert_eq!(x.len(), D);
        let terms = x
            .iter()
            .enumerate()
            .filter_map(|(i, &v)| {
                assert!(v.fract() == 0. && v.abs() <= 8.);
                (v != 0.).then_some((i, v as i64))
            })
            .collect();
        Self {
            terms,
            norm: dot(x, x).sqrt(),
        }
    }
    fn gap(&self, w: &[i64]) -> i64 {
        let mut logits = [0_i64; 2];
        for &(j, v) in &self.terms {
            logits[0] += w[j] * v;
            logits[1] += w[j + D] * v;
        }
        assert!(logits.iter().all(|v| v.abs() <= 8 * ONE));
        logits[1] - logits[0]
    }
}

struct TrialState<'a> {
    index: usize,
    features: &'a Features,
    blocks: Vec<Block>,
    held: Vec<bool>,
    sparse: &'a [Sparse],
}

impl TrialState<'_> {
    fn run(&self, mode: Storage, t: &mut Times) -> ResultOf<Vec<Case>> {
        let start = Instant::now();
        let f = self.features;
        let blocks = &self.blocks;
        let mut prior = vec![0.; 2 * D];
        prior[D - 1] = 0.5;
        prior[2 * D - 1] = 0.5;
        let mut history = vec![prior.clone()];
        let mut max_error = 0_f64;
        for (j, b) in blocks.iter().enumerate() {
            let (w, e) = apply(f, &history[j], b, mode)?;
            history.push(w);
            max_error = max_error.max(e);
        }
        t.original += start.elapsed().as_nanos();
        let mut cases = Vec::new();
        for (skip, b) in blocks.iter().enumerate() {
            let start = Instant::now();
            let naive = undo(&history[blocks.len()], &history[skip + 1], &history[skip]);
            t.subtract += start.elapsed().as_nanos();
            let start = Instant::now();
            let propagated = transport(&history, blocks, skip);
            t.propagate += start.elapsed().as_nanos();
            let start = Instant::now();
            let mut reference = prior.clone();
            for (k, step) in blocks.iter().enumerate() {
                if skip != k {
                    let (w, e) = apply(f, &reference, step, mode)?;
                    max_error = max_error.max(e);
                    reference = w;
                }
            }
            t.rebuild += start.elapsed().as_nanos();
            let start = Instant::now();
            let remaining = blocks.len() - 1 - skip;
            let mut record = Case {
                index: self.index,
                storage: mode,
                rows: blocks.iter().map(|r| r.data.ids.len()).sum(),
                deleted: b.data.ids.len(),
                steps_left: remaining,
                words: [0; 2],
                word_linf: [0; 2],
                norm: [0.; 2],
                flips: [0; 2],
                hold_flips: [0; 2],
                max_gap: [0; 2],
                minimum_margin: i64::MAX,
                near: 0,
                certified_disagreements: 0,
                typed_residual: max_error,
            };
            let correct = qwords(&reference);
            let margins: Vec<_> = self.sparse.iter().map(|r| r.gap(&correct)).collect();
            for (j, method) in [naive, propagated].iter().enumerate() {
                let w = qwords(method);
                record.norm[j] = distance(&reference, method);
                for (&a, &b) in correct.iter().zip(&w) {
                    record.words[j] += usize::from(a != b);
                    record.word_linf[j] = record.word_linf[j].max((a - b).abs());
                }
                for (i, x) in self.sparse.iter().enumerate() {
                    let z = x.gap(&w);
                    let orig = margins[i];
                    let flip = (orig >= 0) != (z >= 0);
                    record.flips[j] += usize::from(flip);
                    record.hold_flips[j] += usize::from(flip && self.held[i]);
                    record.max_gap[j] = record.max_gap[j].max((orig - z).abs());
                    record.minimum_margin = record.minimum_margin.min(orig.abs());
                    if j == 1 {
                        // Conditional diagnostic. Both branches incur rounding at readout.
                        let rounds = match mode {
                            Storage::Continuous => 0,
                            Storage::PerStep => remaining,
                        };
                        let bound = 2. * (D as f64).sqrt() * (rounds + 1) as f64 * x.norm + 1.;
                        let near = (z.abs() as f64) <= bound.ceil();
                        record.near += usize::from(near);
                        record.certified_disagreements += usize::from(!near && flip);
                    }
                }
            }
            t.score += start.elapsed().as_nanos();
            cases.push(record);
        }
        Ok(cases)
    }
}

pub(crate) fn run() -> ResultOf<()> {
    let mut panel: Panel = serde_json::from_reader(io::stdin().lock())?;
    assert_eq!(panel.x.len(), 2);
    let f = Features::new(panel.x.remove(1), /*dim*/ D - 1);
    assert_eq!(panel.g.len(), 230);
    assert_eq!(panel.y.len(), 230);
    assert!(panel.y.iter().all(|&v| v <= 1));
    assert!(panel.g.iter().all(|&v| v < 78));
    assert_eq!(panel.orders.len(), 128);
    let sparse: Vec<_> = f.x.iter().map(|v| Sparse::new(v)).collect();
    let mut time = Times::default();
    let mut cases = Vec::new();
    for (index, order) in panel.orders.iter().enumerate() {
        let mut check = order.clone();
        check.sort_unstable();
        assert!(check.into_iter().eq(0..78));
        let before = Instant::now();
        let mut held = vec![true; panel.g.len()];
        let blocks = order[..32]
            .iter()
            .map(|g| {
                let ids: Vec<_> = panel
                    .g
                    .iter()
                    .enumerate()
                    .filter_map(|(j, x)| (g == x).then_some(j))
                    .collect();
                assert!(!ids.is_empty());
                for &j in &ids {
                    held[j] = false;
                }
                let truth = ids.iter().map(|&j| panel.y[j]).collect();
                Block::new(&f, Labels { ids, truth })
            })
            .collect();
        time.prepare += before.elapsed().as_nanos();
        let trial = TrialState {
            index,
            features: &f,
            blocks,
            held,
            sparse: &sparse,
        };
        cases.extend(trial.run(Storage::Continuous, &mut time)?);
        cases.extend(trial.run(Storage::PerStep, &mut time)?);
    }
    serde_json::to_writer(io::stdout().lock(), &cases)?;
    eprintln!("{}", serde_json::to_string(&time)?);
    Ok(())
}
