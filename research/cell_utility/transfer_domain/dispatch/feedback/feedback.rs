// Compiled following the frozen dispatch definitions by build.sh.
use std::sync::atomic::{AtomicU64, Ordering};

const CAPACITY: usize = 4096;

#[derive(Copy, Clone, Debug, PartialEq, Eq)]
enum Source {
    Cache,
    Fresh,
    Lean,
}
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
enum Method {
    Rows,
    Group,
    Memo,
}

#[derive(Copy, Clone, Default)]
struct Slot {
    key: u64,
    valid: bool,
    decisions: [u8; 6],
}

fn index(bits: u64) -> usize {
    (bits.wrapping_mul(0x9e3779b97f4a7c15) >> 52) as usize
}

fn decision(s: Score) -> u8 {
    match s.logits[0].cmp(&s.logits[1]) {
        std::cmp::Ordering::Greater => 0,
        std::cmp::Ordering::Less => 1,
        std::cmp::Ordering::Equal => 2,
    }
}

#[derive(Clone, Copy, Eq, PartialEq)]
struct Ticket {
    instance: u64,
    sequence: usize,
}

#[derive(Default)]
struct Costs {
    calls: [usize; 8],
    encodes: usize,
    hits: usize,
    collisions: usize,
    misses: usize,
    peak_slots: usize,
    peak_index_bytes: usize,
    peak_service_bytes: usize,
    peak_batch_bytes: usize,
}

struct Pending<'a> {
    pick: usize,
    rows: &'a [Row],
    served: Vec<u8>,
    retained: Vec<SharedFeatureBatchV1>,
}

struct Scope<'a> {
    ticket: Ticket,
    bank: &'a Bank,
    source: Source,
    method: Method,
    owner: Owner,
    p: [f64; 6],
    table: Vec<Slot>,
    occupied: usize,
    pending: Option<Pending<'a>>,
}

#[derive(Default)]
struct Runtime<'a> {
    loaded: Option<Scope<'a>>,
    retired: Vec<[Digest32; 8]>,
    revision: u64,
    costs: Costs,
}

fn identity(bank: &Bank) -> [Digest32; 8] {
    ALL.map(|i| bank.heads[i].head_digest())
}

struct Trace {
    before: [f64; 6],
    after: [f64; 6],
    pick: usize,
    errors: [usize; 6],
}

