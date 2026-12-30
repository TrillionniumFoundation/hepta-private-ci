use codex_hepta_neuron::hcsn_qvi::{LOW, MAX_SEQUENCE_STEPS, SPAN, State};
type Row = [f64; 5];

#[derive(Clone, Copy)]
enum Frame {
    Present(Row),
    Foreign(Row),
    Silent,
}
#[derive(Clone, Copy)]
enum Clock {
    Wall,
    Raw,
    Event,
}

#[derive(Clone)]
struct Acc {
    state: State,
    sum: [f64; 4],
    count: usize,
    now: u64,
    last: Option<u64>,
    revision: u64,
}
fn upper(s: &State, i: usize) -> f64 {
    2. * (s.boundary[4 + i] - LOW) / SPAN - 1.
}

impl Acc {
    fn new(m: &Model, t: u64, revision: u64) -> Self {
        Self {
            state: m.initial_state().unwrap(),
            sum: [0.; 4],
            count: 0,
            now: t,
            last: None,
            revision,
        }
    }
    fn step(&mut self, m: &Model, tick: Frame, clock: Clock) -> Result<(), &'static str> {
        let t = self.now.checked_add(1).ok_or("wall overflow")?;
        let x = match (tick, clock) {
            (Frame::Present(y), _) => Some(y),
            (Frame::Foreign(y), Clock::Raw) => Some(y),
            (_, Clock::Event) => None,
            _ => Some([0.; 5]),
        };
        if let Some(y) = x {
            if self.count + 1 >= MAX_SEQUENCE_STEPS {
                return Err("reserved marker");
            }
            let next = m.step(&self.state, y).map_err(|_| "numerical")?.state;
            for i in 0..4 {
                self.sum[i] += upper(&next, i);
            }
            self.state = next;
            self.count += 1;
        }
        self.now = t;
        if matches!(tick, Frame::Present(_)) {
            self.last = Some(t);
        }
        Ok(())
    }
    fn observe(&self, m: &Model) -> [f64; 8] {
        let final_state = m.step(&self.state, [0.; 5]).unwrap().state;
        std::array::from_fn(|k| {
            let y = upper(&final_state, k % 4);
            if k < 4 {
                (self.sum[k] + y) / (self.count + 1) as f64
            } else {
                y
            }
        })
    }
    fn age(&self) -> Option<u64> {
        self.last.and_then(|s| self.now.checked_sub(s))
    }
    fn accepts(&self, revision: u64, max_age: u64) -> bool {
        self.revision == revision && self.age().is_some_and(|age| age <= max_age)
    }
    fn same_numeric(&self, other: &Self) -> bool {
        self.count == other.count
            && self.sum == other.sum
            && self.state.active == other.state.active
            && self.state.age == other.state.age
            && self.state.boundary == other.state.boundary
            && self.state.escape == other.state.escape
    }
}

struct Reader {
    model: Model,
    stem: MultimodalStemProjectionV1,
    art: MemoryCellArtifactV1,
}
impl Reader {
    fn read(&self, f: &[f64; 8]) -> (u32, Trial) {
        let features = f.iter().map(|x| (x * Q as f64).round() as i64).collect();
        let inputs = vec![ModalityInputV1 {
            modality_id: id("research.qvi"),
            features_q24: features,
        }];
        let request = MultimodalStemRequestV1 {
            generation: gen1(),
            source_digest: canonical_multimodal_source_digest_v1(&inputs),
            modality_manifest_digest: self.stem.manifest_digest(),
            inputs,
        };
        let raw = self.stem.project(&request).unwrap();
        if raw.feature_vector_q24().iter().any(|v| v.abs() > Q) {
            return (u32::MAX, (Vec::new(), Vec::new()));
        }
        let q = project(&self.stem, f);
        assert_eq!(raw.feature_vector_q24(), q.as_slice());
        let input: Vec<i16> = q
            .iter()
            .map(|z| ((z + 2048).div_euclid(4096)) as i16)
            .collect();
        let result = self.art.predict_q12(&input).unwrap();
        (result.value, (q, result.logits_q24))
    }
    fn value(&self, a: &Acc) -> u32 {
        self.read(&a.observe(&self.model)).0
    }
    fn advance(&self, st: &mut Acc, clock: Clock, frames: impl IntoIterator<Item = Frame>) {
        for frame in frames {
            st.step(&self.model, frame, clock).unwrap();
        }
    }
    fn from(&self, series: &[Row], time: u64, revision: u64) -> Acc {
        let mut a = Acc::new(&self.model, time, revision);
        self.advance(
            &mut a,
            Clock::Event,
            series.iter().copied().map(Frame::Present),
        );
        a
    }
}
fn block(word: usize, width: usize) -> Vec<Row> {
    sequence(word, word, width, 0, 0.)[..width].to_vec()
}

