//! Complete companion state replay. Live append uses the same transition checks.
use crate::AnchorWitnessStore;
use crate::CellExecutionError;
use crate::CellMemCreditCandidateEncoderV1;
use crate::CellMemCreditParameterV1;
use crate::CellMemResultMaterialV1;
use crate::CellMemSnapshotV1;
use crate::CellOwnerJournalV1;
use crate::JournalAnchor;
use crate::cell_mem_credit_materials::CellMemCreditMaterialsV1;
use crate::cell_mem_credit_receipts::*;
use crate::cell_mem_credit_records::NativeKind;
use crate::cell_mem_credit_records::RawReturn;
use crate::cell_mem_credit_records::Record;
use crate::cell_mem_credit_types::*;
use crate::cell_mem_credit_wire::Encoder;
use crate::cell_mem_owner::CellMemJournalPartitionV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::sync::Arc;

#[path = "cell_mem_credit_intents.rs"]
mod intents;
#[path = "cell_mem_credit_mem_state.rs"]
mod memory;
#[path = "cell_mem_credit_native_state.rs"]
mod native;
#[path = "cell_mem_credit_settlement_state.rs"]
mod settlement;

pub(super) const MAX_HISTORY: usize = 256;
pub(super) const MAX_LIVE_ORIGINS: usize = 8;
pub(super) const MAX_OPEN_USES: usize = 8;

#[derive(Clone)]
pub(super) struct Call {
    pub(super) kind: NativeKind,
    pub(super) at: u64,
    pub(super) library: Digest32,
    pub(super) input: Vec<u8>,
    pub(super) returned: Option<RawReturn>,
}
#[derive(Clone)]
pub(super) struct Pending {
    pub(super) intent: Record,
    pub(super) semantic: Digest32,
    pub(super) parameters: Option<Arc<CellMemCreditParameterV1>>,
    pub(super) before: CellMemSnapshotV1,
    pub(super) before_anchor: Option<JournalAnchor>,
    pub(super) calls: Vec<Call>,
    pub(super) origin: Option<Arc<CellMemWriteOriginV1>>,
    pub(super) mem_planned: bool,
    pub(super) material: Option<Arc<CellMemResultMaterialV1>>,
    pub(super) remaining_records: usize,
    pub(super) remaining_calls: u64,
}
#[derive(Clone)]
pub(super) struct Completed {
    pub(super) intent: Record,
    pub(super) write: Option<Arc<CellMemCreditWriteReceiptV1>>,
    pub(super) read: Option<Arc<CellMemReadUseV1>>,
    pub(super) receipt: crate::CellMemReceiptV1,
}
#[derive(Clone)]
pub(super) struct OriginRow {
    pub(super) value: Arc<CellMemWriteOriginV1>,
    pub(super) released: bool,
}
#[derive(Clone)]
pub(super) struct UseRow {
    pub(super) value: Arc<CellMemReadUseV1>,
    pub(super) closed: bool,
    pub(super) abandoned: Option<Digest32>,
}
#[derive(Clone)]
pub(super) struct State {
    pub(super) initialized: bool,
    pub(super) identity: Digest32,
    pub(super) profile: CellMemCreditProfileV1,
    pub(super) spec: CellMemJournalPartitionV1,
    pub(super) snapshot: CellMemSnapshotV1,
    pub(super) anchor: Option<JournalAnchor>,
    pub(super) slots: [Option<Digest32>; 2],
    pub(super) pending: Option<Pending>,
    pub(super) origins: Vec<OriginRow>,
    pub(super) completed: Vec<Completed>,
    pub(super) uses: Vec<UseRow>,
    pub(super) credits: Vec<Arc<CellMemCreditCandidateV1>>,
    pub(super) totals: Vec<(Digest32, i128)>,
    pub(super) begun: u64,
    pub(super) returned: u64,
    pub(super) returned_wall_nanos: u128,
    pub(super) last_time: u64,
}
impl State {
    pub(super) fn new(
        identity: Digest32,
        profile: CellMemCreditProfileV1,
        spec: CellMemJournalPartitionV1,
    ) -> Result<Self, CellExecutionError> {
        let snapshot = CellMemSnapshotV1 {
            scope: spec.scope.clone(),
            definition_digest: spec.definition.semantic_digest()?,
            source_frontier: spec.source_frontier,
            writer_epoch: spec.writer_epoch,
            revision: 0,
            checkpoint: crate::CellMemPairStateV1::initial(&spec.definition)?,
        };
        Ok(Self {
            initialized: false,
            identity,
            profile,
            spec,
            snapshot,
            anchor: None,
            slots: [None, None],
            pending: None,
            origins: Vec::new(),
            completed: Vec::new(),
            uses: Vec::new(),
            credits: Vec::new(),
            totals: Vec::new(),
            begun: 0,
            returned: 0,
            returned_wall_nanos: 0,
            last_time: 0,
        })
    }
    pub(super) fn reserved_records(&self) -> usize {
        self.pending.as_ref().map_or(0, |p| p.remaining_records)
    }
    pub(super) fn window(&self) -> Result<CellMemCreditWindowV1, CellExecutionError> {
        let p = self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        match &p.intent {
            Record::Write { operation, .. } | Record::Reset(operation) => Ok(operation.window),
            Record::Read(r) => Ok(r.operation.window),
            Record::Credit { window, .. } => Ok(*window),
            _ => Err(CellExecutionError::JournalCorrupt),
        }
    }
    pub(super) fn operation(&self) -> Result<&CellMemCreditOperationV1, CellExecutionError> {
        match &self
            .pending
            .as_ref()
            .ok_or(CellExecutionError::InferenceNotAdmitted)?
            .intent
        {
            Record::Write { operation, .. } | Record::Reset(operation) => Ok(operation),
            Record::Read(r) => Ok(&r.operation),
            _ => Err(CellExecutionError::InvalidInput),
        }
    }