impl<'a> Runtime<'a> {
    // Only the trusted local supervisor invokes install and withdraw. Revision
    // advances for every new teacher, model, state, or authorization snapshot.
    fn install(
        &mut self,
        revision: u64,
        bank: &'a Bank,
        source: Source,
        method: Method,
    ) -> ResultOf<Ticket> {
        static NONCE: AtomicU64 = AtomicU64::new(1);
        if revision <= self.revision {
            return Err("stale revision".into());
        }
        self.loaded = None;
        self.revision = revision;
        if self.retired.contains(&identity(bank)) {
            return Err("retired bank".into());
        }
        let instance = NONCE
            .fetch_update(Ordering::Relaxed, Ordering::Relaxed, |x| x.checked_add(1))
            .map_err(|_| "epoch limit")?;
        let ticket = Ticket {
            instance,
            sequence: 0,
        };
        self.loaded = Some(Scope {
            ticket,
            bank,
            source,
            method,
            owner: Owner::new(bank.encoder, bank.generation, Identity)?,
            p: UNIFORM,
            table: vec![Slot::default(); if method == Method::Memo { CAPACITY } else { 0 }],
            occupied: 0,
            pending: None,
        });
        Ok(ticket)
    }
    fn withdraw(&mut self, ticket: Ticket) -> ResultOf<()> {
        self.current(ticket)?;
        let old = self.loaded.take().ok_or("inactive")?;
        self.retired.push(identity(old.bank));
        Ok(())
    }
    fn current(&self, ticket: Ticket) -> ResultOf<&Scope<'a>> {
        self.loaded
            .as_ref()
            .filter(|v| v.ticket == ticket)
            .ok_or_else(|| "stale ticket".into())
    }
    fn serve(&mut self, ticket: Ticket, rows: &'a [Row], out: &mut [Score]) -> ResultOf<()> {
        if self.current(ticket)?.pending.is_some() || rows.is_empty() || rows.len() != out.len() {
            return Err("invalid request or already pending".into());
        }
        let s = self.loaded.as_mut().ok_or("inactive")?;
        let pick = winner(&s.p);
        let mut served = Vec::with_capacity(rows.len());
        let mut retained = Vec::with_capacity(if s.source == Source::Fresh {
            rows.len()
        } else {
            0
        });
        // This count describes the fixed-width Vec payload. Batch heap storage is
        // counted separately. Input, oracle and output traces belong to the harness.
        for (row, slot) in rows.iter().zip(out) {
            let id = SIX[row.role()][pick];
            let temp;
            let batch = match s.source {
                Source::Cache => &row.cache,
                Source::Fresh => {
                    retained.push(s.bank.encode(&mut s.owner, row.i, row.bits, &s.bank.ids)?);
                    self.costs.encodes += 1;
                    retained.last().ok_or("missing retained batch")?
                }
                Source::Lean => {
                    temp = s
                        .bank
                        .encode(&mut s.owner, row.i, row.bits, &s.bank.ids[id..=id])?;
                    self.costs.encodes += 1;
                    &temp
                }
            };
            let score = black_box(s.bank.score(id, batch)?);
            self.costs.calls[id] += 1;
            served.push(decision(score));
            *slot = score;
        }
        self.costs.peak_service_bytes = self.costs.peak_service_bytes.max(served.capacity());
        self.costs.peak_batch_bytes = self.costs.peak_batch_bytes.max(
            retained.capacity() * size_of::<SharedFeatureBatchV1>()
                + retained.len() * batch_payload(),
        );
        s.pending = Some(Pending {
            pick,
            rows,
            served,
            retained,
        });
        Ok(())
    }
    fn finish(&mut self, ticket: Ticket, labels: &[u8]) -> ResultOf<(Trace, Ticket)> {
        self.current(ticket)?;
        // If the pending computation itself fails, drop the entire epoch. No
        // partially populated table may be reused by a later request.
        let mut s = self.loaded.take().ok_or("inactive")?;
        let task = s.pending.take().ok_or("no pending task")?;
        if labels.len() != task.rows.len() || labels.iter().any(|&v| v > 1) {
            return Err("bad feedback".into());
        }
        let mut order = Vec::<usize>::new();
        if s.method != Method::Rows {
            order.extend(0..labels.len());
            order.sort_unstable_by_key(|&i| task.rows[i].bits);
            self.costs.peak_index_bytes = self
                .costs
                .peak_index_bytes
                .max(order.capacity() * size_of::<usize>());
        }
        let position = |i: usize| if order.is_empty() { i } else { order[i] };
        let mut errors = [0; 6];
        let mut i = 0;
        while i < labels.len() {
            let first = position(i);
            let row = &task.rows[first];
            let selected = task.served[first];
            let mut counts = [0usize; 2];
            loop {
                let j = position(i);
                if task.served[j] != selected {
                    return Err("nonstationary selected head".into());
                }
                counts[labels[j] as usize] += 1;
                i += 1;
                if s.method == Method::Rows
                    || i == labels.len()
                    || task.rows[position(i)].bits != row.bits
                {
                    break;
                }
            }
            let predictions = s.counterfactuals(&task, first, &mut self.costs)?;
            if predictions[task.pick] != selected {
                return Err("memo and serving disagree".into());
            }
            for (e, d) in errors.iter_mut().zip(predictions) {
                *e += match d {
                    0 => counts[1],
                    1 => counts[0],
                    2 => counts[0] + counts[1],
                    _ => return Err("bad decision".into()),
                };
            }
        }
        let before = s.p;
        update(&mut s.p, &errors, labels.len());
        s.ticket.sequence = s.ticket.sequence.checked_add(1).ok_or("sequence limit")?;
        let ticket = s.ticket;
        let trace = Trace {
            before,
            after: s.p,
            pick: task.pick,
            errors,
        };
        self.loaded = Some(s);
        Ok((trace, ticket))
    }
}

