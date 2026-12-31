// Controls follow the same trajectory of observations and hidden parameter writes.
const N: usize = 8;
const DUAL: usize = 0;
const GROUP: usize = 1;
const ARITH: usize = 2;
const GEOM: usize = 3;
const HALF: usize = 4;
const FOUR: usize = 5;
const NONE: usize = 6;
const CEILING: usize = 7;
#[derive(Clone, Copy, PartialEq, Debug)]
struct Wallet {
    reference: Funds,
    cash: [Funds; N],
    hits: [i64; N],
}
impl Wallet {
    fn new() -> Self {
        let v = Funds { nll: 1., brier: 1. };
        Self {
            reference: v,
            cash: [v; N],
            hits: [16; N],
        }
    }
}
struct Row {
    origin: [Law; M],
    masks: Masks,
    base: Proposal,
    arms: [Law; N],
    trace: [f64; WIDTH],
}
fn verdict(p: &Law, q: &Law) -> (f64, f64) {
    let mut ratio = 1.0_f64;
    let mut b = 0.;
    let mut gap = 0.0_f64;
    for j in 0..256 {
        ratio = ratio.max(p[j] / q[j]);
        b += (q[j] - p[j]) * (q[j] + p[j]);
        gap = gap.max(p[j] - q[j]);
    }
    (ratio.ln(), b + 2. * gap)
}
impl Row {
    fn before(x: &State, w: &Wallet) -> Self {
        let mut origin = [[0.; 256]; M];
        x.forecast(&mut origin);
        let masks = x.masks();
        let seen = &masks.0;
        let p = &origin[17];
        let base = Proposal::new(p, seen, &w.reference);
        let anchor = &base.laws[2];
        let mut arms = [*p; N];
        let mut r = [0.; WIDTH];
        if seen.contains(&true) && seen.contains(&false) {
            let i = route::top(p);
            let masked: Law = std::array::from_fn(|k| if seen[k] { -1. } else { p[k] });
            let j = route::top(&masked);
            let gap = p[i] - p[j];
            let theta = gap / (gap + p[j] / base.u);
            r[44] = seen[i] as u8 as f64;
            r[45] = j as f64;
            r[46] = theta;
            r[47] = p[i];
            r[48] = p[j];
            r[49] = anchor[i];
            r[50] = anchor[j];
            r[53] = base.u;
            r[59] = route::top(&moved(p, seen, base.u, 0.25)) as f64;
            r[60] = base.delta[2];
            let proposal = ProposalSet::new(x, p, seen, &base);
            if let Some(ref set) = proposal {
                assert_eq!((i, j), (set.i, set.j));
                r[43] = 1.;
                r[51] = set.votes[0] as u8 as f64;
                r[52] = set.votes[1] as u8 as f64;
                r[54] = set.arithmetic.mass;
                r[55] = set.geometric.mass;
                r[56] = set.arithmetic.count as f64;
                r[57] = set.geometric.count as f64;
                r[58] = set.geometric.scale;
            }
            for a in 0..N {
                let t = 61 + 7 * a;
                let cap = w.cash[a].cap();
                let mut act = false;
                if let Some(ref set) = proposal {
                    let support = match a {
                        NONE => true,
                        FOUR => set.votes[1],
                        DUAL | GROUP | ARITH | GEOM | HALF | CEILING => {
                            set.votes[0] && set.votes[1]
                        }
                        _ => unreachable!(),
                    };
                    let ratio = a == DUAL || anchor[j] >= 0.5 * anchor[i];
                    let limit = a != CEILING || anchor[i] <= 0.5;
                    if w.hits[a] > 0 && cap >= 0.25 && support && ratio && limit {
                        act = true;
                        arms[a] = match a {
                            ARITH => set.arithmetic.law,
                            GEOM => set.geometric.law,
                            HALF => {
                                std::array::from_fn(|k| 0.5 * (set.ratio[k] + set.geometric.law[k]))
                            }
                            _ => set.ratio,
                        };
                        assert_eq!(route::top(&arms[a]), j);
                        r[t] = 1.;
                        r[t + 4] = 0.25;
                    }
                }
                if !act {
                    let keep = if seen[i] { 0.5 * theta } else { 1. };
                    let delta = 0.0625_f64.min(cap).min(keep);
                    let bg = moved(p, seen, base.u, delta);
                    if route::top(&bg) == i {
                        arms[a] = bg;
                        r[t + 4] = delta;
                    }
                }
                let (worst_l, worst_b) = verdict(p, &arms[a]);
                assert!(worst_l <= w.cash[a].nll + CREDIT + 1.0e-10);
                assert!(worst_b <= w.cash[a].brier + CREDIT + 1.0e-10);
                r[t + 5] = worst_l;
                r[t + 6] = worst_b;
            }
        }
        Self {
            origin,
            masks,
            base,
            arms,
            trace: r,
        }
    }
    fn settle(&self, x: &mut State, w: &mut Wallet, label: u8) -> ([f64; WIDTH], Edit) {
        let mut r = self.trace;
        let y = label as usize;
        for (k, &idx) in NAMES.iter().enumerate() {
            emit(&self.origin[idx], y, &mut r, k);
        }
        let original = (r[9], r[10]);
        let winner = r[11] as usize;
        emit(&self.base.laws[0], y, &mut r, 4);
        let previous = emit(&self.base.laws[2], y, &mut r, 5);
        w.reference.observe(original, previous);
        let (seen, initial) = &self.masks;
        r[42] = if x.clock.depth() != 8 {
            0.
        } else if !seen.contains(&true) {
            1.
        } else if initial[y] {
            2.
        } else if seen[y] {
            3.
        } else {
            4.
        };
        for k in 0..N {
            let current = emit(&self.arms[k], y, &mut r, 6 + k);
            w.cash[k].observe(original, current);
            w.hits[k] += (r[3 * (6 + k) + 2] as usize == y) as i64 - (winner == y) as i64;
            let t = 61 + 7 * k;
            r[t + 1] = w.cash[k].nll;
            r[t + 2] = w.cash[k].brier;
            r[t + 3] = w.hits[k] as f64;
            assert!(w.hits[k] >= 0);
        }
        (r, x.arrival(label, &self.origin))
    }
}
fn pull(state: &mut State, budget: &mut Wallet) {
    let saved = *budget;
    let route = state.route.clone();
    let clock = state.clock.clone();
    let cache = state.cache.clone();
    let reference = Row::before(state, budget);
    let mut edits = Vec::new();
    for k in 0..WITHDRAW {
        let pending = Row::before(state, budget);
        let (_, e) = pending.settle(state, budget, ((37 * k + 19) % 256) as u8);
        edits.push(e);
    }
    assert_ne!(*budget, saved);
    for e in edits.iter().rev() {
        assert_eq!(state.cache.pop_back().unwrap(), e.arrived);
        if let Some(y) = e.dropped {
            state.cache.push_front(y);
            state.near.apply(y, 1);
        }
        state.near.apply(e.arrived, -1);
        state.full.apply(e.arrived, -1);
    }
    state.clock = clock;
    state.route = route;
    assert_eq!(state.cache, cache);
    *budget = saved;
    let check = Row::before(state, budget);
    assert_eq!(reference.origin, check.origin);
    assert_eq!(reference.arms, check.arms);
    assert_eq!(reference.base.laws, check.base.laws);
    state.snapshot();
}
fn main() {
    let live = match std::env::args().nth(1).unwrap().as_str() {
        "live" => true,
        "control" => false,
        _ => panic!(),
    };
    let mut source = std::io::BufReader::new(std::io::stdin().lock());
    let mut sink = std::io::BufWriter::new(std::io::stdout().lock());
    let mut state = State::new();
    let mut budget = Wallet::new();
    loop {
        if live && SITES.contains(&state.clock.seen) {
            pull(&mut state, &mut budget);
        }
        let now = Row::before(&state, &budget);
        let mut y = [0; 1];
        if source.read(&mut y).unwrap() == 0 {
            break;
        }
        let (row, _) = now.settle(&mut state, &mut budget, y[0]);
        for t in row {
            sink.write_all(&t.to_le_bytes()).unwrap();
        }
    }
    if live {
        state.snapshot();
    }
    sink.flush().unwrap();
}
