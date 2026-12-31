// This file follows the frozen reader up to, but not including, its rollback driver.
use std::collections::HashMap;
const SHARE: f64 = 1. / 512.;
const ALPHAS: [f64; 7] = [
    0.,
    1. / 16.,
    1. / 4.,
    1. / 2.,
    3. / 4.,
    15. / 16.,
    255. / 256.,
];
const LENGTHS: [usize; 7] = [32, 24, 16, 12, 8, 5, 3];
const SIZE: usize = 98;
type Context = [u8; 32];
fn recent(raw: &Context, len: usize) -> Context {
    let mut k = [0; 32];
    k[32 - len..].copy_from_slice(&raw[32 - len..]);
    k
}
#[derive(Clone, Debug, PartialEq)]
struct Pointers {
    tick: usize,
    query: Context,
    ring: VecDeque<Context>,
    tables: [HashMap<Context, (usize, u8)>; 7],
}
impl Pointers {
    fn new() -> Self {
        Self {
            tick: 0,
            query: [0; 32],
            ring: VecDeque::with_capacity(4096),
            tables: std::array::from_fn(|_| HashMap::with_capacity(4096)),
        }
    }
    fn ask(&self, old: &Pending) -> Option<(usize, usize)> {
        for j in 0..2 {
            if let Some(g) = old.hard[j + 1] {
                return Some((g as usize, j));
            }
        }
        for (j, len) in LENGTHS.into_iter().enumerate() {
            if self.tick < len {
                continue;
            }
            if let Some(&(t, v)) = self.tables[j].get(&recent(&self.query, len)) {
                assert!(t < self.tick && self.tick - t <= 4096);
                return Some((v as usize, j + 2));
            }
        }
        None
    }
    fn push(&mut self, y: u8) {
        let expired = if self.ring.len() == 4096 {
            self.ring.pop_front()
        } else {
            None
        };
        for (j, len) in LENGTHS.into_iter().enumerate() {
            let map = &mut self.tables[j];
            if let Some(old) = expired {
                if self.tick >= 4096 + len {
                    let key = recent(&old, len);
                    if map.get(&key).unwrap().0 == self.tick - 4096 {
                        map.remove(&key);
                    }
                }
            }
            if self.tick >= len {
                map.insert(recent(&self.query, len), (self.tick, y));
            }
            assert!(map.len() <= 4096);
        }
        self.ring.push_back(self.query);
        self.query.copy_within(1.., 0);
        self.query[31] = y;
        self.tick += 1;
    }
}
fn revise<const L: usize>(w: &mut [f64; L], pr: [f64; L]) {
    let mut z = 0.;
    for j in 0..L {
        w[j] *= pr[j];
        z += w[j];
    }
    assert!(z > 0.);
    for x in w {
        *x = (1. - SHARE) * (*x / z) + SHARE / L as f64;
    }
}
#[derive(Clone, Debug, PartialEq)]
struct Updates {
    global: [f64; 10],
    local: [[f64; 11]; 32],
    trials: [[u64; 2]; 72],
    strength: [[f64; 7]; 72],
    log_mass: [f64; 16],
    pointers: Pointers,
}
impl Updates {
    fn new() -> Self {
        Self {
            global: [0.1; 10],
            local: [[1. / 11.; 11]; 32],
            trials: [[0; 2]; 72],
            strength: [[1. / 7.; 7]; 72],
            log_mass: [0.; 16],
            pointers: Pointers::new(),
        }
    }
    fn posterior(&self) -> [f64; 16] {
        let m = self.log_mass[route::top(&self.log_mass)];
        let mut z = self.log_mass.map(|v| (v - m).exp());
        let total = z.iter().sum::<f64>();
        for v in &mut z {
            *v /= total;
        }
        z
    }
}
fn add(q: &mut Law, a: f64, p: &Law) {
    for i in 0..256 {
        q[i] += a * p[i];
    }
}
struct Offers {
    laws: [Law; 7],
    bucket: usize,
    guess: Option<(usize, usize)>,
    prior: [f64; 16],
}
impl Offers {
    fn new(u: &Updates, old: &Pending) -> Self {
        let f = &old.laws;
        let p = f[0];
        let active = |j: usize| old.flags[j] >= 0.;
        let conflict = active(7) && active(9) && old.flags[7] != old.flags[9];
        let bucket = active(2) as usize
            + 2 * active(3) as usize
            + 4 * active(7) as usize
            + 8 * active(9) as usize
            + 16 * conflict as usize;
        let anchor = if active(1) { f[1] } else { f[9] };
        let mut local = route::mix(f, &u.local[bucket][..10]);
        add(&mut local, u.local[bucket][10], &anchor);
        let mut trust = p;
        let mut chain = p;
        let mut guess = None;
        if let Some((g, source)) = u.pointers.ask(old) {
            let band = [0.01, 0.125, 0.5]
                .into_iter()
                .filter(|&x| p[g] >= x)
                .count();
            let ix = 8 * source + 4 * usize::from(route::top(&p) == g) + band;
            guess = Some((g, ix));
            let [hits, n] = u.trials[ix];
            let r = (hits as f64 + 1.) / (n as f64 + 2.);
            if r > p[g] {
                trust = p.map(|v| v * (1. - r) / (1. - p[g]));
                trust[g] = r;
            }
            let a = ALPHAS
                .iter()
                .zip(u.strength[ix])
                .map(|(x, w)| x * w)
                .sum::<f64>();
            chain = p.map(|v| (1. - a) * v);
            chain[g] += a;
        }
        let prior = u.posterior();
        let mut laws = [
            route::mix(f, &[0.1; 10]),
            anchor,
            route::mix(f, &u.global),
            local,
            trust,
            chain,
            [0.; 256],
        ];
        let mut q = route::mix(f, &prior[..10]);
        for i in 0..6 {
            add(&mut q, prior[10 + i], &laws[i]);
        }
        laws[6] = q;
        Self {
            laws,
            bucket,
            guess,
            prior,
        }
    }
    fn update(&self, u: &mut Updates, old: &Pending, label: u8, row: &mut [f64; SIZE]) {
        let y = label as usize;
        let f = &old.laws;
        let at = std::array::from_fn(|j| f[j][y]);
        revise(&mut u.global, at);
        revise(
            &mut u.local[self.bucket],
            std::array::from_fn(|j| if j < 10 { at[j] } else { self.laws[1][y] }),
        );
        row[76] = self.bucket as f64;
        row[77] = -1.;
        row[78] = -1.;
        if let Some((g, ix)) = self.guess {
            let truth = usize::from(g == y);
            u.trials[ix][0] += truth as u64;
            u.trials[ix][1] += 1;
            let pr = ALPHAS.map(|a| (1. - a) * at[0] + a * truth as f64);
            revise(&mut u.strength[ix], pr);
            row[77] = g as f64;
            row[78] = ix as f64;
        }
        row[79] = u.pointers.tables.iter().map(|h| h.len()).sum::<usize>() as f64;
        row[80..96].copy_from_slice(&self.prior);
        row[96] = self.guess.map_or(-1., |(g, _)| f[0][g]);
        row[97] = f[0][route::top(&f[0])];
        for (j, p) in self.laws.iter().enumerate() {
            let (nll, brier, _) = metric(p, y);
            row[55 + 3 * j] = nll;
            row[56 + 3 * j] = brier;
            row[57 + 3 * j] = route::top(p) as f64;
        }
        for i in 0..16 {
            u.log_mass[i] -= if i < 10 {
                row[5 * i]
            } else {
                row[55 + 3 * (i - 10)]
            };
        }
        u.pointers.push(label);
    }
}
fn withdraw(x: &mut State, w: &mut Extra, u: &mut Updates, k: &Kernel) {
    let route = x.route.clone();
    let clock = x.clock.clone();
    let cache = x.cache.clone();
    let snapshot = w.clone();
    let router = u.clone();
    let mut t = Meter::default();
    let old = Pending::forecast(x, w, k, &mut t);
    let before = Offers::new(u, &old);
    let mut edits = Vec::new();
    for j in 0..WITHDRAW {
        let f = Pending::forecast(x, w, k, &mut t);
        let more = Offers::new(u, &f);
        let b = ((37 * j + 19) % 256) as u8;
        let (start, e) = f.settle(x, w, b, &mut t);
        let mut row = [0.; SIZE];
        row[..WIDTH].copy_from_slice(&start);
        more.update(u, &f, b, &mut row);
        edits.push(e);
    }
    for e in edits.iter().rev() {
        assert_eq!(x.cache.pop_back().unwrap(), e.arrived);
        if let Some(y) = e.dropped {
            x.cache.push_front(y);
            x.near.apply(y, 1);
        }
        x.near.apply(e.arrived, -1);
        x.full.apply(e.arrived, -1);
    }
    x.route = route;
    x.clock = clock;
    assert_eq!(cache, x.cache);
    *w = snapshot;
    *u = router;
    let end = Pending::forecast(x, w, k, &mut t);
    let after = Offers::new(u, &end);
    assert_eq!(old.experts, end.experts);
    assert_eq!(old.laws, end.laws);
    assert_eq!(old.hard, end.hard);
    assert_eq!(old.soft, end.soft);
    assert_eq!(before.laws, after.laws);
    assert_eq!(before.guess, after.guess);
    assert_eq!(before.prior, after.prior);
    x.snapshot();
}
fn main() {
    let live = match std::env::args().nth(1).unwrap().as_str() {
        "live" => true,
        "control" => false,
        _ => panic!(),
    };
    let mut src = std::io::BufReader::new(std::io::stdin().lock());
    let mut dst = std::io::BufWriter::new(std::io::stdout().lock());
    let mut x = State::new();
    let mut extra = Extra::new();
    let mut u = Updates::new();
    let kernel = Kernel::new();
    let mut meter = Meter::default();
    let mut elapsed = [0u128; 2];
    let mut peak = 0;
    loop {
        if live && [32768, 131072].contains(&x.clock.seen) {
            withdraw(&mut x, &mut extra, &mut u, &kernel);
        }
        let forecast = Pending::forecast(&x, &extra, &kernel, &mut meter);
        let a = std::time::Instant::now();
        let offered = Offers::new(&u, &forecast);
        elapsed[0] += a.elapsed().as_nanos();
        let mut next = [0u8; 1];
        if src.read(&mut next).unwrap() == 0 {
            break;
        }
        let (init, _) = forecast.settle(&mut x, &mut extra, next[0], &mut meter);
        let mut row = [0.; SIZE];
        row[..WIDTH].copy_from_slice(&init);
        let a = std::time::Instant::now();
        offered.update(&mut u, &forecast, next[0], &mut row);
        elapsed[1] += a.elapsed().as_nanos();
        peak = peak.max(row[79] as usize);
        for v in row {
            dst.write_all(&v.to_le_bytes()).unwrap();
        }
    }
    if live {
        x.snapshot();
    }
    dst.flush().unwrap();
    let mut log = File::create("fusion_cost").unwrap();
    use std::mem::size_of;
    for z in [
        elapsed[0] as usize,
        elapsed[1] as usize,
        peak,
        size_of::<Updates>(),
        size_of::<Context>(),
        size_of::<(Context, (usize, u8))>(),
        u.pointers.ring.capacity(),
        u.pointers.tables.iter().map(|h| h.capacity()).sum(),
    ] {
        writeln!(log, "{}", z).unwrap();
    }
}
