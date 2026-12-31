// Overlay policy for fixed-share and for growing alone. Neither receives segmentation metadata.
const CREDIT: f64 = 1.0 / 65536.0;
const SITES: [usize; 2] = [32768, 131072];
const NAMES: [usize; 4] = [7, 8, 9, 17];
const PARENTS: [usize; 2] = [17, 9];
const WIDTH: usize = 48;
#[derive(Clone, Copy, Debug, PartialEq)]
struct Funds {
    nll: f64,
    brier: f64,
}
impl Funds {
    fn cap(&self) -> f64 {
        (-(-0.5 * (self.nll + CREDIT)).exp_m1())
            .min((self.brier + CREDIT) / 8.)
            .max(0.)
    }
    fn observe(&mut self, old: (f64, f64), new: (f64, f64)) {
        self.nll += CREDIT - (new.0 - old.0);
        self.brier += CREDIT - (new.1 - old.1);
        assert!(self.nll.is_finite() && self.brier.is_finite());
        assert!(self.nll >= -1e-7 && self.brier >= -1e-7);
    }
}
type FundsPair = [Funds; 2];
type Masks = ([bool; 256], [bool; 256]);
impl State {
    fn masks(&self) -> Masks {
        if self.clock.depth() != 8 {
            return ([false; 256], [false; 256]);
        }
        (
            self.full.raw.seen8(self.clock.hist),
            self.fixed[7].seen8(self.clock.hist),
        )
    }
}
fn moved(p: &Law, seen: &[bool; 256], u: f64, d: f64) -> Law {
    if d == 0. {
        return *p;
    }
    // A two-column output field evaluated before reading the target.
    let factors = [1. - d + d / u, 1. - d];
    std::array::from_fn(|i| p[i] * factors[seen[i] as usize])
}

