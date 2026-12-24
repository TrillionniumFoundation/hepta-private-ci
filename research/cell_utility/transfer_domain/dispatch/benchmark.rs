//! Offline CPU benchmark of immutable native CellHeadV1 instances.
//! No model receipt, durable route, access grant, peer, or action execution.
use codex_hepta_neuron::{
    CellHeadV1, SharedEncoderDriver, SharedEncoderDriverError, SharedEncoderOutputV1,
    SharedEncoderOwnerV1, SharedEncoderRequestV1, SharedFeatureBatchV1,
    canonical_cell_head_digest_v1, canonical_shared_encoder_feature_digest_v1,
    canonical_shared_encoder_input_digest_v1,
};
use codex_hepta_types::{Digest32, Generation, StableId};
use serde::Deserialize;
use serde_json::{Value, json};
use std::error::Error;
use std::hint::black_box;
use std::io::Read;
use std::time::Instant;

const Q: i64 = 1 << 24;
const ALL: [usize; 8] = [0, 1, 2, 3, 4, 5, 6, 7];
const SIX: [[usize; 6]; 2] = [[0, 1, 2, 3, 5, 7], [0, 1, 2, 4, 6, 7]];
const UNIFORM: [f64; 6] = [1.0 / 6.0; 6];
type ResultOf<T> = Result<T, Box<dyn Error>>;
type Owner = SharedEncoderOwnerV1<Identity>;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Task {
    reset: bool,
    bits: Vec<u64>,
    labels: Vec<u8>,
    // Independent integer reference, checked only outside timed paths.
    exact: Vec<[[i64; 2]; 8]>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Packet {
    encoder: String,
    weights: Vec<[Vec<i64>; 2]>,
    tasks: Vec<Task>,
}

struct Identity;
impl SharedEncoderDriver for Identity {
    fn encode(
        &mut self,
        req: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: req.request_id.clone(),
            generation: req.generation,
            encoder_digest: req.encoder_digest,
            input_digest: req.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&req.input_features_q24),
            feature_vector_q24: req.input_features_q24.clone(),
        })
    }
}

struct Bank {
    encoder: Digest32,
    generation: Generation,
    heads: Vec<CellHeadV1>,
    ids: [StableId; 8],
    six_ids: [[StableId; 6]; 2],
}

impl Bank {
    fn build(p: &Packet) -> ResultOf<Self> {
        let encoder = p.encoder.parse()?;
        let generation = Generation::new(1)?;
        let mut heads = Vec::with_capacity(8);
        let mut ids = Vec::with_capacity(8);
        for (i, rows) in p.weights.iter().enumerate() {
            let id = StableId::new(format!("candidate-{i}"))?;
            let mut weights = vec![0; 4 * 64];
            let mut bias = vec![0; 4];
            for (j, row) in rows.iter().enumerate() {
                if row.len() != 65 {
                    return Err("head shape".into());
                }
                weights[j * 64..(j + 1) * 64].copy_from_slice(&row[..64]);
                bias[j] = row[64];
            }
            let digest =
                canonical_cell_head_digest_v1(&id, generation, encoder, 64, 2, &weights, &bias, 0);
            heads.push(CellHeadV1::new(
                id.clone(),
                generation,
                encoder,
                digest,
                64,
                2,
                weights,
                bias,
                0,
            )?);
            ids.push(id);
        }
        let ids: [StableId; 8] = ids.try_into().map_err(|_| "head count")?;
        let six_ids = SIX.map(|group| group.map(|i| ids[i].clone()));
        Ok(Self {
            encoder,
            generation,
            heads,
            ids,
            six_ids,
        })
    }

    fn encode(
        &self,
        owner: &mut Owner,
        i: usize,
        bits: u64,
        ids: &[StableId],
    ) -> ResultOf<SharedFeatureBatchV1> {
        let x: Vec<i64> = (0..64).map(|j| (((bits >> j) & 1) as i64) * Q).collect();
        let req = SharedEncoderRequestV1 {
            request_id: StableId::new(format!("row-{i}"))?,
            generation: self.generation,
            encoder_digest: self.encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&x),
            input_features_q24: x,
        };
        Ok(owner.encode_for_cells(&req, ids)?)
    }

    fn score(&self, id: usize, batch: &SharedFeatureBatchV1) -> ResultOf<Score> {
        let v = self.heads[id].evaluate(batch)?;
        if v.abstain || v.value_q24 != 0 || v.uncertainty_q24 != 0 || v.cell_id != self.ids[id] {
            return Err("unexpected head".into());
        }
        Ok(Score {
            id,
            logits: v.action_logits_q24.as_ref().try_into()?,
            digest: v.action_digest,
        })
    }
}

#[derive(Copy, Clone, Eq, PartialEq)]
struct Score {
    id: usize,
    logits: [i64; 2],
    digest: Digest32,
}

