//! Private, precharged group publication for one immutable numerical tape.
//! No arbitrary model implementation, output setter or mutable inner journal
//! escapes this type. An explicit anchored reissue consumes an additional bounded permit.
use super::*;
use crate::CellCheckpointV1;
use crate::{
    FileAnchorWitnessStore, TemporalTraceConfigV2 as K2, canonical_cell_step_request_digest_v1,
};
use codex_hepta_types::AuthorityPosture;
type R<T> = Result<T, CellExecutionError>;
const BAD: CellExecutionError = CellExecutionError::JournalCorrupt;
const HELD: CellExecutionError = CellExecutionError::InferencePending;
const LIMIT: CellExecutionError = CellExecutionError::CapacityExceeded;
const LATE: CellExecutionError = CellExecutionError::DeadlineExceeded;
const UNCERTAIN: CellExecutionError = CellExecutionError::CommitUncertain;
const GRANT: u8 = 207;
const SEALED: u8 = 208;
const RETRY: u8 = 209;
const MAX_PERMITS: u8 = 3;
const MAX_ENVELOPE: usize = 8 * 1024 * 1024;

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LeaseReadV2 {
    pub receipt: CellDecisionReceiptV1,
    pub trace_q61: Vec<String>,
    pub trace_q24: Vec<i64>,
}
type J = CellOwnerJournalV1<FileAnchorWitnessStore, K2>;
pub struct NumericalLeaseV2 {
    j: J,
    physical: Option<JournalAnchor>,
    physical_len: u64,
    context: Vec<u8>,
    input: Vec<CellStepInputV1>,
    map: [u8; 7],
    grant: Option<(usize, u64)>,
    dead: bool,
    active: bool,
    committed: Vec<LeaseReadV2>,
    private: Vec<LeaseReadV2>,
    executed: usize,
    permits: u8,
    last: u64,
    slots: usize,
    recovered: bool,
    fenced: Option<JournalAnchor>,
    tail_profile: Option<(u8, Vec<[u64; 5]>)>,
    tail_paused: bool,
    recorded: Option<PreparedProof>,
}
fn take<'a>(xs: &mut &'a [u8], n: usize) -> R<&'a [u8]> {
    let (a, b) = xs.split_at_checked(n).ok_or(BAD)?;
    *xs = b;
    Ok(a)
}
fn number(xs: &mut &[u8]) -> R<u64> {
    Ok(u64::from_be_bytes(
        take(xs, 8)?.try_into().map_err(|_| BAD)?,
    ))
}
fn frame<'a>(
    src: &mut &'a [u8],
    header: &[u8],
    head: Option<JournalAnchor>,
) -> R<(&'a [u8], JournalAnchor)> {
    let n = u32::from_be_bytes(take(src, 4)?.try_into().map_err(|_| BAD)?) as usize;
    if n == 0 || n > MAX_ENVELOPE {
        return Err(BAD);
    }
    let body = take(src, n)?;
    let h = next_anchor(header, head, body)?;
    if take(src, 32)? != h.checkpoint_digest.as_array() {
        return Err(BAD);
    }
    Ok((body, h))
}
fn observe(j: &J, r: CellDecisionReceiptV1, i: usize) -> R<LeaseReadV2> {
    let saved = j.owner.snapshot(&r.scope)?;
    let c = saved.checkpoint.ok_or(BAD)?;
    if saved.revision != i as u64 + 1
        || c.sequence() != saved.revision
        || c.digest() != r.checkpoint_after
        || r.authority != AuthorityPosture::DENY_ALL
    {
        return Err(BAD);
    }
    Ok(LeaseReadV2 {
        receipt: r,
        trace_q61: c.trace_q61().iter().map(|v| v.to_string()).collect(),
        trace_q24: c.trace_q24().collect(),
    })
}

impl NumericalLeaseV2 {
    pub fn completed(&self) -> &[LeaseReadV2] {
        &self.committed
    }
    pub fn outstanding(&self) -> usize {
        self.grant.map_or(0, |(n, _)| n)
    }
    pub fn evaluations(&self) -> usize {
        self.executed
    }
    pub fn root(&self) -> Option<JournalAnchor> {
        self.physical
    }

    pub fn outstanding_permits(&self) -> u8 {
        self.permits
    }
    pub fn reserved_slots(&self) -> usize {
        self.slots
    }
    pub fn last_granted_at(&self) -> Option<u64> {
        self.grant.map(|_| self.last)
    }
    pub fn original_grant_at(&self) -> Option<u64> {
        self.grant.map(|(_, at)| at)
    }