struct Proposal {
    u: f64,
    delta: [f64; 3],
    laws: [Law; 3],
}
impl Proposal {
    fn new(p: &Law, seen: &[bool; 256], wallet: &Funds) -> Self {
        let first = route::top(p);
        let mut a: f64 = 0.;
        let mut u = 0.;
        let mut n = 0;
        for i in 0..256 {
            if !seen[i] {
                u += p[i];
                a = a.max(p[i]);
                n += 1;
            }
        }
        if n == 0 || n == 256 {
            return Self {
                u,
                delta: [0.; 3],
                laws: [*p; 3],
            };
        }
        assert!(u > 0.);
        let fixed: f64 = 1. / 16.;
        let retained = if seen[first] {
            let gap = p[first] - a;
            fixed.min(gap / (2. * (gap + a / u)))
        } else {
            fixed
        };
        let mut delta = [fixed, retained, retained.min(wallet.cap())];
        let mut laws = std::array::from_fn(|j| moved(p, seen, u, delta[j]));
        for j in 1..3 {
            if route::top(&laws[j]) != first {
                delta[j] = 0.;
                laws[j] = *p;
            }
            assert_eq!(route::top(&laws[j]), first);
        }
        Self { u, delta, laws }
    }
}
fn emit(p: &Law, y: usize, r: &mut [f64; WIDTH], index: usize) -> (f64, f64) {
    let (l, b, _) = metric(p, y);
    r[3 * index] = l;
    r[3 * index + 1] = b;
    r[3 * index + 2] = route::top(p) as f64;
    (l, b)
}
struct Forecast {
    values: [Law; M],
    masks: Masks,
    opt: [Proposal; 2],
}
impl Forecast {
    fn before(state: &State, funds: &FundsPair) -> Self {
        let mut values = [[0.; 256]; M];
        state.forecast(&mut values);
        let masks = state.masks();
        let opt = std::array::from_fn(|j| Proposal::new(&values[PARENTS[j]], &masks.0, &funds[j]));
        Self { values, masks, opt }
    }
    fn after(&self, state: &mut State, funds: &mut FundsPair, y: u8) -> ([f64; WIDTH], Edit) {
        let mut r = [0.; WIDTH];
        let idx = y as usize;
        let reference: [(f64, f64); 4] =
            std::array::from_fn(|j| emit(&self.values[NAMES[j]], idx, &mut r, j));
        let (all, original) = &self.masks;
        let label = if state.clock.depth() != 8 {
            0
        } else if !all.iter().any(|&x| x) {
            1
        } else if original[idx] {
            assert!(all[idx]);
            2
        } else if all[idx] {
            3
        } else {
            4
        };
        r[30] = label as f64;
        for i in 0..2 {
            let proposal = &self.opt[i];
            r[31 + i] = proposal.u;
            for j in 0..3 {
                r[33 + i * 3 + j] = proposal.delta[j];
                let new = emit(&proposal.laws[j], idx, &mut r, 4 + 3 * i + j);
                if j == 2 {
                    funds[i].observe(reference[3 - i], new);
                    r[39 + i * 2] = funds[i].nll;
                    r[40 + i * 2] = funds[i].brier;
                }
            }
        }
        (r, state.arrival(y, &self.values))
    }
}
fn withdraw(state: &mut State, funds: &mut FundsPair) -> FundsPair {
    let clock = state.clock.clone();
    let route = state.route.clone();
    let cache = state.cache.clone();
    let saved = *funds;
    let mut writes = Vec::new();
    let old = Forecast::before(state, funds);
    for k in 0..WITHDRAW {
        let read = Forecast::before(state, funds);
        let (_, e) = read.after(state, funds, ((37 * k + 19) % 256) as u8);
        writes.push(e);
    }
    let stale = *funds;
    for w in writes.iter().rev() {
        assert_eq!(state.cache.pop_back().unwrap(), w.arrived);
        if let Some(y) = w.dropped {
            state.cache.push_front(y);
            state.near.apply(y, 1);
        }
        state.near.apply(w.arrived, -1);
        state.full.apply(w.arrived, -1);
    }
    assert_eq!(state.cache, cache);
    state.route = route;
    state.clock = clock;
    *funds = saved;
    let restored = Forecast::before(state, funds);
    assert_eq!(old.values, restored.values);
    assert!(old.masks == restored.masks);
    for j in 0..2 {
        assert_eq!(old.opt[j].laws, restored.opt[j].laws);
    }
    state.snapshot();
    stale
}
fn main() {
    let live = match std::env::args().nth(1).unwrap().as_str() {
        "live" => true,
        "control" => false,
        _ => panic!(),
    };
    let mut pipe = std::io::BufReader::new(std::io::stdin().lock());
    let mut sink = std::io::BufWriter::new(std::io::stdout().lock());
    let mut x = State::new();
    let mut funds = [Funds { nll: 1., brier: 1. }; 2];
    let mut leaked = None;
    let mut end = 0;
    loop {
        let t = x.clock.seen;
        if live && SITES.contains(&t) {
            leaked = Some(withdraw(&mut x, &mut funds));
            end = t + WITHDRAW;
        }
        let decision = Forecast::before(&x, &funds);
        let shadow = leaked.as_ref().map(|z| Forecast::before(&x, z));
        let mut next = [0u8; 1];
        if pipe.read(&mut next).unwrap() == 0 {
            break;
        }
        let (mut r, _) = decision.after(&mut x, &mut funds, next[0]);
        if let (Some(b), Some(stale)) = (shadow, leaked.as_mut()) {
            r[43] = 1.;
            for j in 0..2 {
                let y = next[0] as usize;
                let (l, brier, _) = metric(&b.opt[j].laws[2], y);
                stale[j].observe((r[9 - 3 * j], r[10 - 3 * j]), (l, brier));
                r[44 + 2 * j] = (b.opt[j].laws[2] != decision.opt[j].laws[2]) as u8 as f64;
                r[45 + 2 * j] = l - r[18 + 9 * j];
            }
            if x.clock.seen == end {
                leaked = None;
            }
        }
        for value in r {
            sink.write_all(&value.to_le_bytes()).unwrap();
        }
    }
    if live {
        x.snapshot();
    }
    sink.flush().unwrap();
}
