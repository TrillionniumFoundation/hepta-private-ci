//! Production durable writer/outbox capability.
//!
//! This module is the boundary between an externally-authorized supervisor
//! grant and the Agent-local durable journal. The older
//! `local_lease_outbox` API remains available for qualification and replay
//! tests; this wrapper refuses to open without an independently verified
//! authority lease and a WAL/FULL SQLite store. It does not invent a provider
//! or target effect: an embedding must explicitly attach a
//! `ProductionOutboxTarget` to dispatch a queued row.

use std::fmt;
use std::future::Future;
use std::pin::Pin;
use std::sync::Arc;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseError;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_operations::OperationIntentV1;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;

use crate::CognitiveAccess;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::CognitiveWriteReceipt;
use crate::ForgetMemoryDraft;
use crate::KgFactSetDraft;
use crate::LocalAdmission;
use crate::LocalLease;
use crate::LocalLeaseHeadDisposition;
use crate::LocalLeaseOutbox;
use crate::LocalLeaseOutboxError;
use crate::LocalOutcomeReceipt;
use crate::LocalOutcomeState;
use crate::LocalReconcileOutcome;
use crate::LocalReplayFinalization;
use crate::MemoryDraft;
use crate::MemoryRevisionDraft;
use crate::QueuedReceipt;
use crate::SourceDraft;
use crate::StableMemoryId;
use crate::cognitive_intelligence_writer::CorrectionTarget;
use crate::local_lease_outbox::InheritedQueuedReceipt;
use crate::local_lease_outbox::dispatch_operation_digest;
#[cfg(test)]
use crate::local_lease_outbox::legacy_dispatch_operation_digest;
use crate::operation_claims;
use crate::operation_claims::DurableDispatchClaim;

#[path = "production_episodic.rs"]
mod episodic;

#[path = "objective_sender.rs"]
mod objective_sender;
pub use objective_sender::ObjectiveSenderError;
pub use objective_sender::ObjectiveSenderIdentity;
pub use objective_sender::ObjectiveSenderInputError;
pub use objective_sender::ObjectiveSenderObservation;
pub use objective_sender::ObjectiveSenderObservationKind;
pub use objective_sender::ObjectiveSenderOrigin;
pub use objective_sender::ObjectiveSenderRequest;
pub use objective_sender::ObjectiveSenderRetainedCursor;
pub use objective_sender::ObjectiveSenderRetainedPage;
pub use objective_sender::ObjectiveSenderRetainedPosition;
pub use objective_sender::ObjectiveSenderSnapshot;
pub use objective_sender::ObjectiveSenderTicket;
pub use objective_sender::OriginalDesktopThreadReference;
pub use objective_sender::OriginalNotesThreadReference;
pub use objective_sender::ProductionObjectiveSender;
pub(crate) use objective_sender::verify_sender_store;

#[path = "production_owner_publication.rs"]
mod owner_publication;

#[path = "production_checkpoint_observation.rs"]
mod checkpoint_observation;

#[path = "production_effect_entry.rs"]
mod effect_entry;
#[path = "production_target_entry.rs"]
mod target_entry;
pub use target_entry::ProductionTargetEntry;
#[path = "production_cognitive_entry.rs"]
mod cognitive_entry;

#[path = "production_streaming_effect_entry.rs"]
mod streaming_effect_entry;
pub use streaming_effect_entry::ProductionEffectCompletionFence;
pub use streaming_effect_entry::ProductionEffectEntry;
pub use streaming_effect_entry::ProductionEnteredEffect;
pub use streaming_effect_entry::ProductionEntryCurrentness;
pub use streaming_effect_entry::ProductionReadyEffectEntry;
#[path = "production_effect_observation.rs"]
mod effect_observation;
pub use effect_observation::ProductionEffectObservation;
#[path = "production_writer_lifecycle.rs"]
mod writer_lifecycle;
pub use writer_lifecycle::ProductionCurrentLeaseGuard;
#[path = "production_operation_resolver.rs"]
mod operation_resolver;
pub use operation_resolver::ProductionTerminalReceiptProtocol;
pub use operation_resolver::ProductionUnusedScope;
#[path = "production_scope_frontier.rs"]
mod scope_frontier;
pub use scope_frontier::ProductionScopeClaim;
pub use scope_frontier::ProductionScopeClaimState;
pub use scope_frontier::ProductionScopeFrontier;
pub use scope_frontier::ProductionScopeOperation;

#[path = "production_retained_operation.rs"]
mod retained_operation;
pub use retained_operation::ProductionRetainedOperation;

#[path = "production_reauthorization.rs"]
mod reauthorization;
pub(crate) use reauthorization::PreBoundaryRejected;

#[path = "production_hos2_owner.rs"]
mod hos2_owner;
pub use hos2_owner::Hos2RetirementObservation;
pub use hos2_owner::Hos2RetirementPermit;
pub use hos2_owner::ProductionRetainedHos2Terminal;

#[path = "production_retirement_ack.rs"]
mod retirement_ack;
pub use retirement_ack::ProductionRetirementAck;
pub(crate) use retirement_ack::RecordedRetirementAck;
pub(crate) use terminal_journal::committed_terminal_observation_for_binding;

#[path = "production_notes_owner.rs"]
mod notes_owner;

#[path = "production_notes_cancellation.rs"]
mod notes_cancellation;
#[path = "production_notes_read_fence.rs"]
mod notes_read_fence;
pub(crate) use notes_owner::NotesPreDispatchRejection;
pub use notes_owner::NotesRetirementPermit;

#[path = "production_calculator_owner.rs"]
mod calculator_owner;
pub(crate) use calculator_owner::CalculatorPreDispatchRejection;
pub use calculator_owner::CalculatorRetirementPermit;

#[path = "production_hos2_execution.rs"]
mod hos2_execution;
use hos2_execution::Hos2OwnerGate;
use hos2_execution::Hos2OwnerUse;

#[cfg(all(test, unix))]
#[path = "production_hos2_tests.rs"]
mod hos2_tests;

#[path = "memory_cell_invocation.rs"]
mod memory_cell_invocation;
#[path = "memory_cell_retained.rs"]
mod memory_cell_retained;
#[path = "memory_cell_source.rs"]
mod memory_cell_source;
#[path = "memory_cell_types.rs"]
mod memory_cell_types;
pub use memory_cell_invocation::MemoryCellAdmissionV1;
pub use memory_cell_invocation::MemoryCellUseReceiptV1;
pub use memory_cell_retained::decode_retained_memory_cell_source_claim_v1;
pub use memory_cell_types::MemoryCellDocumentV1;
pub use memory_cell_types::MemoryCellKeyV1;
pub use memory_cell_types::MemoryCellQueryV1;
pub use memory_cell_types::MemoryCellRoleV1;
pub use memory_cell_types::MemoryCellSourceBindingV1;
pub use memory_cell_types::MemoryCellSourceClaimV1;
pub use memory_cell_types::MemoryCellSourceError;
#[cfg(test)]
#[path = "memory_cell_delivery_tests.rs"]
mod memory_cell_delivery_tests;
#[cfg(test)]
#[path = "memory_cell_test_support.rs"]
mod memory_cell_test_support;
#[cfg(test)]
#[path = "memory_cell_tests.rs"]
mod memory_cell_tests;

#[path = "production_cognitive_readback.rs"]
mod cognitive_readback;
pub use cognitive_readback::ProductionCognitiveCommitAcknowledgementV1;
pub use cognitive_readback::ProductionCognitiveMutationQueryV1;
pub use cognitive_readback::ProductionCognitiveQueryFuture;
pub use cognitive_readback::ProductionCognitiveReadFuture;
pub use cognitive_readback::ProductionCognitiveReadbackError;

#[path = "production_cognitive_marker.rs"]
mod cognitive_marker;

#[path = "production_reconciliation_cursor.rs"]
mod reconciliation_cursor;
pub(crate) use reconciliation_cursor::ReconciliationCursor;
#[path = "production_terminal_journal.rs"]
mod terminal_journal;

use terminal_journal::TerminalObservation;

#[cfg(feature = "hia-native")]
#[path = "production_authority_validation.rs"]
mod authority_validation;

#[cfg(feature = "hia-native")]
#[path = "production_cognitive_receipt_validation.rs"]
mod cognitive_receipt_validation;

#[cfg(feature = "hia-native")]
#[path = "production_lease_head_native.rs"]
mod lease_head_native;

#[cfg(feature = "hia-native")]
#[path = "production_queued_receipt_binding.rs"]
mod queued_receipt_binding;

#[cfg(feature = "hia-native")]
#[path = "production_final_use_dispatch_binding.rs"]
mod final_use_dispatch_binding;

#[cfg(feature = "hia-native")]
#[path = "production_reconciliation_batch.rs"]
mod reconciliation_batch;

#[path = "production_writer_lock.rs"]
mod writer_lock;
use writer_lock::DurableWriterLock;

#[cfg(all(
    feature = "hia-native",
    feature = "sqlite-error-capture",
    target_os = "linux",
    target_arch = "x86_64",
    target_env = "gnu"
))]
#[path = "production_sqlite_owner_worker.rs"]
mod sqlite_owner_worker;

/// Schema version of the externally-authorized H4 writer boundary.
pub const PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION: u32 = 1;
/// Stable provenance namespace for production writer receipts.
pub const PRODUCTION_DURABLE_WRITER_NAMESPACE: &str = "production_durable_writer";
pub const PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION: u32 = 1;
pub const PRODUCTION_COGNITIVE_MUTATION_NAMESPACE: &str = "production_cognitive_mutation";
const PRODUCTION_COGNITIVE_MUTATION_TOPIC: &str = "cognitive.store.semantic-mutation.v1";
/// The store opened by `CognitiveStore` must use this journal mode.
pub const PRODUCTION_DURABLE_WRITER_JOURNAL_MODE: &str = "wal";
/// SQLite `PRAGMA synchronous` value for FULL.
pub const PRODUCTION_DURABLE_WRITER_SYNCHRONOUS_FULL: i64 = 2;
/// Default owner-local lease held while one queued operation is being moved
/// from retryable/pre-dispatch state into the irreversible Indeterminate fence.
pub const PRODUCTION_DISPATCH_CLAIM_LEASE_MS: u64 = 30_000;

/// Errors returned by the production writer and dispatcher boundary.
#[derive(Debug, thiserror::Error)]
pub enum ProductionWriterError {
    #[error(transparent)]
    Local(#[from] LocalLeaseOutboxError),
    #[error("production authority rejected: {0}")]
    AuthorityRejected(String),
    #[error("production authority lease expired at {deadline}")]
    AuthorityExpired { deadline: u64 },
    #[error("production authority lease does not match Agent {0}")]
    AuthorityAgentMismatch(AgentId),
    #[error("production writer input is invalid: {0}")]
    Invalid(String),
    #[error("production writer durability precondition failed: {0}")]
    Durability(String),
    #[error("production writer receipt is stale or belongs to another authority")]
    StaleReceipt,
    #[error("production writer already has an active owner for this Cognitive database")]
    WriterBusy,
    #[error("final-use authority rejected dispatch: {0}")]
    FinalUse(#[from] FinalUseError),
    #[error("consumer rejected dispatch before effect entry: {0}")]
    ConsumerEntryRejected(String),
    #[error("the owner generation is fenced after uncertain checkpoint publication")]
    CheckpointFenced,
    #[error("production semantic mutation requires a retained live authority verifier")]
    LiveVerifierRequired,
}

/// Opaque authority token supplied by an external grant verifier.
///
/// There is deliberately no seed/random/default constructor. The only public
/// constructor is named `from_verified_bytes`; callers are expected to obtain
/// the bytes from a supervisor/grant verifier. The token is never rendered or
/// serialized; only a one-way digest is used as the local SQLite fencing token.
#[derive(Clone, Eq, PartialEq)]
pub struct ProductionAuthorityToken(Arc<[u8]>);

impl ProductionAuthorityToken {
    pub fn from_verified_bytes(bytes: impl Into<Vec<u8>>) -> Result<Self, ProductionWriterError> {
        let bytes = bytes.into();
        if bytes.is_empty() || bytes.len() > 4096 || bytes.contains(&0) {
            return Err(ProductionWriterError::Invalid(
                "authority token must contain 1..=4096 non-NUL bytes".to_string(),
            ));
        }
        Ok(Self(Arc::from(bytes)))
    }

    fn fencing_digest(&self) -> Sha256Digest {
        let mut hasher = Sha256::new();
        hasher.update(b"hepta:production-authority-token:v1\0");
        hasher.update(self.0.as_ref());
        Sha256Digest::for_bytes(&hasher.finalize())
    }

    /// Bind the local fence to both the opaque verifier token and the exact
    /// signed grant it authorizes. Persisting only a token digest would let a
    /// lease be reopened under a different grant that reused the same
    /// token/epochs. The grant-bound digest makes that cross-grant reopen fail
    /// closed without adding a mutable column to the append-only lease journal.
    fn fencing_digest_for_grant(&self, grant_digest: &Sha256Digest) -> Sha256Digest {
        let mut hasher = Sha256::new();
        hasher.update(b"hepta:production-authority-token-grant:v2\0");
        hasher.update(grant_digest.as_str().as_bytes());
        hasher.update(self.0.as_ref());
        Sha256Digest::for_bytes(&hasher.finalize())
    }
}

impl fmt::Debug for ProductionAuthorityToken {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionAuthorityToken")
            .field("digest", &self.fencing_digest())
            .finish()
    }
}

/// Minimum externally supplied authority material needed by H4.
///
/// `grant_digest` identifies the signed supervisor/OPE grant. The opaque token
/// is supplied by that verifier and is not derived from a local seed. Epochs
/// and expiry are persisted in the lease chain and checked on each mutation.
#[derive(Clone, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionAuthorityLease {
    pub agent_id: AgentId,
    pub grant_digest: Sha256Digest,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub lease_expires_at_unix_seconds: u64,
    #[serde(skip)]
    token: Option<ProductionAuthorityToken>,
}

impl fmt::Debug for ProductionAuthorityLease {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionAuthorityLease")
            .field("agent_id", &self.agent_id)
            .field("grant_digest", &self.grant_digest)
            .field("authority_epoch", &self.authority_epoch)
            .field("owner_epoch", &self.owner_epoch)
            .field(
                "lease_expires_at_unix_seconds",
                &self.lease_expires_at_unix_seconds,
            )
            .field(
                "token",
                &self
                    .token
                    .as_ref()
                    .map(ProductionAuthorityToken::fencing_digest),
            )
            .finish()
    }
}

impl ProductionAuthorityLease {
    /// Construct lease material after an external verifier has checked the
    /// signed grant and supplied its opaque token. This performs shape checks
    /// only; `ProductionDurableWriter::open` still requires a verifier.
    pub fn from_verified_parts(
        agent_id: AgentId,
        grant_digest: Sha256Digest,
        authority_epoch: u64,
        owner_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        token: ProductionAuthorityToken,
    ) -> Result<Self, ProductionWriterError> {
        if authority_epoch == 0 || owner_epoch == 0 {
            return Err(ProductionWriterError::Invalid(
                "authority and owner epochs must be non-zero".to_string(),
            ));
        }
        if lease_expires_at_unix_seconds == 0 {
            return Err(ProductionWriterError::Invalid(
                "authority lease expiry must be non-zero".to_string(),
            ));
        }
        Ok(Self {
            agent_id,
            grant_digest,
            authority_epoch,
            owner_epoch,
            lease_expires_at_unix_seconds,
            token: Some(token),
        })
    }

    pub fn fencing_token_digest(&self) -> Result<Sha256Digest, ProductionWriterError> {
        self.token
            .as_ref()
            .map(|token| token.fencing_digest_for_grant(&self.grant_digest))
            .ok_or_else(|| {
                ProductionWriterError::AuthorityRejected(
                    "deserialized authority lease has no opaque token".to_string(),
                )
            })
    }

    pub fn is_expired_at(&self, now_unix_seconds: u64) -> bool {
        now_unix_seconds >= self.lease_expires_at_unix_seconds
    }

    #[cfg(feature = "hia-native")]
    pub(crate) fn validate_for_agent(
        &self,
        agent_id: &AgentId,
    ) -> Result<(), ProductionWriterError> {
        authority_validation::validate(self, agent_id)
    }

    #[cfg(not(feature = "hia-native"))]
    pub(crate) fn validate_for_agent(
        &self,
        agent_id: &AgentId,
    ) -> Result<(), ProductionWriterError> {
        if &self.agent_id != agent_id {
            return Err(ProductionWriterError::AuthorityAgentMismatch(
                agent_id.clone(),
            ));
        }
        let now = now_unix_seconds()?;
        if self.is_expired_at(now) {
            return Err(ProductionWriterError::AuthorityExpired {
                deadline: self.lease_expires_at_unix_seconds,
            });
        }
        let _ = self.fencing_token_digest()?;
        Ok(())
    }
}

/// External verifier hook. Implementations should verify the signed grant,
/// scope, epoch, and opaque token before returning `Ok(())`.
///
/// The writer never treats a boolean field on the lease as authority and has
/// no built-in/self-signing implementation of this trait.
pub trait ProductionAuthorityVerifier: Send + Sync {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String>;

    /// Authenticate a sender's process generation separately from the local
    /// lease CAS generation. Existing verifiers retain the original equal-
    /// generation profile. A verifier admitting different values must bind
    /// both and the lease id to its independently verified live registration;
    /// possession of a writer handle alone does not authorize a new process.
    fn verify_sender_process_binding(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
        _local_lease_id: &str,
        local_generation: u64,
        spawn_generation: u64,
    ) -> Result<(), String> {
        self.verify(authority, expected_agent)?;
        if spawn_generation == 0 || spawn_generation != local_generation {
            return Err("sender process generation is not authorized by this verifier".into());
        }
        Ok(())
    }
}

impl<F> ProductionAuthorityVerifier for F
where
    F: Fn(&ProductionAuthorityLease, &AgentId) -> Result<(), String> + Send + Sync,
{
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        self(authority, expected_agent)
    }
}