fn batch_payload() -> usize {
    64 * size_of::<i64>() + 8 * (size_of::<StableId>() + size_of::<usize>())
}

impl Scope<'_> {
    fn counterfactuals(
        &mut self,
        task: &Pending<'_>,
        j: usize,
        c: &mut Costs,
    ) -> ResultOf<[u8; 6]> {
        let row = &task.rows[j];
        let address = index(row.bits);
        if self.method == Method::Memo {
            let slot = self.table[address];
            if slot.valid && slot.key == row.bits {
                c.hits += 1;
                return Ok(slot.decisions);
            }
            c.collisions += usize::from(slot.valid);
        }
        c.misses += 1;
        let temp;
        let batch = match self.source {
            Source::Cache => &row.cache,
            Source::Fresh => &task.retained[j],
            Source::Lean => {
                // Distinct offline request namespace. Its feature vector is
                // shared by all five unevaluated policies on this input.
                temp = self.bank.encode(
                    &mut self.owner,
                    row.i + 65536,
                    row.bits,
                    &self.bank.six_ids[row.role()],
                )?;
                c.encodes += 1;
                &temp
            }
        };
        let mut decisions = [0; 6];
        for (k, id) in SIX[row.role()].into_iter().enumerate() {
            decisions[k] = if k == task.pick {
                task.served[j]
            } else {
                c.calls[id] += 1;
                decision(black_box(self.bank.score(id, batch)?))
            };
        }
        if self.method == Method::Memo {
            self.occupied += usize::from(!self.table[address].valid);
            c.peak_slots = c.peak_slots.max(self.occupied);
            self.table[address] = Slot {
                key: row.bits,
                valid: true,
                decisions,
            };
        }
        Ok(decisions)
    }
}

fn audit_trace(stream: &Stream, taken: &[Trace]) -> ResultOf<()> {
    if taken.len() != stream.blocks.len() {
        return Err("missing trace".into());
    }
    for (got, b) in taken.iter().zip(&stream.blocks) {
        let mut expected = b.before;
        update(&mut expected, &b.errors, b.end - b.start);
        if got.before.map(f64::to_bits) != b.before.map(f64::to_bits)
            || got.after.map(f64::to_bits) != expected.map(f64::to_bits)
            || got.pick != winner(&b.before)
            || got.errors != b.errors
        {
            return Err("wrong full-feedback trajectory".into());
        }
    }
    Ok(())
}

fn trial(
    source: Source,
    method: Method,
    bank: &Bank,
    stream: &Stream,
    tasks: &[Task],
    out: &mut [Score],
) -> ResultOf<(Value, Value)> {
    let mut taken = Vec::with_capacity(tasks.len());
    let mut service = 0u64;
    let mut feedback = 0u64;
    let mut active = None;
    let start = Instant::now();
    let mut rt = Runtime::default();
    for (i, (block, task)) in stream.blocks.iter().zip(tasks).enumerate() {
        let t = Instant::now();
        if block.reset {
            active = Some(rt.install((i + 1) as u64, bank, source, method)?);
        }
        let ticket = active.ok_or("inactive")?;
        rt.serve(
            ticket,
            &stream.rows[block.start..block.end],
            &mut out[block.start..block.end],
        )?;
        service += t.elapsed().as_nanos() as u64;
        let t = Instant::now();
        let (actual, next) = rt.finish(ticket, &task.labels)?;
        feedback += t.elapsed().as_nanos() as u64;
        taken.push(actual);
        active = Some(next);
    }
    drop(rt.loaded.take());
    let elapsed = start.elapsed().as_nanos() as u64;
    audit_trace(stream, &taken)?;
    verify(stream, out, Serve)?;
    let c = rt.costs;
    if c.calls.iter().sum::<usize>() != stream.rows.len() + 5 * c.misses {
        return Err("counterfactual work accounting".into());
    }
    Ok((
        json!([elapsed, service, feedback]),
        json!({
            "evaluations":c.calls,"encodes":c.encodes,"hits":c.hits,"recomputed":c.misses,
            "collisions":c.collisions,"peak_slots":c.peak_slots,
            "peak_served_bytes":c.peak_service_bytes,"peak_index_bytes":c.peak_index_bytes,
            "peak_held_batch_bytes":c.peak_batch_bytes,
            "cache_bytes":if method==Method::Memo {CAPACITY*size_of::<Slot>()} else {0}
        }),
    ))
}

