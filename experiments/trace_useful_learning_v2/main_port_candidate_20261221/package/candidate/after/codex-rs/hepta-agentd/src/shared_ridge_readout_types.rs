//! Public bounded readout records. These are history, never grants or CNS adoption.
use crate::SharedRidgeCellErrorV1;
use codex_hepta_neuron::CellHeadOutputV1;
use codex_hepta_neuron::JournalAnchor;
use codex_hepta_neuron::WitnessStoreError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use std::fs::File;

/// Native host-owned handles. No path or authority is decoded from the journal.
pub struct RidgeReadoutFilesV1 {
    pub journal: File,
    pub witness: File,
    /// Native host budget, persisted exactly; valid range is 3..=4096 records.
    pub record_capacity: usize,
}

#[derive(Debug, thiserror::Error)]
pub enum RidgeReadoutErrorV1 {
    #[error("readout requires its native registered owner")]
    RegisteredOwnerRequired,
    #[error("ridge readout owner: {0}")]
    Owner(#[from] SharedRidgeCellErrorV1),
    #[error("ridge readout I/O: {0}")]
    Io(#[from] std::io::Error),
    #[error("ridge readout witness: {0}")]
    Witness(#[from] WitnessStoreError),
    #[error("ridge readout encoding: {0}")]
    Codec(#[from] crate::SharedRidgeRestoreErrorV1),
    #[error("ridge readout binding: {0}")]
    Binding(&'static str),
    #[error("ridge readout capacity")]
    Capacity,
    #[error("ridge readout file already owned")]
    Busy,
    #[error("ridge readout consumer closed")]
    Closed,
    #[error("ridge readout epoch/checkpoint conflict")]
    Conflict,
    #[error("ridge readout operation pending")]
    Pending,
    #[error("ridge readout commit retained but consumer unavailable: {source}")]
    CommittedUnavailable {
        receipt: Box<RidgeReadoutReceiptV1>,
        source: Box<SharedRidgeCellErrorV1>,
    },
}

/// Exact g2 readout binding, not a full CellDefinition or canonical CNS slot.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutBindingV1 {
    pub slot_id: StableId,
    pub cell_id: StableId,
    pub artifact_id: StableId,
    pub manifest_digest: Digest32,
    pub payload_digest: Digest32,
    pub head_digest: Digest32,
    pub exact_parent_digest: Digest32,
    /// Native Memory owner namespace; current grants still require actual reads.
    pub memory_owner_domain: Digest32,
    pub original_objective_digest: Digest32,
    pub running_g2_source_frontier: Digest32,
    pub feature_width: usize,
    pub action_width: usize,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RidgeReadoutRecordKindV1 {
    Bootstrap,
    EpochAdvance,
    Begin,
    Complete,
    Aborted,
    Registered,
    AdoptedG3,
    AdoptedG4,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutReceiptV1 {
    pub sequence: u64,
    pub checkpoint_digest: Digest32,
    pub epoch: u64,
    pub operation_id: Option<StableId>,
    pub kind: RidgeReadoutRecordKindV1,
}
/// An opaque compare-and-swap observation from this actual readout owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutVersionV1 {
    pub(crate) binding: Digest32,
    pub(crate) epoch: u64,
    pub(crate) anchor: JournalAnchor,
}
impl RidgeReadoutVersionV1 {
    pub fn epoch(&self) -> u64 {
        self.epoch
    }
    pub fn checkpoint_digest(&self) -> Digest32 {
        self.anchor.checkpoint_digest
    }
}
/// Ticket for one already durable pending call; it does not authorize effects.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct PendingRidgeReadoutV1 {
    pub(crate) version: RidgeReadoutVersionV1,
    pub(crate) operation_id: StableId,
    pub(crate) request_digest: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutResultV1 {
    pub output: CellHeadOutputV1,
    pub receipt: RidgeReadoutReceiptV1,
}
/// Readable after source withdrawal. Outputs require the live readback interface.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RidgeReadoutHistoryV1 {
    pub binding: RidgeReadoutBindingV1,
    pub epoch: u64,
    pub records: Vec<RidgeReadoutReceiptV1>,
}