#[derive(Debug, thiserror::Error)]
pub enum ProductionCognitiveMutationError {
    #[error(transparent)]
    Authority(#[from] ProductionWriterError),
    #[error(transparent)]
    Store(#[from] CognitiveStoreError),
    /// The episodic owner could not confirm begin/commit/rollback settlement.
    /// Callers must retain an unresolved fence until original owner recovery.
    #[error("cognitive transaction {operation} did not confirm settlement: {source}")]
    TransactionSettlementUnknown {
        operation: &'static str,
        #[source]
        source: CognitiveStoreError,
    },
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ProductionCognitiveMutationReceiptV1 {
    pub schema_version: u32,
    pub namespace: String,
    pub mutation_kind: String,
    pub operation_digest: Sha256Digest,
    pub input_payload_sha256: Sha256Digest,
    pub source_content_sha256: Sha256Digest,
    pub source_observed_at_unix_seconds: i64,
    pub expected_predecessor_revision: Option<u64>,
    pub owner_agent_id: AgentId,
    pub authority_grant_digest: Sha256Digest,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub lease_id: String,
    pub generation: u64,
    pub provenance_event_id: String,
    pub provenance_outbox_id: String,
    pub provenance_commit_event_id: String,
    pub write_digest: Sha256Digest,
    pub write: CognitiveWriteReceipt,
    pub receipt_sha256: Sha256Digest,
    pub external_effect: bool,
}

impl ProductionCognitiveMutationReceiptV1 {
    #[must_use]
    pub fn compute_receipt_sha256(&self) -> Sha256Digest {
        production_cognitive_receipt_digest(self)
    }

    #[cfg(feature = "hia-native")]
    pub fn validate(&self) -> Result<(), ProductionWriterError> {
        cognitive_receipt_validation::validate(self)
    }

    #[cfg(not(feature = "hia-native"))]
    pub fn validate(&self) -> Result<(), ProductionWriterError> {
        if self.schema_version != PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION
            || self.namespace != PRODUCTION_COGNITIVE_MUTATION_NAMESPACE
            || self.external_effect
            || self.write_digest != production_cognitive_write_digest(&self.write)?
            || self.receipt_sha256 != self.compute_receipt_sha256()
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        Ok(())
    }
}

pub type ProductionCognitiveMutationFuture<'a> = Pin<
    Box<
        dyn Future<
                Output = Result<
                    ProductionCognitiveMutationReceiptV1,
                    ProductionCognitiveMutationError,
                >,
            > + Send
            + 'a,
    >,
>;

mod production_cognitive_mutation_sealed {
    pub trait Sealed {}
}

/// Opaque production mutation capability. Consumers can request canonical
/// semantic mutations, but cannot open the durable owner, mint authority, or
/// manufacture a current-cut witness through this interface. The trait is
/// sealed: only this durable-owner crate can mint an implementation.
#[allow(private_bounds)]
pub trait ProductionCognitiveMutation:
    production_cognitive_mutation_sealed::Sealed + Send + Sync
{
    fn owner_agent_id(&self) -> &AgentId;

    /// Prepare historical query coordinates before committing a remember.
    /// This grants no permission and does not append any durable record.
    fn prepare_remember_query<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveQueryFuture<'a>;

    /// Commit only if the exact prepared owner/generation/input still matches.
    /// An existing committed occurrence retains the original duplicate-write rejection.
    fn remember_prepared<'a>(
        &'a self,
        query: &'a ProductionCognitiveMutationQueryV1,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a>;

    /// Read a historical commit through the current owner of the same lease.
    /// None is only this observation cut, never a retry or source-use capability.
    fn read_remember_commit<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        query: &'a ProductionCognitiveMutationQueryV1,
    ) -> ProductionCognitiveReadFuture<'a>;

    fn remember_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a>;

    fn correct_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        memory_id: &'a StableMemoryId,
        expected_revision: u64,
        source: &'a SourceDraft,
        draft: &'a MemoryRevisionDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a>;

    fn forget_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        memory_id: &'a StableMemoryId,
        expected_revision: u64,
        source: &'a SourceDraft,
        draft: &'a ForgetMemoryDraft,
    ) -> ProductionCognitiveMutationFuture<'a>;
}

/// Durable writer bound to one externally-authorized lease.
#[derive(Clone)]
pub struct ProductionDurableWriter {
    store: CognitiveStore,
    authority: ProductionAuthorityLease,
    lease: LocalLeaseOutbox,
    lease_id: Arc<str>,
    live_verifier: Option<Arc<dyn ProductionAuthorityVerifier>>,
    lifecycle: Arc<writer_lifecycle::WriterLifecycle>,
    // One admission slot, shared by every capability/clone of this writer.
    episodic_imports: Arc<tokio::sync::Semaphore>,
    // Retain the OS-level lock for the lifetime of the writer.  SQLite's
    // transaction lock serializes individual mutations, but it does not
    // establish the H4 single-writer boundary: two processes could otherwise
    // open different leases over the same database and interleave
    // independent recovery decisions.  The lock is local qualification
    // plumbing only; it grants no authority and is released automatically on
    // process exit/drop.
    _writer_lock: Arc<DurableWriterLock>,
}

impl fmt::Debug for ProductionDurableWriter {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionDurableWriter")
            .field("lease_id", &self.lease_id)
            .field("authority", &self.authority)
            .field("lease", &self.lease)
            .finish()
    }
}

impl ProductionDurableWriter {
    /// Close the original shared pool before releasing its writer/store fences.
    /// Shared writer clones must first be released. This refuses to close a
    /// pool still owned by another writer clone; Drop alone is no close barrier.
    pub async fn close(self) -> Result<(), ProductionWriterError> {
        if Arc::strong_count(&self._writer_lock) != 1 {
            return Err(ProductionWriterError::Invalid(
                "cannot close a shared original writer".to_string(),
            ));
        }
        self.store.clone().close().await;
        Ok(())
    }

    /// Open a writer only after external authority verification and a WAL/FULL
    /// durability check. Acquisition/reopen is CAS-protected by the
    /// append-only lease chain.
    #[cfg(feature = "hia-native")]
    pub async fn open<V>(
        store: CognitiveStore,
        authority: ProductionAuthorityLease,
        verifier: &V,
        lease_id: impl Into<String>,
        generation: u64,
    ) -> Result<Self, ProductionWriterError>
    where
        V: ProductionAuthorityVerifier + ?Sized,
    {
        lease_head_native::open(store, authority, verifier, lease_id, generation).await
    }