    fn renewal(&self, expected: JournalAnchor, n: usize, at: u64) -> R<Vec<u8>> {
        if Some(expected) != self.physical {
            return Err(CellExecutionError::OperationConflict);
        }
        let (size, first) = self.grant.ok_or(HELD)?;
        if size != n {
            return Err(CellExecutionError::OperationConflict);
        }
        if self.permits >= MAX_PERMITS {
            return Err(LIMIT);
        }
        let oldest = &self.input[self.committed.len()];
        if at < self.last
            || at >= oldest.deadline_micros
            || at - first >= self.j.specs[0].definition.max_queue_age_micros
        {
            return Err(LATE);
        }
        let mut data = vec![RETRY];
        data.extend(at.to_be_bytes());
        data.push(self.permits + 1);
        data.extend(expected.sequence.to_be_bytes());
        data.extend(expected.checkpoint_digest.as_array());
        data.extend(self.authorization(n, first)?);
        Ok(data)
    }

    /// A new charge linked to the exact witnessed predecessor. Never re-use
    /// a previous permit. Preserve the original queue epoch and deadline.
    pub fn reissue(&mut self, expected: JournalAnchor, n: usize, at: u64) -> R<()> {
        if self.active || self.dead || !self.recovered || !self.private.is_empty() {
            return Err(HELD);
        }
        let record = self.renewal(expected, n, at)?;
        self.write(&record)?;
        self.permits += 1;
        self.slots += n;
        self.last = at;
        self.active = true;
        self.recovered = false;
        Ok(())
    }

    fn check_anchor(&mut self) -> R<Option<JournalAnchor>> {
        let spec = &self.j.specs[0];
        self.j
            .witness
            .audit_locked_v2(
                crate::JournalScope {
                    scope_digest: spec.scope.digest(),
                    objective_digest: spec.definition.bundle_digest,
                },
                spec.definition.runtime.generation,
            )
            .map_err(|_| UNCERTAIN)
    }

    /// Rebuild the complete state from the file under both existing locks.
    /// The previous owner, cached rows, partial proposal and counters do not
    /// feed the decoder. A mismatch poisons this owner and exposes no rows.
    pub fn verify_locked(&mut self) -> R<()> {
        if self.dead || self.active {
            return Err(HELD);
        }
        self.dead = true;
        let old = std::mem::take(&mut self.committed);
        let want = (
            self.physical,
            self.grant,
            self.last,
            self.permits,
            self.slots,
            self.fenced,
        );
        let verified = (|| -> R<()> {
            let anchor = self.check_anchor()?;
            let len = self.j.file.metadata().map_err(|_| UNCERTAIN)?.len();
            if len != self.physical_len || len > MAX_JOURNAL_BYTES {
                return Err(BAD);
            }
            self.j.file.rewind().map_err(|_| UNCERTAIN)?;
            let mut bytes = vec![0u8; len as usize];
            self.j.file.read_exact(&mut bytes).map_err(|_| UNCERTAIN)?;
            if self.slotted() {
                bytes = if self.redo() {
                    self.rd_check(&bytes, false)?.packed
                } else {
                    unpack_slots(&bytes)?
                };
            }
            let mut src = bytes.as_slice();
            if take(&mut src, self.context.len())? != self.context {
                return Err(BAD);
            }
            self.j.owner = initial_owner(&self.j.specs)?;
            self.j.head = None;
            self.j.length = self.j.header.len() as u64;
            self.j.staged = Some(Vec::new());
            self.private.clear();
            self.grant = None;
            self.physical = None;
            self.last = 0;
            self.permits = 0;
            self.slots = 0;
            self.fenced = None;
            if self.recorded.is_some() && self.match_recorded(src, false)? != anchor {
                return Err(UNCERTAIN);
            }
            self.reconstruct(src, anchor)?;
            if self.check_anchor()? != anchor
                || self.j.file.metadata().map_err(|_| UNCERTAIN)?.len() != len
                || want
                    != (
                        self.physical,
                        self.grant,
                        self.last,
                        self.permits,
                        self.slots,
                        self.fenced,
                    )
                || old != self.committed
            {
                return Err(UNCERTAIN);
            }
            Ok(())
        })();
        if verified.is_err() {
            self.committed.clear();
            return verified;
        }
        self.dead = false;
        self.recovered = true;
        Ok(())
    }