impl Score {
    fn error(self, label: u8) -> usize {
        let k = usize::from(label);
        usize::from(self.logits[k] <= self.logits[1 - k])
    }
}

fn winner(p: &[f64; 6]) -> usize {
    (1..6).fold(0, |a, b| if p[b] > p[a] { b } else { a })
}

fn update(p: &mut [f64; 6], errors: &[usize; 6], n: usize) {
    const SHARE: f64 = 1.0 / 98.0;
    for (pi, &e) in p.iter_mut().zip(errors) {
        *pi *= (-0.5 * e as f64 / n as f64).exp();
    }
    let z: f64 = p.iter().sum();
    for pi in p {
        let w = *pi / z;
        *pi = (1.0 - SHARE) * w + SHARE * (1.0 - w) / 5.0;
    }
}

struct Row {
    i: usize,
    bits: u64,
    choice: usize,
    cache: SharedFeatureBatchV1,
}

impl Row {
    fn role(&self) -> usize {
        (self.bits & 1) as usize
    }
}

struct Block {
    start: usize,
    end: usize,
    reset: bool,
    before: [f64; 6],
    errors: [usize; 6],
}

struct Stream {
    rows: Vec<Row>,
    blocks: Vec<Block>,
    reference: Vec<[Score; 8]>,
}

fn prepare(p: &Packet, bank: &Bank, owner: &mut Owner) -> ResultOf<Stream> {
    if !(1..=1024).contains(&p.tasks.len())
        || !p.tasks[0].reset
        || !(1..=65536).contains(&p.tasks.iter().map(|t| t.bits.len()).sum::<usize>())
    {
        return Err("stream size or reset".into());
    }
    let mut rows = Vec::new();
    let mut reference = Vec::new();
    let mut blocks = Vec::new();
    let mut probs = UNIFORM;
    for t in &p.tasks {
        if t.bits.is_empty()
            || t.bits.len() != t.labels.len()
            || t.bits.len() != t.exact.len()
            || t.labels.iter().any(|&y| y > 1)
        {
            return Err("task shape or label".into());
        }
        if t.reset {
            probs = UNIFORM;
        }
        let choice = winner(&probs);
        let start = rows.len();
        let mut errors = [0; 6];
        for ((&bits, exact), &y) in t.bits.iter().zip(&t.exact).zip(&t.labels) {
            let i = rows.len();
            let cache = bank.encode(owner, i, bits, &bank.ids)?;
            let mut scores = Vec::with_capacity(8);
            for (id, expected) in exact.iter().enumerate() {
                let score = bank.score(id, &cache)?;
                if score.logits != *expected {
                    return Err("wrong integer reference".into());
                }
                scores.push(score);
            }
            let row = Row {
                i,
                bits,
                cache,
                choice,
            };
            for (e, id) in errors.iter_mut().zip(SIX[row.role()]) {
                *e += scores[id].error(y);
            }
            rows.push(row);
            reference.push(scores.try_into().map_err(|_| "reference shape")?);
        }
        blocks.push(Block {
            start,
            end: rows.len(),
            reset: t.reset,
            before: probs,
            errors,
        });
        update(&mut probs, &errors, t.bits.len());
    }
    Ok(Stream {
        rows,
        blocks,
        reference,
    })
}

#[derive(Copy, Clone, Debug)]
enum Arm {
    Single,
    Split,
    Both,
    Serve,
    Six,
    Eight,
    Cycle,
    CycleEight,
}
use Arm::*;
const ARMS: [Arm; 8] = [Single, Split, Both, Serve, Six, Eight, Cycle, CycleEight];

impl Arm {
    fn choose(self, row: &Row) -> usize {
        match self {
            Single => 2,
            Split | Both => 5 + row.role(),
            Serve | Six | Eight => SIX[row.role()][row.choice],
            Cycle | CycleEight => row.i % 8,
        }
    }
    fn calls(self) -> usize {
        match self {
            Single | Split | Serve | Cycle => 1,
            Both => 2,
            Six => 6,
            Eight | CycleEight => 8,
        }
    }
}

#[derive(Copy, Clone, Debug)]
enum Mode {
    Cache,
    Wide,
    Narrow,
}
use Mode::*;

#[derive(Copy, Clone)]
struct Case {
    mode: Mode,
    arm: Arm,
    chunk: usize,
}

impl Case {
    fn key(self) -> String {
        format!("{:?}/{:?}/{}", self.mode, self.arm, self.chunk)
    }
}