    #[cfg(not(feature = "hia-native"))]
    pub async fn open<V>(
        store: CognitiveStore,
        authority: ProductionAuthorityLease,
        verifier: &V,
        lease_id: impl Into<String>,
        generation: u64,
    ) -> Result<Self, ProductionWriterError>
    where
        V: ProductionAuthorityVerifier + ?Sized,
    {
        let lease_id = lease_id.into();
        validate_text(&lease_id, "production lease id", /*max_bytes*/ 512)?;
        verifier
            .verify(&authority, store.owner_agent_id())
            .map_err(ProductionWriterError::AuthorityRejected)?;
        authority.validate_for_agent(store.owner_agent_id())?;
        verify_durable_store(&store).await?;
        let fencing_token = authority.fencing_token_digest()?.as_str().to_string();
        let binding = (
            authority.authority_epoch,
            authority.owner_epoch,
            authority.lease_expires_at_unix_seconds,
        );

        // Preserve the more specific stale-grant error for an active lease,
        // then acquire the lifetime writer lock before making any mutating
        // lease decision.  The second inspection closes the small race
        // between the preflight read and lock acquisition.
        let inspection = store.inspect_local_lease_head(&lease_id).await?;
        if let (LocalLeaseHeadDisposition::Active, Some(head)) =
            (inspection.disposition, inspection.head.as_ref())
            && (head.generation != generation
                || head.fencing_token != authority.fencing_token_digest()?.as_str()
                || head.authority_epoch != Some(binding.0)
                || head.owner_epoch != Some(binding.1)
                || head.lease_expires_at_unix_seconds != Some(binding.2))
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        let writer_lock = DurableWriterLock::acquire(&store, &lease_id)?;
        let inspection = store.inspect_local_lease_head(&lease_id).await?;
        let lease = match (inspection.disposition, inspection.head) {
            (LocalLeaseHeadDisposition::Missing, None) => store
                .acquire_host_bound_lease(
                    &lease_id,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle(),
            (LocalLeaseHeadDisposition::Active, Some(head)) => {
                if head.generation != generation
                    || head.fencing_token != authority.fencing_token_digest()?.as_str()
                    || head.authority_epoch != Some(binding.0)
                    || head.owner_epoch != Some(binding.1)
                    || head.lease_expires_at_unix_seconds != Some(binding.2)
                {
                    return Err(ProductionWriterError::StaleReceipt);
                }
                store
                    .reopen_host_bound_lease(head, binding.0, binding.1, binding.2)
                    .await?
            }
            (LocalLeaseHeadDisposition::ExpiredActive, Some(head)) => {
                // The new authority has already been independently verified
                // and is live. Close the exact expired predecessor first,
                // preserving its unresolved occurrences, then acquire the
                // successor generation through the append-only head CAS.
                // No outbox row is dispatched during takeover.
                let previous_authority_epoch = head
                    .authority_epoch
                    .ok_or(ProductionWriterError::StaleReceipt)?;
                let previous_owner_epoch = head
                    .owner_epoch
                    .ok_or(ProductionWriterError::StaleReceipt)?;
                let previous_expiry = head
                    .lease_expires_at_unix_seconds
                    .ok_or(ProductionWriterError::StaleReceipt)?;
                let expired = store
                    .reopen_host_bound_lease(
                        head,
                        previous_authority_epoch,
                        previous_owner_epoch,
                        previous_expiry,
                    )
                    .await?
                    .expire_lease()
                    .await?;
                store
                    .acquire_host_bound_lease_after_head(
                        &lease_id,
                        expired,
                        binding.0,
                        binding.1,
                        generation,
                        fencing_token,
                        binding.2,
                    )
                    .await?
                    .into_handle()
            }
            (
                LocalLeaseHeadDisposition::Released | LocalLeaseHeadDisposition::RolledBack,
                Some(head),
            ) => store
                .acquire_host_bound_lease_after_head(
                    &lease_id,
                    head,
                    binding.0,
                    binding.1,
                    generation,
                    fencing_token,
                    binding.2,
                )
                .await?
                .into_handle(),
            (LocalLeaseHeadDisposition::Missing, Some(_)) => {
                return Err(ProductionWriterError::StaleReceipt);
            }
            (_, None) => return Err(ProductionWriterError::StaleReceipt),
        };
        Ok(Self {
            store,
            authority,
            lease,
            lease_id: Arc::from(lease_id),
            live_verifier: None,
            episodic_imports: Arc::new(tokio::sync::Semaphore::new(/*permits*/ 1)),
            lifecycle: Arc::new(writer_lifecycle::WriterLifecycle::default()),
            _writer_lock: writer_lock,
        })
    }

    /// Open a writer with a verifier retained for every final-use authority
    /// check. Production semantic mutation must use this constructor.
    pub async fn open_with_live_verifier(
        store: CognitiveStore,
        authority: ProductionAuthorityLease,
        verifier: Arc<dyn ProductionAuthorityVerifier>,
        lease_id: impl Into<String>,
        generation: u64,
    ) -> Result<Self, ProductionWriterError> {
        let retained_verifier = Arc::clone(&verifier);
        let mut writer =
            Self::open(store, authority, verifier.as_ref(), lease_id, generation).await?;
        writer.live_verifier = Some(retained_verifier);
        writer.verify_authority().await?;
        Ok(writer)
    }

    /// Revalidate the external authority immediately before a semantic owner
    /// mutation. Legacy qualification writers fail closed at this boundary.
    pub async fn verify_current_authority(&self) -> Result<(), ProductionWriterError> {
        self.store
            .commit_gate
            .require_open()
            .map_err(|_| ProductionWriterError::CheckpointFenced)?;
        if self.live_verifier.is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired);
        }
        self.verify_authority().await?;
        // A coordinated checkout may have discovered uncertain Dirty publication.
        // Do not return a mutation capability after it fenced this same owner.
        self.store
            .commit_gate
            .require_open()
            .map_err(|_| ProductionWriterError::CheckpointFenced)
    }

    /// All clones of the bound owner share this permanent commit fence.
    /// Independent readback can reconcile a cut but cannot rearm this generation.
    pub fn checkpoint_fenced(&self) -> bool {
        self.store.commit_gate.is_fenced()
    }

    /// Mint the only production cognitive mutation capability. A legacy writer
    /// opened without a retained live verifier cannot obtain this capability.
    pub fn cognitive_mutation_capability(
        self: &Arc<Self>,
    ) -> Result<ProductionCognitiveMutationCapability, ProductionWriterError> {
        if self.live_verifier.is_none() {
            return Err(ProductionWriterError::LiveVerifierRequired);
        }
        Ok(ProductionCognitiveMutationCapability {
            writer: Arc::clone(self),
        })
    }

    pub fn authority(&self) -> &ProductionAuthorityLease {
        &self.authority
    }

    pub fn lease_id(&self) -> &str {
        &self.lease_id
    }

    pub fn generation(&self) -> u64 {
        self.lease.generation()
    }

    /// Read-only owner identity exposed to host composition without leaking the
    /// raw mutable CognitiveStore capability across crate boundaries.
    pub fn owner_agent_id(&self) -> &AgentId {
        self.store.owner_agent_id()
    }

    /// Read-only database path for qualification/evidence tooling. This does
    /// not expose the mutable owner handle.
    pub fn database_path(&self) -> &std::path::Path {
        self.store.path()
    }

    /// Capture a read-only exact-cut witness for qualification/evidence. The
    /// returned digest is not write authority and still requires independent
    /// host authentication before a later writable recovery.
    pub async fn recovery_anchor(
        &self,
    ) -> Result<crate::CognitiveRecoveryAnchor, crate::CognitiveStoreError> {
        self.store.recovery_anchor().await
    }

    pub(crate) fn store(&self) -> &CognitiveStore {
        &self.store
    }

    pub async fn admit(
        &self,
        occurrence_key: impl Into<String>,
        topic: impl Into<String>,
        payload_json: impl Into<String>,
    ) -> Result<ProductionQueuedReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        let occurrence_key = occurrence_key.into();
        let topic = topic.into();
        let payload_json = payload_json.into();
        let admission = self
            .lease
            .admit(&occurrence_key, &topic, &payload_json)
            .await?;
        let (receipt, replayed) = match admission {
            LocalAdmission::Queued(receipt) => (receipt, false),
            LocalAdmission::Replay(receipt) => (receipt, true),
        };
        ProductionQueuedReceipt::from_local(
            &self.authority,
            &topic,
            &payload_json,
            receipt,
            replayed,
        )
    }

    /// Prepare a complete kernel operation and publish its outbox identity in
    /// the same durable SQLite transaction.
    pub async fn prepare_operation(
        &self,
        operation: OperationIntentV1,
        topic: impl Into<String>,
        payload_json: impl Into<String>,
    ) -> Result<ProductionQueuedReceipt, ProductionWriterError> {
        self.prepare_operation_checked(operation, topic, payload_json, || Ok(()))
            .await
    }

    /// Admit through the same owner task while retaining its lifecycle permit.
    /// The supplied callback must revalidate the original live host before admission.
    pub async fn prepare_operation_checked<F>(
        &self,
        operation: OperationIntentV1,
        topic: impl Into<String>,
        payload_json: impl Into<String>,
        current: F,
    ) -> Result<ProductionQueuedReceipt, ProductionWriterError>
    where
        F: FnOnce() -> Result<(), ProductionWriterError> + Send + 'static,
    {
        let writer = self.clone();
        let topic = topic.into();
        let payload_json = payload_json.into();
        // SQL may finish after a caller drops its future. The original owner
        // task must retain this lease until the durable operation/outbox join
        // is known, including while a preparation-recovery fence is waiting.
        tokio::spawn(async move {
            let _lease = writer.acquire_owner_lease().await?;
            current()?;
            let admission = writer
                .lease
                .admit_operation(operation, &topic, &payload_json)
                .await?;
            let (receipt, replayed) = match admission {
                LocalAdmission::Queued(receipt) => (receipt, false),
                LocalAdmission::Replay(receipt) => (receipt, true),
            };
            ProductionQueuedReceipt::from_local(
                &writer.authority,
                &topic,
                &payload_json,
                receipt,
                replayed,
            )
        })
        .await
        .map_err(|error| {
            ProductionWriterError::Durability(format!("original operation admission task: {error}"))
        })?
    }

    /// Derive the only FinalUseBinding accepted for this durable operation
    /// and destination. Grant signers should sign this value verbatim.
    pub async fn final_use_binding(
        &self,
        receipt: &ProductionQueuedReceipt,
        destination_id: &str,
    ) -> Result<FinalUseBinding, ProductionWriterError> {
        self.verify_authority().await?;
        self.validate_queued_receipt(receipt)?;
        let operation = self
            .lease
            .verify_operation_dispatch_binding(&receipt.occurrence_key, destination_id)
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let request = ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id.clone(),
            occurrence_key: receipt.occurrence_key.clone(),
            topic: receipt.topic.clone(),
            payload_json: receipt.payload_json.clone(),
            payload_sha256: receipt.payload_sha256.clone(),
            idempotency_key: receipt.occurrence_key.clone(),
            operation_scope_sha256: operation.scope_sha256.clone(),
            operation_subject_id: operation.subject_id.clone(),
            operation_destination_id: operation.destination_id.clone(),
            operation_semantic_sha256: operation.operation_semantic_sha256.clone(),
            operation_policy_generation: operation.policy_generation,
            expected_predecessor_sha256: operation.expected_predecessor_sha256.clone(),
            operation_digest: operation_digest(&self.authority, receipt, &operation),
        };
        Ok(FinalUseBinding {
            subject_id: self.store.owner_agent_id().as_str().to_string(),
            destination_id: operation.destination_id,
            request_sha256: digest_bytes(&request.operation_digest)?,
            scope_sha256: digest_bytes(&operation.scope_sha256)?,
            payload_sha256: digest_bytes(&request.payload_sha256)?,
        })
    }

    /// Acquire the durable owner-local dispatch lease for one exact queued
    /// operation. This lease is retryable only before the one-shot
    /// Indeterminate/effect-entry fence is written.
    pub async fn claim_dispatch_lease(
        &self,
        receipt: &ProductionQueuedReceipt,
        lease_duration_ms: u64,
    ) -> Result<DurableDispatchClaim, ProductionWriterError> {
        self.verify_authority().await?;
        self.validate_queued_receipt(receipt)?;
        Ok(operation_claims::claim(
            &self.store,
            &receipt.occurrence_key,
            self.generation(),
            self.lease.fencing_token(),
            now_unix_ms()?,
            lease_duration_ms,
        )
        .await?)
    }

    /// Extend a live pre-dispatch claim. Renewal never makes an entered or
    /// indeterminate operation retryable.
    pub async fn renew_dispatch_claim(
        &self,
        claim: &DurableDispatchClaim,
        lease_duration_ms: u64,
    ) -> Result<DurableDispatchClaim, ProductionWriterError> {
        self.verify_authority().await?;
        if claim.owner_generation != self.generation()
            || claim.fencing_token != self.lease.fencing_token()
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        Ok(operation_claims::renew(&self.store, claim, now_unix_ms()?, lease_duration_ms).await?)
    }

    pub async fn recover(
        &self,
        occurrence_key: impl Into<String>,
    ) -> Result<ProductionRecoveryReceipt, ProductionWriterError> {
        self.recover_owned_lease(occurrence_key.into()).await
    }

    /// Recover one queued outbox row inherited from a terminal predecessor
    /// generation without creating another outbox identity.
    pub async fn recover_inherited_queued(
        &self,
        occurrence_key: impl Into<String>,
    ) -> Result<Option<ProductionQueuedReceipt>, ProductionWriterError> {
        self.verify_authority().await?;
        let occurrence_key = occurrence_key.into();
        self.lease
            .inherited_queued_receipt(&occurrence_key)
            .await?
            .map(|receipt| {
                ProductionQueuedReceipt::from_inherited(&self.authority, self.generation(), receipt)
            })
            .transpose()
    }

    pub async fn status(
        &self,
        occurrence_key: impl Into<String>,
    ) -> Result<LocalOutcomeState, ProductionWriterError> {
        self.verify_observation_authority().await?;
        let state = self.lease.status(occurrence_key).await?;
        self.verify_observation_live_authority()?;
        Ok(state)
    }

    /// Reconcile an indeterminate occurrence under the current durable fence.
    ///
    /// The local journal permits this across an expired-owner handoff only
    /// after the predecessor fence is durably terminal. This method never
    /// dispatches a queued row.
    pub async fn reconcile(
        &self,
        occurrence_key: impl Into<String>,
        outcome: LocalReconcileOutcome,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        Ok(self.lease.reconcile(occurrence_key, outcome).await?.into())
    }

    /// Discover and reconcile a bounded batch of operations whose latest
    /// durable source state is indeterminate. Discovery is destination-scoped
    /// and reconciliation calls only the target observer, never dispatch.
    pub async fn reconcile_target_batch<T>(
        &self,
        target: &T,
        limit: usize,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        self.reconcile_target_batch_with_cursor(
            target,
            limit,
            &reconciliation_cursor::ReconciliationCursor::default(),
        )
        .await
    }

    pub(crate) async fn reconcile_target_batch_with_cursor<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        self.reconcile_target_batch_with_cursor_and_notes_retirement(
            target, limit, cursor, /*notes_retirement_operation*/ None,
        )
        .await
    }

    pub(crate) async fn reconcile_target_batch_with_cursor_and_notes_retirement<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
        notes_retirement_operation: Option<&str>,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        #[cfg(feature = "hia-native")]
        {
            reconciliation_batch::run(self, target, limit, cursor, notes_retirement_operation).await
        }
        #[cfg(not(feature = "hia-native"))]
        {
            self.verify_observation_authority().await?;
            if !(1..=256).contains(&limit) {
                return Err(ProductionWriterError::Invalid(
                    "reconcile batch limit must be 1..=256".to_string(),
                ));
            }
            if target.destination_id() != crate::HOS2_DESTINATION_V1 {
                return self
                    .reconcile_target_batch_with_owner(
                        target,
                        limit,
                        cursor,
                        /*hos2_owner*/ None,
                        notes_retirement_operation,
                    )
                    .await;
            }
            // Every current caller enters through this cursor wrapper. Keep the
            // cross-process writer fence and serialize HOS2 observation against
            // live dispatch by this owner's clones.
            let Some(mut owner) = self._writer_lock.hos2_uses.observe()? else {
                return Ok(0);
            };
            let result = self
                .reconcile_target_batch_with_owner(
                    target,
                    limit,
                    cursor,
                    Some(&mut owner),
                    notes_retirement_operation,
                )
                .await;
            owner.complete();
            result
        }
    }

    #[cfg(any(not(feature = "hia-native"), test))]
    async fn reconcile_target_batch_with_owner<T>(
        &self,
        target: &T,
        limit: usize,
        cursor: &reconciliation_cursor::ReconciliationCursor,
        mut hos2_owner: Option<&mut Hos2OwnerUse<'_>>,
        notes_retirement_operation: Option<&str>,
    ) -> Result<usize, ProductionWriterError>
    where
        T: FinalUseProductionOutboxTarget + ?Sized,
    {
        let mut observed = std::collections::BTreeSet::new();
        let mut reconciled = 0;
        for _ in 0..limit {
            let Some(operation_id) = cursor.reserve_next(self, target.destination_id()).await?
            else {
                break;
            };
            // A short cycle cannot amplify the observer calls in one pass.
            if !observed.insert(operation_id.clone()) {
                break;
            }
            let request = self
                .observation_request(&operation_id, target.destination_id())
                .await?;
            if target.terminal_receipt_protocol()
                == ProductionTerminalReceiptProtocol::OriginalStreamingReceipt
            {
                reconciled += self
                    .reconcile_original_streaming_observation(target, &request)
                    .await?;
                continue;
            }
            if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                && operation_claims::has_rejection_proof(
                    &self.store,
                    &self.reauthorization_binding(&request),
                )
                .await?
            {
                continue;
            }
            match target.observe_terminal(&request).await {
                ProductionTerminalObservation::Hos2ProtocolConflict { evidence } => {
                    if let Some(owner) = hos2_owner.as_deref_mut() {
                        owner.contradiction_observed();
                    }
                    self.settle_hos2_protocol_conflict(request, &evidence)
                        .await?;
                    if let Some(owner) = hos2_owner.as_deref_mut() {
                        owner.contradiction_recorded();
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Applied { receipt } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.settle_hos2_terminal(
                            &request,
                            &receipt,
                            LocalReconcileOutcome::Committed,
                        )
                        .await?;
                    } else if crate::production_notes::is_notes_topic(&request.topic) {
                        self.settle_notes_terminal(
                            &request,
                            &receipt,
                            LocalReconcileOutcome::Committed,
                        )
                        .await?;
                    } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                        self.settle_calculator_terminal(
                            &request,
                            &receipt,
                            LocalReconcileOutcome::Committed,
                        )
                        .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::Committed { receipt: &receipt },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::NotApplied { reason } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.settle_hos2_terminal(
                            &request,
                            &reason,
                            LocalReconcileOutcome::Rejected,
                        )
                        .await?;
                    } else if crate::production_notes::is_notes_topic(&request.topic) {
                        self.settle_notes_terminal(
                            &request,
                            &reason,
                            LocalReconcileOutcome::Rejected,
                        )
                        .await?;
                    } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                        self.settle_calculator_terminal(
                            &request,
                            &reason,
                            LocalReconcileOutcome::Rejected,
                        )
                        .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::NotApplied { reason: &reason },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Quarantined { reason } => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                        self.reconcile(&operation_id, LocalReconcileOutcome::StillIndeterminate)
                            .await?;
                    } else {
                        self.reconcile_terminal_observation(
                            &request,
                            TerminalObservation::Quarantined { reason: &reason },
                        )
                        .await?;
                    }
                    reconciled += 1;
                }
                ProductionTerminalObservation::Indeterminate { .. } => {
                    self.reconcile(&operation_id, LocalReconcileOutcome::StillIndeterminate)
                        .await?;
                    reconciled += 1;
                }
                ProductionTerminalObservation::Unavailable { .. } => {}
            }
        }
        // A failed ACK retains the durable source terminal result for a later retry.
        // Explicit old-Notes recovery attempts only its selected receipt once;
        // ordinary targets keep the existing destination-latest selection.
        if let Some(operation_id) = notes_retirement_operation {
            let _ = self.retire_notes_receipt(target, operation_id).await;
        } else {
            let _ = self.retry_notes_retirement(target).await;
        }
        let _ = self.retry_calculator_retirement(target).await;
        Ok(reconciled)
    }

    async fn reconciliation_request(
        &self,
        occurrence_key: &str,
        destination_id: &str,
    ) -> Result<ProductionDispatchRequest, ProductionWriterError> {
        let operation = self
            .lease
            .verify_operation_dispatch_binding(occurrence_key, destination_id)
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let (topic, payload_json, payload_sha256): (String, String, String) = sqlx::query_as(
            "SELECT topic, payload_json, payload_sha256
                 FROM cognitive_local_outbox
                 WHERE lease_id = ? AND occurrence_key = ?
                 LIMIT 1",
        )
        .bind(self.lease_id())
        .bind(occurrence_key)
        .fetch_optional(&self.store.pool)
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?
        .ok_or_else(|| {
            ProductionWriterError::Durability(
                "indeterminate operation is missing its durable outbox row".to_string(),
            )
        })?;
        let payload_sha256 =
            Sha256Digest::parse(&payload_sha256).map_err(ProductionWriterError::Invalid)?;
        let operation_digest = dispatch_operation_digest(
            &self.authority.grant_digest,
            self.lease_id(),
            occurrence_key,
            &topic,
            &payload_sha256,
            &operation.operation_semantic_sha256,
            operation.expected_predecessor_sha256.as_ref(),
        );
        Ok(ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: self.lease_id().to_string(),
            occurrence_key: occurrence_key.to_string(),
            topic,
            payload_json,
            payload_sha256,
            idempotency_key: occurrence_key.to_string(),
            operation_scope_sha256: operation.scope_sha256,
            operation_subject_id: operation.subject_id,
            operation_destination_id: operation.destination_id,
            operation_semantic_sha256: operation.operation_semantic_sha256,
            operation_policy_generation: operation.policy_generation,
            expected_predecessor_sha256: operation.expected_predecessor_sha256,
            operation_digest,
        })
    }

    async fn observation_request(
        &self,
        occurrence_key: &str,
        destination_id: &str,
    ) -> Result<ProductionDispatchRequest, ProductionWriterError> {
        let operation = self
            .lease
            .verify_operation_observation_binding(occurrence_key, destination_id)
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let (topic, payload_json, payload_sha256): (String, String, String) = sqlx::query_as(
            "SELECT topic, payload_json, payload_sha256
                 FROM cognitive_local_outbox
                 WHERE lease_id = ? AND occurrence_key = ?
                 LIMIT 1",
        )
        .bind(self.lease_id())
        .bind(occurrence_key)
        .fetch_optional(self.store.observation_pool())
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?
        .ok_or_else(|| {
            ProductionWriterError::Durability(
                "indeterminate operation is missing its durable outbox row".to_string(),
            )
        })?;
        let payload_sha256 =
            Sha256Digest::parse(&payload_sha256).map_err(ProductionWriterError::Invalid)?;
        let operation_digest = dispatch_operation_digest(
            &self.authority.grant_digest,
            self.lease_id(),
            occurrence_key,
            &topic,
            &payload_sha256,
            &operation.operation_semantic_sha256,
            operation.expected_predecessor_sha256.as_ref(),
        );
        Ok(ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: self.lease_id().to_string(),
            occurrence_key: occurrence_key.to_string(),
            topic,
            payload_json,
            payload_sha256,
            idempotency_key: occurrence_key.to_string(),
            operation_scope_sha256: operation.scope_sha256,
            operation_subject_id: operation.subject_id,
            operation_destination_id: operation.destination_id,
            operation_semantic_sha256: operation.operation_semantic_sha256,
            operation_policy_generation: operation.policy_generation,
            expected_predecessor_sha256: operation.expected_predecessor_sha256,
            operation_digest,
        })
    }

    pub async fn mark_indeterminate(
        &self,
        occurrence_key: impl Into<String>,
        reason: impl Into<String>,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        Ok(self
            .lease
            .mark_indeterminate(occurrence_key, reason)
            .await?
            .into())
    }

    pub async fn apply(
        &self,
        occurrence_key: impl Into<String>,
        receipt: impl Into<String>,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        Ok(self.lease.apply(occurrence_key, receipt).await?.into())
    }

    pub async fn reject(
        &self,
        occurrence_key: impl Into<String>,
        reason: impl Into<String>,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        Ok(self.lease.reject(occurrence_key, reason).await?.into())
    }

    pub async fn rollback_occurrence(
        &self,
        occurrence_key: impl Into<String>,
        reason: impl Into<String>,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        Ok(self
            .lease
            .rollback_occurrence(occurrence_key, reason)
            .await?
            .into())
    }

    pub async fn release(&self) -> Result<ProductionLeaseReceipt, ProductionWriterError> {
        self.close_owned_lease(/*rollback*/ false).await
    }

    pub async fn rollback_lease(&self) -> Result<ProductionLeaseReceipt, ProductionWriterError> {
        self.close_owned_lease(/*rollback*/ true).await
    }

    async fn verify_authority(&self) -> Result<(), ProductionWriterError> {
        self.store
            .commit_gate
            .require_open()
            .map_err(|_| ProductionWriterError::CheckpointFenced)?;
        self.authority
            .validate_for_agent(self.store.owner_agent_id())?;
        if let Some(verifier) = &self.live_verifier {
            verifier
                .verify(&self.authority, self.store.owner_agent_id())
                .map_err(ProductionWriterError::AuthorityRejected)?;
        }
        verify_durable_store(&self.store).await?;
        self.lease.verify_current_hot_path().await?;
        // A coordinated checkout can fence this owner while verification awaits.
        // Do not return mutation authority after that same generation is fenced.
        self.store
            .commit_gate
            .require_open()
            .map_err(|_| ProductionWriterError::CheckpointFenced)
    }

    #[cfg(not(feature = "hia-native"))]
    fn validate_queued_receipt(
        &self,
        receipt: &ProductionQueuedReceipt,
    ) -> Result<(), ProductionWriterError> {
        if receipt.schema_version != PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION
            || receipt.namespace != PRODUCTION_DURABLE_WRITER_NAMESPACE
            || receipt.lease_id != self.lease_id()
            || receipt.owner_agent_id != *self.store.owner_agent_id()
            || receipt.authority_grant_digest != self.authority.grant_digest
            || receipt.authority_epoch != self.authority.authority_epoch
            || receipt.owner_epoch != self.authority.owner_epoch
            || receipt.generation != self.lease.generation()
            || receipt
                .inherited_from_generation
                .is_some_and(|source| source >= receipt.generation)
            || receipt.fencing_token_digest != self.authority.fencing_token_digest()?
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        if Sha256Digest::for_bytes(receipt.payload_json.as_bytes()) != receipt.payload_sha256 {
            return Err(ProductionWriterError::StaleReceipt);
        }
        Ok(())
    }

    #[cfg(feature = "hia-native")]
    fn validate_queued_receipt(
        &self,
        receipt: &ProductionQueuedReceipt,
    ) -> Result<(), ProductionWriterError> {
        queued_receipt_binding::validate(self, receipt)
    }

    #[cfg(test)]
    async fn dispatch_target<T: ProductionOutboxTarget + ?Sized>(
        &self,
        target: &T,
        receipt: ProductionQueuedReceipt,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        self.validate_queued_receipt(&receipt)?;
        self.lease
            .verify_queued_receipt_binding(
                &receipt.occurrence_key,
                &receipt.event_id,
                &receipt.outbox_id,
                &receipt.topic,
                &receipt.payload_json,
                &receipt.payload_sha256,
            )
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let request = ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id.clone(),
            occurrence_key: receipt.occurrence_key.clone(),
            topic: receipt.topic.clone(),
            payload_json: receipt.payload_json.clone(),
            payload_sha256: receipt.payload_sha256.clone(),
            idempotency_key: receipt.occurrence_key.clone(),
            operation_scope_sha256: Sha256Digest::for_bytes(b"legacy-unbound-scope"),
            operation_subject_id: String::new(),
            operation_destination_id: String::new(),
            operation_semantic_sha256: receipt.payload_sha256.clone(),
            operation_policy_generation: 0,
            expected_predecessor_sha256: None,
            operation_digest: legacy_operation_digest(&self.authority, &receipt),
        };
        // Persist a single-consumer dispatch claim before crossing the target
        // boundary.  A crash after the target observes this request can no
        // longer leave a replayable `Queued` row behind: reopen sees the
        // durable `Indeterminate` marker and must status/reconcile it.  The
        // strict claim also prevents two concurrent dispatchers that verified
        // the same immutable receipt from both calling the target.
        let dispatch_claim_event_id = self
            .lease
            .claim_dispatch(
                &receipt.occurrence_key,
                &self.authority.grant_digest,
                &request.operation_digest,
            )
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?
            .event_id;
        let outcome = target.dispatch(request.clone()).await;
        self.settle_dispatch_outcome(
            request,
            &receipt.occurrence_key,
            dispatch_claim_event_id,
            outcome,
        )
        .await
    }

    async fn dispatch_final_use_target<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        final_use: &FinalUseAuthority,
        target: &T,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        if receipt.topic != crate::HOS2_INSTALL_TOPIC_V1 {
            return self
                .dispatch_final_use_target_with_owner(
                    final_use, target, signed, expected, receipt, /*hos2_owner*/ None,
                )
                .await;
        }
        let mut owner = self._writer_lock.hos2_uses.dispatch().await?;
        let result = self
            .dispatch_final_use_target_with_owner(
                final_use,
                target,
                signed,
                expected,
                receipt,
                Some(&mut owner),
            )
            .await;
        owner.complete();
        result
    }

    async fn dispatch_final_use_target_with_owner<T: FinalUseProductionOutboxTarget + ?Sized>(
        &self,
        final_use: &FinalUseAuthority,
        target: &T,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
        mut hos2_owner: Option<&mut Hos2OwnerUse<'_>>,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        self.verify_authority().await?;
        self.validate_queued_receipt(&receipt)?;
        let target_entry = target.protected_entry();
        if self.store.commit_gate.is_managed() {
            target_entry.require_compatible(
                &self.store,
                target.destination_id(),
                &receipt.topic,
            )?;
        }
        let durable_operation = self
            .lease
            .verify_operation_dispatch_binding(&receipt.occurrence_key, target.destination_id())
            .await
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?;
        let request = ProductionDispatchRequest {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id.clone(),
            occurrence_key: receipt.occurrence_key.clone(),
            topic: receipt.topic.clone(),
            payload_json: receipt.payload_json.clone(),
            payload_sha256: receipt.payload_sha256.clone(),
            idempotency_key: receipt.occurrence_key.clone(),
            operation_scope_sha256: durable_operation.scope_sha256.clone(),
            operation_subject_id: durable_operation.subject_id.clone(),
            operation_destination_id: durable_operation.destination_id.clone(),
            operation_semantic_sha256: durable_operation.operation_semantic_sha256.clone(),
            operation_policy_generation: durable_operation.policy_generation,
            expected_predecessor_sha256: durable_operation.expected_predecessor_sha256.clone(),
            operation_digest: operation_digest(&self.authority, &receipt, &durable_operation),
        };
        verify_final_use_dispatch_binding(
            self.store.owner_agent_id(),
            target.destination_id(),
            &durable_operation.scope_sha256,
            &request,
            expected,
        )?;

        // A pre-boundary proof can authorize only the same original HOS2
        // request under this exact owner fence. A new claim atomically consumes
        // that proof; ordinary unknown operations still use the one-shot gate.
        let reauthorized = if request.topic == crate::HOS2_INSTALL_TOPIC_V1
            && receipt.inherited_from_generation.is_none()
        {
            operation_claims::claim_reauthorization(
                &self.store,
                &self.reauthorization_binding(&request),
                &receipt,
                signed.grant.nonce,
                now_unix_ms()?,
                PRODUCTION_DISPATCH_CLAIM_LEASE_MS,
            )
            .await?
        } else {
            None
        };
        let owner_claim = match reauthorized.as_ref() {
            Some(reauthorized) => reauthorized.claim.clone(),
            None => {
                // Only an exact current internal proof can bypass Queued.
                // The proof branch verifies this same immutable receipt
                // before consuming it. Every ordinary, proof-less or raced
                // unknown request still meets the original one-shot gate.
                if receipt.inherited_from_generation.is_none() {
                    self.lease
                        .verify_queued_receipt_binding(
                            &receipt.occurrence_key,
                            &receipt.event_id,
                            &receipt.outbox_id,
                            &receipt.topic,
                            &receipt.payload_json,
                            &receipt.payload_sha256,
                        )
                        .await
                        .map_err(|error| match error {
                            LocalLeaseOutboxError::StaleFence(_)
                            | LocalLeaseOutboxError::IllegalTransition(_)
                            | LocalLeaseOutboxError::CasConflict(_) => {
                                ProductionWriterError::StaleReceipt
                            }
                            other => ProductionWriterError::Local(other),
                        })?;
                }
                self.claim_dispatch_lease(&receipt, PRODUCTION_DISPATCH_CLAIM_LEASE_MS)
                    .await?
            }
        };
        let is_reauthorization = reauthorized.is_some();
        #[cfg(all(test, unix))]
        if is_reauthorization {
            hos2_tests::checkpoint("new-claimed")
                .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        }

        // Now make the ambiguous external boundary durable. A crash from this
        // point onward reopens as Indeterminate and must reconcile; the
        // per-operation claim is no longer allowed to authorize a resend.
        let inherited_from_generation = receipt.inherited_from_generation;
        let dispatch_claim_event_id = if let Some(reauthorized) = reauthorized {
            reauthorized.dispatch_event_id
        } else {
            match inherited_from_generation {
                Some(source_generation) => {
                    self.lease
                        .claim_inherited_dispatch(
                            &receipt.occurrence_key,
                            &receipt.event_id,
                            &receipt.outbox_id,
                            source_generation,
                            &receipt.topic,
                            &receipt.payload_json,
                            &receipt.payload_sha256,
                            &self.authority.grant_digest,
                            &request.operation_digest,
                        )
                        .await
                }
                None => {
                    self.lease
                        .claim_dispatch(
                            &receipt.occurrence_key,
                            &self.authority.grant_digest,
                            &request.operation_digest,
                        )
                        .await
                }
            }
            .map_err(|error| match error {
                LocalLeaseOutboxError::StaleFence(_)
                | LocalLeaseOutboxError::IllegalTransition(_)
                | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                other => ProductionWriterError::Local(other),
            })?
            .event_id
        };
        let entered_claim = if is_reauthorization {
            operation_claims::enter_reauthorization(
                &self.store,
                &self.reauthorization_binding(&request),
                &owner_claim,
                &dispatch_claim_event_id,
                now_unix_ms()?,
            )
            .await?
        } else {
            operation_claims::mark_entered(&self.store, &owner_claim, now_unix_ms()?).await?
        };

        #[cfg(all(test, unix))]
        if is_reauthorization {
            hos2_tests::checkpoint("new-entered")
                .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
        }

        let outcome = if self.store.commit_gate.is_managed()
            && let Some(cognitive) = target_entry.internal_cognitive()
        {
            self.dispatch_bound_cognitive_entry(cognitive_entry::BoundCognitiveDispatch {
                target: cognitive,
                final_use,
                signed,
                expected,
                receipt: &receipt,
                request: &request,
                entered: &entered_claim,
                dispatch_event_id: &dispatch_claim_event_id,
            })
            .await?
        } else {
            // Then consume the single-use grant and revalidate it immediately at
            // target entry. If either check fails before the adapter is entered we
            // know no external effect happened. HOS2 retains an internal proof
            // for fresh authorization of the same K/D; other destinations retain
            // their existing terminal Rejected behavior.
            let mut bound_entry = self
                .begin_bound_effect_entry(&entered_claim, &request, &dispatch_claim_event_id)
                .await?;
            let token = match final_use.claim(signed, expected) {
                Ok(token) => token,
                Err(error) => {
                    if let Some(entry) = bound_entry.take() {
                        entry.release().await?;
                    }
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                        && inherited_from_generation.is_none()
                    {
                        let proof = PreBoundaryRejected::at_rejected_entry(
                            self.reauthorization_binding(&request),
                            entered_claim,
                            dispatch_claim_event_id,
                            operation_claims::RejectionStage::Claim,
                            signed.grant.nonce,
                        );
                        // If this transaction fails, no proof exists: preserve the
                        // original Indeterminate state and never infer non-entry.
                        #[cfg(all(test, unix))]
                        hos2_tests::checkpoint("before-proof").map_err(|error| {
                            ProductionWriterError::Durability(error.to_string())
                        })?;
                        operation_claims::record_rejection(&self.store, proof, now_unix_ms()?)
                            .await?;
                        #[cfg(all(test, unix))]
                        hos2_tests::checkpoint("after-proof").map_err(|error| {
                            ProductionWriterError::Durability(error.to_string())
                        })?;
                        return Err(ProductionWriterError::FinalUse(error));
                    }
                    if self
                        .settle_pre_dispatch_rejection(
                            &request,
                            &dispatch_claim_event_id,
                            inherited_from_generation.is_some(),
                            format!("final-use claim rejected: {error}"),
                        )
                        .await
                        .is_ok()
                    {
                        let _ = operation_claims::mark_settled(
                            &self.store,
                            &entered_claim,
                            now_unix_ms().unwrap_or(1),
                        )
                        .await;
                    }
                    return Err(ProductionWriterError::FinalUse(error));
                }
            };
            // Keep the existing effect fence alive while the selected target future runs.
            // This covers targets whose durable write begins only when polled.
            let pending_entry = &mut bound_entry;

            match final_use
                .with_verified_use_async(token, expected, || {
                    // Borrow the optional barrier until this closure is actually
                    // called: FinalUse rejection must retain it for rollback ACK.
                    let entry = pending_entry.take();
                    let entered = if entry.is_some() {
                        self.effect_entry_live_check(&entered_claim)
                            .and_then(|()| target_entry.dispatch_sync(request.clone()))
                    } else {
                        target
                            .enter(request.clone())
                            .map_err(ProductionWriterError::ConsumerEntryRejected)
                    };
                    async move {
                        match entered {
                            Ok(future) => {
                                if let Some(entry) = entry {
                                    entry.release().await?;
                                }
                                // The existing FinalUse active-effect guard remains
                                // held across the selected future, including lazy writes.
                                Ok(future.await)
                            }
                            Err(ProductionWriterError::ConsumerEntryRejected(reason)) => {
                                // The concrete consumer guarantees synchronous
                                // non-entry. Settle SQLite before retaining its proof.
                                if let Some(entry) = entry {
                                    entry.release().await?;
                                }
                                Err(ProductionWriterError::ConsumerEntryRejected(reason))
                            }
                            // A live-owner/claim failure is not a non-entry proof.
                            // Dropping its unsettled barrier irreversibly fences it.
                            Err(error) => Err(error),
                        }
                    }
                })
                .await
            {
                Ok(Ok(outcome)) => outcome,
                Ok(Err(ProductionWriterError::ConsumerEntryRejected(reason))) => {
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                        && inherited_from_generation.is_none()
                    {
                        // The consumer contract proves it did not enter its device.
                        // Retain the same original K/D and current internal proof;
                        // refusal is not a fabricated native terminal observation.
                        let proof = PreBoundaryRejected::at_rejected_entry(
                            self.reauthorization_binding(&request),
                            entered_claim,
                            dispatch_claim_event_id,
                            operation_claims::RejectionStage::Entry,
                            signed.grant.nonce,
                        );
                        operation_claims::record_rejection(&self.store, proof, now_unix_ms()?)
                            .await?;
                    } else {
                        self.settle_pre_dispatch_rejection(
                            &request,
                            &dispatch_claim_event_id,
                            inherited_from_generation.is_some(),
                            reason.clone(),
                        )
                        .await?;
                        let _ = operation_claims::mark_settled(
                            &self.store,
                            &entered_claim,
                            now_unix_ms().unwrap_or(/*default*/ 1),
                        )
                        .await;
                    }
                    return Err(ProductionWriterError::ConsumerEntryRejected(reason));
                }
                Ok(Err(error)) => return Err(error),
                Err(error) => {
                    if let Some(entry) = bound_entry.take() {
                        entry.release().await?;
                    }
                    if request.topic == crate::HOS2_INSTALL_TOPIC_V1
                        && inherited_from_generation.is_none()
                    {
                        let proof = PreBoundaryRejected::at_rejected_entry(
                            self.reauthorization_binding(&request),
                            entered_claim,
                            dispatch_claim_event_id,
                            operation_claims::RejectionStage::Entry,
                            signed.grant.nonce,
                        );
                        // If this transaction fails, no proof exists: preserve the
                        // original Indeterminate state and never infer non-entry.
                        #[cfg(all(test, unix))]
                        hos2_tests::checkpoint("before-proof").map_err(|error| {
                            ProductionWriterError::Durability(error.to_string())
                        })?;
                        operation_claims::record_rejection(&self.store, proof, now_unix_ms()?)
                            .await?;
                        #[cfg(all(test, unix))]
                        hos2_tests::checkpoint("after-proof").map_err(|error| {
                            ProductionWriterError::Durability(error.to_string())
                        })?;
                        return Err(ProductionWriterError::FinalUse(error));
                    }
                    if self
                        .settle_pre_dispatch_rejection(
                            &request,
                            &dispatch_claim_event_id,
                            inherited_from_generation.is_some(),
                            format!("final-use entry rejected: {error}"),
                        )
                        .await
                        .is_ok()
                    {
                        let _ = operation_claims::mark_settled(
                            &self.store,
                            &entered_claim,
                            now_unix_ms().unwrap_or(1),
                        )
                        .await;
                    }
                    return Err(ProductionWriterError::FinalUse(error));
                }
            }
        };
        let observed_contradiction = matches!(
            &outcome,
            ProductionTargetOutcome::Hos2ProtocolConflict { .. }
        );
        if observed_contradiction && let Some(owner) = hos2_owner.as_deref_mut() {
            owner.contradiction_observed();
        }
        let settled = if inherited_from_generation.is_some() {
            self.settle_inherited_dispatch_outcome(request, dispatch_claim_event_id, outcome)
                .await
        } else {
            self.settle_dispatch_outcome(
                request,
                &receipt.occurrence_key,
                dispatch_claim_event_id,
                outcome,
            )
            .await
        };
        if observed_contradiction
            && settled.is_ok()
            && let Some(owner) = hos2_owner
        {
            owner.contradiction_recorded();
        }
        if let Ok(dispatch_receipt) = settled.as_ref()
            && dispatch_receipt.target_disposition != ProductionTargetDisposition::Indeterminate
        {
            // Local terminality is already durable at this point, so failure
            // to append the secondary claim-settled marker must not erase a
            // real destination result or make the operation retryable.
            let _ = operation_claims::mark_settled(
                &self.store,
                &entered_claim,
                now_unix_ms().unwrap_or(1),
            )
            .await;
        }
        if let Ok(receipt) = &settled
            && crate::production_notes::is_notes_topic(&receipt.request.topic)
            && receipt.state == LocalOutcomeState::Committed
        {
            let _ = self
                .retire_notes_receipt(target, &receipt.request.occurrence_key)
                .await;
        }
        if let Ok(receipt) = &settled
            && receipt.request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1
            && receipt.state == LocalOutcomeState::Committed
        {
            let _ = self
                .retire_calculator_receipt(target, &receipt.request.occurrence_key)
                .await;
        }
        settled
    }

    async fn settle_pre_dispatch_rejection(
        &self,
        request: &ProductionDispatchRequest,
        dispatch_event_id: &str,
        inherited: bool,
        reason: String,
    ) -> Result<ProductionOutcomeReceipt, ProductionWriterError> {
        if crate::production_notes::is_notes_topic(&request.topic) {
            self.verify_authority().await?;
            let proof =
                NotesPreDispatchRejection::at_rejected_entry(request, dispatch_event_id, reason);
            Ok(self
                .lease
                .reject_notes_before_dispatch(&proof)
                .await?
                .into())
        } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
            self.verify_authority().await?;
            let proof = CalculatorPreDispatchRejection::at_rejected_entry(
                request,
                dispatch_event_id,
                reason,
            );
            Ok(self
                .lease
                .reject_calculator_before_dispatch(&proof)
                .await?
                .into())
        } else if inherited {
            self.reconcile(&request.occurrence_key, LocalReconcileOutcome::Rejected)
                .await
        } else {
            self.reject(&request.occurrence_key, reason).await
        }
    }

    async fn settle_inherited_dispatch_outcome(
        &self,
        request: ProductionDispatchRequest,
        dispatch_claim_event_id: String,
        outcome: ProductionTargetOutcome,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        match outcome {
            ProductionTargetOutcome::Hos2ProtocolConflict { evidence } => {
                self.settle_hos2_protocol_conflict(request, &evidence).await
            }
            ProductionTargetOutcome::Committed { receipt } => {
                let local = if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                    self.settle_hos2_terminal(&request, &receipt, LocalReconcileOutcome::Committed)
                        .await?
                } else if crate::production_notes::is_notes_topic(&request.topic) {
                    self.settle_notes_terminal(&request, &receipt, LocalReconcileOutcome::Committed)
                        .await?
                } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                    self.settle_calculator_terminal(
                        &request,
                        &receipt,
                        LocalReconcileOutcome::Committed,
                    )
                    .await?
                } else {
                    self.reconcile_terminal_observation(
                        &request,
                        TerminalObservation::Committed { receipt: &receipt },
                    )
                    .await?
                };
                Ok(ProductionDispatchReceipt {
                    request,
                    state: LocalOutcomeState::Committed,
                    target_disposition: ProductionTargetDisposition::Committed,
                    target_receipt: Some(receipt),
                    target_reason: None,
                    local_event_id: local.event_id,
                    external_effect: true,
                })
            }
            ProductionTargetOutcome::NotApplied { reason } => {
                let local = if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                    self.settle_hos2_terminal(&request, &reason, LocalReconcileOutcome::Rejected)
                        .await?
                } else if crate::production_notes::is_notes_topic(&request.topic) {
                    self.settle_notes_terminal(&request, &reason, LocalReconcileOutcome::Rejected)
                        .await?
                } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                    self.settle_calculator_terminal(
                        &request,
                        &reason,
                        LocalReconcileOutcome::Rejected,
                    )
                    .await?
                } else {
                    self.reconcile_terminal_observation(
                        &request,
                        TerminalObservation::NotApplied { reason: &reason },
                    )
                    .await?
                };
                Ok(ProductionDispatchReceipt {
                    request,
                    state: LocalOutcomeState::Rejected,
                    target_disposition: ProductionTargetDisposition::NotApplied,
                    target_receipt: None,
                    target_reason: Some(reason),
                    local_event_id: local.event_id,
                    external_effect: false,
                })
            }
            ProductionTargetOutcome::Rejected { reason } => {
                let local = self
                    .reconcile_terminal_observation(
                        &request,
                        TerminalObservation::Rejected { reason: &reason },
                    )
                    .await?;
                Ok(ProductionDispatchReceipt {
                    request,
                    state: LocalOutcomeState::Rejected,
                    target_disposition: ProductionTargetDisposition::Rejected,
                    target_receipt: None,
                    target_reason: Some(reason),
                    local_event_id: local.event_id,
                    external_effect: false,
                })
            }
            ProductionTargetOutcome::Indeterminate { reason } => Ok(ProductionDispatchReceipt {
                request,
                state: LocalOutcomeState::Indeterminate,
                target_disposition: ProductionTargetDisposition::Indeterminate,
                target_receipt: None,
                target_reason: Some(reason),
                local_event_id: dispatch_claim_event_id,
                external_effect: false,
            }),
        }
    }

    async fn settle_dispatch_outcome(
        &self,
        request: ProductionDispatchRequest,
        occurrence_key: &str,
        dispatch_claim_event_id: String,
        outcome: ProductionTargetOutcome,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        match outcome {
            ProductionTargetOutcome::Hos2ProtocolConflict { evidence } => {
                self.settle_hos2_protocol_conflict(request, &evidence).await
            }
            ProductionTargetOutcome::Committed {
                receipt: target_receipt,
            } => {
                let applied = if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                    self.settle_hos2_terminal(
                        &request,
                        &target_receipt,
                        LocalReconcileOutcome::Committed,
                    )
                    .await
                } else if crate::production_notes::is_notes_topic(&request.topic) {
                    self.settle_notes_terminal(
                        &request,
                        &target_receipt,
                        LocalReconcileOutcome::Committed,
                    )
                    .await
                } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                    self.settle_calculator_terminal(
                        &request,
                        &target_receipt,
                        LocalReconcileOutcome::Committed,
                    )
                    .await
                } else {
                    self.apply(occurrence_key, target_receipt.clone()).await
                };
                match applied {
                    Ok(local) => Ok(ProductionDispatchReceipt {
                        request,
                        state: LocalOutcomeState::Committed,
                        target_disposition: ProductionTargetDisposition::Committed,
                        target_receipt: Some(target_receipt),
                        target_reason: None,
                        local_event_id: local.event_id,
                        external_effect: true,
                    }),
                    // The pre-dispatch claim already keeps this occurrence
                    // indeterminate if the target ACK cannot be journaled.
                    Err(error) => Err(error),
                }
            }
            ProductionTargetOutcome::NotApplied { reason } => {
                let local = if request.topic == crate::HOS2_INSTALL_TOPIC_V1 {
                    self.settle_hos2_terminal(&request, &reason, LocalReconcileOutcome::Rejected)
                        .await?
                } else if crate::production_notes::is_notes_topic(&request.topic) {
                    self.settle_notes_terminal(&request, &reason, LocalReconcileOutcome::Rejected)
                        .await?
                } else if request.topic == crate::CALCULATOR_EVALUATE_TOPIC_V1 {
                    self.settle_calculator_terminal(
                        &request,
                        &reason,
                        LocalReconcileOutcome::Rejected,
                    )
                    .await?
                } else {
                    self.reject(occurrence_key, &reason).await?
                };
                Ok(ProductionDispatchReceipt {
                    request,
                    state: LocalOutcomeState::Rejected,
                    target_disposition: ProductionTargetDisposition::NotApplied,
                    target_receipt: None,
                    target_reason: Some(reason),
                    local_event_id: local.event_id,
                    external_effect: false,
                })
            }
            ProductionTargetOutcome::Rejected { reason } => {
                let local = self.reject(occurrence_key, &reason).await?;
                Ok(ProductionDispatchReceipt {
                    request,
                    state: LocalOutcomeState::Rejected,
                    target_disposition: ProductionTargetDisposition::Rejected,
                    target_receipt: None,
                    target_reason: Some(reason),
                    local_event_id: local.event_id,
                    external_effect: false,
                })
            }
            ProductionTargetOutcome::Indeterminate { reason } => Ok(ProductionDispatchReceipt {
                request,
                state: LocalOutcomeState::Indeterminate,
                target_disposition: ProductionTargetDisposition::Indeterminate,
                target_receipt: None,
                target_reason: Some(reason),
                local_event_id: dispatch_claim_event_id,
                external_effect: false,
            }),
        }
    }
}