fn report(packet: Packet) -> ResultOf<Value> {
    let bank = Bank::build(&packet)?;
    let mut owner = Owner::new(bank.encoder, bank.generation, Identity)?;
    let stream = prepare(&packet, &bank, &mut owner)?;
    let mut out = vec![stream.reference[0][0]; stream.rows.len()];
    let mut costs = serde_json::Map::new();
    let mut rounds = Vec::new();
    let mut seed = 24122609;
    for i in 0..=7 {
        let mut plans = vec![None];
        for source in [Source::Cache, Source::Fresh, Source::Lean] {
            for method in [Method::Rows, Method::Group, Method::Memo] {
                plans.push(Some((source, method)));
            }
        }
        shuffle(&mut plans, &mut seed);
        let mut times = serde_json::Map::new();
        for plan in plans {
            if let Some((source, method)) = plan {
                let key = format!("{source:?}/{method:?}");
                let (time, ledger) =
                    trial(source, method, &bank, &stream, &packet.tasks, &mut out)?;
                if let Some(old) = costs.get(&key) {
                    if *old != ledger {
                        return Err("unstable ledger".into());
                    }
                }
                costs.insert(key.clone(), ledger);
                times.insert(key, time);
            } else {
                times.insert(
                    "prior".into(),
                    live(true, &bank, &stream, &packet.tasks, &mut out)?,
                );
            }
        }
        if i > 0 {
            rounds.push(times);
        }
    }
    let before: Vec<_> = stream.blocks.iter().map(|b| b.before).collect();
    let after: Vec<_> = stream
        .blocks
        .iter()
        .map(|b| {
            let mut v = b.before;
            update(&mut v, &b.errors, b.end - b.start);
            v
        })
        .collect();
    let errors: Vec<_> = stream.blocks.iter().map(|b| b.errors).collect();
    let heads: Vec<_> = out.iter().map(|v| v.id).collect();
    let layout = json!({"slot":size_of::<Slot>(),"batch":size_of::<SharedFeatureBatchV1>(),
        "feature_and_id_arrays":batch_payload(),"index":size_of::<usize>(),
        "ticket":size_of::<Ticket>(),"decision":size_of::<u8>(),
        "runtime":size_of::<Runtime>(),"score":size_of::<Score>(),
        "legacy_preencoded_payload":stream.rows.len()*(size_of::<SharedFeatureBatchV1>()+batch_payload())});
    Ok(
        json!({"before":before,"after":after,"errors":errors,"heads":heads,
        "rounds":rounds,"work":costs,"layout":layout}),
    )
}

