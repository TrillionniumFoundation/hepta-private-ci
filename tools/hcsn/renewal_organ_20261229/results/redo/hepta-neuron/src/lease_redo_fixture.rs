// Experimental single-extent/full-payload redo, opt-in numerical fixture.
// E and H are independently framed, but share a data file and one fsync.
// W remains a separately locked, independently durable witness. No claim
// that the two ranges are atomically written, authenticated or independent
// hardware. A torn range, a gap, an unexpected prefix or W ahead is fatal.
const REDO_MAGIC: &[u8; 8] = b"HPTARD05";
const HALF: usize = SLOT_WIDTH / 2;
const E_OFFSET: usize = 40 + SLOT_COUNT * HALF;

#[derive(PartialEq, Eq)]
struct RedoRead {
    packed: Vec<u8>,
    history: Vec<JournalAnchor>,
    primary_count: usize,
    missing: Option<Vec<u8>>,
}
fn rd_tag(header: &[u8], index: usize, data: &[u8]) -> Digest32 {
    let mut s = b"hepta.numeric.redo-copy.v1".to_vec();
    s.extend(header);
    s.extend((index as u64).to_be_bytes());
    s.extend(data);
    Digest32::of_bytes(&s)
}
fn rd_record(row: &[u8]) -> R<Option<&[u8]>> {
    if row.iter().all(|&x| x == UNWRITTEN) {
        return Ok(None);
    }
    let n = u32::from_be_bytes(row[..4].try_into().map_err(|_| BAD)?) as usize;
    if n == 0 || n > row.len() - 36 || !row[n + 36..].iter().all(|&x| x == UNWRITTEN) {
        return Err(BAD);
    }
    Ok(Some(&row[..n + 36]))
}
fn rd_unpack(bytes: &[u8]) -> R<RedoRead> {
    if bytes.len() != SLOT_FILE || !bytes.starts_with(REDO_MAGIC) {
        return Err(BAD);
    }
    let header = &bytes[..40];
    let mut out = RedoRead {
        packed: header.to_vec(),
        history: Vec::with_capacity(SLOT_COUNT),
        primary_count: 0,
        missing: None,
    };
    for i in 0..SLOT_COUNT {
        let p = 40 + i * HALF;
        let e = E_OFFSET + i * HALF;
        let h = rd_record(&bytes[p..p + HALF])?;
        let Some(copy) = rd_record(&bytes[e + 32..e + HALF])? else {
            if h.is_some() || bytes[e..e + 32].iter().any(|&x| x != UNWRITTEN) {
                return Err(UNCERTAIN);
            }
            continue;
        };
        if out.history.len() != i
            || out.missing.is_some()
            || bytes[e..e + 32] != *rd_tag(header, i, copy).as_array()
        {
            return Err(BAD);
        }
        let mut src = copy;
        let (_, next) = frame(&mut src, header, out.history.last().copied())?;
        if !src.is_empty() {
            return Err(BAD);
        }
        match h {
            Some(a) if a == copy => out.primary_count += 1,
            Some(_) => return Err(UNCERTAIN),
            None => out.missing = Some(copy.to_vec()),
        }
        out.packed.extend(copy);
        out.history.push(next);
    }
    Ok(out)
}
impl NumericalLeaseV2 {
    fn redo(&self) -> bool {
        self.context.starts_with(REDO_MAGIC)
    }
    fn rd_check(&mut self, bytes: &[u8], recover: bool) -> R<RedoRead> {
        if !self.redo() || !bytes.starts_with(&self.context) {
            return Err(BAD);
        }
        let r = rd_unpack(bytes)?;
        let spec = &self.j.specs[0];
        let w = self
            .j
            .witness
            .bridge_history_fixture(
                crate::JournalScope {
                    scope_digest: spec.scope.digest(),
                    objective_digest: spec.definition.bundle_digest,
                },
                spec.definition.runtime.generation,
            )
            .map_err(|_| UNCERTAIN)?;
        if !r.history.starts_with(&w)
            || r.history.len() > w.len() + usize::from(recover)
            || r.primary_count < w.len()
        {
            return Err(UNCERTAIN);
        }
        Ok(r)
    }
    fn rd_disk(&mut self, recover: bool) -> R<RedoRead> {
        let f = &mut self.j.file;
        if f.metadata().map_err(|_| UNCERTAIN)?.len() != SLOT_FILE as u64 {
            return Err(UNCERTAIN);
        }
        let mut data = vec![0; SLOT_FILE];
        f.rewind()
            .and_then(|_| f.read_exact(&mut data))
            .map_err(|_| UNCERTAIN)?;
        self.rd_check(&data, recover)
    }
    fn rd_write_copy(&mut self, next: JournalAnchor, raw: &[u8]) -> R<()> {
        let live = self.rd_disk(false)?;
        if live.history.last().copied() != self.physical {
            return Err(UNCERTAIN);
        }
        let i = live.history.len();
        if next.sequence != i as u64 + 1 || i >= SLOT_COUNT || raw.len() + 32 > HALF {
            return Err(LIMIT);
        }
        let mut copy = rd_tag(&self.context, i, raw).as_array().to_vec();
        copy.extend(raw);
        let f = &mut self.j.file;
        f.seek(SeekFrom::Start((E_OFFSET + i * HALF) as u64))
            .and_then(|_| f.write_all(&copy))
            .map_err(|_| UNCERTAIN)?;
        if self
            .tail_profile
            .as_ref()
            .is_some_and(|(k, _)| *k as u64 == 2 + next.sequence)
        {
            // Fault injection only. Force a durable E-only image, then
            // poison and park this writer. Normal dispatch skips this sync.
            f.sync_all().map_err(|_| UNCERTAIN)?;
            self.tail_paused = true;
            return Err(UNCERTAIN);
        }
        f.seek(SeekFrom::Start((40 + i * HALF) as u64))
            .map_err(|_| UNCERTAIN)?;
        Ok(())
    }
}
impl StaticLeaseFixtureV3 {
    pub fn prepare_redo_fixture(
        file: File,
        witness: FileAnchorWitnessStore,
        spec: CellJournalPartitionV1<K2>,
        map: [u8; 7],
        fresh: bool,
    ) -> R<Self> {
        Self::prepare_common(file, witness, spec, map, fresh, None, true)
    }
    // Caller holds the control lock, checks full identity, retirement and
    // pending state. No dispatch or grant is returned to the caller.
    pub fn repair_redo_fixture(
        mut self,
        q: CellStepInputV1,
        max_permits: usize,
        parked_after_fill: impl FnOnce(),
    ) -> R<(bool, bool, u64, usize, usize)> {
        if !self.lease.redo() || !(1..=3).contains(&max_permits) {
            return Err(HELD);
        }
        self.bind_checked(q)?;
        let l = &mut self.lease;
        let orig = l.rd_disk(true)?;
        if orig.packed != self.records || l.check_anchor()? != self.target {
            return Err(UNCERTAIN);
        }
        let top = orig.history.last().copied().ok_or(HELD)?;
        l.reconstruct(&orig.packed[40..], Some(top))?;
        if l.slots == 0 || l.slots > max_permits || l.committed.len() > 1 {
            return Err(LIMIT);
        }
        if let Some(row) = l.committed.first() {
            let r = &row.receipt;
            let mut signal = vec![0; 8];
            let channel = l.map[l.input[0].observation[0] as usize] as usize;
            signal[channel - 1] = 1 << 24;
            if r.deadline_exceeded
                || r.authority != AuthorityPosture::DENY_ALL
                || r.cost.queue_age_micros > 1_000_000
                || r.cost.model_latency_micros > 1_000_000
                || r.cost.resident_bytes > 65536
                || r.cost.transient_allocation_bytes > 65536
                || r.cost.checkpoint_bytes > 8192
                || r.representation.drive_q24 != signal
                || r.representation.prediction_q24 != vec![0; 8]
            {
                return Err(BAD);
            }
        }

        if l.rd_disk(true)? != orig || l.check_anchor()? != self.target {
            return Err(UNCERTAIN);
        }
        if let Some(ref raw) = orig.missing {
            let f = &mut l.j.file;
            let pos = 40 + orig.primary_count * HALF;
            // Only an entirely blank next H slot may be filled. Never
            // overwrite even a proper prefix of a torn record.
            let mut empty = [0u8; HALF];
            f.seek(SeekFrom::Start(pos as u64))
                .and_then(|_| f.read_exact(&mut empty))
                .map_err(|_| UNCERTAIN)?;
            if empty.iter().any(|&x| x != UNWRITTEN) {
                return Err(UNCERTAIN);
            }
            f.seek(SeekFrom::Start(pos as u64))
                .and_then(|_| f.write_all(raw))
                .map_err(|_| UNCERTAIN)?;
            f.sync_all().map_err(|_| UNCERTAIN)?;
            parked_after_fill();
        }
        // The static reopen has already synced the file. Any newly
        // copied frame has just been separately synced above.
        let now = l.rd_disk(true)?;
        if now.missing.is_some()
            || now.packed != orig.packed
            || now.history != orig.history
            || l.check_anchor()? != self.target
        {
            return Err(UNCERTAIN);
        }
        let changed = Some(top) != self.target;
        if changed {
            l.j.witness
                .compare_and_swap(self.target, top)
                .map_err(|_| UNCERTAIN)?;
        }
        l.verify_locked()?;
        Ok((
            changed,
            orig.missing.is_some(),
            top.sequence,
            l.slots,
            l.committed.len(),
        ))
    }
}