// One entry into the persistent process's scoring routine per slice. There is
// no per-row IPC or SIMD kernel. Dynamic dispatch is identical at both sizes.
#[inline(never)]
fn dispatch(
    case: Case,
    bank: &Bank,
    owner: &mut Owner,
    rows: &[Row],
    out: &mut [Score],
) -> ResultOf<()> {
    for (row, slot) in rows.iter().zip(out) {
        let selected = case.arm.choose(row);
        let (plan, ids): (&[usize], &[StableId]) = match case.arm {
            Both => (&ALL[5..7], &bank.ids[5..7]),
            Six => (&SIX[row.role()], &bank.six_ids[row.role()]),
            Eight | CycleEight => (&ALL, &bank.ids),
            _ => (&ALL[selected..=selected], &bank.ids[selected..=selected]),
        };
        let temp;
        let batch = match case.mode {
            Cache => &row.cache,
            Wide | Narrow => {
                let bound = if matches!(case.mode, Wide) {
                    &bank.ids[..]
                } else {
                    ids
                };
                temp = bank.encode(owner, row.i, row.bits, bound)?;
                &temp
            }
        };
        let mut chosen = None;
        for &id in plan {
            let s = black_box(bank.score(id, batch)?);
            if id == selected {
                chosen = Some(s);
            }
        }
        *slot = chosen.ok_or("missing branch")?;
    }
    Ok(())
}

fn verify(stream: &Stream, out: &[Score], arm: Arm) -> ResultOf<()> {
    if out.len() != stream.rows.len()
        || stream
            .rows
            .iter()
            .any(|row| out[row.i] != stream.reference[row.i][arm.choose(row)])
    {
        return Err("service mismatch".into());
    }
    Ok(())
}

fn profile(
    case: Case,
    bank: &Bank,
    owner: &mut Owner,
    stream: &Stream,
    out: &mut [Score],
    timed_calls: bool,
) -> ResultOf<Value> {
    let mut times = Vec::with_capacity(out.len().div_ceil(case.chunk));
    let start = Instant::now();
    for (rows, slots) in stream
        .rows
        .chunks(case.chunk)
        .zip(out.chunks_mut(case.chunk))
    {
        let t = timed_calls.then(Instant::now);
        dispatch(black_box(case), bank, owner, rows, slots)?;
        if let Some(t) = t {
            times.push(t.elapsed().as_nanos() as u64);
        }
    }
    let elapsed = start.elapsed().as_nanos() as u64;
    verify(stream, out, case.arm)?;
    if !timed_calls {
        return Ok(json!(elapsed));
    }
    times.sort_unstable();
    let at = |p: usize| times[(times.len() * p).div_ceil(100) - 1];
    Ok(json!([elapsed, at(50), at(95)]))
}

// No oracle labels, cached outcomes, or stored choices enter the serving loop.
// Reuse six slots per step so feedback never needs to rerun the selected head.
fn live(
    deferred: bool,
    bank: &Bank,
    stream: &Stream,
    tasks: &[Task],
    out: &mut [Score],
) -> ResultOf<Value> {
    let mut scores = vec![[out[0]; 6]; tasks.iter().map(|t| t.bits.len()).max().ok_or("empty")?];
    let mut taken = Vec::with_capacity(tasks.len());
    let (mut service, mut feedback) = (0u64, 0u64);
    let mut p = UNIFORM;
    let total = Instant::now();
    for (task, block) in tasks.iter().zip(&stream.blocks) {
        let t = Instant::now();
        if block.reset {
            p = UNIFORM;
        }
        let pick = winner(&p);
        let rows = &stream.rows[block.start..block.end];
        for (row, staged) in rows.iter().zip(&mut scores) {
            let ids = SIX[row.role()];
            if deferred {
                staged[pick] = black_box(bank.score(ids[pick], &row.cache)?);
            } else {
                for (cell, id) in staged.iter_mut().zip(ids) {
                    *cell = black_box(bank.score(id, &row.cache)?);
                }
            }
            out[row.i] = staged[pick];
        }
        service += t.elapsed().as_nanos() as u64;

        let t = Instant::now();
        let mut errors = [0; 6];
        for ((row, staged), &y) in rows.iter().zip(&mut scores).zip(&task.labels) {
            if deferred {
                for (j, id) in SIX[row.role()].into_iter().enumerate() {
                    if j != pick {
                        staged[j] = black_box(bank.score(id, &row.cache)?);
                    }
                }
            }
            for (e, score) in errors.iter_mut().zip(staged) {
                *e += score.error(y);
            }
        }
        update(&mut p, &errors, rows.len());
        feedback += t.elapsed().as_nanos() as u64;
        taken.push((pick, errors));
    }
    let elapsed = total.elapsed().as_nanos() as u64;
    if taken.len() != stream.blocks.len()
        || taken
            .iter()
            .zip(&stream.blocks)
            .any(|(got, b)| *got != (winner(&b.before), b.errors))
    {
        return Err("feedback mismatch".into());
    }
    verify(stream, out, Serve)?;
    Ok(json!([elapsed, service, feedback]))
}