#[derive(Clone)]
struct Ledger {
    rev: u64,
    blocks: Vec<(u64, Vec<Row>)>,
    retired: Vec<u64>,
}
impl Ledger {
    fn append(&mut self, id: u64, signal: Vec<Row>) -> Result<bool, &'static str> {
        if id == 0 || self.retired.contains(&id) {
            return Err("old id");
        }
        if let Some((_, old)) = self.blocks.iter().find(|p| p.0 == id) {
            return if *old == signal {
                Ok(false)
            } else {
                Err("conflict")
            };
        }
        if self.blocks.last().is_some_and(|p| id < p.0) || self.retired.iter().any(|t| *t >= id) {
            return Err("order");
        }
        if signal.is_empty()
            || signal.len() > 64
            || self.blocks.len() == 3
            || signal.iter().flatten().any(|x| !x.is_finite())
        {
            return Err("bounds");
        }
        self.blocks.push((id, signal));
        Ok(true)
    }
    fn withdraw(&mut self, old: u64, id: u64) -> Result<(), &'static str> {
        if self.rev != old || self.retired.len() >= 3 {
            return Err("generation");
        }
        let index = self
            .blocks
            .iter()
            .position(|p| p.0 == id)
            .ok_or("no event")?;
        self.rev = self.rev.checked_add(1).ok_or("generation")?;
        self.blocks.remove(index);
        self.retired.push(id);
        Ok(())
    }
    fn rebuild(&self, r: &Reader, now: u64) -> Acc {
        let rows: Vec<Row> = self
            .blocks
            .iter()
            .flat_map(|(_, v)| v.iter().copied())
            .collect();
        let mut state = r.from(&rows, 0, self.rev);
        state.now = now;
        state.last = self.blocks.last().map(|p| p.0);
        state
    }
}
type Stats = [usize; 5];
fn record(row: &mut Stats, code: u32, target: usize) {
    if code == u32::MAX {
        row[if target < 10 { 3 } else { 4 }] += 1;
        return;
    }
    if target < 10 {
        row[0] += usize::from(code == class(target));
        row[2] += usize::from(code == 0);
    } else {
        row[1] += usize::from(code == 0);
    }
}

