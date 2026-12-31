#[derive(Default)]
struct Meter {
    ns: [u128; 5],
    field_peak: usize,
    token_peak: usize,
    dict_peak: usize,
}
struct Pending {
    experts: [Law; M],
    hard: [Option<u8>; HARD],
    soft: Option<(Law, bool)>,
    laws: [Law; N],
    flags: [f64; N],
    shape: Option<Chunk>,
}
impl Pending {
    fn forecast(x: &State, w: &Extra, k: &Kernel, t: &mut Meter) -> Self {
        let mut experts = [[0.; 256]; M];
        x.forecast(&mut experts);
        let mut hard = [None; HARD];
        let a = std::time::Instant::now();
        let shape = w.fields.view();
        hard[..6].copy_from_slice(&w.fields.propose(shape));
        let b = std::time::Instant::now();
        hard[6] = w.window.last();
        let c = std::time::Instant::now();
        let soft = w.window.attention(k);
        let d = std::time::Instant::now();
        t.ns[0] += (b - a).as_nanos();
        t.ns[1] += (c - b).as_nanos();
        t.ns[2] += (d - c).as_nanos();
        let base = &experts[17];
        let mut laws = [*base; N];
        let mut flags = [-1.; N];
        let mut save = |a: usize, p: &Law, active: bool, guess: Option<usize>| {
            laws[a] = *p;
            assert_eq!(active, guess.is_some());
            flags[a] = guess.map_or(-1., |ix| ix as f64);
        };
        for (ix, g) in hard.iter().enumerate() {
            if let Some(a) = g {
                let mut q = base.map(|v| 0.25 * v);
                q[*a as usize] += 0.75;
                assert_eq!(route::top(&q), *a as usize);
                save(ix + 1, &q, true, Some(*a as usize));
            } else {
                save(ix + 1, base, false, None);
            }
        }
        let mut dense = None;
        let mut strict = false;
        if let Some((att, exact)) = &soft {
            let winner = route::top(att);
            strict = *exact && att[winner] >= 0.7;
            let q: Law = std::array::from_fn(|i| 0.25 * base[i] + 0.75 * att[i]);
            dense = Some((q, winner));
        }
        for ix in 8..N {
            if let Some((law, j)) = &dense {
                if ix == 8 || strict {
                    save(ix, law, true, Some(*j));
                    continue;
                }
            }
            save(ix, base, false, None);
        }
        Self {
            experts,
            hard,
            soft,
            shape,
            laws,
            flags,
        }
    }
    fn settle(
        &self,
        x: &mut State,
        w: &mut Extra,
        label: u8,
        t: &mut Meter,
    ) -> ([f64; WIDTH], Edit) {
        let y = label as usize;
        let mut entry = [0.; WIDTH];
        for (a, p) in self.laws.iter().enumerate() {
            let (l, b, _) = metric(p, y);
            entry[5 * a] = l;
            entry[5 * a + 1] = b;
            entry[5 * a + 2] = route::top(p) as f64;
            entry[5 * a + 3] = (self.flags[a] >= 0.) as u8 as f64;
            entry[5 * a + 4] = self.flags[a];
        }
        if let Some(c) = self.shape {
            entry[50] = if c.key.is_some() { 1. } else { 0. };
            entry[51] = c.stem.n as f64;
        } else {
            entry[51] = -1.;
        }
        if let Some((att, exact)) = &self.soft {
            entry[52] = *exact as u8 as f64;
            entry[53] = att[route::top(att)];
            entry[54] = att[y];
        }
        let a = std::time::Instant::now();
        w.fields.push(self.shape, label);
        let b = std::time::Instant::now();
        w.window.push(label);
        let c = std::time::Instant::now();
        t.ns[3] += (b - a).as_nanos();
        t.ns[4] += (c - b).as_nanos();
        t.field_peak = t.field_peak.max(w.fields.records.len());
        t.token_peak = t.token_peak.max(w.fields.tokens.len());
        t.dict_peak = t.dict_peak.max(w.window.dict.len());
        (entry, x.arrival(label, &self.experts))
    }
}
fn restore(x: &mut State, w: &mut Extra, k: &Kernel) {
    let route = x.route.clone();
    let clock = x.clock.clone();
    let cache = x.cache.clone();
    let snapshot = w.clone();
    let mut t = Meter::default();
    let old = Pending::forecast(x, w, k, &mut t);
    let mut edits = Vec::new();
    for j in 0..WITHDRAW {
        let f = Pending::forecast(x, w, k, &mut t);
        edits.push(f.settle(x, w, ((37 * j + 19) % 256) as u8, &mut t).1);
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
    let end = Pending::forecast(x, w, k, &mut t);
    assert_eq!(old.experts, end.experts);
    assert_eq!(old.laws, end.laws);
    assert_eq!(old.hard, end.hard);
    assert_eq!(old.soft, end.soft);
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
    let kernel = Kernel::new();
    let mut meter = Meter::default();
    loop {
        if live && [32768, 131072].contains(&x.clock.seen) {
            restore(&mut x, &mut extra, &kernel);
        }
        let forecast = Pending::forecast(&x, &extra, &kernel, &mut meter);
        let mut next = [0u8; 1];
        if src.read(&mut next).unwrap() == 0 {
            break;
        }
        let (row, _) = forecast.settle(&mut x, &mut extra, next[0], &mut meter);
        for v in row {
            dst.write_all(&v.to_le_bytes()).unwrap();
        }
    }
    if live {
        x.snapshot();
    }
    dst.flush().unwrap();
    let mut log = File::create("cost").unwrap();
    for v in meter.ns {
        writeln!(log, "{}", v).unwrap();
    }
    use std::mem::size_of;
    for v in [
        meter.field_peak,
        meter.token_peak,
        meter.dict_peak,
        size_of::<Chunk>(),
        size_of::<Entries>(),
        size_of::<Pair>(),
        size_of::<Kernel>(),
        size_of::<Direct>(),
        size_of::<(u64, (usize, u8))>(),
    ] {
        writeln!(log, "{}", v).unwrap();
    }
}
