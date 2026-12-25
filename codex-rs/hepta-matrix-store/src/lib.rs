//! Durable, per-agent Matrix ingress and egress state.
//!
//! This crate deliberately contains no Matrix SDK, App Server, supervisor, or
//! execution authority. It only owns a bounded, restart-safe local queue and
//! the typed identities needed to drive it.

#![forbid(unsafe_code)]

mod claim;
mod dispatch;
mod model;
mod quarantine;
mod rand;
mod store;
mod turn_recovery;

pub use claim::MatrixAttemptFailureClass;
pub use claim::MatrixDispatchAttemptEvent;
pub use claim::MatrixDispatchAttemptEventKind;
pub use claim::MatrixFencedOutboxClaim;
pub use claim::MatrixOutboxAuthorityWitness;
pub use codex_hepta_matrix_protocol::MatrixEventId;
pub use codex_hepta_matrix_protocol::MatrixRoomId;
pub use codex_hepta_matrix_protocol::MatrixTransactionId;
pub use codex_hepta_matrix_protocol::MatrixUserId;
pub use dispatch::MAX_UNRESOLVED_MATRIX_DISPATCHES;
pub use dispatch::MatrixDispatchAuthority;
pub use dispatch::MatrixDispatchAuthorityClaim;
pub use dispatch::MatrixDispatchRecord;
pub use dispatch::MatrixDispatchState;
pub use model::ChangeEvent;
pub use model::ChangeKind;
pub use model::ChangePage;
pub use model::InboxAdmissionDraft;
pub use model::InboxDispatchRecord;
pub use model::InboxDispatchState;
pub use model::InboxDisposition;
pub use model::InboxDraft;
pub use model::InboxQueuedDraft;
pub use model::InboxRecord;
pub use model::InboxState;
pub use model::MatrixControlPage;
pub use model::MatrixControlSnapshot;
pub use model::MatrixDurableConfig;
pub use model::MatrixQueueMetrics;
pub use model::MatrixSnapshot;
pub use model::MatrixSyncCheckpoint;
pub use model::MatrixSyncCommit;
pub use model::OutboxDisposition;
pub use model::OutboxDraft;
pub use model::OutboxKind;
pub use model::OutboxRecord;
pub use model::OutboxState;
pub use model::PendingApprovalDraft;
pub use model::PendingApprovalKind;
pub use model::PendingApprovalRecord;
pub use model::RoomBinding;
pub use model::RoomBindingDraft;
pub use model::RoomThreadBinding;
pub use model::RoomThreadBindingDraft;
pub use quarantine::MatrixRedactionQuarantine;
pub use store::MatrixDurableError;
pub use store::MatrixDurableStore;
pub use store::MatrixRecoveryDisposition;
pub use store::MatrixRecoveryFailure;
pub use store::MatrixRecoveryPurpose;
// Native channel.matrix owner-local observations, not an inter-module wire API.
#[doc(hidden)]
pub use store::MatrixSyncUnchangedRequestV1;
#[doc(hidden)]
pub use store::MatrixSyncUnchangedResultV1;

/// Original Source16d queue semantics with an independent five-migration history.
pub mod source16d_v1;