fn protocol(r: &Reader, a: usize, b: usize, base: &Acc, mid: &Acc, hist: &mut [Stats; 4]) {
    let x = block(a, 12);
    let y = block(b, 12);
    let mut journal = Ledger {
        rev: 1,
        blocks: vec![],
        retired: vec![],
    };
    assert_eq!(journal.append(12, x.clone()), Ok(true));
    assert_eq!(journal.append(24, y.clone()), Ok(true));
    assert_eq!(journal.append(24, y.clone()), Ok(false));
    assert_eq!(journal.append(24, block(b ^ 15, 12)), Err("conflict"));
    assert_eq!(journal.append(16, y.clone()), Err("order"));
    assert!(journal.rebuild(r, 24).same_numeric(base));
    let mut dup = base.clone();
    r.advance(
        &mut dup,
        Clock::Event,
        x.iter().copied().map(Frame::Present),
    );
    record(&mut hist[0], r.value(&dup), b);
    let mut remove_first = journal.clone();
    remove_first.withdraw(1, 12).unwrap();
    assert_eq!(remove_first.append(12, x.clone()), Err("old id"));
    assert!(remove_first.withdraw(1, 24).is_err());
    let child = remove_first.rebuild(r, 24);
    assert!(child.same_numeric(&r.from(&y, 0, 2)));
    assert!(!base.accepts(remove_first.rev, 7));
    record(&mut hist[1], r.value(&child), b);
    journal.withdraw(1, 24).unwrap();
    assert_eq!(journal.append(16, y.clone()), Err("order"));
    let rolled = journal.rebuild(r, 24);
    assert!(rolled.same_numeric(mid));
    assert_eq!(rolled.age(), Some(12));
    assert!(!rolled.accepts(2, 7));
    record(&mut hist[2], r.value(&rolled), a);
    record(&mut hist[3], r.value(base), b);
}