    pub fn open(
        file: File,
        witness: FileAnchorWitnessStore,
        spec: CellJournalPartitionV1<K2>,
        input: Vec<CellStepInputV1>,
        map: [u8; 7],
    ) -> R<Self> {
        if witness.numeric_slots() {
            return Err(BAD);
        }
        if input.is_empty() || input.len() > 128 {
            return Err(LIMIT);
        }
        let mut sort = map;
        sort.sort_unstable();
        if sort != [1, 2, 3, 4, 5, 6, 7]
            || spec.definition.max_queue_age_micros != 1_000_000
            || spec.definition.runtime.runtime_digest != crate::pure_runtime_digest_v1()
        {
            return Err(BAD);
        }
        let mut manifest = b"hepta.numeric.group.v2".to_vec();
        manifest.extend(map);
        let mut last = 0;
        for (i, q) in input.iter().enumerate() {
            if q.scope != spec.scope
                || q.source_frontier != spec.source_frontier
                || q.monotonic_micros <= last
                || q.deadline_micros.checked_sub(q.monotonic_micros) != Some(2_000_000)
                || q.observation.len() != 1
                || q.observation[0] > 6
                || input[..i].iter().any(|u| u.operation_id == q.operation_id)
            {
                return Err(BAD);
            }
            last = q.monotonic_micros;
            manifest.extend(canonical_cell_step_request_digest_v1(&spec.definition, q)?.as_array());
        }
        let specs = vec![spec];
        let inner = header(&specs)?;
        manifest.extend(&inner);
        let mut context = b"HPTALV02".to_vec();
        context.extend(Digest32::of_bytes(&manifest).as_array());
        let owner = initial_owner(&specs)?;
        let mut file =
            LockedFile::acquire(file).map_err(|_| CellExecutionError::OwnerUnavailable)?;
        let expected = witness.current().map_err(|_| UNCERTAIN)?;
        let len = file.metadata().map_err(|_| UNCERTAIN)?.len();
        if len == 0 {
            if expected.is_some() {
                return Err(CellExecutionError::AcknowledgedHistoryMissing);
            }
            file.write_all(&context)
                .and_then(|_| file.sync_all())
                .map_err(|_| UNCERTAIN)?;
        }
        if len > MAX_JOURNAL_BYTES {
            return Err(LIMIT);
        }
        let mut data = Vec::new();
        file.rewind()
            .and_then(|_| file.read_to_end(&mut data))
            .map_err(|_| UNCERTAIN)?;
        let mut src = data.as_slice();
        if take(&mut src, context.len())? != context {
            return Err(BAD);
        }
        let j = J {
            file,
            witness,
            specs,
            owner,
            staged: Some(vec![]),
            header: inner,
            head: None,
            max_records: 4096,
            length: 40,
            healthy: true,
            genesis: None,
        };
        let mut out = Self {
            j,
            context,
            physical: None,
            physical_len: data.len() as u64,
            input,
            map,
            grant: None,
            dead: false,
            active: false,
            committed: vec![],
            private: vec![],
            executed: 0,
            permits: 0,
            last: 0,
            slots: 0,
            recovered: true,
            fenced: None,
            tail_profile: None,
            tail_paused: false,
            recorded: None,
        };
        out.reconstruct(src, expected)?;
        out.j.file.sync_all().map_err(|_| UNCERTAIN)?;
        Ok(out)
    }

