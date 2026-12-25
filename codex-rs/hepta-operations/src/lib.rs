//! Canonical operation identity plus bounded reference and standalone durable semantics.
//!
//! `OperationIntentV1` is the canonical cross-owner semantic identity. The
//! in-memory reference models `OperationLedger` and `Outbox` provide deterministic
//! oracles and do not provide durable storage.
//!
//! `StandaloneSqliteOperationStore` is the standalone durable qualification owner. It is
//! used for fault-matrix, recovery and migration qualification where one isolated
//! SQLite database owns both the source ledger and source outbox. It is not the
//! Agentd product owner and must never dual-write one logical operation with the
//! CognitiveStore-backed production path.
//!
//! The Agentd product owner is CognitiveStore through
//! `codex_hepta_memory::ProductionDurableWriter`; that owner atomically binds canonical
//! `OperationIntentV1`, local event/outbox state, final-use dispatch claims and
//! destination terminal observations. `DestinationDedupeStore` remains a reusable
//! destination-owner helper for stores whose domain mutation and dedupe proof can
//! share one transaction.

#![forbid(unsafe_code)]

mod cell_split_receipt_gate;
mod destination_dedupe;
mod dispatcher;
mod durable_model;
mod durable_store;
mod error;
mod exact_claim;
mod ledger;
mod model;
mod native_cell_binding;
mod outbox;
mod schema_manifest;
mod split_receipt_gate;
mod sqlite;

pub use destination_dedupe::DestinationApplyStart;
pub use destination_dedupe::DestinationApplyTransaction;
pub use destination_dedupe::DestinationDedupeStore;
pub use durable_model::DestinationApplyDisposition;
pub use durable_model::DestinationApplyReceipt;
pub use durable_model::DestinationOperationIdentity;
pub use durable_model::DurableOperationError;
pub use error::OperationError;
pub use ledger::MAX_MODEL_OPERATION_RECORDS;
pub use ledger::OperationLedger;
pub use model::OPERATION_INTENT_V1_SCHEMA_VERSION;
pub use model::OperationIntentV1;
pub use model::OperationKey;
pub use model::OperationRecord;
pub use model::OperationState;
pub use model::ReconciliationOutcome;
pub use model::ReferenceAuthorityWitness;
pub use native_cell_binding::NativeCellBindingError;
pub use native_cell_binding::check_native_cell_receipt_v1;
pub use outbox::MAX_MODEL_OUTBOX_ATTEMPTS;
pub use outbox::MAX_MODEL_OUTBOX_RECORDS;
pub use outbox::Outbox;
pub use outbox::OutboxIntent;
pub use outbox::OutboxState;
pub use split_receipt_gate::SplitReceiptErrorV1;
pub use split_receipt_gate::SplitReceiptGateV1;
pub use split_receipt_gate::SplitStageReceiptV1;
pub use split_receipt_gate::SplitStageV1;

/// Deterministic cell-split sequencing reference model retained from the source.
///
/// Its receipt flag is a caller assertion, not independent authentication or
/// execution authority. Product entry must use its actual owner and verifier;
/// this reference model neither dispatches effects nor grants activation.
pub mod reference_cell_split {
    pub use crate::cell_split_receipt_gate::CellSplitReceiptGate;
    pub use crate::cell_split_receipt_gate::SplitGateError;
    pub use crate::cell_split_receipt_gate::SplitStep;
    pub use crate::cell_split_receipt_gate::VerifiedSplitReceipt;
}

/// Isolated SQLite source-owner machinery for migration, crash and adversarial
/// qualification. This namespace is deliberately separate from the canonical
/// production API; product callers must use [`OperationIntentV1`] and the
/// CognitiveStore-backed `ProductionDurableWriter`.
pub mod standalone_sqlite_qualification {
    pub use crate::dispatcher::StandaloneSqliteDispatcher;
    pub use crate::durable_model::DispatchClaim;
    pub use crate::durable_model::DispatchEffect;
    pub use crate::durable_model::DurableOperationRecord;
    pub use crate::durable_model::DurableOperationState;
    pub use crate::durable_model::DurableOutboxState;
    pub use crate::durable_model::MAX_DURABLE_CLAIM_BATCH;
    pub use crate::durable_model::MAX_DURABLE_LEASE_MS;
    pub use crate::durable_model::MAX_DURABLE_OUTBOX_ATTEMPTS;
    pub use crate::durable_model::MAX_DURABLE_PENDING_OPERATIONS;
    pub use crate::durable_model::OperationArchiveSegment;
    pub use crate::durable_model::OperationBacklogMetrics;
    pub use crate::durable_model::OutboxStatusV1;
    pub use crate::durable_model::PrepareDisposition;
    pub use crate::durable_model::PreparedIntent;
    pub use crate::durable_model::ReconciliationReceiptV1;
    pub use crate::durable_model::StandaloneSqliteOperationIntentV1;
    pub use crate::durable_store::StandaloneAuthorizedDispatch;
    pub use crate::durable_store::StandaloneSqliteOperationStore;
    pub use crate::native_cell_binding::NativeCellBindingError;
    pub use crate::native_cell_binding::bind_native_cell_to_durable_outbox_v1;
    pub use crate::native_cell_binding::check_native_cell_outbox_claim_v1;
    pub use crate::native_cell_binding::check_native_cell_receipt_v1;
}

pub(crate) use durable_model::DispatchClaim;
pub(crate) use durable_model::DispatchEffect;
pub(crate) use durable_model::DurableOperationRecord;
pub(crate) use durable_model::DurableOperationState;
pub(crate) use durable_model::DurableOutboxState;
pub(crate) use durable_model::MAX_DURABLE_CLAIM_BATCH;
pub(crate) use durable_model::MAX_DURABLE_LEASE_MS;
pub(crate) use durable_model::MAX_DURABLE_OUTBOX_ATTEMPTS;
pub(crate) use durable_model::MAX_DURABLE_PENDING_OPERATIONS;
pub(crate) use durable_model::OperationArchiveSegment;
pub(crate) use durable_model::OperationBacklogMetrics;
pub(crate) use durable_model::OutboxStatusV1;
pub(crate) use durable_model::PrepareDisposition;
pub(crate) use durable_model::PreparedIntent;
pub(crate) use durable_model::ReconciliationReceiptV1;
pub(crate) use durable_model::StandaloneSqliteOperationIntentV1;
pub(crate) use durable_store::StandaloneSqliteOperationStore;

#[cfg(test)]
mod exact_claim_tests;
#[cfg(test)]
mod fault_tests;