fn primitives(packet: &Packet, stream: &Stream) -> ResultOf<Value> {
    const REPS: u64 = 64;
    let start = Instant::now();
    for _ in 0..REPS {
        black_box(Bank::build(black_box(packet))?);
    }
    let bank = start.elapsed().as_nanos() as u64;
    let start = Instant::now();
    for _ in 0..REPS {
        for b in &stream.blocks {
            black_box(winner(black_box(&b.before)));
        }
    }
    let pick = start.elapsed().as_nanos() as u64;
    let start = Instant::now();
    for _ in 0..REPS {
        for b in &stream.blocks {
            let mut p = black_box(b.before);
            update(&mut p, &b.errors, b.end - b.start);
            black_box(p);
        }
    }
    let change = start.elapsed().as_nanos() as u64;
    let mut route = serde_json::Map::new();
    for arm in [Single, Split, Serve, Cycle] {
        let start = Instant::now();
        for _ in 0..REPS {
            for r in &stream.rows {
                black_box(black_box(arm).choose(black_box(r)));
            }
        }
        route.insert(format!("{arm:?}"), json!(start.elapsed().as_nanos() as u64));
    }
    Ok(json!({"repeats":REPS, "build_bank":bank, "pick":pick, "update":change, "route":route}))
}

#[derive(Clone, Copy)]
enum Job {
    Service(Case, bool),
    Live(bool),
    Primitives,
}

fn jobs() -> Vec<Job> {
    let mut jobs = vec![Job::Live(false), Job::Live(true), Job::Primitives];
    for mode in [Cache, Wide, Narrow] {
        for arm in ARMS {
            for chunk in [1, 256] {
                for timed in [false, true] {
                    jobs.push(Job::Service(Case { mode, arm, chunk }, timed));
                }
            }
        }
    }
    jobs
}

fn shuffle<T>(x: &mut [T], seed: &mut u64) {
    for i in (1..x.len()).rev() {
        *seed = seed
            .wrapping_mul(6364136223846793005)
            .wrapping_add(1442695040888963407);
        x.swap(i, ((*seed >> 32) as usize) % (i + 1));
    }
}

fn run(packet: Packet) -> ResultOf<Value> {
    let bank = Bank::build(&packet)?;
    let mut owner = Owner::new(bank.encoder, bank.generation, Identity)?;
    let stream = prepare(&packet, &bank, &mut owner)?;
    let mut out = vec![stream.reference[0][0]; stream.rows.len()];
    let mut rounds = Vec::new();
    let mut seed = 24122608;
    for i in 0..=7 {
        let mut jobs = jobs();
        shuffle(&mut jobs, &mut seed);
        let mut round = serde_json::Map::new();
        for job in jobs {
            let (key, value) = match job {
                Job::Service(case, timed) => {
                    let prefix = if timed { "latency" } else { "elapsed" };
                    (
                        format!("{prefix}/{}", case.key()),
                        profile(case, &bank, &mut owner, &stream, &mut out, timed)?,
                    )
                }
                Job::Live(deferred) => (
                    if deferred { "deferred" } else { "eager" }.to_string(),
                    live(deferred, &bank, &stream, &packet.tasks, &mut out)?,
                ),
                Job::Primitives => ("primitives".to_string(), primitives(&packet, &stream)?),
            };
            round.insert(key, value);
        }
        if i > 0 {
            rounds.push(round);
        }
    }
    let mut paths = serde_json::Map::new();
    for arm in ARMS {
        let visits: Vec<_> = stream.rows.iter().map(|r| arm.choose(r)).collect();
        let counts = ALL.map(|i| visits.iter().filter(|&&id| id == i).count());
        let switches: usize = stream
            .blocks
            .iter()
            .map(|b| {
                let first = if b.reset { b.start + 1 } else { b.start };
                (first..b.end)
                    .filter(|&i| visits[i] != visits[i - 1])
                    .count()
            })
            .sum();
        paths.insert(
            format!("{arm:?}"),
            json!({"visits":counts,"switches":switches,"calls":arm.calls()}),
        );
    }
    let choices: Vec<_> = stream.blocks.iter().map(|b| winner(&b.before)).collect();
    let errors: Vec<_> = stream.blocks.iter().map(|b| b.errors).collect();
    Ok(json!({"paths":paths,"choices":choices,"errors":errors,"rounds":rounds}))
}

fn main() -> ResultOf<()> {
    const CAP: u64 = 16 * 1024 * 1024;
    let mut input = Vec::new();
    std::io::stdin().take(CAP + 1).read_to_end(&mut input)?;
    if input.len() as u64 > CAP {
        return Err("input limit".into());
    }
    let packet: Packet = serde_json::from_slice(&input)?;
    serde_json::to_writer(std::io::stdout(), &run(packet)?)?;
    Ok(())
}