/// Non-forgeable semantic write capability minted only by a live-verified
/// ProductionDurableWriter. Its fields are private and the public trait is
/// sealed, so downstream crates cannot substitute a raw-store implementation.
#[derive(Clone)]
pub struct ProductionCognitiveMutationCapability {
    writer: Arc<ProductionDurableWriter>,
}

impl production_cognitive_mutation_sealed::Sealed for ProductionCognitiveMutationCapability {}

impl ProductionCognitiveMutation for ProductionCognitiveMutationCapability {
    fn owner_agent_id(&self) -> &AgentId {
        self.writer.store().owner_agent_id()
    }

    fn prepare_remember_query<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveQueryFuture<'a> {
        Box::pin(self.prepare_remember_readback(access, source, draft, facts))
    }

    fn remember_prepared<'a>(
        &'a self,
        query: &'a ProductionCognitiveMutationQueryV1,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a> {
        Box::pin(async move {
            let current = self
                .prepare_remember_readback(access, source, draft, facts)
                .await?;
            if &current != query {
                return Err(ProductionWriterError::StaleReceipt.into());
            }
            self.remember_with_kg(access, source, draft, facts).await
        })
    }

    fn read_remember_commit<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        query: &'a ProductionCognitiveMutationQueryV1,
    ) -> ProductionCognitiveReadFuture<'a> {
        Box::pin(self.read_remember_readback(access, query))
    }

    fn remember_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        source: &'a SourceDraft,
        draft: &'a MemoryDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a> {
        Box::pin(async move {
            self.writer.verify_current_authority().await?;
            let prepared = self.prepare_semantic_mutation(
                "remember",
                source,
                /*expected_predecessor_revision*/ None,
                &(draft, facts),
            )?;
            let mut transaction = self.writer.store().begin_write_transaction().await?;
            let result: Result<_, ProductionCognitiveMutationError> = async {
                let queued = self
                    .admit_prepared_mutation(transaction.transaction(), &prepared)
                    .await?;
                let write = self
                    .writer
                    .store()
                    .remember_with_kg_tx(transaction.transaction(), access, source, draft, facts)
                    .await?;
                self.finish_prepared_mutation(transaction.transaction(), prepared, queued, write)
                    .await
            }
            .await;
            let receipt = transaction.finish(result).await?;
            receipt.validate()?;
            Ok(receipt)
        })
    }

    fn correct_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        memory_id: &'a StableMemoryId,
        expected_revision: u64,
        source: &'a SourceDraft,
        draft: &'a MemoryRevisionDraft,
        facts: &'a KgFactSetDraft,
    ) -> ProductionCognitiveMutationFuture<'a> {
        Box::pin(async move {
            self.writer.verify_current_authority().await?;
            let prepared = self.prepare_semantic_mutation(
                "correct",
                source,
                Some(expected_revision),
                &(memory_id.as_str(), draft, facts),
            )?;
            let mut transaction = self.writer.store().begin_write_transaction().await?;
            let result: Result<_, ProductionCognitiveMutationError> = async {
                let queued = self
                    .admit_prepared_mutation(transaction.transaction(), &prepared)
                    .await?;
                let write = self
                    .writer
                    .store()
                    .correct_with_kg_tx(
                        transaction.transaction(),
                        access,
                        CorrectionTarget {
                            memory_id,
                            expected_revision,
                        },
                        source,
                        draft,
                        facts,
                    )
                    .await?;
                self.finish_prepared_mutation(transaction.transaction(), prepared, queued, write)
                    .await
            }
            .await;
            let receipt = transaction.finish(result).await?;
            receipt.validate()?;
            Ok(receipt)
        })
    }

    fn forget_with_kg<'a>(
        &'a self,
        access: &'a CognitiveAccess,
        memory_id: &'a StableMemoryId,
        expected_revision: u64,
        source: &'a SourceDraft,
        draft: &'a ForgetMemoryDraft,
    ) -> ProductionCognitiveMutationFuture<'a> {
        Box::pin(async move {
            self.writer.verify_current_authority().await?;
            let prepared = self.prepare_semantic_mutation(
                "forget",
                source,
                Some(expected_revision),
                &(memory_id.as_str(), draft),
            )?;
            let mut transaction = self.writer.store().begin_write_transaction().await?;
            let result: Result<_, ProductionCognitiveMutationError> = async {
                let queued = self
                    .admit_prepared_mutation(transaction.transaction(), &prepared)
                    .await?;
                let write = self
                    .writer
                    .store()
                    .forget_with_kg_tx(
                        transaction.transaction(),
                        access,
                        memory_id,
                        expected_revision,
                        source,
                        draft,
                    )
                    .await?;
                self.finish_prepared_mutation(transaction.transaction(), prepared, queued, write)
                    .await
            }
            .await;
            let receipt = transaction.finish(result).await?;
            receipt.validate()?;
            Ok(receipt)
        })
    }
}

