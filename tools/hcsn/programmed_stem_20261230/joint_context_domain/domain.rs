// Controls follow the same trajectory of observations and hidden parameter writes.
const N: usize = 8;

const GROUP: usize = 0;
const UNION: usize = 1;
const MAJ: usize = 2;
const ALL: usize = 3;
const UNCAPPED: usize = 4;
const GEO: usize = 5;
const TWO: usize = 6;
const ONLINE: usize = 7;
#[derive(Clone, Copy, PartialEq, Debug)]
struct Wallet {
    reference: Funds,
    cash: [Funds; N],
    hits: [i64; N],
    lost: [usize; N],
    cells: [i64; 32],
}
impl Wallet {
    fn new() -> Self {
        let v = Funds { nll: 1., brier: 1. };
        Self {
            reference: v,
            cash: [v; N],
            hits: [16; N],
            lost: [0; N],
            cells: [0; 32],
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
            let group = moved(p, seen, base.u, 0.25);
            r[58] = route::top(&group) as f64;
            let mut legal = [false; N];
            let mut geo = *anchor;
            let mut original = false;
            if seen[i] {
                let votes = [2, 4, 7].map(|n| {
                    let z = x.full.kn.predict(x.clock.hist, n);
                    z[j] > z[i]
                });
                let v = votes.iter().map(|&a| a as usize).sum::<usize>();
                let count = x.full.raw.support(x.clock.hist);
                let strong = anchor[j] >= 0.5 * anchor[i];
                let cell = 8 * v
                    + 4 * (strong as usize)
                    + 2 * ((count == 1) as usize)
                    + (theta < 1. / 3.) as usize;
                r[43] = v as f64;
                r[51] = votes[0] as u8 as f64;
                r[52] = votes[1] as u8 as f64;
                r[54] = votes[2] as u8 as f64;
                r[55] = cell as f64;
                r[56] = w.cells[cell] as f64;
                r[57] = count as f64;
                original =
                    strong && votes[0] && votes[1] && theta < 0.25 && route::top(&group) == j;
                let maj = v >= 2 && strong;
                let all = v == 3 && 4. * anchor[j] >= anchor[i];
                let growth = (v >= 2 && 3. * anchor[j] >= anchor[i]) || (v >= 1 && strong);
                legal[GROUP] = original;
                legal[UNION] = maj || all;
                legal[MAJ] = maj;
                legal[ALL] = all;
                legal[UNCAPPED] = maj || all;
                legal[GEO] = maj || all;
                legal[TWO] = strong && votes[0] && votes[1];
                legal[ONLINE] = maj || all || (growth && w.cells[cell] >= -2);
                if legal.contains(&true) {
                    geo = project(anchor, i, j, true).law;
                    (r[59], r[60]) = verdict(p, &geo);
                }
            }
            for a in 0..N {
                let t = 61 + 7 * a;
                let cap = w.cash[a].cap();
                let room = a == GROUP || a == UNCAPPED || w.lost[a] < 16 + x.clock.seen / 256;
                let exact = r[59] <= w.cash[a].nll + CREDIT && r[60] <= w.cash[a].brier + CREDIT;
                let standard = original && a != GEO;
                let take = legal[a] && room && w.hits[a] > 0 && cap >= 0.25 && (standard || exact);
                if take {
                    arms[a] = if standard { group } else { geo };
                    r[t] = if standard { 1. } else { 2. };
                    assert_eq!(route::top(&arms[a]), j);
                } else {
                    let keep = if seen[i] { 0.5 * theta } else { 1. };
                    let delta = 0.0625_f64.min(cap).min(keep);
                    let bg = moved(p, seen, base.u, delta);
                    if route::top(&bg) == i {
                        arms[a] = bg;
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
        if r[44] == 1. {
            let cell = r[55] as usize;
            w.cells[cell] += (r[45] as usize == y) as i64 - (winner == y) as i64;
        }
        for k in 0..N {
            let current = emit(&self.arms[k], y, &mut r, 6 + k);
            w.cash[k].observe(original, current);
            w.hits[k] += (r[3 * (6 + k) + 2] as usize == y) as i64 - (winner == y) as i64;
            let t = 61 + 7 * k;
            if winner == y && r[3 * (6 + k) + 2] as usize != y {
                w.lost[k] += 1;
            }
            r[t + 4] = w.lost[k] as f64;
            if k != GROUP && k != UNCAPPED {
                assert!(w.lost[k] <= 16 + (x.clock.seen + 1) / 256);
            }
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

// Sampling the current process only. The predictor never sees the measurements.
fn observe(x: &State, w: &Wallet, log: &mut File, time: &std::time::Instant) {
    let now = x.clock.seen;
    let before = time.elapsed().as_micros();
    let rss = std::fs::read_to_string("/proc/self/status").unwrap_or_default();
    let read = |key: &str| {
        rss.lines()
            .find(|l| l.starts_with(key))
            .and_then(|l| l.split_whitespace().nth(1))
            .and_then(|v| v.parse::<usize>().ok())
            .unwrap_or(0)
    };
    let mut total = [0usize; 5];
    let tables: Vec<_> = x
        .fixed
        .iter()
        .chain([&x.near.raw, &x.near.kn, &x.full.raw, &x.full.kn])
        .collect();
    let mut rows = Vec::new();
    for tab in &tables {
        let a = tab.volume();
        rows.push(a);
        for i in 0..5 {
            total[i] += a[i];
        }
    }
    let inline = std::mem::size_of_val(x) + std::mem::size_of_val(w);
    let queue = x.cache.capacity() * std::mem::size_of::<Event>();
    let end = time.elapsed().as_micros();
    writeln!(
        log,
        "{} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {} {}",
        now,
        before,
        end,
        read("VmRSS:"),
        read("VmHWM:"),
        inline,
        queue,
        total[0],
        total[1],
        total[2],
        total[3],
        total[4],
        rows[8][0],
        rows[8][1],
        rows[9][0],
        rows[9][1],
        rows[10][0],
        rows[10][1],
        rows[11][0],
        rows[11][1]
    )
    .unwrap();
}

fn main() {
    let started = std::time::Instant::now();
    let mut log = File::create("volumes.dat").unwrap();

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
        let seen = state.clock.seen;
        if [
            0, 1024, 8192, 32768, 131072, 196608, 197632, 204800, 229376, 393216,
        ]
        .contains(&seen)
        {
            observe(&state, &budget, &mut log, &started);
        }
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
