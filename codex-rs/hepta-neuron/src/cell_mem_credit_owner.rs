//! Opt-in companion owner: one original CJ04 writer and one credit writer.
//! Existing CJ03/CJ04/tag5/HPTAMR01 encodings and execution tokens are unchanged.
//! The companion sidecar durability profile is Unix-only; parameter and typed
//! numerical ports remain platform independent.
use super::CellOwnerJournalV1;
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellMemCreditCandidateEncoderV1;
use crate::CellMemCreditParameterSourceV1;
use crate::cell_mem_credit_log::Log;
use crate::cell_mem_credit_materials::CellMemCreditMaterialsV1;
use crate::cell_mem_credit_receipts::*;
use crate::cell_mem_credit_records::Record;
use crate::cell_mem_credit_types::*;
use crate::cell_mem_credit_wire::Encoder;
use codex_hepta_types::Digest32;
use std::fs::File;
use std::sync::Arc;
#[path = "cell_mem_credit_state.rs"]
mod state;
use state::State;
#[path = "cell_mem_credit_consume.rs"]
mod consume;
#[path = "cell_mem_credit_evaluation_owner.rs"]
mod evaluation;
#[path = "cell_mem_credit_execute.rs"]
mod execute;

/// Owns the original journal and never exports a mutable bypass or a new owner.
/// The parameter/outcome/native/codec implementations remain trusted host ports.
/// Non-Unix hosts are refused before this component opens its credit log. The
/// host remains responsible for publishing its directory and pre-opened files.
pub struct CellMemCreditOwnerV1<W, CW, C, E>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
{
    inner: CellOwnerJournalV1<W>,
    log: Log<CW>,
    materials: CellMemCreditMaterialsV1,
    state: State,
    clock: C,
    clock_last: u64,
    encoder: E,
    healthy: bool,
}
impl<W, CW, C, E> CellMemCreditOwnerV1<W, CW, C, E>
where
    W: AnchorWitnessStore,
    CW: AnchorWitnessStore,
    C: CellMemCreditClockV1,
    E: CellMemCreditCandidateEncoderV1,
{
    #[allow(clippy::too_many_arguments)]
    pub fn open(
        inner: CellOwnerJournalV1<W>,
        file: File,
        witness: CW,
        materials: CellMemCreditMaterialsV1,
        profile: CellMemCreditProfileV1,
        clock: C,
        encoder: E,
    ) -> Result<Self, CellExecutionError> {
        crate::cell_mem_credit_materials::require_supported_platform()?;
        inner.require_healthy()?;
        if inner.current.is_some()
            || inner.header.len() != 40
            || &inner.header[..8] != b"HPTACJ04"
            || clock.epoch() != profile.clock_epoch
            || materials.max_bytes() != profile.budget.material_bytes
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let spec = inner
            .mem_specs
            .iter()
            .find(|s| s.scope == profile.scope)
            .ok_or(CellExecutionError::ScopeMismatch)?
            .clone();
        if spec.definition.library_digest != profile.libraries.memory {
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let mut encoded = Encoder::new(4096);
        encoded.put(b"hepta.cell.mem-direct-bias-quarter.owner.v1\0")?;
        encoded.put(&inner.header)?;
        encoded.scope(&profile.scope)?;
        for d in [
            spec.definition.semantic_digest()?,
            spec.source_frontier,
            profile.clock_epoch,
            profile.libraries.memory,
            profile.libraries.forward,
            profile.libraries.trace,
            materials.identity(),
        ] {
            encoded.digest(d)?;
        }
        for n in [
            spec.writer_epoch,
            u64::from(profile.eta),
            profile.budget.journal_bytes,
            profile.budget.material_bytes,
            profile.budget.records as u64,
            profile.budget.native_calls,
        ] {
            encoded.u64(n)?;
        }
        let mut header = [0; 40];
        header[..8].copy_from_slice(b"HPTAMC01");
        header[8..].copy_from_slice(Digest32::of_bytes(&encoded.finish()).as_array());
        let state = State::new(Digest32::of_bytes(&header), profile.clone(), spec)?;
        let log = Log::open(
            file,
            witness,
            header,
            profile.budget.journal_bytes,
            profile.budget.records,
        )?;
        let mut owner = Self {
            inner,
            log,
            materials,
            state,
            clock,
            clock_last: 0,
            encoder,
            healthy: false,
        };
        owner.recover()?;
        Ok(owner)
    }

    /// No native dispatch or token reconstruction. Only complete original retained
    /// results may close an old pending operation; missing replies stay pending.
    pub fn recover(&mut self) -> Result<(), CellExecutionError> {
        self.healthy = false;
        self.inner.recover()?;
        let replay = self.log.begin_recovery()?;
        let mut state = State::new(
            self.state.identity,
            self.state.profile.clone(),
            self.state.spec.clone(),
        )?;
        let mut length = 40_u64;
        for (index, record) in replay.records.iter().enumerate() {
            state.apply(record, &self.inner, &self.materials, &self.encoder)?;
            length = length
                .checked_add(record.encode()?.len() as u64 + 36)
                .ok_or(CellExecutionError::CapacityExceeded)?;
            self.log.check_replayed_reservation(
                length,
                index as u64 + 1,
                state.reserved_records(),
            )?;
        }
        if !state.initialized {
            if self.inner.mem_snapshot(&state.profile.scope)? != state.snapshot
                || self.inner.pending_record_reservations() != 0
            {
                return Err(CellExecutionError::CommitConflict);
            }
            self.log.finish_recovery(&replay, 0)?;
            self.state = state;
            self.healthy = true;
            self.record(Record::Genesis {
                base: self.inner.head,
            })?;
            return Ok(());
        }
        let extra = if let Some(p) = &state.pending {
            if p.mem_planned && p.material.is_none() {
                self.materials
                    .find_envelope(p.semantic)?
                    .map(Record::Envelope)
            } else {
                None
            }
        } else {
            None
        };
        let mut checked = state.clone();
        if let Some(record) = &extra {
            checked.apply(record, &self.inner, &self.materials, &self.encoder)?;
        }
        checked.check_inner(&self.inner)?;
        self.log
            .finish_recovery(&replay, state.reserved_records())?;
        self.clock_last = self.clock_last.max(state.last_time);
        self.state = state;
        self.healthy = true;
        if let Some(record) = extra {
            self.record(record)?;
        }
        if self
            .state
            .pending
            .as_ref()
            .is_some_and(|p| p.material.is_some())
        {
            self.finish_mem_readback()?;
        }
        if self
            .state
            .pending
            .as_ref()
            .is_some_and(|p| matches!(p.intent, Record::Credit { .. }))
            && self.state.checked_credit().is_ok()
        {
            self.finish_credit_readback()?;
        }
        Ok(())
    }

    fn record(&mut self, record: Record) -> Result<(), CellExecutionError> {
        if !self.healthy {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.log.require_current()?;
        let mut next = self.state.clone();
        next.apply(&record, &self.inner, &self.materials, &self.encoder)?;
        next.check_inner(&self.inner)?;
        if let Err(error) = self.log.append(&record, next.reserved_records()) {
            self.healthy = false;
            return Err(error);
        }
        self.state = next;
        Ok(())
    }
    fn require_current(&self) -> Result<(), CellExecutionError> {
        if !self.healthy {
            return Err(CellExecutionError::CommitUncertain);
        }
        self.log.require_current()?;
        self.state.check_inner(&self.inner)
    }
    fn sample_clock(&mut self) -> Result<u64, CellExecutionError> {
        if self.clock.epoch() != self.state.profile.clock_epoch {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        let now = self.clock.now_micros()?;
        if now < self.clock_last || now < self.state.last_time {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        self.clock_last = now;
        Ok(now)
    }
    fn check_window(&mut self, window: CellMemCreditWindowV1) -> Result<u64, CellExecutionError> {
        self.require_current()?;
        let now = self.sample_clock()?;
        if window.epoch != self.state.profile.clock_epoch
            || now < window.not_before
            || now >= window.deadline
        {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        Ok(now)
    }
    fn start(
        &mut self,
        record: Record,
        material_bytes: u64,
        material_files: usize,
    ) -> Result<(), CellExecutionError> {
        let mut next = self.state.clone();
        next.apply(&record, &self.inner, &self.materials, &self.encoder)?;
        self.log
            .check_capacity(record.encode()?.len(), next.reserved_records())?;
        self.materials.reserve(material_bytes, material_files)?;
        self.record(record)
    }
    fn finish_mem_readback(&mut self) -> Result<(), CellExecutionError> {
        self.require_current()?;
        let p = self
            .state
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        let material = p
            .material
            .clone()
            .ok_or(CellExecutionError::InferencePending)?;
        if self.inner.checked_mem_result_input(&material)? != self.state.mem_input()? {
            return Err(CellExecutionError::OperationConflict);
        }
        if let Err(error) = self.inner.commit_mem_readback(&material) {
            self.healthy = false;
            return Err(error);
        }
        let observed_at = self.sample_clock()?;
        self.record(Record::Bound { observed_at })
    }
    pub fn has_pending(&self) -> Result<bool, CellExecutionError> {
        self.require_current()?;
        Ok(self.state.pending.is_some())
    }
    pub fn usage(&self) -> Result<CellMemCreditUsageV1, CellExecutionError> {
        self.require_current()?;
        Ok(CellMemCreditUsageV1 {
            begun: self.state.begun,
            returned: self.state.returned,
            returned_wall_nanos: self.state.returned_wall_nanos,
            journal_bytes: self.log.length(),
            material_bytes: self.materials.retained_bytes()?,
        })
    }
    pub fn snapshot(&self) -> Result<crate::CellMemSnapshotV1, CellExecutionError> {
        self.require_current()?;
        Ok(self.state.snapshot.clone())
    }
    /// Release only logical origin capacity. Every original file and log record
    /// remains retained/charged; no active slot or unsettled use may reference it.
    pub fn release_origin(&mut self, identity: Digest32) -> Result<(), CellExecutionError> {
        self.require_current()?;
        if self
            .state
            .origins
            .iter()
            .any(|o| o.value.identity == identity && o.released)
        {
            return Ok(());
        }
        self.record(Record::Release(identity))
    }
    pub fn abandon_use(
        &mut self,
        use_id: &codex_hepta_types::StableId,
        reason: Digest32,
    ) -> Result<(), CellExecutionError> {
        self.require_current()?;
        if self.state.find_use(use_id)?.abandoned == Some(reason) {
            return Ok(());
        }
        self.record(Record::Abandon {
            use_id: use_id.clone(),
            reason,
        })
    }
}

#[cfg(all(test, unix))]
#[path = "cell_mem_credit_tests.rs"]
mod tests;