struct PreparedProductionCognitiveMutation {
    mutation_kind: String,
    operation_digest: Sha256Digest,
    input_payload_sha256: Sha256Digest,
    source_content_sha256: Sha256Digest,
    source_observed_at_unix_seconds: i64,
    expected_predecessor_revision: Option<u64>,
    occurrence_key: String,
    intent_json: String,
}

impl ProductionCognitiveMutationCapability {
    fn prepare_semantic_mutation<T: Serialize + ?Sized>(
        &self,
        mutation_kind: &str,
        source: &SourceDraft,
        expected_predecessor_revision: Option<u64>,
        semantic_input: &T,
    ) -> Result<PreparedProductionCognitiveMutation, ProductionCognitiveMutationError> {
        let input_payload_sha256 =
            production_cognitive_input_digest(mutation_kind, source, semantic_input)?;
        let source_content_sha256 = Sha256Digest::for_bytes(&source.content);
        let operation_digest = production_cognitive_operation_digest(
            &self.writer,
            mutation_kind,
            &input_payload_sha256,
            expected_predecessor_revision,
        );
        let occurrence_key = format!("cognitive-mutation:{}", operation_digest.as_str());
        let intent_json = serde_json::to_string(&ProductionCognitiveMutationIntentJournalV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
            mutation_kind,
            operation_digest: &operation_digest,
            input_payload_sha256: &input_payload_sha256,
            expected_predecessor_revision,
            authority_grant_digest: &self.writer.authority.grant_digest,
            authority_epoch: self.writer.authority.authority_epoch,
            owner_epoch: self.writer.authority.owner_epoch,
            lease_id: self.writer.lease_id(),
            generation: self.writer.generation(),
            owner_agent_id: self.writer.store().owner_agent_id().as_str(),
        })
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
        Ok(PreparedProductionCognitiveMutation {
            mutation_kind: mutation_kind.to_string(),
            operation_digest,
            input_payload_sha256,
            source_content_sha256,
            source_observed_at_unix_seconds: source.observed_at_unix_seconds,
            expected_predecessor_revision,
            occurrence_key,
            intent_json,
        })
    }

    async fn admit_prepared_mutation(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
        prepared: &PreparedProductionCognitiveMutation,
    ) -> Result<QueuedReceipt, ProductionCognitiveMutationError> {
        let admission = self
            .writer
            .lease
            .admit_in_transaction(
                transaction,
                prepared.occurrence_key.clone(),
                PRODUCTION_COGNITIVE_MUTATION_TOPIC.to_string(),
                prepared.intent_json.clone(),
            )
            .await
            .map_err(ProductionWriterError::from)?;
        Ok(match admission {
            LocalAdmission::Queued(receipt) | LocalAdmission::Replay(receipt) => receipt,
        })
    }

    async fn finish_prepared_mutation(
        &self,
        transaction: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
        prepared: PreparedProductionCognitiveMutation,
        queued: QueuedReceipt,
        write: CognitiveWriteReceipt,
    ) -> Result<ProductionCognitiveMutationReceiptV1, ProductionCognitiveMutationError> {
        let write_digest = production_cognitive_write_digest(&write)?;
        let commit_json = serde_json::to_string(&ProductionCognitiveMutationCommitJournalV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE,
            operation_digest: &prepared.operation_digest,
            write_digest: &write_digest,
            source_content_sha256: &prepared.source_content_sha256,
            source_observed_at_unix_seconds: prepared.source_observed_at_unix_seconds,
            memory_id: write.memory.id.memory_id.as_str(),
            memory_revision: write.memory.id.revision,
            source_id: write.source.source_id.as_str(),
            source_revision: write.source.revision,
            projection_output_sha256: &write.projection.output_sha256,
        })
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
        let terminal = self
            .writer
            .lease
            .apply_in_transaction(transaction, prepared.occurrence_key, commit_json)
            .await
            .map_err(ProductionWriterError::from)?;

        let mut receipt = ProductionCognitiveMutationReceiptV1 {
            schema_version: PRODUCTION_COGNITIVE_MUTATION_SCHEMA_VERSION,
            namespace: PRODUCTION_COGNITIVE_MUTATION_NAMESPACE.to_string(),
            mutation_kind: prepared.mutation_kind,
            operation_digest: prepared.operation_digest,
            input_payload_sha256: prepared.input_payload_sha256,
            source_content_sha256: prepared.source_content_sha256,
            source_observed_at_unix_seconds: prepared.source_observed_at_unix_seconds,
            expected_predecessor_revision: prepared.expected_predecessor_revision,
            owner_agent_id: self.writer.store().owner_agent_id().clone(),
            authority_grant_digest: self.writer.authority.grant_digest.clone(),
            authority_epoch: self.writer.authority.authority_epoch,
            owner_epoch: self.writer.authority.owner_epoch,
            lease_id: self.writer.lease_id().to_string(),
            generation: self.writer.generation(),
            provenance_event_id: queued.event_id,
            provenance_outbox_id: queued.outbox_id,
            provenance_commit_event_id: terminal.event_id,
            write_digest,
            write,
            receipt_sha256: Sha256Digest::for_bytes(b"pending"),
            external_effect: false,
        };
        receipt.receipt_sha256 = receipt.compute_receipt_sha256();
        cognitive_marker::insert_in_transaction(transaction, &receipt).await?;
        Ok(receipt)
    }
}

#[derive(Serialize)]
struct ProductionCognitiveMutationIntentJournalV1<'a> {
    schema_version: u32,
    namespace: &'static str,
    mutation_kind: &'a str,
    operation_digest: &'a Sha256Digest,
    input_payload_sha256: &'a Sha256Digest,
    expected_predecessor_revision: Option<u64>,
    authority_grant_digest: &'a Sha256Digest,
    authority_epoch: u64,
    owner_epoch: u64,
    lease_id: &'a str,
    generation: u64,
    owner_agent_id: &'a str,
}

#[derive(Serialize)]
struct ProductionCognitiveMutationCommitJournalV1<'a> {
    schema_version: u32,
    namespace: &'static str,
    operation_digest: &'a Sha256Digest,
    write_digest: &'a Sha256Digest,
    source_content_sha256: &'a Sha256Digest,
    source_observed_at_unix_seconds: i64,
    memory_id: &'a str,
    memory_revision: u64,
    source_id: &'a str,
    source_revision: u64,
    projection_output_sha256: &'a Sha256Digest,
}

fn production_cognitive_input_digest<T: Serialize + ?Sized>(
    mutation_kind: &str,
    source: &SourceDraft,
    semantic_input: &T,
) -> Result<Sha256Digest, ProductionWriterError> {
    let bytes = serde_json::to_vec(&(mutation_kind, source, semantic_input))
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    Ok(Sha256Digest::for_bytes(&bytes))
}

struct ProductionCognitiveOperationContext<'a> {
    grant_digest: &'a Sha256Digest,
    authority_epoch: u64,
    owner_epoch: u64,
    lease_id: &'a str,
    generation: u64,
}

fn production_cognitive_operation_digest(
    writer: &ProductionDurableWriter,
    mutation_kind: &str,
    input_payload_sha256: &Sha256Digest,
    expected_predecessor_revision: Option<u64>,
) -> Sha256Digest {
    production_cognitive_operation_digest_for_context(
        ProductionCognitiveOperationContext {
            grant_digest: &writer.authority.grant_digest,
            authority_epoch: writer.authority.authority_epoch,
            owner_epoch: writer.authority.owner_epoch,
            lease_id: writer.lease_id(),
            generation: writer.generation(),
        },
        mutation_kind,
        input_payload_sha256,
        expected_predecessor_revision,
    )
}

fn production_cognitive_operation_digest_for_context(
    context: ProductionCognitiveOperationContext<'_>,
    mutation_kind: &str,
    input_payload_sha256: &Sha256Digest,
    expected_predecessor_revision: Option<u64>,
) -> Sha256Digest {
    let predecessor = expected_predecessor_revision
        .map(u64::to_be_bytes)
        .unwrap_or([0; 8]);
    digest_framed(
        b"hepta:production-cognitive-mutation-operation:v1",
        &[
            context.grant_digest.as_str().as_bytes(),
            &context.authority_epoch.to_be_bytes(),
            &context.owner_epoch.to_be_bytes(),
            context.lease_id.as_bytes(),
            &context.generation.to_be_bytes(),
            mutation_kind.as_bytes(),
            input_payload_sha256.as_str().as_bytes(),
            &predecessor,
        ],
    )
}

fn production_cognitive_write_digest(
    write: &CognitiveWriteReceipt,
) -> Result<Sha256Digest, ProductionWriterError> {
    let bytes = serde_json::to_vec(write)
        .map_err(|error| ProductionWriterError::Invalid(error.to_string()))?;
    Ok(digest_framed(
        b"hepta:production-cognitive-mutation-write:v1",
        &[&bytes],
    ))
}

fn production_cognitive_receipt_digest(
    receipt: &ProductionCognitiveMutationReceiptV1,
) -> Sha256Digest {
    let predecessor = receipt
        .expected_predecessor_revision
        .map(u64::to_be_bytes)
        .unwrap_or([0; 8]);
    digest_framed(
        b"hepta:production-cognitive-mutation-receipt:v1",
        &[
            &receipt.schema_version.to_be_bytes(),
            receipt.namespace.as_bytes(),
            receipt.mutation_kind.as_bytes(),
            receipt.operation_digest.as_str().as_bytes(),
            receipt.input_payload_sha256.as_str().as_bytes(),
            receipt.source_content_sha256.as_str().as_bytes(),
            &receipt.source_observed_at_unix_seconds.to_be_bytes(),
            &predecessor,
            receipt.owner_agent_id.as_str().as_bytes(),
            receipt.authority_grant_digest.as_str().as_bytes(),
            &receipt.authority_epoch.to_be_bytes(),
            &receipt.owner_epoch.to_be_bytes(),
            receipt.lease_id.as_bytes(),
            &receipt.generation.to_be_bytes(),
            receipt.provenance_event_id.as_bytes(),
            receipt.provenance_outbox_id.as_bytes(),
            receipt.provenance_commit_event_id.as_bytes(),
            receipt.write_digest.as_str().as_bytes(),
        ],
    )
}

fn digest_framed(domain: &[u8], parts: &[&[u8]]) -> Sha256Digest {
    let mut bytes = Vec::new();
    for part in std::iter::once(domain).chain(parts.iter().copied()) {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part);
    }
    Sha256Digest::for_bytes(&bytes)
}

/// Queue receipt returned by the production writer. It carries enough data to
/// dispatch after a process restart without trusting mutable process state.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionQueuedReceipt {
    pub schema_version: u32,
    pub namespace: String,
    pub lease_id: String,
    pub occurrence_key: String,
    pub event_id: String,
    pub outbox_id: String,
    pub owner_agent_id: AgentId,
    pub authority_grant_digest: Sha256Digest,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub generation: u64,
    pub fencing_token_digest: Sha256Digest,
    pub topic: String,
    pub payload_json: String,
    pub payload_sha256: Sha256Digest,
    /// Source generation for an immutable queued row adopted after its old
    /// owner fence became terminal. Absent for normal/current-generation rows.
    #[serde(default)]
    pub inherited_from_generation: Option<u64>,
    pub replayed: bool,
    /// Always false until an explicitly attached target returns committed.
    pub external_effect: bool,
}

impl ProductionQueuedReceipt {
    fn from_local(
        authority: &ProductionAuthorityLease,
        topic: &str,
        payload_json: &str,
        receipt: QueuedReceipt,
        replayed: bool,
    ) -> Result<Self, ProductionWriterError> {
        Ok(Self {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id,
            occurrence_key: receipt.occurrence_key,
            event_id: receipt.event_id,
            outbox_id: receipt.outbox_id,
            owner_agent_id: receipt.owner_agent_id,
            authority_grant_digest: authority.grant_digest.clone(),
            authority_epoch: authority.authority_epoch,
            owner_epoch: authority.owner_epoch,
            generation: receipt.generation,
            fencing_token_digest: authority.fencing_token_digest()?,
            topic: topic.to_string(),
            payload_json: payload_json.to_string(),
            payload_sha256: receipt.payload_sha256,
            inherited_from_generation: None,
            replayed,
            external_effect: false,
        })
    }

    fn from_inherited(
        authority: &ProductionAuthorityLease,
        generation: u64,
        receipt: InheritedQueuedReceipt,
    ) -> Result<Self, ProductionWriterError> {
        Ok(Self {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: receipt.lease_id,
            occurrence_key: receipt.occurrence_key,
            event_id: receipt.event_id,
            outbox_id: receipt.outbox_id,
            owner_agent_id: receipt.owner_agent_id,
            authority_grant_digest: authority.grant_digest.clone(),
            authority_epoch: authority.authority_epoch,
            owner_epoch: authority.owner_epoch,
            generation,
            fencing_token_digest: authority.fencing_token_digest()?,
            topic: receipt.topic,
            payload_json: receipt.payload_json,
            payload_sha256: receipt.payload_sha256,
            inherited_from_generation: Some(receipt.source_generation),
            replayed: true,
            external_effect: false,
        })
    }
}

/// Explicit host-to-provider dispatch request. The target must implement its
/// own idempotency/status contract; this seam never silently retries unknown
/// outcomes.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionDispatchRequest {
    pub schema_version: u32,
    pub namespace: String,
    pub lease_id: String,
    pub occurrence_key: String,
    pub topic: String,
    pub payload_json: String,
    pub payload_sha256: Sha256Digest,
    pub idempotency_key: String,
    /// Exact semantic fields needed by the destination to revalidate the
    /// durable OperationIntentV1 rather than trusting an opaque source digest.
    pub operation_scope_sha256: Sha256Digest,
    pub operation_subject_id: String,
    pub operation_destination_id: String,
    /// Canonical digest of the complete durable OperationIntentV1.
    pub operation_semantic_sha256: Sha256Digest,
    pub operation_policy_generation: u64,
    /// Destination-owned CAS expectation. The destination must compare this
    /// against its authoritative predecessor inside the apply transaction.
    pub expected_predecessor_sha256: Option<Sha256Digest>,
    /// Final-use request identity. Product dispatch binds the semantic digest
    /// and predecessor expectation in addition to the local outbox fields.
    pub operation_digest: Sha256Digest,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProductionTargetOutcome {
    /// The native adapter observed a contradiction for this exact K/D. This
    /// disables only the local intent; the external effect remains unknown.
    Hos2ProtocolConflict {
        evidence: Box<crate::Hos2ProtocolConflict>,
    },
    Committed {
        receipt: String,
    },
    /// The destination deterministically proved that the requested mutation
    /// was not applied (for example, predecessor/CAS mismatch).
    NotApplied {
        reason: String,
    },
    /// The request itself is invalid or unauthorized for this destination.
    Rejected {
        reason: String,
    },
    /// Unknown/timeout/provider ambiguity must remain quarantined.
    Indeterminate {
        reason: String,
    },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProductionTargetDisposition {
    Committed,
    NotApplied,
    Rejected,
    Indeterminate,
}

pub type ProductionDispatchFuture<'a> =
    Pin<Box<dyn Future<Output = ProductionTargetOutcome> + Send + 'a>>;

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum ProductionTerminalObservation {
    Hos2ProtocolConflict {
        evidence: Box<crate::Hos2ProtocolConflict>,
    },
    Applied {
        receipt: String,
    },
    NotApplied {
        reason: String,
    },
    Quarantined {
        reason: String,
    },
    Indeterminate {
        reason: String,
    },
    Unavailable {
        reason: String,
    },
}

pub type ProductionTerminalObservationFuture<'a> =
    Pin<Box<dyn Future<Output = ProductionTerminalObservation> + Send + 'a>>;

pub trait ProductionOutboxTarget: Send + Sync {
    fn dispatch<'a>(&'a self, request: ProductionDispatchRequest) -> ProductionDispatchFuture<'a>;
}

/// Production target with a stable destination identity and an independent
/// terminal observer. The default observer is deliberately unavailable so a
/// target cannot accidentally turn transport acknowledgement into terminality.
pub trait FinalUseProductionOutboxTarget: ProductionOutboxTarget {
    fn destination_id(&self) -> &str;

    /// Encoding of terminal evidence returned by this registered target.
    /// This choice carries no effect authority and cannot replace a specialized owner.
    fn terminal_receipt_protocol(&self) -> ProductionTerminalReceiptProtocol {
        ProductionTerminalReceiptProtocol::BoundEnvelope
    }

    /// Explicit concrete entry semantics for a managed checkpoint owner.
    /// Unsupported targets are refused before consuming the one-shot claim.
    /// Unmanaged targets retain the existing asynchronous admission contract.
    fn protected_entry(&self) -> ProductionTargetEntry<'_> {
        ProductionTargetEntry::unsupported()
    }

    /// Perform synchronous consumer admission before returning the effect future.
    /// Err must mean no device or effect entry occurred. An error after entry
    /// belongs in the returned outcome as indeterminate. The original writer
    /// invokes this under its existing async FinalUse active-effect guard and
    /// retains that guard until the returned future completes or is dropped.
    /// The writer alone records any durable pre-entry proof for the original K/D.
    fn enter<'a>(
        &'a self,
        request: ProductionDispatchRequest,
    ) -> Result<ProductionDispatchFuture<'a>, String> {
        Ok(self.dispatch(request))
    }

    /// Notes-only metadata retirement. A caller cannot construct this permit;
    /// the original writer derives it from its existing durable terminal event.
    fn retire_notes_receipt(
        &self,
        _permit: &NotesRetirementPermit,
    ) -> Result<ProductionRetirementAck, String> {
        Err("target does not provide Notes receipt retirement".to_string())
    }

    /// Calculator-only metadata retirement under the original writer's permit.
    fn retire_calculator_receipt(
        &self,
        _permit: &CalculatorRetirementPermit,
    ) -> Result<ProductionRetirementAck, String> {
        Err("target does not provide Calculator receipt retirement".to_string())
    }

    fn observe_terminal<'a>(
        &'a self,
        _request: &'a ProductionDispatchRequest,
    ) -> ProductionTerminalObservationFuture<'a> {
        Box::pin(async {
            ProductionTerminalObservation::Unavailable {
                reason: "target does not provide a terminal observer".to_string(),
            }
        })
    }
}

/// Legacy direct dispatcher retained only for in-crate qualification tests.
/// Product composition must use `ProductionFinalUseOutboxDispatcher`.
#[cfg(test)]
#[derive(Clone)]
pub(crate) struct ProductionOutboxDispatcher {
    target: Arc<dyn ProductionOutboxTarget>,
}

