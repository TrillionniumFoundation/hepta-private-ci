// Seven frozen arms. State and the old distribution never see segment metadata.
const N: usize = 7;
const BG: usize = 0;
const DUAL: usize = 1;
const DUAL_FREE: usize = 2;
const FOUR: usize = 3;
const ANY: usize = 4;
const WILD: usize = 5;
const RANK4: usize = 6;

#[derive(Clone, Copy, Debug, PartialEq)]
struct Budget {
    old: Funds,
    losses: [Funds; N],
    hits: [i64; N],
}
impl Budget {
    fn new() -> Self {
        let one = Funds { nll: 1., brier: 1. };
        Self {
            old: one,
            losses: [one; N],
            hits: [16; N],
        }
    }
}
#[derive(Debug, PartialEq)]
struct Deck {
    p: [Law; N],
    trace: [f64; WIDTH],
}
fn outside(x: &Law, seen: &[bool; 256]) -> usize {
    let mut s = [0.; 256];
    for i in 0..256 {
        s[i] = if seen[i] { -1. } else { x[i] };
    }
    route::top(&s)
}
impl Deck {
    fn propose(state: &State, p: &Law, seen: &[bool; 256], budgets: &Budget) -> Self {
        let mut deck = Deck {
            p: [*p; N],
            trace: [0.; WIDTH],
        };
        let r = &mut deck.trace;
        if !seen.contains(&true) || !seen.contains(&false) {
            return deck;
        }
        let first = route::top(p);
        let h = state.clock.hist;
        let short = state.full.kn.predict(h, 2);
        let middle = state.full.kn.predict(h, 4);
        let u: f64 = (0..256).filter(|&i| !seen[i]).map(|i| p[i]).sum();
        let v: f64 = (0..256).filter(|&i| !seen[i]).map(|i| middle[i]).sum();
        assert!(u > 0. && v > 0.);
        let rank: Law = std::array::from_fn(|i| {
            let add = if seen[i] {
                0.
            } else {
                0.5 * (p[i] / u + middle[i] / v)
            };
            0.75 * p[i] + 0.25 * add
        });
        let j = outside(p, seen);
        let a = outside(&rank, seen);
        let theta = |i: usize, b: f64| {
            let gap = p[first] - p[i];
            gap / (gap + b)
        };
        r[40] = u;
        r[41] = seen[first] as u8 as f64;
        r[42] = j as f64;
        r[43] = theta(j, p[j] / u);
        r[44] = (short[j] > short[first]) as u8 as f64;
        r[45] = (middle[j] > middle[first]) as u8 as f64;
        r[46] = a as f64;
        r[47] = theta(a, 0.5 * (p[a] / u + middle[a] / v));
        r[48] = (short[a] > short[first]) as u8 as f64;
        r[49] = (middle[a] > middle[first]) as u8 as f64;
        r[50] = p[first];
        r[51] = p[j];
        r[52] = p[a];
        r[53] = middle[a] / v;
        r[54] = route::top(&rank) as f64;
        let normal = moved(p, seen, u, 0.25);
        let wild = moved(p, seen, u, 0.5);
        r[55] = route::top(&normal) as f64;
        r[56] = route::top(&wild) as f64;
        for k in 0..N {
            let cap = if k == WILD {
                1.
            } else {
                budgets.losses[k].cap()
            };
            let size = if k == WILD { 0.5 } else { 0.25 };
            let base = if k == RANK4 { 46 } else { 42 };
            let candidate = match k {
                RANK4 => &rank,
                WILD => &wild,
                _ => &normal,
            };
            let votes = match k {
                BG => false,
                DUAL | DUAL_FREE | RANK4 => r[base + 2] == 1. && r[base + 3] == 1.,
                FOUR => r[45] == 1.,
                ANY | WILD => true,
                _ => unreachable!(),
            };
            let take = seen[first]
                && votes
                && (k != DUAL || budgets.hits[k] > 0)
                && cap >= size
                && r[base + 1] < size
                && route::top(candidate) == r[base] as usize;
            let offset = 57 + 5 * k;
            if take {
                deck.p[k] = *candidate;
                r[offset] = size;
                r[offset + 1] = 1.;
            } else {
                let limit = if seen[first] { 0.5 * r[43] } else { 1. };
                let d = 0.125_f64.min(limit).min(cap);
                let bg = moved(p, seen, u, d);
                if route::top(&bg) == first {
                    deck.p[k] = bg;
                    r[offset] = d;
                }
            }
        }
        deck
    }
}
struct Now {
    values: [Law; M],
    masks: Masks,
    old: Proposal,
    deck: Deck,
}
impl Now {
    fn before(state: &State, budget: &Budget) -> Self {
        let mut values = [[0.; 256]; M];
        state.forecast(&mut values);
        let masks = state.masks();
        let old = Proposal::new(&values[17], &masks.0, &budget.old);
        let deck = Deck::propose(state, &values[17], &masks.0, budget);
        Self {
            values,
            masks,
            old,
            deck,
        }
    }
    fn settle(&self, state: &mut State, budget: &mut Budget, y: u8) -> ([f64; WIDTH], Edit) {
        let mut r = self.deck.trace;
        let i = y as usize;
        for (k, &idx) in NAMES.iter().enumerate() {
            emit(&self.values[idx], i, &mut r, k);
        }
        let reference = (r[9], r[10]);
        let winner = r[11] as usize;
        emit(&self.old.laws[0], i, &mut r, 4);
        let old = emit(&self.old.laws[2], i, &mut r, 5);
        budget.old.observe(reference, old);
        let (all, orig) = &self.masks;
        r[39] = if state.clock.depth() != 8 {
            0.
        } else if !all.contains(&true) {
            1.
        } else if orig[i] {
            2.
        } else if all[i] {
            3.
        } else {
            4.
        };
        for k in 0..N {
            let new = emit(&self.deck.p[k], i, &mut r, 6 + k);
            let card = &mut budget.losses[k];
            if k == WILD {
                card.nll += CREDIT - (new.0 - reference.0);
                card.brier += CREDIT - (new.1 - reference.1);
            } else {
                card.observe(reference, new);
            }
            let hit = r[3 * (6 + k) + 2] as usize == i;
            budget.hits[k] += hit as i64 - (winner == i) as i64;
            let offset = 57 + 5 * k;
            r[offset + 2] = card.nll;
            r[offset + 3] = card.brier;
            r[offset + 4] = budget.hits[k] as f64;
        }
        assert!(budget.hits[DUAL] >= 0);
        (r, state.arrival(y, &self.values))
    }
}
fn pull(state: &mut State, budget: &mut Budget) {
    let saved = *budget;
    let route = state.route.clone();
    let clock = state.clock.clone();
    let cache = state.cache.clone();
    let reference = Now::before(state, budget);
    let mut edits = Vec::new();
    for k in 0..WITHDRAW {
        let pending = Now::before(state, budget);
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
    let check = Now::before(state, budget);
    assert_eq!(reference.values, check.values);
    assert_eq!(reference.deck, check.deck);
    assert_eq!(reference.old.laws, check.old.laws);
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
    let mut budget = Budget::new();
    loop {
        if live && SITES.contains(&state.clock.seen) {
            pull(&mut state, &mut budget);
        }
        let now = Now::before(&state, &budget);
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