    pub(super) fn apply<W: AnchorWitnessStore>(
        &mut self,
        record: &Record,
        inner: &CellOwnerJournalV1<W>,
        materials: &CellMemCreditMaterialsV1,
        encoder: &impl CellMemCreditCandidateEncoderV1,
    ) -> Result<(), CellExecutionError> {
        if !matches!(record, Record::Genesis { .. }) && !self.initialized {
            return Err(CellExecutionError::JournalCorrupt);
        }
        let intent = matches!(
            record,
            Record::Write { .. } | Record::Read(_) | Record::Reset(_) | Record::Credit { .. }
        );
        if !intent && let Some(p) = &mut self.pending {
            p.remaining_records = p
                .remaining_records
                .checked_sub(1)
                .ok_or(CellExecutionError::CapacityExceeded)?;
        }
        match record {
            Record::Genesis { base } => {
                if self.initialized || self.pending.is_some() {
                    return Err(CellExecutionError::JournalCorrupt);
                }
                self.initialized = true;
                self.anchor = *base;
            }
            Record::Write { .. } | Record::Read(_) | Record::Reset(_) | Record::Credit { .. } => {
                self.begin_intent(record, materials)?
            }
            Record::Begin {
                kind,
                at,
                library,
                input,
            } => self.begin_native(*kind, *at, *library, input)?,
            Record::Returned {
                kind,
                elapsed_nanos,
                raw,
            } => self.return_native(*kind, *elapsed_nanos, raw)?,
            Record::OriginReady => self.finish_origin()?,
            Record::MemPlanned => self.plan_mem(inner)?,
            Record::Envelope(reference) => self.accept_envelope(*reference, materials, inner)?,
            Record::Bound { observed_at } => self.bind_mem(*observed_at, inner)?,
            Record::Consumed {
                candidate,
                cumulative,
                observed_at,
            } => self.consume(*candidate, *cumulative, *observed_at, materials, encoder)?,
            Record::Release(id) => {
                if self.pending.is_some()
                    || self.slots.contains(&Some(*id))
                    || self
                        .uses
                        .iter()
                        .any(|u| !u.closed && u.value.origin.identity == *id)
                {
                    return Err(CellExecutionError::InferencePending);
                }
                let row = self
                    .origins
                    .iter_mut()
                    .find(|r| r.value.identity == *id)
                    .ok_or(CellExecutionError::OperationConflict)?;
                if row.released {
                    return Err(CellExecutionError::OperationConflict);
                }
                row.released = true;
            }
            Record::Abandon { use_id, reason } => {
                if self.pending.is_some() {
                    return Err(CellExecutionError::InferencePending);
                }
                if reason.is_zero() {
                    return Err(CellExecutionError::InvalidInput);
                }
                let row = self
                    .uses
                    .iter_mut()
                    .find(|u| u.value.use_id() == use_id)
                    .ok_or(CellExecutionError::OperationConflict)?;
                if row.closed {
                    return Err(CellExecutionError::OperationConflict);
                }
                row.closed = true;
                row.abandoned = Some(*reason);
            }
        }
        let reserved = self.pending.as_ref().map_or(0, |p| p.remaining_calls);
        if self
            .begun
            .checked_add(reserved)
            .is_none_or(|n| n > self.profile.budget.native_calls)
            || self.returned > self.begun
        {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(())
    }
    pub(super) fn observe(&mut self, at: u64) -> Result<(), CellExecutionError> {
        if at < self.last_time {
            return Err(CellExecutionError::DeadlineExceeded);
        }
        self.last_time = at;
        Ok(())
    }
    pub(super) fn find_use(&self, id: &StableId) -> Result<&UseRow, CellExecutionError> {
        self.uses
            .iter()
            .find(|row| row.value.use_id() == id)
            .ok_or(CellExecutionError::OperationConflict)
    }
    pub(super) fn parent_total(&self, identity: Digest32) -> i128 {
        self.totals
            .iter()
            .find(|(id, _)| *id == identity)
            .map_or(0, |(_, total)| *total)
    }
}