#[cfg(test)]
impl fmt::Debug for ProductionOutboxDispatcher {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionOutboxDispatcher")
            .finish_non_exhaustive()
    }
}

#[cfg(test)]
impl ProductionOutboxDispatcher {
    pub fn attach(target: Arc<dyn ProductionOutboxTarget>) -> Self {
        Self { target }
    }

    pub async fn dispatch(
        &self,
        writer: &ProductionDurableWriter,
        receipt: ProductionQueuedReceipt,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        writer.dispatch_target(self.target.as_ref(), receipt).await
    }
}

/// Production dispatcher that consumes a kernel-owned final-use grant exactly
/// at the attached destination boundary.
#[derive(Clone)]
pub struct ProductionFinalUseOutboxDispatcher {
    final_use: FinalUseAuthority,
    target: Arc<dyn FinalUseProductionOutboxTarget>,
    reconciliation_cursor: Arc<reconciliation_cursor::ReconciliationCursor>,
}

impl fmt::Debug for ProductionFinalUseOutboxDispatcher {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionFinalUseOutboxDispatcher")
            .field("destination_id", &self.target.destination_id())
            .finish_non_exhaustive()
    }
}

impl ProductionFinalUseOutboxDispatcher {
    pub fn attach(
        final_use: FinalUseAuthority,
        target: Arc<dyn FinalUseProductionOutboxTarget>,
    ) -> Self {
        Self {
            final_use,
            target,
            reconciliation_cursor: Arc::default(),
        }
    }

    pub fn destination_id(&self) -> &str {
        self.target.destination_id()
    }

    pub async fn dispatch(
        &self,
        writer: &ProductionDurableWriter,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
    ) -> Result<ProductionDispatchReceipt, ProductionWriterError> {
        writer
            .dispatch_final_use_target(
                &self.final_use,
                self.target.as_ref(),
                signed,
                expected,
                receipt,
            )
            .await
    }

    /// Reconcile a bounded batch of already-indeterminate operations through
    /// the destination-owned observer. This path never calls dispatch.
    pub async fn reconcile(
        &self,
        writer: &ProductionDurableWriter,
        limit: usize,
    ) -> Result<usize, ProductionWriterError> {
        writer
            .reconcile_target_batch_with_cursor(
                self.target.as_ref(),
                limit,
                &self.reconciliation_cursor,
            )
            .await
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionDispatchReceipt {
    pub request: ProductionDispatchRequest,
    pub state: LocalOutcomeState,
    pub target_disposition: ProductionTargetDisposition,
    pub target_receipt: Option<String>,
    /// Provider-side reason is returned verbatim for status/reconcile
    /// qualification. It is not an authority receipt; committed outcomes
    /// leave this field absent.
    #[serde(default)]
    pub target_reason: Option<String>,
    pub local_event_id: String,
    pub external_effect: bool,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionOutcomeReceipt {
    pub lease_id: String,
    pub occurrence_key: String,
    pub state: LocalOutcomeState,
    pub event_id: String,
    pub external_effect: bool,
}

impl From<LocalOutcomeReceipt> for ProductionOutcomeReceipt {
    fn from(value: LocalOutcomeReceipt) -> Self {
        Self {
            lease_id: value.lease_id,
            occurrence_key: value.occurrence_key,
            state: value.state,
            event_id: value.event_id,
            external_effect: false,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionLeaseReceipt {
    pub schema_version: u32,
    pub namespace: String,
    pub lease_id: String,
    pub owner_agent_id: AgentId,
    pub generation: u64,
    pub authority_grant_digest: Sha256Digest,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub state: String,
    pub lease_head_digest: Sha256Digest,
    pub external_effect: bool,
}

impl ProductionLeaseReceipt {
    fn new(authority: &ProductionAuthorityLease, head: LocalLease, state: &str) -> Self {
        Self {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: head.lease_id,
            owner_agent_id: head.owner_agent_id,
            generation: head.generation,
            authority_grant_digest: authority.grant_digest.clone(),
            authority_epoch: authority.authority_epoch,
            owner_epoch: authority.owner_epoch,
            state: state.to_string(),
            lease_head_digest: head.lease_sha256,
            external_effect: false,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
pub struct ProductionRecoveryReceipt {
    pub schema_version: u32,
    pub namespace: String,
    pub lease_id: String,
    pub authority_grant_digest: Sha256Digest,
    pub state: String,
    pub occurrence_key: Option<String>,
    pub external_effect: bool,
    /// A SIGKILL/crash probe is not a physical power-loss proof.
    pub physical_power_loss_claim: bool,
}

impl ProductionRecoveryReceipt {
    fn from_local(
        authority: &ProductionAuthorityLease,
        lease_id: &str,
        requested_occurrence_key: &str,
        result: LocalReplayFinalization,
    ) -> Self {
        let (state, occurrence_key) = match result {
            LocalReplayFinalization::NotAdmitted => (
                "not_admitted".to_string(),
                Some(requested_occurrence_key.to_string()),
            ),
            LocalReplayFinalization::Queued(receipt) => {
                ("queued".to_string(), Some(receipt.occurrence_key))
            }
            LocalReplayFinalization::Released { outcome, .. } => (
                format!(
                    "released_{}",
                    match outcome {
                        LocalOutcomeState::Queued => "queued",
                        LocalOutcomeState::Indeterminate => "indeterminate",
                        LocalOutcomeState::Committed => "committed",
                        LocalOutcomeState::Rejected => "rejected",
                        LocalOutcomeState::RolledBack => "rolled_back",
                    }
                ),
                Some(requested_occurrence_key.to_string()),
            ),
        };
        Self {
            schema_version: PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION,
            namespace: PRODUCTION_DURABLE_WRITER_NAMESPACE.to_string(),
            lease_id: lease_id.to_string(),
            authority_grant_digest: authority.grant_digest.clone(),
            state,
            occurrence_key,
            external_effect: false,
            physical_power_loss_claim: false,
        }
    }
}

#[cfg(feature = "hia-native")]
fn verify_final_use_dispatch_binding(
    owner: &AgentId,
    destination_id: &str,
    scope_sha256: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
) -> Result<(), ProductionWriterError> {
    final_use_dispatch_binding::verify(owner, destination_id, scope_sha256, request, expected)
}

#[cfg(not(feature = "hia-native"))]
fn verify_final_use_dispatch_binding(
    owner: &AgentId,
    destination_id: &str,
    scope_sha256: &Sha256Digest,
    request: &ProductionDispatchRequest,
    expected: &FinalUseBinding,
) -> Result<(), ProductionWriterError> {
    if expected.subject_id != owner.as_str()
        || expected.destination_id != destination_id
        || expected.scope_sha256 != digest_bytes(scope_sha256)?
        || expected.payload_sha256 != digest_bytes(&request.payload_sha256)?
        || expected.request_sha256 != digest_bytes(&request.operation_digest)?
    {
        return Err(ProductionWriterError::FinalUse(
            FinalUseError::BindingMismatch,
        ));
    }
    Ok(())
}

fn digest_bytes(digest: &Sha256Digest) -> Result<[u8; 32], ProductionWriterError> {
    let source = digest.as_str().as_bytes();
    if source.len() != 64 {
        return Err(ProductionWriterError::Invalid(
            "internal SHA-256 digest length is invalid".to_string(),
        ));
    }
    let mut output = [0_u8; 32];
    for (index, byte) in output.iter_mut().enumerate() {
        let high = decode_hex(source[index * 2]).ok_or_else(|| {
            ProductionWriterError::Invalid("internal SHA-256 digest is invalid".to_string())
        })?;
        let low = decode_hex(source[index * 2 + 1]).ok_or_else(|| {
            ProductionWriterError::Invalid("internal SHA-256 digest is invalid".to_string())
        })?;
        *byte = (high << 4) | low;
    }
    Ok(output)
}

fn decode_hex(byte: u8) -> Option<u8> {
    match byte {
        b'0'..=b'9' => Some(byte - b'0'),
        b'a'..=b'f' => Some(byte - b'a' + 10),
        _ => None,
    }
}

#[cfg(test)]
fn legacy_operation_digest(
    authority: &ProductionAuthorityLease,
    receipt: &ProductionQueuedReceipt,
) -> Sha256Digest {
    legacy_dispatch_operation_digest(
        &authority.grant_digest,
        &receipt.lease_id,
        &receipt.occurrence_key,
        &receipt.topic,
        &receipt.payload_sha256,
    )
}

fn operation_digest(
    authority: &ProductionAuthorityLease,
    receipt: &ProductionQueuedReceipt,
    operation: &crate::local_lease_outbox::DurableOperationDispatchBinding,
) -> Sha256Digest {
    dispatch_operation_digest(
        &authority.grant_digest,
        &receipt.lease_id,
        &receipt.occurrence_key,
        &receipt.topic,
        &receipt.payload_sha256,
        &operation.operation_semantic_sha256,
        operation.expected_predecessor_sha256.as_ref(),
    )
}

async fn verify_durable_store(store: &CognitiveStore) -> Result<(), ProductionWriterError> {
    let journal_mode: String = sqlx::query_scalar("PRAGMA journal_mode")
        .fetch_one(store.observation_pool())
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
    let synchronous: i64 = sqlx::query_scalar("PRAGMA synchronous")
        .fetch_one(store.observation_pool())
        .await
        .map_err(|error| ProductionWriterError::Durability(error.to_string()))?;
    if !journal_mode.eq_ignore_ascii_case(PRODUCTION_DURABLE_WRITER_JOURNAL_MODE)
        || synchronous != PRODUCTION_DURABLE_WRITER_SYNCHRONOUS_FULL
    {
        return Err(ProductionWriterError::Durability(format!(
            "required journal_mode=WAL and synchronous=FULL, observed mode={journal_mode:?} synchronous={synchronous}"
        )));
    }
    Ok(())
}

fn validate_text(value: &str, label: &str, max_bytes: usize) -> Result<(), ProductionWriterError> {
    if value.is_empty() || value.len() > max_bytes || value.as_bytes().contains(&0) {
        return Err(ProductionWriterError::Invalid(format!(
            "{label} must contain 1..={max_bytes} non-NUL bytes"
        )));
    }
    Ok(())
}

fn now_unix_ms() -> Result<u64, ProductionWriterError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| ProductionWriterError::Invalid(format!("system clock failed: {error}")))?
        .as_millis();
    u64::try_from(millis).map_err(|_| {
        ProductionWriterError::Invalid("system clock millisecond overflow".to_string())
    })
}

fn now_unix_seconds() -> Result<u64, ProductionWriterError> {
    #[cfg(test)]
    if let Some(seconds) = crate::cognitive_test_support::lease_test_unix_seconds() {
        return Ok(seconds);
    }
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .map_err(|error| ProductionWriterError::Invalid(format!("system clock failed: {error}")))
}

#[cfg(test)]
#[path = "production_cognitive_readback_tests.rs"]
mod cognitive_readback_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use crate::CognitiveScope;
    use codex_hepta_paths::HeptaFleetRoot;
    use codex_utils_absolute_path::AbsolutePathBuf;
    use std::sync::atomic::AtomicBool;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use std::time::Duration;
    use tempfile::TempDir;
    use tokio::time::sleep;
    use tokio::time::timeout;

    const OWNER: u8 = 222;

    fn agent_id(number: u8) -> AgentId {
        AgentId::parse(format!("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c{number:02x}")).unwrap()
    }

    async fn store(temp: &TempDir) -> CognitiveStore {
        let fleet_root = temp.path().join("fleet");
        #[cfg(not(windows))]
        std::fs::create_dir_all(&fleet_root).unwrap();
        #[cfg(windows)]
        crate::cognitive_test_support::prepare_private_fleet_root(&fleet_root).unwrap();
        let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().unwrap()).unwrap();
        CognitiveStore::open(&fleet.layout().agent(&agent_id(OWNER)))
            .await
            .unwrap()
    }

    fn authority(agent: AgentId) -> ProductionAuthorityLease {
        ProductionAuthorityLease::from_verified_parts(
            agent,
            Sha256Digest::for_bytes(b"signed-grant"),
            /*authority_epoch*/ 9,
            /*owner_epoch*/ 4,
            now_unix_seconds().unwrap() + 3_600,
            ProductionAuthorityToken::from_verified_bytes(b"opaque-supervisor-token".to_vec())
                .unwrap(),
        )
        .unwrap()
    }

    struct Target {
        calls: AtomicUsize,
        outcome: ProductionTargetOutcome,
    }

    struct AllowVerifier;

    impl ProductionAuthorityVerifier for AllowVerifier {
        fn verify(
            &self,
            _authority: &ProductionAuthorityLease,
            _expected_agent: &AgentId,
        ) -> Result<(), String> {
            Ok(())
        }
    }

    struct RevocableVerifier {
        revoked: Arc<AtomicBool>,
    }

    impl ProductionAuthorityVerifier for RevocableVerifier {
        fn verify(
            &self,
            _authority: &ProductionAuthorityLease,
            _expected_agent: &AgentId,
        ) -> Result<(), String> {
            if self.revoked.load(Ordering::SeqCst) {
                Err("grant revoked after writer open".to_string())
            } else {
                Ok(())
            }
        }
    }

    struct DenyVerifier;

    impl ProductionAuthorityVerifier for DenyVerifier {
        fn verify(
            &self,
            _authority: &ProductionAuthorityLease,
            _expected_agent: &AgentId,
        ) -> Result<(), String> {
            Err("no independent grant".to_string())
        }
    }

    impl ProductionOutboxTarget for Target {
        fn dispatch<'a>(
            &'a self,
            _request: ProductionDispatchRequest,
        ) -> ProductionDispatchFuture<'a> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            let outcome = self.outcome.clone();
            Box::pin(async move { outcome })
        }
    }

    struct PanicAfterSendTarget {
        calls: Arc<AtomicUsize>,
    }

    impl ProductionOutboxTarget for PanicAfterSendTarget {
        fn dispatch<'a>(
            &'a self,
            _request: ProductionDispatchRequest,
        ) -> ProductionDispatchFuture<'a> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            Box::pin(async { panic!("qualification target crashed after send") })
        }
    }

    struct SlowTarget {
        calls: Arc<AtomicUsize>,
    }

    impl ProductionOutboxTarget for SlowTarget {
        fn dispatch<'a>(
            &'a self,
            _request: ProductionDispatchRequest,
        ) -> ProductionDispatchFuture<'a> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            Box::pin(async move {
                sleep(Duration::from_millis(100)).await;
                ProductionTargetOutcome::Indeterminate {
                    reason: "qualification target timeout".to_string(),
                }
            })
        }
    }

    #[tokio::test]
    async fn semantic_capability_requires_retained_live_verifier() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner.clone());
        let lease_id = "production:h4:semantic-capability";

        let legacy = Arc::new(
            ProductionDurableWriter::open(
                store.clone(),
                auth.clone(),
                &AllowVerifier,
                lease_id,
                /*generation*/ 1,
            )
            .await
            .unwrap(),
        );
        assert!(matches!(
            legacy.cognitive_mutation_capability(),
            Err(ProductionWriterError::LiveVerifierRequired)
        ));
        drop(legacy);

        let live_verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(AllowVerifier);
        let live = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store,
                auth,
                live_verifier,
                lease_id,
                /*generation*/ 1,
            )
            .await
            .unwrap(),
        );
        let capability = live
            .cognitive_mutation_capability()
            .expect("live-verified writer mints semantic capability");
        assert_eq!(capability.owner_agent_id(), &owner);
    }

    #[tokio::test]
    async fn post_open_revocation_blocks_semantic_use_dispatch_and_reconcile() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let revoked = Arc::new(AtomicBool::new(false));
        let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(RevocableVerifier {
            revoked: Arc::clone(&revoked),
        });
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                store,
                auth,
                verifier,
                "production:h4:post-open-revoke",
                /*generation*/ 1,
            )
            .await
            .unwrap(),
        );
        let queued = writer
            .admit("occurrence:post-open-revoke", "memory.write", "payload")
            .await
            .unwrap();

        revoked.store(true, Ordering::SeqCst);

        assert!(matches!(
            writer.verify_current_authority().await,
            Err(ProductionWriterError::AuthorityRejected(_))
        ));
        assert!(matches!(
            writer
                .admit("occurrence:post-open-revoke:new", "memory.write", "payload",)
                .await,
            Err(ProductionWriterError::AuthorityRejected(_))
        ));
        assert!(matches!(
            writer.recover("occurrence:post-open-revoke").await,
            Err(ProductionWriterError::AuthorityRejected(_))
        ));

        let target = Arc::new(Target {
            calls: AtomicUsize::new(0),
            outcome: ProductionTargetOutcome::Committed {
                receipt: "must-not-run-after-revoke".to_string(),
            },
        });
        let dispatcher = ProductionOutboxDispatcher::attach(target.clone());
        assert!(matches!(
            dispatcher.dispatch(&writer, queued).await,
            Err(ProductionWriterError::AuthorityRejected(_))
        ));
        assert_eq!(target.calls.load(Ordering::SeqCst), 0);
    }

    #[tokio::test]
    async fn semantic_response_loss_restart_rejects_duplicate_and_preserves_committed_cut() {
        let temp = TempDir::new().unwrap();
        let initial_store = store(&temp).await;
        let owner = initial_store.owner_agent_id().clone();
        let auth = authority(owner.clone());
        let lease_id = "production:h4:semantic-response-loss";
        let verifier: Arc<dyn ProductionAuthorityVerifier> = Arc::new(AllowVerifier);
        let writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                initial_store.clone(),
                auth.clone(),
                Arc::clone(&verifier),
                lease_id,
                /*generation*/ 1,
            )
            .await
            .unwrap(),
        );
        let capability = writer
            .cognitive_mutation_capability()
            .expect("live verifier must mint semantic mutation capability");
        let access = CognitiveAccess::agent_private(owner);
        let now = i64::try_from(now_unix_seconds().unwrap()).unwrap();
        let content = "Committed semantic mutation survives response loss.";
        let source = SourceDraft {
            scope: CognitiveScope::AgentPrivate,
            kind: crate::LedgerSourceKind::ExplicitMemoryDirective,
            event_key: "semantic-response-loss:1".to_string(),
            content: content.as_bytes().to_vec(),
            observed_at_unix_seconds: now,
        };
        let draft = MemoryDraft {
            stable_key: "semantic-response-loss-memory".to_string(),
            revision: MemoryRevisionDraft {
                scope: CognitiveScope::AgentPrivate,
                content: content.to_string(),
                verification: crate::MemoryVerification::Verified,
                lifecycle: crate::MemoryLifecycleState::Active,
                valid_from_unix_seconds: now,
                valid_to_unix_seconds: None,
                citations: Vec::new(),
            },
        };
        let facts = KgFactSetDraft::default();

        // Simulate a response that was durably committed but lost before the
        // caller could retain the returned receipt.
        let committed = capability
            .remember_with_kg(&access, &source, &draft, &facts)
            .await
            .expect("initial semantic mutation");
        committed.validate().expect("committed receipt");
        let occurrence_key = format!("cognitive-mutation:{}", committed.operation_digest.as_str());
        assert_eq!(
            writer.status(&occurrence_key).await.unwrap(),
            LocalOutcomeState::Committed
        );
        let committed_cut = writer.recovery_anchor().await.unwrap();

        drop(capability);
        drop(writer);
        drop(initial_store);

        // A process restart may repeat the exact semantic request. The durable
        // committed occurrence must stop that retry before a second Memory
        // revision/source/fact mutation is attempted.
        let reopened_store = store(&temp).await;
        let reopened_writer = Arc::new(
            ProductionDurableWriter::open_with_live_verifier(
                reopened_store,
                auth,
                verifier,
                lease_id,
                /*generation*/ 1,
            )
            .await
            .unwrap(),
        );
        let reopened_capability = reopened_writer
            .cognitive_mutation_capability()
            .expect("reopened live writer capability");
        let retry = reopened_capability
            .remember_with_kg(&access, &source, &draft, &facts)
            .await;
        assert!(matches!(
            retry,
            Err(ProductionCognitiveMutationError::Authority(
                ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(ref message))
            )) if message.contains("committed")
        ));
        assert_eq!(
            reopened_writer.status(&occurrence_key).await.unwrap(),
            LocalOutcomeState::Committed
        );
        assert_eq!(
            reopened_writer.recovery_anchor().await.unwrap(),
            committed_cut,
            "response-loss retry must not append a duplicate semantic revision"
        );
    }

    #[tokio::test]
    async fn production_writer_requires_verifier_and_records_commit() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let denied = ProductionDurableWriter::open(
            store.clone(),
            auth.clone(),
            &DenyVerifier,
            "production:h4:test",
            /*generation*/ 1,
        )
        .await
        .unwrap_err();
        assert!(matches!(
            denied,
            ProductionWriterError::AuthorityRejected(_)
        ));

        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:test",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:1", "memory.write", "{\"x\":1}")
            .await
            .unwrap();
        assert!(!queued.external_effect);
        let target = Arc::new(Target {
            calls: AtomicUsize::new(0),
            outcome: ProductionTargetOutcome::Committed {
                receipt: "provider-ack-1".to_string(),
            },
        });
        let dispatcher = ProductionOutboxDispatcher::attach(target.clone());
        let dispatched = dispatcher.dispatch(&writer, queued).await.unwrap();
        assert_eq!(dispatched.state, LocalOutcomeState::Committed);
        assert!(dispatched.external_effect);
        assert_eq!(target.calls.load(Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn unknown_target_outcome_is_indeterminate_and_replay_is_durable() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:unknown",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:unknown", "memory.write", "payload")
            .await
            .unwrap();
        let target = Arc::new(Target {
            calls: AtomicUsize::new(0),
            outcome: ProductionTargetOutcome::Indeterminate {
                reason: "timeout".to_string(),
            },
        });
        let receipt = ProductionOutboxDispatcher::attach(target)
            .dispatch(&writer, queued)
            .await
            .unwrap();
        assert_eq!(receipt.state, LocalOutcomeState::Indeterminate);
        assert_eq!(receipt.target_reason.as_deref(), Some("timeout"));
        assert!(!receipt.external_effect);
        assert_eq!(
            writer.status("occurrence:unknown").await.unwrap(),
            LocalOutcomeState::Indeterminate
        );
        let recovery = writer.recover("occurrence:unknown").await.unwrap();
        assert!(recovery.state.starts_with("released_"));
        assert!(!recovery.physical_power_loss_claim);
    }

    #[tokio::test]
    async fn recovery_does_not_release_production_lease_with_peer_pending() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:recovery-peer",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        writer
            .admit(
                "occurrence:recovery-indeterminate",
                "memory.write",
                "payload-a",
            )
            .await
            .unwrap();
        writer
            .admit("occurrence:recovery-queued", "memory.write", "payload-b")
            .await
            .unwrap();
        writer
            .mark_indeterminate(
                "occurrence:recovery-indeterminate",
                "target-may-have-committed",
            )
            .await
            .unwrap();

        let error = writer
            .recover("occurrence:recovery-indeterminate")
            .await
            .expect_err("peer queued intent must block replay release");
        assert!(matches!(
            error,
            ProductionWriterError::Local(LocalLeaseOutboxError::IllegalTransition(ref message))
                if message.contains("occurrence:recovery-queued")
        ));
        assert_eq!(
            writer.status("occurrence:recovery-queued").await.unwrap(),
            LocalOutcomeState::Queued
        );

        writer
            .rollback_occurrence("occurrence:recovery-queued", "operator-revoked")
            .await
            .unwrap();
        let recovery = writer
            .recover("occurrence:recovery-indeterminate")
            .await
            .unwrap();
        assert_eq!(recovery.state, "released_indeterminate");
        assert!(!recovery.external_effect);
    }

    #[tokio::test]
    async fn forged_queue_receipt_cannot_substitute_provider_payload_or_topic() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:receipt-binding",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:binding", "memory.write", "{\"x\":1}")
            .await
            .unwrap();
        let mut forged = queued.clone();
        forged.topic = "different.topic".to_string();
        forged.payload_json = "{\"x\":2}".to_string();
        forged.payload_sha256 = Sha256Digest::for_bytes(forged.payload_json.as_bytes());
        let target = Arc::new(Target {
            calls: AtomicUsize::new(0),
            outcome: ProductionTargetOutcome::Committed {
                receipt: "must-not-be-called".to_string(),
            },
        });
        let result = ProductionOutboxDispatcher::attach(target.clone())
            .dispatch(&writer, forged)
            .await;
        assert!(matches!(result, Err(ProductionWriterError::StaleReceipt)));
        assert_eq!(target.calls.load(Ordering::SeqCst), 0);
        assert_eq!(
            writer.status("occurrence:binding").await.unwrap(),
            LocalOutcomeState::Queued
        );
    }

    #[tokio::test]
    async fn dispatch_claim_rejects_unbound_or_malformed_operation_digest() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:claim-binding",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:claim-binding", "memory.write", "payload")
            .await
            .unwrap();
        let malformed: Sha256Digest = serde_json::from_str("\"not-a-sha256\"").unwrap();
        let malformed_result = writer
            .lease
            .claim_dispatch(
                &queued.occurrence_key,
                &writer.authority.grant_digest,
                &malformed,
            )
            .await;
        assert!(matches!(
            malformed_result,
            Err(LocalLeaseOutboxError::Invalid(_))
        ));
        assert_eq!(
            writer.status("occurrence:claim-binding").await.unwrap(),
            LocalOutcomeState::Queued
        );

        let unbound = Sha256Digest::for_bytes(b"different-operation");
        let unbound_result = writer
            .lease
            .claim_dispatch(
                &queued.occurrence_key,
                &writer.authority.grant_digest,
                &unbound,
            )
            .await;
        assert!(matches!(
            unbound_result,
            Err(LocalLeaseOutboxError::StaleFence(_))
        ));
        assert_eq!(
            writer.status("occurrence:claim-binding").await.unwrap(),
            LocalOutcomeState::Queued
        );

        let expected = legacy_operation_digest(&writer.authority, &queued);
        let claim = writer
            .lease
            .claim_dispatch(
                &queued.occurrence_key,
                &writer.authority.grant_digest,
                &expected,
            )
            .await
            .unwrap();
        assert_eq!(claim.state, LocalOutcomeState::Indeterminate);
        assert_eq!(
            writer.status("occurrence:claim-binding").await.unwrap(),
            LocalOutcomeState::Indeterminate
        );
    }

    #[tokio::test]
    async fn restart_reopens_exact_bound_lease_and_replays_queue() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store.clone(),
            auth.clone(),
            &AllowVerifier,
            "production:h4:restart",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:restart", "memory.write", "payload")
            .await
            .unwrap();
        drop(writer);
        let reopened = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:restart",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let replay = reopened
            .admit("occurrence:restart", "memory.write", "payload")
            .await
            .unwrap();
        assert!(replay.replayed);
        assert_eq!(replay.event_id, queued.event_id);
        assert_eq!(replay.outbox_id, queued.outbox_id);
    }

    #[tokio::test]
    async fn second_writer_open_is_rejected_until_first_owner_drops() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let lease_id = "production:h4:single-writer";
        let first = ProductionDurableWriter::open(
            store.clone(),
            auth.clone(),
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        first
            .admit("occurrence:single-writer", "memory.write", "payload")
            .await
            .unwrap();

        // A second process/handle with the same exact authority must not
        // silently become a co-owner merely because SQLite serializes each
        // individual transaction.  The writer lock is held for the lifetime
        // of `first`, so the failed open must not append a successor lease.
        // Reopen through the ordinary path as well: on Windows the first store
        // was opened through the OS verbatim spelling. Both must share a lock.
        let native_fleet = AbsolutePathBuf::from_absolute_path(temp.path().join("fleet"))
            .unwrap()
            .canonicalize()
            .unwrap();
        let second_store = CognitiveStore::open(
            &HeptaFleetRoot::parse(native_fleet.into_path_buf())
                .unwrap()
                .layout()
                .agent(store.owner_agent_id()),
        )
        .await
        .unwrap();
        assert!(store.is_same_local_store(&second_store));
        let second = ProductionDurableWriter::open(
            second_store,
            auth.clone(),
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await;
        assert!(matches!(second, Err(ProductionWriterError::WriterBusy)));
        let head = store.inspect_local_lease_head(lease_id).await.unwrap();
        assert_eq!(head.disposition, LocalLeaseHeadDisposition::Active);
        assert_eq!(head.head.unwrap().lease_sequence, 1);

        // A normal close releases the OS lock, while the append-only lease
        // remains replayable for the next owner handle.
        drop(first);
        let reopened = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let replay = reopened
            .admit("occurrence:single-writer", "memory.write", "payload")
            .await
            .unwrap();
        assert!(replay.replayed);
    }

    #[tokio::test]
    async fn crash_after_target_send_reopens_as_indeterminate_and_cannot_redispatch() {
        let temp = TempDir::new().unwrap();
        let initial_store = store(&temp).await;
        let owner = initial_store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            initial_store.clone(),
            auth.clone(),
            &AllowVerifier,
            "production:h4:dispatch-crash",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:dispatch-crash", "memory.write", "payload")
            .await
            .unwrap();
        let retry_receipt = queued.clone();
        let calls = Arc::new(AtomicUsize::new(0));
        let target = Arc::new(PanicAfterSendTarget {
            calls: calls.clone(),
        });
        let dispatcher = ProductionOutboxDispatcher::attach(target.clone());
        let task = tokio::spawn(async move { dispatcher.dispatch(&writer, queued).await });
        let join_error = timeout(Duration::from_secs(5), task)
            .await
            .expect("crash-after-send fixture must not hang")
            .unwrap_err();
        assert!(join_error.is_panic());
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        drop(initial_store);

        let reopened_store = store(&temp).await;
        let reopened = ProductionDurableWriter::open(
            reopened_store,
            auth,
            &AllowVerifier,
            "production:h4:dispatch-crash",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        assert_eq!(
            reopened.status("occurrence:dispatch-crash").await.unwrap(),
            LocalOutcomeState::Indeterminate
        );
        let retry = ProductionOutboxDispatcher::attach(target);
        let result = retry.dispatch(&reopened, retry_receipt).await;
        assert!(matches!(result, Err(ProductionWriterError::StaleReceipt)));
        assert_eq!(calls.load(Ordering::SeqCst), 1);
        let recovery = reopened.recover("occurrence:dispatch-crash").await.unwrap();
        assert_eq!(recovery.state, "released_indeterminate");
        assert!(!recovery.external_effect);
    }

    #[tokio::test]
    async fn concurrent_dispatchers_have_one_durable_claim_and_one_target_call() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let auth = authority(owner);
        let writer = ProductionDurableWriter::open(
            store,
            auth,
            &AllowVerifier,
            "production:h4:dispatch-race",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        let queued = writer
            .admit("occurrence:dispatch-race", "memory.write", "payload")
            .await
            .unwrap();
        let calls = Arc::new(AtomicUsize::new(0));
        let target = Arc::new(SlowTarget {
            calls: calls.clone(),
        });
        let dispatcher = ProductionOutboxDispatcher::attach(target);
        let (first, second) = timeout(Duration::from_secs(5), async {
            tokio::join!(
                dispatcher.dispatch(&writer, queued.clone()),
                dispatcher.dispatch(&writer, queued),
            )
        })
        .await
        .expect("concurrent dispatch claim fixture must not hang");
        let first_ok = matches!(
            &first,
            Ok(receipt) if receipt.state == LocalOutcomeState::Indeterminate
        );
        let second_ok = matches!(
            &second,
            Ok(receipt) if receipt.state == LocalOutcomeState::Indeterminate
        );
        let first_stale = matches!(&first, Err(ProductionWriterError::StaleReceipt));
        let second_stale = matches!(&second, Err(ProductionWriterError::StaleReceipt));
        assert!(
            (first_ok && second_stale) || (second_ok && first_stale),
            "expected one successful claim and one stale receipt, first={first:?} second={second:?}"
        );
        assert_eq!(calls.load(Ordering::SeqCst), 1);
    }

    #[tokio::test]
    async fn active_lease_cannot_reopen_under_a_different_grant_with_same_token() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let original = authority(owner.clone());
        let writer = ProductionDurableWriter::open(
            store.clone(),
            original.clone(),
            &AllowVerifier,
            "production:h4:grant-binding",
            /*generation*/ 1,
        )
        .await
        .unwrap();
        writer
            .admit("occurrence:grant-binding", "memory.write", "payload")
            .await
            .unwrap();

        // A verifier may receive a fresh grant while an old active lease is
        // still present. Reusing the same opaque token/epochs must not make
        // the old append-only lease look valid for that new grant.
        let rebound = ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(b"different-signed-grant"),
            original.authority_epoch,
            original.owner_epoch,
            original.lease_expires_at_unix_seconds,
            ProductionAuthorityToken::from_verified_bytes(b"opaque-supervisor-token".to_vec())
                .unwrap(),
        )
        .unwrap();
        let result = ProductionDurableWriter::open(
            store.clone(),
            rebound,
            &AllowVerifier,
            "production:h4:grant-binding",
            /*generation*/ 1,
        )
        .await;
        assert!(matches!(result, Err(ProductionWriterError::StaleReceipt)));
        let head = store
            .inspect_local_lease_head("production:h4:grant-binding")
            .await
            .unwrap();
        assert_eq!(head.disposition, LocalLeaseHeadDisposition::Active);
        assert_eq!(
            head.head.unwrap().fencing_token,
            original.fencing_token_digest().unwrap().as_str()
        );
    }

    #[tokio::test]
    async fn expired_or_rebound_authority_cannot_open_a_writer() {
        let temp = TempDir::new().unwrap();
        let store = store(&temp).await;
        let owner = store.owner_agent_id().clone();
        let expired = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"expired-grant"),
            /*authority_epoch*/ 9,
            /*owner_epoch*/ 4,
            now_unix_seconds().unwrap().saturating_sub(1),
            ProductionAuthorityToken::from_verified_bytes(b"expired-token".to_vec()).unwrap(),
        )
        .unwrap();
        let expired_result = ProductionDurableWriter::open(
            store.clone(),
            expired,
            &AllowVerifier,
            "production:h4:expired-open",
            /*generation*/ 1,
        )
        .await;
        assert!(matches!(
            expired_result,
            Err(ProductionWriterError::AuthorityExpired { .. })
        ));
        assert_eq!(
            store
                .inspect_local_lease_head("production:h4:expired-open")
                .await
                .unwrap()
                .disposition,
            LocalLeaseHeadDisposition::Missing,
            "an expired authority must not create a lease while opening"
        );

        let original = authority(owner.clone());
        let lease_id = "production:h4:reopen-binding";
        let writer = ProductionDurableWriter::open(
            store.clone(),
            original.clone(),
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await
        .unwrap();
        writer
            .admit("occurrence:reopen-binding", "memory.write", "payload")
            .await
            .unwrap();

        // An active lease cannot be reopened under a changed owner epoch,
        // even when the Agent and grant verifier are otherwise valid. The
        // successor must first observe/release the exact current head.
        let rebound = ProductionAuthorityLease::from_verified_parts(
            owner,
            original.grant_digest.clone(),
            original.authority_epoch,
            original.owner_epoch + 1,
            original.lease_expires_at_unix_seconds,
            ProductionAuthorityToken::from_verified_bytes(b"opaque-supervisor-token".to_vec())
                .unwrap(),
        )
        .unwrap();
        let rebound_result = ProductionDurableWriter::open(
            store.clone(),
            rebound,
            &AllowVerifier,
            lease_id,
            /*generation*/ 1,
        )
        .await;
        assert!(matches!(
            rebound_result,
            Err(ProductionWriterError::StaleReceipt)
        ));
        let head = store.inspect_local_lease_head(lease_id).await.unwrap();
        assert_eq!(head.disposition, LocalLeaseHeadDisposition::Active);
        assert_eq!(head.head.unwrap().owner_epoch, Some(original.owner_epoch));
    }
}