fn scope_check(mut packet: Packet) -> ResultOf<Value> {
    // Synthetic test packet. Force opposite actions on every input under the
    // replacement model. Its encoder remains identical to the old model.
    let old = Bank::build(&packet)?;
    let mut owner = Owner::new(old.encoder, old.generation, Identity)?;
    let stream = prepare(&packet, &old, &mut owner)?;
    let one = &stream.rows[..1];
    let mut out = [stream.reference[0][0]; 1];
    let y = [decision(out[0])];
    if y[0] > 1 {
        return Err("self-test needs untied source".into());
    }
    for w in &mut packet.weights {
        *w = [vec![0; 65], vec![0; 65]];
        w[1 - y[0] as usize][64] = Q;
    }
    let new = Bank::build(&packet)?;
    let mut rt = Runtime::default();
    let mut refusals = Vec::new();
    macro_rules! reject {
        ($what:literal,$attempt:expr) => {
            if $attempt.is_ok() {
                return Err($what.into());
            }
            refusals.push($what);
        };
    }
    let first = rt.install(1, &old, Source::Fresh, Method::Memo)?;
    rt.serve(first, one, &mut out)?;
    reject!("duplicate service", rt.serve(first, one, &mut out));
    let (_, next) = rt.finish(first, &y)?;
    reject!("repeat feedback", rt.finish(first, &y));
    rt.serve(next, one, &mut out)?;
    let (_, third) = rt.finish(next, &y)?;
    if rt.costs.hits != 1 {
        return Err("no hit on repeated input".into());
    }
    rt.serve(third, one, &mut out)?;
    let fourth = rt.install(2, &old, Source::Fresh, Method::Memo)?;
    reject!("old state feedback", rt.finish(third, &y));
    reject!("old state request", rt.serve(third, one, &mut out));
    reject!(
        "revision rollback",
        rt.install(1, &old, Source::Fresh, Method::Memo)
    );
    rt.serve(fourth, one, &mut out)?;
    let (record, fifth) = rt.finish(fourth, &y)?;
    if rt.costs.misses != 2 || record.before != UNIFORM {
        return Err("stale state survived".into());
    }
    rt.serve(fifth, one, &mut out)?;
    rt.withdraw(fifth)?;
    reject!("old feedback after withdrawal", rt.finish(fifth, &y));
    reject!(
        "old request after withdrawal",
        rt.serve(fifth, one, &mut out)
    );
    reject!(
        "retired model under new revision",
        rt.install(3, &old, Source::Fresh, Method::Memo)
    );
    let replacement = rt.install(4, &new, Source::Fresh, Method::Memo)?;
    reject!("prior model ticket", rt.serve(fifth, one, &mut out));
    rt.serve(replacement, one, &mut out)?;
    let (record, ticket) = rt.finish(replacement, &y)?;
    if decision(out[0]) == y[0]
        || record.errors != [1; 6]
        || rt.costs.misses != 3
        || record.before != UNIFORM
    {
        return Err("stale model survived".into());
    }
    let mut other = Runtime::default();
    let foreign = other.install(1, &new, Source::Fresh, Method::Memo)?;
    reject!("different runtime", rt.serve(foreign, one, &mut out));
    rt.serve(ticket, one, &mut out)?;
    reject!("invalid feedback aborts scope", rt.finish(ticket, &[2]));
    reject!("aborted scope", rt.serve(ticket, one, &mut out));
    Ok(
        json!({"refusals":refusals,"misses":rt.costs.misses,"hits":rt.costs.hits,
        "old_decision":y[0],"new_decision":decision(out[0]),"new_errors":record.errors}),
    )
}

fn main() -> ResultOf<()> {
    const CAP: u64 = 16 * 1024 * 1024;
    let mut raw = Vec::new();
    std::io::stdin().take(CAP + 1).read_to_end(&mut raw)?;
    if raw.len() as u64 > CAP {
        return Err("input limit".into());
    }
    let packet: Packet = serde_json::from_slice(&raw)?;
    let output = match std::env::args().nth(1).as_deref() {
        Some("scope-check") => scope_check(packet)?,
        None => report(packet)?,
        _ => return Err("unknown mode".into()),
    };
    serde_json::to_writer(std::io::stdout(), &output)?;
    Ok(())
}