    fn reconstruct(&mut self, mut src: &[u8], expected: Option<JournalAnchor>) -> R<()> {
        while !src.is_empty() {
            let (body, h) = frame(&mut src, &self.context, self.physical)?;
            if expected.is_none_or(|v| h.sequence > v.sequence) {
                return Err(UNCERTAIN);
            }
            if self.fenced.is_some() {
                return Err(BAD);
            }
            match body[0] {
                FENCED_UNKNOWN => self.replay_fence(body)?,
                GRANT => {
                    let mut args = &body[1..];
                    let n = usize::try_from(number(&mut args)?).map_err(|_| BAD)?;
                    let at = number(&mut args)?;
                    if self.grant.is_some() || body != self.authorization(n, at)? {
                        return Err(BAD);
                    }
                    self.grant = Some((n, at));
                    self.permits = 1;
                    self.slots += n;
                    self.last = at;
                }
                RETRY => {
                    let mut args = &body[1..];
                    let at = number(&mut args)?;
                    let (n, _) = self.grant.ok_or(BAD)?;
                    if body != self.renewal(self.physical.ok_or(BAD)?, n, at)? {
                        return Err(BAD);
                    }
                    self.permits += 1;
                    self.slots += n;
                    self.last = at;
                }
                SEALED => self.read_terminal(body)?,
                _ => return Err(BAD),
            }
            self.physical = Some(h);
        }
        if expected != self.physical {
            return Err(CellExecutionError::AcknowledgedHistoryMissing);
        }

        Ok(())
    }
    fn authorization(&self, n: usize, at: u64) -> R<Vec<u8>> {
        if self.fenced.is_some() {
            return Err(HELD);
        }
        let start = self.committed.len();
        if n == 0 || n > 40 || start + n > self.input.len() {
            return Err(LIMIT);
        }
        let mut data = vec![GRANT];
        data.extend((n as u64).to_be_bytes());
        data.extend(at.to_be_bytes());
        let mut chain = self
            .committed
            .last()
            .map_or(Digest32::ZERO, |z| z.receipt.checkpoint_after);
        data.extend(chain.as_array());
        let d = &self.j.specs[0].definition;
        for (i, q) in self.input[start..start + n].iter().enumerate() {
            if at < q.monotonic_micros || at >= q.deadline_micros {
                return Err(LATE);
            }
            let mut leaf = chain.as_array().to_vec();
            leaf.extend(((start + i + 1) as u64).to_be_bytes());
            leaf.extend(canonical_cell_step_request_digest_v1(d, q)?.as_array());
            leaf.extend(self.map);
            chain = Digest32::of_bytes(&leaf);
            data.extend(chain.as_array());
        }
        Ok(data)
    }
    fn write(&mut self, payload: &[u8]) -> R<()> {
        if self.dead || payload.len() > MAX_ENVELOPE {
            return Err(LIMIT);
        }
        let next = next_anchor(&self.context, self.physical, payload)?;
        let mut buf = (payload.len() as u32).to_be_bytes().to_vec();
        buf.extend(payload);
        buf.extend(next.checkpoint_digest.as_array());
        if self.physical_len + buf.len() as u64 > MAX_JOURNAL_BYTES {
            return Err(LIMIT);
        }
        self.dead = true;
        let t = self.tail_profile.is_some().then(std::time::Instant::now);
        let slotted = self.slotted();
        if self.j.file.seek(SeekFrom::End(0)).map_err(|_| UNCERTAIN)? != self.physical_len {
            return Err(UNCERTAIN);
        }
        if slotted {
            if self.redo() {
                self.rd_write_copy(next, &buf)?;
            } else {
                self.prepare_slot_write(next, buf.len())?;
            }
        }
        if let Some(p) = self.recorded.as_mut() {
            p.store
                .compare_and_swap(self.physical, next)
                .map_err(|_| UNCERTAIN)?;
            if self
                .tail_profile
                .as_ref()
                .is_some_and(|(point, _)| *point as u64 == 2 + next.sequence)
            {
                self.tail_paused = true;
                return Err(UNCERTAIN);
            }
        }
        self.j.file.write_all(&buf).map_err(|_| UNCERTAIN)?;
        let pre = t.map_or(0, |v| v.elapsed().as_nanos() as u64);
        self.j.file.sync_all().map_err(|_| UNCERTAIN)?;
        let primary = t.map_or(0, |v| v.elapsed().as_nanos() as u64);
        if self
            .tail_profile
            .as_ref()
            .is_some_and(|(point, _)| *point as u64 == next.sequence)
        {
            // Only in the isolated test driver. Poison and retain the live
            // ownership handles until the driver is interrupted.
            self.tail_paused = true;
            return Err(UNCERTAIN);
        }
        self.j
            .witness
            .compare_and_swap(self.physical, next)
            .map_err(|_| UNCERTAIN)?;
        if let Some((_, v)) = &mut self.tail_profile {
            let end = t.map_or(0, |z| z.elapsed().as_nanos() as u64);
            v.push([
                pre,
                primary - pre,
                end - primary,
                self.j.witness.witness_sync_ns(),
                end,
            ]);
        }
        self.physical = Some(next);
        if !slotted {
            self.physical_len += buf.len() as u64;
        }
        self.dead = false;
        Ok(())
    }
    /// One hard reservation per item before any forward. A recovered grant
    /// without a terminal is never transferred back to the caller.
    pub fn authorize(&mut self, n: usize, at: u64) -> R<()> {
        if self.dead || self.active || self.grant.is_some() {
            return Err(HELD);
        }
        let g = self.authorization(n, at)?;
        self.write(&g)?;
        self.grant = Some((n, at));
        self.permits = 1;
        self.slots += n;
        self.last = at;
        self.active = true;
        self.recovered = false;
        Ok(())
    }
    /// Each successful call consumes one position; an error poisons this
    /// in-process grant. Nothing computed is readable before publication.
    pub fn compute(&mut self, base: u64, origin: std::time::Instant) -> R<()> {
        let now =
            || base.saturating_add(u64::try_from(origin.elapsed().as_micros()).unwrap_or(u64::MAX));
        let (n, at) = self.grant.ok_or(HELD)?;
        if self.dead || !self.active || self.private.len() >= n {
            return Err(HELD);
        }
        self.active = false;
        if now() < self.last {
            return Err(LATE);
        }
        let index = self.committed.len() + self.private.len();
        let q = self.input[index].clone();
        self.j.reserve_pure_v1(q.clone(), self.map, at)?;
        let token = self.j.issue_pure_v1(q.clone(), self.map, now())?;
        let out = token.evaluate()?;
        self.executed += 1;
        out.persist()?;
        let floor = now().saturating_add(3);
        while now() < floor {
            std::hint::spin_loop()
        }
        let r = self.j.commit_pure_v1(q, now())?;
        self.private.push(observe(&self.j, r, index)?);
        self.active = true;
        Ok(())
    }
    pub fn publish(&mut self) -> R<()> {
        let (n, _) = self.grant.ok_or(HELD)?;
        if !self.active || self.dead || self.private.len() != n {
            return Err(HELD);
        }
        let mut bytes = vec![SEALED];
        bytes.extend(self.physical.ok_or(BAD)?.checkpoint_digest.as_array());
        bytes.extend((n as u64).to_be_bytes());
        bytes.append(self.j.staged.as_mut().ok_or(BAD)?);
        self.active = false;
        self.write(&bytes)?;
        self.committed.append(&mut self.private);
        self.grant = None;
        self.last = 0;
        self.permits = 0;
        Ok(())
    }