fn clock_test_impl(r: &Reader) -> Value {
    let mut physical = vec![[0usize; 5]; 128];
    let mut event = physical.clone();
    let mut effect = [[0usize; 5]; 4];
    let offsets = [1usize, 4, 8, 16, 32, 64];
    let duration = [1usize, 2, 4, 6, 8, 12, 16, 20, 24, 32, 48, 64];
    let lens = [1usize, 2, 4, 8, 12, 24, 48];
    let mut phase = [[[0usize; 5]; 3]; 6];
    let mut span = [[[0usize; 5]; 3]; 12];
    let mut noise = [[[0usize; 5]; 4]; 7];
    let mut no_history = [0usize; 5];
    let mut ticks_in = Vec::new();
    let mut runs = 0;
    let mut restore = 0;
    let mut count = 0;
    let mut all_zero = 0;
    for a in 0..16 {
        for b in 0..16 {
            let x = block(a, 12);
            let y = block(b, 12);
            let rows = sequence(a, b, 12, 0, 0.);
            let mid = r.from(&x, 0, 1);
            let mut state = mid.clone();
            r.advance(
                &mut state,
                Clock::Event,
                y.iter().copied().map(Frame::Present),
            );
            let fresh = r.from(&rows, 0, 1);
            assert!(state.same_numeric(&fresh));
            assert_eq!(state.observe(&r.model), fresh.observe(&r.model));
            assert_eq!(
                r.from(&rows, 1_000_000, 1).observe(&r.model),
                fresh.observe(&r.model)
            );
            let mut erased = mid.clone();
            erased.sum = [0.; 4];
            erased.count = 0;
            r.advance(
                &mut erased,
                Clock::Event,
                y.iter().copied().map(Frame::Present),
            );
            record(&mut no_history, r.value(&erased), b);
            restore += 1;
            protocol(r, a, b, &fresh, &mid, &mut effect);
            let mut real = fresh.clone();
            let mut compressed = fresh.clone();
            for g in 0..128 {
                assert_eq!(real.age(), Some(g as u64));
                assert_eq!(compressed.age(), Some(g as u64));
                assert_eq!(compressed.accepts(1, 7), g <= 7);
                assert!(fresh.same_numeric(&compressed));
                let feature = real.observe(&r.model);
                let (event_code, trial) = r.read(&compressed.observe(&r.model));
                record(&mut physical[g], r.read(&feature).0, b);
                record(&mut event[g], event_code, b);
                if g == 23 {
                    ticks_in.push(trial);
                }
                if [0, 7, 23, 63, 127].contains(&g) {
                    let output = r
                        .model
                        .forward(&sequence(a, b, 12, g + 1, 0.), TraceMode::Omit)
                        .unwrap();
                    assert_eq!(feature, output.features);
                    count += 1;
                }
                real.step(&r.model, Frame::Silent, Clock::Wall).unwrap();
                compressed
                    .step(&r.model, Frame::Silent, Clock::Event)
                    .unwrap();
                runs += 1;
            }
            let mut zero = fresh.clone();
            zero.step(&r.model, Frame::Present([0.; 5]), Clock::Event)
                .unwrap();
            assert_eq!(zero.age(), Some(0));
            assert_eq!(zero.count, 25);
            all_zero += usize::from(!zero.same_numeric(&fresh));
            for (index, n) in offsets.into_iter().enumerate() {
                for (slot, lead) in [true, false].into_iter().enumerate() {
                    let zeros = std::iter::repeat_n(Frame::Silent, n);
                    let stream: Vec<Frame> = if lead {
                        zeros
                            .chain(rows.iter().copied().map(Frame::Present))
                            .collect()
                    } else {
                        x.iter()
                            .copied()
                            .map(Frame::Present)
                            .chain(zeros)
                            .chain(y.iter().copied().map(Frame::Present))
                            .collect()
                    };
                    let mut v = Acc::new(&r.model, 0, 1);
                    let mut z = v.clone();
                    r.advance(&mut v, Clock::Wall, stream.iter().copied());
                    r.advance(&mut z, Clock::Event, stream);
                    assert!(z.same_numeric(&fresh));
                    record(&mut phase[index][slot], r.value(&v), b);
                    if !lead {
                        record(&mut phase[index][2], r.value(&z), b);
                    }
                }
            }
            for (index, n) in duration.into_iter().enumerate() {
                for (slot, (first, last)) in [(n, n), (n, 12), (12, n)].into_iter().enumerate() {
                    let mut h = block(a, first);
                    h.extend(block(b, last));
                    record(&mut span[index][slot], r.value(&r.from(&h, 0, 1)), b);
                }
            }
            for (index, n) in lens.into_iter().enumerate() {
                let extra = block(b ^ 15, n);
                for (slot, mode) in [Clock::Raw, Clock::Wall, Clock::Event]
                    .into_iter()
                    .enumerate()
                {
                    let mut z = fresh.clone();
                    r.advance(&mut z, mode, extra.iter().copied().map(Frame::Foreign));
                    assert_eq!(z.age(), Some(n as u64));
                    record(&mut noise[index][slot], r.value(&z), b);
                }
                let mut own = fresh.clone();
                r.advance(
                    &mut own,
                    Clock::Event,
                    extra.into_iter().map(Frame::Present),
                );
                assert_eq!(own.age(), Some(0));
                record(&mut noise[index][3], r.value(&own), b ^ 15);
            }
        }
    }
    let mut edge = Acc::new(&r.model, u64::MAX, 1);
    assert_eq!(
        edge.step(&r.model, Frame::Silent, Clock::Event),
        Err("wall overflow")
    );
    edge.now = 0;
    edge.count = MAX_SEQUENCE_STEPS - 1;
    assert_eq!(
        edge.step(&r.model, Frame::Present([0.; 5]), Clock::Event),
        Err("reserved marker")
    );
    let receipts = ticks(
        &memory(),
        digest(&r.model.encode()),
        r.stem.manifest_digest(),
        &ticks_in,
    );
    json!({"authority":"DENY_ALL","external_actions":0,"runtime":receipts,
           "queries":runs,"snapshot_pairs":restore,"forward_pairs":count,"explicit_zero_updates":all_zero,
           "physical":physical,"event":event,"lost_prefix":no_history,"journal":effect,
           "offsets":offsets,"phase":phase,"widths":duration,"duration":span,"foreign":lens,"interference":noise})
}
pub fn clock_test() {
    let r = Reader {
        model: Model::decode(&Model::from_parameters(parameters(ALPHA)).unwrap().encode()).unwrap(),
        stem: stem(),
        art: MemoryCellArtifactV1::from_bytes(&memory()).unwrap(),
    };
    println!("{}", clock_test_impl(&r));
}