#[cfg(test)]
mod takeover_regression_tests {
    use super::*;
    use codex_hepta_paths::HeptaFleetRoot;
    use tempfile::TempDir;

    fn test_agent() -> AgentId {
        AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cfe").expect("agent")
    }

    struct TakeoverAllowVerifier;

    impl ProductionAuthorityVerifier for TakeoverAllowVerifier {
        fn verify(
            &self,
            _authority: &ProductionAuthorityLease,
            _expected_agent: &AgentId,
        ) -> Result<(), String> {
            Ok(())
        }
    }

    async fn test_store(temp: &TempDir) -> CognitiveStore {
        let fleet_root = temp.path().join("fleet-takeover");
        #[cfg(not(windows))]
        std::fs::create_dir_all(&fleet_root).expect("fleet root");
        #[cfg(windows)]
        crate::cognitive_test_support::prepare_private_fleet_root(&fleet_root).expect("fleet root");
        let fleet = HeptaFleetRoot::parse(fleet_root.canonicalize().expect("canonical fleet"))
            .expect("fleet");
        CognitiveStore::open(&fleet.layout().agent(&test_agent()))
            .await
            .expect("store")
    }

    fn authority_for(
        owner: AgentId,
        grant: &[u8],
        authority_epoch: u64,
        owner_epoch: u64,
        expiry: u64,
        token: &[u8],
    ) -> ProductionAuthorityLease {
        ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(grant),
            authority_epoch,
            owner_epoch,
            expiry,
            ProductionAuthorityToken::from_verified_bytes(token.to_vec()).expect("token"),
        )
        .expect("authority")
    }

    #[tokio::test]
    async fn expired_active_writer_is_terminalized_and_successor_reconciles_unknown_effect() {
        let temp = TempDir::new().expect("temp");
        let store = test_store(&temp).await;
        let clock_start = now_unix_seconds().expect("clock");
        crate::cognitive_test_support::with_lease_test_unix_seconds(clock_start, async {
            let owner = store.owner_agent_id().clone();
            let old_expiry = now_unix_seconds().expect("clock") + 2;
            let old_authority = authority_for(
                owner.clone(),
                b"grant-old",
                /*authority_epoch*/ 9,
                /*owner_epoch*/ 40,
                old_expiry,
                b"token-old",
            );
            let old = ProductionDurableWriter::open(
                store.clone(),
                old_authority,
                &TakeoverAllowVerifier,
                "production:h4:takeover",
                /*generation*/ 1,
            )
            .await
            .expect("old writer");
            old.admit("occurrence:takeover", "destination.write", "{\"value\":1}")
                .await
                .expect("admission");
            old.mark_indeterminate("occurrence:takeover", "ack-lost")
                .await
                .expect("indeterminate");
            drop(old);

            let before_expiry = store
                .inspect_local_lease_head("production:h4:takeover")
                .await
                .expect("active predecessor inspection");
            assert_eq!(before_expiry.disposition, LocalLeaseHeadDisposition::Active);
            crate::cognitive_test_support::advance_lease_test_unix_seconds_to(old_expiry);
            let at_expiry = store
                .inspect_local_lease_head("production:h4:takeover")
                .await
                .expect("expired predecessor inspection");
            assert_eq!(
                at_expiry.disposition,
                LocalLeaseHeadDisposition::ExpiredActive
            );
            assert_eq!(at_expiry.head, before_expiry.head);

            let new_authority = authority_for(
                owner,
                b"grant-new",
                /*authority_epoch*/ 9,
                /*owner_epoch*/ 41,
                now_unix_seconds().expect("clock") + 3_600,
                b"token-new",
            );
            let successor = ProductionDurableWriter::open(
                store,
                new_authority,
                &TakeoverAllowVerifier,
                "production:h4:takeover",
                /*generation*/ 2,
            )
            .await
            .expect("successor writer");
            assert_eq!(successor.generation(), 2);
            assert_eq!(
                successor
                    .status("occurrence:takeover")
                    .await
                    .expect("inherited status"),
                LocalOutcomeState::Indeterminate
            );

            let retained = successor
                .reconcile(
                    "occurrence:takeover",
                    LocalReconcileOutcome::StillIndeterminate,
                )
                .await
                .expect("successor retains unknown outcome");
            assert_eq!(retained.state, LocalOutcomeState::Indeterminate);
            assert!(matches!(
                successor.release().await,
                Err(ProductionWriterError::Local(
                    LocalLeaseOutboxError::IllegalTransition(_)
                ))
            ));

            let settled = successor
                .reconcile("occurrence:takeover", LocalReconcileOutcome::Committed)
                .await
                .expect("successor reconciliation");
            assert_eq!(settled.state, LocalOutcomeState::Committed);
            assert_eq!(
                successor
                    .status("occurrence:takeover")
                    .await
                    .expect("terminal status"),
                LocalOutcomeState::Committed
            );
            successor
                .release()
                .await
                .expect("settled inherited occurrence permits ordinary release");
        })
        .await;
    }
}