    fn read_terminal(&mut self, body: &[u8]) -> R<()> {
        let (n, at) = self.grant.ok_or(BAD)?;
        let mut src = &body[1..];
        if take(&mut src, 32)? != self.physical.ok_or(BAD)?.checkpoint_digest.as_array()
            || number(&mut src)? != n as u64
        {
            return Err(BAD);
        }
        for _ in 0..n {
            let k = self.committed.len();
            let q = self.input.get(k).ok_or(BAD)?;
            let key = canonical_cell_step_request_digest_v1(&self.j.specs[0].definition, q)?;
            let mut expected = vec![0_i64; 7];
            expected[q.observation[0] as usize] = 1 << 24;
            let before = if let Some(old) = self.committed.last() {
                expected.extend_from_slice(&old.trace_q24);
                old.receipt.checkpoint_after
            } else {
                expected.resize(15, 0);
                Digest32::ZERO
            };
            for tag in [190, 194, 195, 0] {
                let (b, h) = frame(&mut src, &self.j.header, self.j.head)?;
                if b.first() != Some(&tag) || b.len() > MAX_FRAME_BYTES {
                    return Err(BAD);
                }
                if tag == 194
                    && (b.len() < 8
                        || u64::from_be_bytes(b[b.len() - 8..].try_into().map_err(|_| BAD)?)
                            < self.last)
                {
                    return Err(BAD);
                }
                let ctx = FrameContext {
                    header: &self.j.header,
                    previous: self.j.head,
                    anchor: h,
                };
                apply_frame(b, &self.j.specs, &mut self.j.owner, &ctx, None)?;
                self.j.head = Some(h);
                self.j.length += b.len() as u64 + 36;
                if tag == 190 {
                    let a = self.j.owner.pending_inference(&q.scope)?.ok_or(BAD)?;
                    if a.operation_id != q.operation_id
                        || a.semantic_request_digest != key
                        || a.admitted_at_micros != at
                        || a.deadline_micros != q.deadline_micros
                        || a.model_request.feature_vector_q24 != expected
                    {
                        return Err(BAD);
                    }
                }
            }
            let r = self
                .j
                .owner
                .lookup(&q.scope, &q.operation_id, key)?
                .ok_or(BAD)?;
            let cost = self
                .j
                .owner
                .pure_cost(&q.scope, &q.operation_id)?
                .ok_or(BAD)?;
            if !cost.committed
                || cost.issued != 1
                || cost.min_completed != 1
                || r.checkpoint_before != before
                || r.representation.prediction_q24 != expected[7..]
                || r.representation.drive_q24[usize::from(self.map[q.observation[0] as usize] - 1)]
                    != 1 << 24
            {
                return Err(BAD);
            }
            self.committed.push(observe(&self.j, r, k)?);
        }
        if !src.is_empty() {
            return Err(BAD);
        }
        self.grant = None;
        self.last = 0;
        self.permits = 0;
        Ok(())
    }
}

include!("lease_fence.rs");

include!("lease_static.rs");

include!("lease_slots.rs");

include!("lease_bridge_fixture.rs");

include!("lease_redo_fixture.rs");

#[cfg(unix)]
pub(crate) mod literal_draft { include!("literal_draft.rs"); }
