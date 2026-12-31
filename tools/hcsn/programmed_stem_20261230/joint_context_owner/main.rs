#![forbid(unsafe_code)]
mod kn;
mod route;
use kn::{Clock, Editable, Event, Law, Table};
use route::{Choice, M, Route, Weights, metric, mix, update};
use std::collections::VecDeque;
use std::fs::{File, read};
use std::io::{Read, Write};

const HOLD: usize = 4096;
const WITHDRAW: usize = 257;
const STOPS: [usize; 2] = [32768, 98304];
struct State {
    fixed: Vec<Table>,
    near: Editable,
    full: Editable,
    cache: VecDeque<Event>,
    clock: Clock,
    route: Route,
    base: u16,
}
struct Edit {
    arrived: Event,
    dropped: Option<Event>,
}
impl State {
    fn new() -> Self {
        let code = read("program").unwrap();
        assert_eq!(code.len(), 52);
        assert_eq!(&code[0..8], b"STY1\x08\x08\x03\x0a");
        let fixed: Vec<Table> = (0..8)
            .map(|j| Table::read(&read(format!("t{j}")).unwrap()))
            .collect();
        let full = Editable::new(Table::read(&read("base").unwrap()), fixed[7].clone());
        Self {
            fixed,
            near: full.clone(),
            full,
            cache: VecDeque::new(),
            clock: Clock::default(),
            route: Route::new(),
            base: code[6] as u16,
        }
    }
    fn forecast(&self, p: &mut [Law; M]) -> Choice {
        let h = self.clock.hist;
        let n = self.clock.depth();
        for j in 0..8 {
            p[j] = self.fixed[j].predict(h, n);
        }
        p[8] = self.near.kn.predict(h, n);
        p[9] = self.full.kn.predict(h, n);
        self.route.issue(p)
    }
    fn arrival(&mut self, y: u8, p: &[Law; M]) -> Edit {
        self.route.observe(p, y as usize);
        let x = self.clock.arrival(y, self.base);
        self.near.apply(x, 1);
        self.full.apply(x, 1);
        self.cache.push_back(x);
        let mut old = None;
        if self.cache.len() > HOLD {
            old = self.cache.pop_front();
            self.near.apply(old.unwrap(), -1)
        }
        Edit {
            arrived: x,
            dropped: old,
        }
    }
    fn snapshot(&self) {
        for (i, data) in [&self.near.raw, &self.near.kn, &self.full.raw, &self.full.kn]
            .iter()
            .enumerate()
        {
            data.serialize(File::create_new(format!("save-{}-{i}", self.clock.seen)).unwrap());
        }
    }
    fn fork(&mut self) -> Weights {
        let clock = self.clock.clone();
        let route = self.route.clone();
        let cache = self.cache.clone();
        let mut writes = vec![];
        let mut p = [[0.; 256]; M];
        self.forecast(&mut p);
        let prior = p;
        for j in 0..WITHDRAW {
            self.forecast(&mut p);
            let y = ((j * 37 + 19) % 256) as u8;
            writes.push(self.arrival(y, &p));
        }
        let wrong = self.route.primary;
        for w in writes.iter().rev() {
            assert_eq!(self.cache.pop_back().unwrap(), w.arrived);
            if let Some(y) = w.dropped {
                self.cache.push_front(y);
                self.near.apply(y, 1);
            }
            self.near.apply(w.arrived, -1);
            self.full.apply(w.arrived, -1);
        }
        assert_eq!(self.cache, cache);
        self.route = route;
        self.clock = clock;
        self.forecast(&mut p);
        assert_eq!(prior, p);
        self.snapshot();
        wrong
    }
}

fn main() {
    let mode = std::env::args().nth(1).unwrap();
    assert!(matches!(mode.as_str(), "live" | "control"));
    let live = mode == "live";
    let mut view = State::new();
    let mut pipe = std::io::BufReader::new(std::io::stdin().lock());
    let mut log = std::io::BufWriter::new(std::io::stdout().lock());
    let mut shadow = None;
    let mut p = [[0.; 256]; M];
    loop {
        let t = view.clock.seen;
        if live && STOPS.contains(&t) {
            shadow = Some((view.fork(), t + WITHDRAW));
        }
        let choice = view.forecast(&mut p);
        let counter = shadow.as_ref().map(|(w, _)| mix(&p, w));
        // The forecast has no data dependency on this read. Input is never sought or rewound.
        let mut next = [0u8; 1];
        if pipe.read(&mut next).unwrap() == 0 {
            break;
        }
        let y = next[0] as usize;
        let mut record = [0u8; 368];
        let mut outcome = 0u32;
        for (j, dist) in p.iter().enumerate() {
            let (l, b, ok) = metric(dist, y);
            record[16 * j..16 * j + 8].copy_from_slice(&l.to_le_bytes());
            record[16 * j + 8..16 * j + 16].copy_from_slice(&b.to_le_bytes());
            outcome |= (ok as u32) << j;
        }
        record[288..292].copy_from_slice(&outcome.to_le_bytes());
        record[292] = choice.near as u8;
        record[293] = choice.map as u8;
        for (i, &w) in view.route.primary.iter().enumerate() {
            record[296 + 4 * i..300 + 4 * i].copy_from_slice(&(w as f32).to_le_bytes());
        }
        if let (Some((w, until)), Some(q)) = (&mut shadow, counter) {
            let (l, b, hit) = metric(&q, y);
            record[336] = 1;
            record[337] = hit as u8;
            record[338] = (route::top(&q) != route::top(&p[17])) as u8;
            record[339] = (q != p[17]) as u8;
            let gap: f64 = q.iter().zip(p[17]).map(|(a, b)| (a - b).abs()).sum();
            for (i, v) in [l, b, gap].iter().enumerate() {
                record[344 + 8 * i..352 + 8 * i].copy_from_slice(&v.to_le_bytes());
            }
            update(w, &p, y);
            if *until == t + 1 {
                shadow = None;
            }
        }
        log.write_all(&record).unwrap();
        view.arrival(next[0], &p);
    }
    if live {
        view.snapshot();
    }
    log.flush().unwrap();
}