#[cfg(all(test, unix))]
mod final_use_dispatch_tests {
    use super::*;
    use codex_hepta_contracts::FinalUseGrant;
    use codex_hepta_contracts::FinalUseRevocations;
    use codex_hepta_operations::OperationIntentV1;
    use codex_hepta_paths::HeptaFleetRoot;
    use codex_hepta_types::Digest32;
    use codex_hepta_types::StableId;
    use ed25519_dalek::Signer;
    use ed25519_dalek::SigningKey;
    use std::collections::BTreeSet;
    use std::os::unix::fs::PermissionsExt;
    use std::sync::atomic::AtomicUsize;
    use std::sync::atomic::Ordering;
    use tempfile::TempDir;

    type FixtureResult<T> = Result<T, Box<dyn std::error::Error>>;

    pub(super) async fn store(temp: &TempDir) -> FixtureResult<CognitiveStore> {
        let root = temp.path().join("fleet-final-use");
        std::fs::create_dir_all(&root)?;
        let fleet = HeptaFleetRoot::parse(root.canonicalize()?)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2cff")?;
        Ok(CognitiveStore::open(&fleet.layout().agent(&agent)).await?)
    }

    pub(super) struct FinalUseVerifier;

    impl ProductionAuthorityVerifier for FinalUseVerifier {
        fn verify(
            &self,
            _authority: &ProductionAuthorityLease,
            _expected_agent: &AgentId,
        ) -> Result<(), String> {
            Ok(())
        }
    }

    #[derive(Debug)]
    struct CountingTarget {
        calls: AtomicUsize,
        destination: String,
    }

    impl CountingTarget {
        fn new(destination: &str) -> Self {
            Self {
                calls: AtomicUsize::new(0),
                destination: destination.to_string(),
            }
        }

        fn calls(&self) -> usize {
            self.calls.load(Ordering::SeqCst)
        }
    }

    impl ProductionOutboxTarget for CountingTarget {
        fn dispatch<'a>(
            &'a self,
            _request: ProductionDispatchRequest,
        ) -> ProductionDispatchFuture<'a> {
            self.calls.fetch_add(1, Ordering::SeqCst);
            Box::pin(async {
                ProductionTargetOutcome::Committed {
                    receipt: "target:committed".to_string(),
                }
            })
        }
    }

    impl FinalUseProductionOutboxTarget for CountingTarget {
        fn destination_id(&self) -> &str {
            &self.destination
        }
    }

    fn bound_operation(
        owner: &AgentId,
        operation_id: &str,
        destination: &str,
        payload: &str,
    ) -> FixtureResult<OperationIntentV1> {
        Ok(OperationIntentV1::new(
            StableId::new(operation_id)?,
            StableId::new(owner.as_str())?,
            StableId::new(destination)?,
            Digest32::of_bytes(payload.as_bytes()),
            Digest32::of_bytes(b"scope:production-test"),
            codex_hepta_types::Generation::new(/*value*/ 1)?,
            /*expected_predecessor*/ None,
        )?)
    }

    pub(super) fn production_authority(owner: AgentId) -> FixtureResult<ProductionAuthorityLease> {
        Ok(ProductionAuthorityLease::from_verified_parts(
            owner,
            Sha256Digest::for_bytes(b"production-grant"),
            /*authority_epoch*/ 31,
            /*owner_epoch*/ 41,
            now_unix_seconds()? + 3_600,
            ProductionAuthorityToken::from_verified_bytes(b"production-token".to_vec())?,
        )?)
    }

    pub(super) fn test_nonce(label: &str) -> FixtureResult<[u8; 32]> {
        let now_nanos = SystemTime::now().duration_since(UNIX_EPOCH)?.as_nanos();
        let material = format!("{label}:{now_nanos}:{}", std::process::id());
        let digest = <sha2::Sha256 as sha2::Digest>::digest(material.as_bytes());
        Ok(digest.into())
    }

    pub(super) fn signed_final_use(
        issuer: &SigningKey,
        binding: FinalUseBinding,
        grant_id: &str,
        nonce: [u8; 32],
    ) -> FixtureResult<SignedFinalUseGrant> {
        let now_ms = SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis() as u64;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "final-use-owner".to_string(),
            authority_epoch: 71,
            grant_id: grant_id.to_string(),
            nonce,
            binding,
            not_before_unix_ms: now_ms.saturating_sub(1_000),
            expires_at_unix_ms: now_ms + 30_000,
        };
        let signature = issuer.sign(&grant.signing_bytes()?).to_bytes().to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }

    #[derive(Debug, Default)]
    struct UnavailableObserver {
        observed: std::sync::Mutex<Vec<String>>,
        dispatches: AtomicUsize,
    }

    impl ProductionOutboxTarget for UnavailableObserver {
        fn dispatch<'a>(
            &'a self,
            _request: ProductionDispatchRequest,
        ) -> ProductionDispatchFuture<'a> {
            self.dispatches.fetch_add(1, Ordering::SeqCst);
            Box::pin(async {
                ProductionTargetOutcome::Indeterminate {
                    reason: "fixture outcome pending".to_string(),
                }
            })
        }
    }

    impl FinalUseProductionOutboxTarget for UnavailableObserver {
        fn destination_id(&self) -> &str {
            "destination:cognitive-store"
        }

        fn observe_terminal<'a>(
            &'a self,
            request: &'a ProductionDispatchRequest,
        ) -> ProductionTerminalObservationFuture<'a> {
            let Ok(mut observed) = self.observed.lock() else {
                return Box::pin(async {
                    ProductionTerminalObservation::Unavailable {
                        reason: "observer fixture lock was poisoned".to_string(),
                    }
                });
            };
            observed.push(request.occurrence_key.clone());
            Box::pin(async {
                ProductionTerminalObservation::Unavailable {
                    reason: "fixture observer unavailable".to_string(),
                }
            })
        }
    }

    #[tokio::test]
    async fn repeated_reconciliation_visits_later_indeterminate_operations() -> FixtureResult<()> {
        let temp = TempDir::new()?;
        let store = store(&temp).await?;
        let owner = store.owner_agent_id().clone();
        let writer = ProductionDurableWriter::open(
            store,
            production_authority(owner.clone())?,
            &FinalUseVerifier,
            "production:h4:reconcile-fairness",
            /*generation*/ 1,
        )
        .await?;

        let authority_dir = temp.path().join("final-use-authority");
        std::fs::create_dir(&authority_dir)?;
        std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))?;
        let issuer = SigningKey::from_bytes(&[83; 32]);
        let final_use = FinalUseAuthority::open_state_dir(
            &authority_dir,
            "final-use-owner".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )?;
        let target = Arc::new(UnavailableObserver::default());
        let dispatcher = ProductionFinalUseOutboxDispatcher::attach(final_use, target.clone());
        let occurrences = ["occurrence:fairness:a", "occurrence:fairness:b"];
        let payload = r#"{"fact":"fixture"}"#;
        for key in occurrences {
            let queued = writer
                .prepare_operation(
                    bound_operation(&owner, key, target.destination_id(), payload)?,
                    "memory.write",
                    payload,
                )
                .await?;
            let binding = writer
                .final_use_binding(&queued, target.destination_id())
                .await?;
            let grant = signed_final_use(&issuer, binding.clone(), key, test_nonce(key)?)?;
            let outcome = dispatcher
                .dispatch(&writer, &grant, &binding, queued)
                .await?;
            assert_eq!(outcome.state, LocalOutcomeState::Indeterminate);
        }

        assert_eq!(dispatcher.reconcile(&writer, /*limit*/ 1).await?, 0);
        assert_eq!(dispatcher.clone().reconcile(&writer, /*limit*/ 1).await?, 0);
        assert_eq!(dispatcher.reconcile(&writer, /*limit*/ 3).await?, 0);

        let observed = target
            .observed
            .lock()
            .map_err(|_| std::io::Error::other("observer fixture lock was poisoned"))?
            .clone();
        assert_eq!(
            observed,
            [
                occurrences[0],
                occurrences[1],
                occurrences[0],
                occurrences[1]
            ]
        );
        assert_eq!(target.dispatches.load(Ordering::SeqCst), 2);
        for key in occurrences {
            assert_eq!(writer.status(key).await?, LocalOutcomeState::Indeterminate);
        }
        Ok(())
    }

    #[tokio::test]
    async fn final_use_is_consumed_at_target_entry_and_binding_mismatch_never_calls_target()
    -> FixtureResult<()> {
        let temp = TempDir::new().expect("temp");
        let store = store(&temp).await?;
        let owner = store.owner_agent_id().clone();
        let writer = ProductionDurableWriter::open(
            store,
            production_authority(owner.clone())?,
            &FinalUseVerifier,
            "production:h4:final-use",
            /*generation*/ 1,
        )
        .await
        .expect("writer");

        let authority_dir = temp.path().join("final-use-authority");
        std::fs::create_dir(&authority_dir).expect("authority dir");
        std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))
            .expect("authority permissions");
        let issuer = SigningKey::from_bytes(&[83; 32]);
        let final_use = FinalUseAuthority::open_state_dir(
            &authority_dir,
            "final-use-owner".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("final-use authority");
        let target = Arc::new(CountingTarget::new("destination:cognitive-store"));
        let dispatcher =
            ProductionFinalUseOutboxDispatcher::attach(final_use.clone(), target.clone());

        let payload_one = "{\"fact\":\"one\"}";
        let queued = writer
            .prepare_operation(
                bound_operation(
                    &owner,
                    "occurrence:final-use:1",
                    target.destination_id(),
                    payload_one,
                )?,
                "memory.write",
                payload_one,
            )
            .await
            .expect("queued");
        let binding = writer
            .final_use_binding(&queued, target.destination_id())
            .await
            .expect("canonical final-use binding");
        let signed = signed_final_use(
            &issuer,
            binding.clone(),
            "final-use-good",
            test_nonce("final-use-good")?,
        )?;
        let dispatched = dispatcher
            .dispatch(&writer, &signed, &binding, queued)
            .await
            .expect("authorized dispatch");
        assert_eq!(dispatched.state, LocalOutcomeState::Committed);
        assert_eq!(target.calls(), 1);

        let payload_two = "{\"fact\":\"two\"}";
        let queued_bad = writer
            .prepare_operation(
                bound_operation(
                    &owner,
                    "occurrence:final-use:2",
                    target.destination_id(),
                    payload_two,
                )?,
                "memory.write",
                payload_two,
            )
            .await
            .expect("second queued");
        let mut bad_binding = writer
            .final_use_binding(&queued_bad, target.destination_id())
            .await
            .expect("canonical bad-case binding");
        bad_binding.destination_id = "destination:substituted".to_string();
        let bad_signed = signed_final_use(
            &issuer,
            bad_binding.clone(),
            "final-use-bad-destination",
            test_nonce("final-use-bad-destination")?,
        )?;
        assert!(matches!(
            dispatcher
                .dispatch(&writer, &bad_signed, &bad_binding, queued_bad.clone())
                .await,
            Err(ProductionWriterError::FinalUse(
                FinalUseError::BindingMismatch
            ))
        ));
        assert_eq!(
            target.calls(),
            1,
            "mismatched destination never enters target"
        );
        assert_eq!(
            writer
                .status("occurrence:final-use:2")
                .await
                .expect("queued status"),
            LocalOutcomeState::Queued,
            "preflight binding rejection happens before durable dispatch claim"
        );

        // Preflight rejection did not consume the owner-signed nonce.
        let token = final_use
            .claim(&bad_signed, &bad_binding)
            .expect("nonce remains unused");
        drop(token);
        Ok(())
    }

    #[tokio::test]
    async fn durable_dispatch_claim_is_idempotent_and_renewable_before_entry() -> FixtureResult<()>
    {
        let temp = TempDir::new().expect("temp");
        let store = store(&temp).await?;
        let owner = store.owner_agent_id().clone();
        let writer = ProductionDurableWriter::open(
            store,
            production_authority(owner.clone())?,
            &FinalUseVerifier,
            "production:h4:claim-lease",
            /*generation*/ 1,
        )
        .await
        .expect("writer");
        let payload = "{\"fact\":\"claim-lease\"}";
        let queued = writer
            .prepare_operation(
                bound_operation(
                    &owner,
                    "occurrence:claim-lease",
                    "destination:cognitive-store",
                    payload,
                )?,
                "memory.write",
                payload,
            )
            .await
            .expect("queued");

        let first = writer
            .claim_dispatch_lease(&queued, /*lease_duration_ms*/ 1_000)
            .await
            .expect("first claim");
        let replay = writer
            .claim_dispatch_lease(&queued, /*lease_duration_ms*/ 1_000)
            .await
            .expect("same-owner claim replay");
        assert_eq!(replay, first);

        let renewed = writer
            .renew_dispatch_claim(&first, /*lease_duration_ms*/ 2_000)
            .await
            .expect("renewed claim");
        assert_eq!(renewed.attempt, 1);
        assert!(renewed.lease_expires_at_unix_ms > first.lease_expires_at_unix_ms);
        assert_ne!(renewed.claim_sha256, first.claim_sha256);
        Ok(())
    }

    #[tokio::test]
    async fn queued_identity_survives_owner_handoff_and_dispatches_once_under_new_final_use()
    -> FixtureResult<()> {
        let temp = TempDir::new().expect("temp");
        let store = store(&temp).await?;
        let owner = store.owner_agent_id().clone();
        let old = ProductionDurableWriter::open(
            store.clone(),
            production_authority(owner.clone())?,
            &FinalUseVerifier,
            "production:h4:queued-handoff",
            /*generation*/ 1,
        )
        .await
        .expect("old writer");
        let handoff_payload = "{\"fact\":\"handoff\"}";
        let queued = old
            .prepare_operation(
                bound_operation(
                    &owner,
                    "occurrence:queued-handoff",
                    "destination:cognitive-store",
                    handoff_payload,
                )?,
                "memory.write",
                handoff_payload,
            )
            .await
            .expect("queued");
        assert_eq!(queued.inherited_from_generation, None);
        let old_claim = old
            .claim_dispatch_lease(&queued, /*lease_duration_ms*/ 1)
            .await
            .expect("old generation claim");
        assert_eq!(old_claim.attempt, 1);
        let expiry = old.authority().lease_expires_at_unix_seconds;
        old.lease
            .expire_lease_at_unix_seconds(expiry)
            .await
            .expect("explicit timeout terminalization");
        drop(old);
        tokio::time::sleep(std::time::Duration::from_millis(60)).await;

        let next_authority = ProductionAuthorityLease::from_verified_parts(
            owner.clone(),
            Sha256Digest::for_bytes(b"production-grant-next"),
            /*authority_epoch*/ 31,
            /*owner_epoch*/ 42,
            now_unix_seconds()? + 7_200,
            ProductionAuthorityToken::from_verified_bytes(b"production-token-next".to_vec())
                .expect("token"),
        )
        .expect("next authority");
        let successor = ProductionDurableWriter::open(
            store,
            next_authority,
            &FinalUseVerifier,
            "production:h4:queued-handoff",
            /*generation*/ 2,
        )
        .await
        .expect("successor writer");
        let inherited = successor
            .recover_inherited_queued("occurrence:queued-handoff")
            .await
            .expect("recover inherited")
            .expect("queued predecessor row");
        assert_eq!(inherited.inherited_from_generation, Some(1));
        assert_eq!(inherited.event_id, queued.event_id);
        assert_eq!(inherited.outbox_id, queued.outbox_id);

        let authority_dir = temp.path().join("final-use-handoff");
        std::fs::create_dir(&authority_dir).expect("authority dir");
        std::fs::set_permissions(&authority_dir, std::fs::Permissions::from_mode(0o700))
            .expect("authority permissions");
        let issuer = SigningKey::from_bytes(&[84; 32]);
        let final_use = FinalUseAuthority::open_state_dir(
            &authority_dir,
            "final-use-owner".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 71,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )
        .expect("final-use authority");
        let target = Arc::new(CountingTarget::new("destination:cognitive-store"));
        let dispatcher = ProductionFinalUseOutboxDispatcher::attach(final_use, target.clone());
        let binding = successor
            .final_use_binding(&inherited, target.destination_id())
            .await
            .expect("canonical handoff binding");
        let signed = signed_final_use(
            &issuer,
            binding.clone(),
            "final-use-handoff",
            test_nonce("final-use-handoff")?,
        )?;
        let result = dispatcher
            .dispatch(&successor, &signed, &binding, inherited)
            .await
            .expect("successor dispatch");
        assert_eq!(result.state, LocalOutcomeState::Committed);
        assert_eq!(target.calls(), 1);
        assert_eq!(
            successor
                .status("occurrence:queued-handoff")
                .await
                .expect("terminal status"),
            LocalOutcomeState::Committed
        );
        let counts = successor.lease.snapshot_counts().await.expect("counts");
        assert_eq!(
            counts.outbox_rows, 1,
            "handoff reuses one durable outbox identity"
        );
        let max_attempt: i64 = sqlx::query_scalar(
            "SELECT MAX(attempt) FROM cognitive_operation_dispatch_claims
             WHERE operation_id = 'occurrence:queued-handoff'",
        )
        .fetch_one(&successor.store.pool)
        .await
        .expect("claim attempt");
        assert_eq!(
            max_attempt, 2,
            "successor takeover must advance the durable dispatch attempt"
        );
        let (generation, payload): (i64, String) = sqlx::query_as(
            "SELECT generation, payload_json FROM cognitive_local_events
             WHERE occurrence_key = 'occurrence:queued-handoff'
               AND event_kind = 'reconcile_committed'",
        )
        .fetch_one(&successor.store.pool)
        .await?;
        let expected = serde_json::json!({
            "schema_version": 1,
            "namespace": "production_terminal_observation",
            "lease_id": result.request.lease_id,
            "operation_id": result.request.occurrence_key,
            "destination_id": result.request.operation_destination_id,
            "operation_semantic_sha256": result.request.operation_semantic_sha256,
            "payload_sha256": result.request.payload_sha256,
            "operation_digest": result.request.operation_digest,
            "observation": {
                "disposition": "committed",
                "receipt": "target:committed",
            },
        });
        pretty_assertions::assert_eq!(
            (
                generation,
                serde_json::from_str::<serde_json::Value>(&payload)?
            ),
            (2, expected)
        );
        successor
            .release()
            .await
            .expect("settled inherited dispatch permits ordinary release");
        Ok(())
    }
}

#[cfg(all(test, unix))]
#[path = "production_notes_pre_entry_tests.rs"]
mod notes_pre_entry_tests;
