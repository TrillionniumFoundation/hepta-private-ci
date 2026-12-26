//! A non-authorizing, generation-scoped group-commit metrics ledger.
//!
//! File locks fence cooperating writers. A digest chain detects damaged complete
//! records, and only a physically incomplete trailing frame may be truncated.
//! This is not an external anti-rollback oracle or a production release gate.

use std::collections::BTreeMap;
use std::fmt;
use std::fs::File;
use std::fs::TryLockError;
use std::io::Read;
use std::io::Seek;
use std::io::SeekFrom;
use std::io::Write;

use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;

const MAGIC: &[u8; 8] = b"HNMTV001";
const HEADER_LEN: usize = 48;
const FRAME_BODY_LEN: usize = 157;
const FRAME_LEN: usize = 4 + FRAME_BODY_LEN + 32;
const MAX_LEDGER_BYTES: usize = 64 * 1024 * 1024;
const MAX_GROUP_EVENTS: usize = 256;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum NeuronMetricsErrorV1 {
    Busy,
    NotRegular,
    ScopeMismatch,
    Corrupt,
    InvalidEvent,
    DuplicatePlan,
    Capacity,
    Poisoned,
    Io(std::io::ErrorKind),
}

impl fmt::Display for NeuronMetricsErrorV1 {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for NeuronMetricsErrorV1 {}

impl From<std::io::Error> for NeuronMetricsErrorV1 {
    fn from(error: std::io::Error) -> Self {
        Self::Io(error.kind())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NeuronBatchMetricV1 {
    pub plan_digest: Digest32,
    pub execution_digest: Digest32,
    pub request_count: u32,
    pub elapsed_micros: u64,
    pub observed_cpu_micros: u64,
    pub observed_rss_bytes: u64,
    pub p95_micros: u64,
    pub p99_micros: u64,
    pub lock_wait_micros: u64,
    /// Bit 0=CPU, bit 1=RSS, bit 2=lock wait were really sampled.
    /// Unset means unavailable; the corresponding numeric field must be zero.
    pub measurements_mask: u8,
}

/// Read-only facts already present in the metrics WAL. An intent predecessor
/// is a durability witness, not a grant or independent proof of authorization.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NeuronRecordedExecutionV1 {
    pub execution_digest: Digest32,
    pub after_dispatch_intent: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum PlanRecord {
    Intent(u32),
    Complete(NeuronRecordedExecutionV1),
}

impl PlanRecord {
    fn following(self, previous: Option<&Self>, request_count: u32) -> Option<Self> {
        match (self, previous) {
            (record, None) => Some(record),
            (Self::Complete(mut execution), Some(Self::Intent(expected)))
                if request_count == *expected =>
            {
                execution.after_dispatch_intent = true;
                Some(Self::Complete(execution))
            }
            _ => None,
        }
    }
}

fn dispatch_intent_digest(plan: Digest32) -> Digest32 {
    Digest32::of_parts(&[
        b"hepta.neuron.metrics.dispatch-intent.v1\0",
        plan.as_array(),
    ])
}

impl NeuronBatchMetricV1 {
    fn record(&self) -> Result<PlanRecord, NeuronMetricsErrorV1> {
        self.validate()?;
        if self.execution_digest != dispatch_intent_digest(self.plan_digest) {
            return Ok(PlanRecord::Complete(NeuronRecordedExecutionV1 {
                execution_digest: self.execution_digest,
                after_dispatch_intent: false,
            }));
        }
        if self.elapsed_micros != 0
            || self.p95_micros != 0
            || self.p99_micros != 0
            || self.measurements_mask != 0
        {
            return Err(NeuronMetricsErrorV1::InvalidEvent);
        }
        Ok(PlanRecord::Intent(self.request_count))
    }

    fn validate(&self) -> Result<(), NeuronMetricsErrorV1> {
        if self.plan_digest.is_zero()
            || self.execution_digest.is_zero()
            || !(1..=256).contains(&self.request_count)
            || self.p95_micros > self.p99_micros
            || self.measurements_mask & !0b111 != 0
            || (self.measurements_mask & 0b001 == 0 && self.observed_cpu_micros != 0)
            || (self.measurements_mask & 0b010 == 0 && self.observed_rss_bytes != 0)
            || (self.measurements_mask & 0b100 == 0 && self.lock_wait_micros != 0)
        {
            return Err(NeuronMetricsErrorV1::InvalidEvent);
        }
        Ok(())
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct NeuronMetricsCommitV1 {
    pub first_sequence: u64,
    pub final_sequence: u64,
    pub final_digest: Digest32,
    pub committed_events: usize,
    pub data_syncs: u32,
    pub recovered_partial_tail: bool,
}

/// One live writer owns the file lock for its lifetime. After any uncertain
/// write/sync, the owner poisons itself instead of acknowledging or retrying.
pub struct NeuronMetricsGroupCommitWriterV1 {
    file: File,
    scope_digest: Digest32,
    generation: Generation,
    length: usize,
    sequence: u64,
    head: Digest32,
    plans: BTreeMap<Digest32, PlanRecord>,
    recovered_partial_tail: bool,
    poisoned: bool,
}

impl NeuronMetricsGroupCommitWriterV1 {
    pub fn open(
        mut file: File,
        scope_digest: Digest32,
        generation: Generation,
    ) -> Result<Self, NeuronMetricsErrorV1> {
        if scope_digest.is_zero() {
            return Err(NeuronMetricsErrorV1::ScopeMismatch);
        }
        if !file.metadata()?.is_file() {
            return Err(NeuronMetricsErrorV1::NotRegular);
        }
        match file.try_lock() {
            Ok(()) => {}
            Err(TryLockError::WouldBlock) => return Err(NeuronMetricsErrorV1::Busy),
            Err(TryLockError::Error(error)) => return Err(error.into()),
        }

        let size =
            usize::try_from(file.metadata()?.len()).map_err(|_| NeuronMetricsErrorV1::Capacity)?;
        if size > MAX_LEDGER_BYTES {
            return Err(NeuronMetricsErrorV1::Capacity);
        }
        if size == 0 {
            let mut header = Vec::with_capacity(HEADER_LEN);
            header.extend_from_slice(MAGIC);
            header.extend_from_slice(scope_digest.as_array());
            header.extend_from_slice(&generation.get().to_be_bytes());
            file.seek(SeekFrom::Start(0))?;
            file.write_all(&header)?;
            sync_metrics_file(&file)?;
            return Ok(Self {
                file,
                scope_digest,
                generation,
                length: HEADER_LEN,
                sequence: 0,
                head: Digest32::ZERO,
                plans: BTreeMap::new(),
                recovered_partial_tail: false,
                poisoned: false,
            });
        }

        file.seek(SeekFrom::Start(0))?;
        let mut data = Vec::with_capacity(size);
        (&mut file)
            .take((MAX_LEDGER_BYTES + 1) as u64)
            .read_to_end(&mut data)?;
        if data.len() != size
            || size < HEADER_LEN
            || &data[..8] != MAGIC
            || &data[8..40] != scope_digest.as_array()
            || &data[40..48] != generation.get().to_be_bytes().as_slice()
        {
            return Err(NeuronMetricsErrorV1::ScopeMismatch);
        }

        let mut offset = HEADER_LEN;
        let mut sequence = 0_u64;
        let mut head = Digest32::ZERO;
        let mut plans = BTreeMap::new();
        while offset < data.len() {
            if data.len() - offset < 4 {
                break;
            }
            let stored_len = u32::from_be_bytes(
                data[offset..offset + 4]
                    .try_into()
                    .map_err(|_| NeuronMetricsErrorV1::Corrupt)?,
            ) as usize;
            if stored_len != FRAME_BODY_LEN {
                return Err(NeuronMetricsErrorV1::Corrupt);
            }
            if data.len() - offset < FRAME_LEN {
                break;
            }
            let body = &data[offset + 4..offset + 4 + FRAME_BODY_LEN];
            let checksum = Digest32::of_parts(&[b"hepta.neuron.metrics.frame.v1\0", body]);
            if &data[offset + 4 + FRAME_BODY_LEN..offset + FRAME_LEN] != checksum.as_array() {
                return Err(NeuronMetricsErrorV1::Corrupt);
            }
            let stored_sequence = u64::from_be_bytes(
                body[..8]
                    .try_into()
                    .map_err(|_| NeuronMetricsErrorV1::Corrupt)?,
            );
            if stored_sequence != sequence + 1 || &body[8..40] != head.as_array() {
                return Err(NeuronMetricsErrorV1::Corrupt);
            }
            let number = |offset| {
                body[offset..offset + 8]
                    .try_into()
                    .map(u64::from_be_bytes)
                    .map_err(|_| NeuronMetricsErrorV1::Corrupt)
            };
            let digest = |offset| {
                body[offset..offset + 32]
                    .try_into()
                    .map(Digest32::from_array)
                    .map_err(|_| NeuronMetricsErrorV1::Corrupt)
            };
            let event = NeuronBatchMetricV1 {
                plan_digest: digest(40)?,
                execution_digest: digest(72)?,
                request_count: u32::from_be_bytes(
                    body[104..108]
                        .try_into()
                        .map_err(|_| NeuronMetricsErrorV1::Corrupt)?,
                ),
                elapsed_micros: number(108)?,
                observed_cpu_micros: number(116)?,
                observed_rss_bytes: number(124)?,
                p95_micros: number(132)?,
                p99_micros: number(140)?,
                lock_wait_micros: number(148)?,
                measurements_mask: body[156],
            };
            let record = event
                .record()
                .map_err(|_| NeuronMetricsErrorV1::Corrupt)?
                .following(plans.get(&event.plan_digest), event.request_count)
                .ok_or(NeuronMetricsErrorV1::Corrupt)?;
            plans.insert(event.plan_digest, record);
            sequence = stored_sequence;
            head = checksum;
            offset += FRAME_LEN;
        }

        let recovered = offset < size;
        if recovered {
            file.set_len(offset as u64)?;
        }
        // A complete tail may have survived an uncertain previous sync.
        // Confirm the replayed bytes through this same locked File before a
        // healthy owner can expose durable execution facts. Errors return no owner.
        sync_metrics_file(&file)?;
        file.seek(SeekFrom::End(0))?;
        Ok(Self {
            file,
            scope_digest,
            generation,
            length: offset,
            sequence,
            head,
            plans,
            recovered_partial_tail: recovered,
            poisoned: false,
        })
    }

    pub fn append_group(
        &mut self,
        events: &[NeuronBatchMetricV1],
    ) -> Result<NeuronMetricsCommitV1, NeuronMetricsErrorV1> {
        self.append_records(events, /*dispatch_intent*/ false)
    }

    /// Fsync a dispatch witness before invoking a backend. An unresolved
    /// witness stays recorded on reopen and blocks another dispatch.
    pub fn record_dispatch_intent(
        &mut self,
        plan_digest: Digest32,
        request_count: u32,
    ) -> Result<NeuronMetricsCommitV1, NeuronMetricsErrorV1> {
        let event = NeuronBatchMetricV1 {
            plan_digest,
            execution_digest: dispatch_intent_digest(plan_digest),
            request_count,
            elapsed_micros: 0,
            observed_cpu_micros: 0,
            observed_rss_bytes: 0,
            p95_micros: 0,
            p99_micros: 0,
            lock_wait_micros: 0,
            measurements_mask: 0,
        };
        self.append_records(&[event], /*dispatch_intent*/ true)
    }

    fn append_records(
        &mut self,
        events: &[NeuronBatchMetricV1],
        dispatch_intent: bool,
    ) -> Result<NeuronMetricsCommitV1, NeuronMetricsErrorV1> {
        if self.poisoned {
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        if events.is_empty() || events.len() > MAX_GROUP_EVENTS {
            return Err(NeuronMetricsErrorV1::Capacity);
        }
        let mut batch_plans = BTreeMap::new();
        for event in events {
            let record = event.record()?;
            if matches!(record, PlanRecord::Intent(_)) != dispatch_intent {
                return Err(NeuronMetricsErrorV1::InvalidEvent);
            }
            let record = record
                .following(self.plans.get(&event.plan_digest), event.request_count)
                .ok_or(NeuronMetricsErrorV1::DuplicatePlan)?;
            if batch_plans.insert(event.plan_digest, record).is_some() {
                return Err(NeuronMetricsErrorV1::DuplicatePlan);
            }
        }
        let bytes_needed = self.next_group_length(events.len())?;
        let mut buffer = Vec::with_capacity(events.len() * FRAME_LEN);
        let first = self
            .sequence
            .checked_add(1)
            .ok_or(NeuronMetricsErrorV1::Capacity)?;
        let mut sequence = self.sequence;
        let mut previous = self.head;
        for event in events {
            sequence = sequence
                .checked_add(1)
                .ok_or(NeuronMetricsErrorV1::Capacity)?;
            let mut body = Vec::with_capacity(FRAME_BODY_LEN);
            body.extend_from_slice(&sequence.to_be_bytes());
            body.extend_from_slice(previous.as_array());
            body.extend_from_slice(event.plan_digest.as_array());
            body.extend_from_slice(event.execution_digest.as_array());
            body.extend_from_slice(&event.request_count.to_be_bytes());
            for value in [
                event.elapsed_micros,
                event.observed_cpu_micros,
                event.observed_rss_bytes,
                event.p95_micros,
                event.p99_micros,
                event.lock_wait_micros,
            ] {
                body.extend_from_slice(&value.to_be_bytes());
            }
            body.push(event.measurements_mask);
            if body.len() != FRAME_BODY_LEN {
                return Err(NeuronMetricsErrorV1::Corrupt);
            }
            let checksum = Digest32::of_parts(&[b"hepta.neuron.metrics.frame.v1\0", &body]);
            buffer.extend_from_slice(&(FRAME_BODY_LEN as u32).to_be_bytes());
            buffer.extend_from_slice(&body);
            buffer.extend_from_slice(checksum.as_array());
            previous = checksum;
        }
        let result = (|| -> Result<(), std::io::Error> {
            if self.file.metadata()?.len() != self.length as u64 {
                return Err(std::io::Error::other("metrics length drift"));
            }
            self.file.write_all(&buffer)?;
            sync_metrics_file(&self.file)
        })();
        if result.is_err() {
            self.poisoned = true;
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        self.length = bytes_needed;
        self.sequence = sequence;
        self.head = previous;
        self.plans.extend(batch_plans);
        Ok(NeuronMetricsCommitV1 {
            first_sequence: first,
            final_sequence: sequence,
            final_digest: previous,
            committed_events: events.len(),
            data_syncs: 1,
            recovered_partial_tail: self.recovered_partial_tail,
        })
    }

    /// Check the current durable ledger's configured byte budget before an
    /// external effect. This does not reserve space or predict successful I/O;
    /// append_group repeats the check and still requires a successful sync.
    pub fn preflight_group_append(&self, event_count: usize) -> Result<(), NeuronMetricsErrorV1> {
        self.next_group_length(event_count).map(|_| ())
    }

    fn next_group_length(&self, event_count: usize) -> Result<usize, NeuronMetricsErrorV1> {
        if self.poisoned {
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        if event_count == 0 || event_count > MAX_GROUP_EVENTS {
            return Err(NeuronMetricsErrorV1::Capacity);
        }
        let next_length = event_count
            .checked_mul(FRAME_LEN)
            .and_then(|len| len.checked_add(self.length))
            .ok_or(NeuronMetricsErrorV1::Capacity)?;
        if next_length > MAX_LEDGER_BYTES {
            return Err(NeuronMetricsErrorV1::Capacity);
        }
        Ok(next_length)
    }

    pub fn scope_digest(&self) -> Digest32 {
        self.scope_digest
    }

    pub fn generation(&self) -> Generation {
        self.generation
    }

    pub fn recorded_sequence(&self) -> u64 {
        self.sequence
    }

    pub fn contains_committed_plan(&self, plan_digest: Digest32) -> bool {
        matches!(self.plans.get(&plan_digest), Some(PlanRecord::Complete(_)))
    }

    /// Query the exact committed numerical execution identity without appending
    /// or dispatching. An unresolved intent returns None. A poisoned writer must
    /// be reopened before it can supply facts for recovery.
    pub fn recorded_execution(
        &self,
        plan_digest: Digest32,
    ) -> Result<Option<NeuronRecordedExecutionV1>, NeuronMetricsErrorV1> {
        if self.poisoned {
            return Err(NeuronMetricsErrorV1::Poisoned);
        }
        Ok(match self.plans.get(&plan_digest) {
            Some(PlanRecord::Complete(execution)) => Some(*execution),
            Some(PlanRecord::Intent(_)) | None => None,
        })
    }

    pub fn contains_recorded_plan(&self, plan_digest: Digest32) -> bool {
        self.plans.contains_key(&plan_digest)
    }

    pub fn completed_execution_count(&self) -> usize {
        self.plans
            .values()
            .filter(|record| matches!(record, PlanRecord::Complete(_)))
            .count()
    }

    pub fn recovered_partial_tail(&self) -> bool {
        self.recovered_partial_tail
    }
}

fn sync_metrics_file(file: &File) -> std::io::Result<()> {
    #[cfg(test)]
    sync_faults::reject_if_armed()?;
    file.sync_data()
}

// This one-shot thread-local refusal is absent from production. It exercises
// the real write/replay boundary without claiming an OS or power-loss failure.
#[cfg(test)]
mod sync_faults {
    use std::cell::Cell;

    std::thread_local! {
        static REJECT_NEXT: Cell<bool> = const { Cell::new(false) };
    }

    pub(super) struct RejectNext;

    impl RejectNext {
        pub(super) fn arm() -> Self {
            REJECT_NEXT.with(|state| {
                assert!(!state.replace(true), "metrics sync refusal already armed");
            });
            Self
        }

        pub(super) fn was_consumed(&self) -> bool {
            REJECT_NEXT.with(|state| !state.get())
        }
    }

    impl Drop for RejectNext {
        fn drop(&mut self) {
            REJECT_NEXT.with(|state| state.set(false));
        }
    }

    pub(super) fn reject_if_armed() -> std::io::Result<()> {
        if REJECT_NEXT.with(|state| state.replace(false)) {
            Err(std::io::Error::other("controlled metrics sync rejection"))
        } else {
            Ok(())
        }
    }
}

impl Drop for NeuronMetricsGroupCommitWriterV1 {
    fn drop(&mut self) {
        let _ = self.file.unlock();
    }
}

#[cfg(test)]
#[path = "metrics_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "metrics_recovery_tests.rs"]
mod recovery_tests;
