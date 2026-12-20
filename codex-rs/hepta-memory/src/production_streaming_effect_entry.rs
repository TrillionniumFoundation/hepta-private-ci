//! One-shot handoff from the existing durable writer to an asynchronous effect.
//!
//! This is a child of `production_writer`: it reuses that writer's operation
//! ledger, dispatch claim, lease and FinalUse authority. It owns no second
//! outbox. Dropping a prepared entry leaves the original operation
//! indeterminate; a transport acknowledgement never makes it committed.

use codex_hepta_contracts::FinalUseEffectGuard;
use std::sync::Arc;

use super::effect_observation::EffectEntryPhase;
#[path = "production_streaming_bound_entry.rs"]
mod owned_bound;
use super::DurableDispatchClaim;
use super::ProductionCurrentLeaseGuard;
use super::ProductionEffectObservation;
use owned_bound::StreamingBoundEffectEntry;

use super::FinalUseAuthority;
use super::FinalUseBinding;
use super::LocalLeaseOutboxError;
use super::LocalOutcomeState;
use super::PRODUCTION_DISPATCH_CLAIM_LEASE_MS;
use super::PRODUCTION_DURABLE_WRITER_NAMESPACE;
use super::PRODUCTION_DURABLE_WRITER_SCHEMA_VERSION;
use super::ProductionDispatchRequest;
use super::ProductionDurableWriter;
use super::ProductionQueuedReceipt;
use super::ProductionWriterError;
use super::SignedFinalUseGrant;
use super::now_unix_ms;
use super::operation_claims;
use super::operation_digest;
use super::verify_final_use_dispatch_binding;

/// The embedding host's final, synchronous Fleet/turn/queue fence.
///
/// Implementations must validate the exact request, cancellation and deadline,
/// and invoke `enter` exactly once while holding the original owner's
/// cancellation/lifecycle lock. The callback claims the signed grant and
/// consumes the real FinalUse token inside that synchronous critical section.
/// Returned guards retain any asynchronous owner lease; no application await
/// precedes physical entry.
/// There is deliberately no permissive default or production fixture.
pub trait ProductionEntryCurrentness: Send + Sync {
    fn enter(
        &self,
        request: &ProductionDispatchRequest,
        enter: &mut dyn FnMut() -> Result<(), ProductionWriterError>,
    ) -> Result<Box<dyn Send>, ProductionWriterError>;
}

/// Non-cloneable handoff for one already durably claimed operation.
///
/// The retained writer shares its original lock and authority. This value is
/// neither serializable nor a replacement operation on recovery. The retained
/// signed grant has not yet claimed a FinalUse nonce.
#[must_use = "dropping an entry leaves the original operation indeterminate"]
pub struct ProductionEffectEntry {
    writer: ProductionDurableWriter,
    request: ProductionDispatchRequest,
    expected: FinalUseBinding,
    final_use: FinalUseAuthority,
    signed: Option<SignedFinalUseGrant>,
    claim: DurableDispatchClaim,
    dispatch_claim_event_id: String,
    lease: ProductionCurrentLeaseGuard,
    phase: Arc<EffectEntryPhase>,
}

/// A prepared entry whose exact durable cut is held through real observation.
///
/// Field order ensures an abandoned managed cut is fenced before releasing the
/// original active-effect count or the owner's asynchronous lifetime permit.
#[must_use = "retain this value until the complete effect observation is known"]
pub struct ProductionReadyEffectEntry {
    bound: Option<StreamingBoundEffectEntry>,
    active: Option<FinalUseEffectGuard>,
    currentness: Option<Box<dyn Send>>,
    entry_attempted: bool,
    entry: ProductionEffectEntry,
}

/// Borrow the retained entry across the actual synchronous-send transport.
///
/// Dropping this borrow releases no authority or SQLite cut. The owning ready
/// entry must survive headers and continue through the complete stream.
#[must_use = "retain this borrow through the actual transport entry"]
pub struct ProductionEnteredEffect<'a> {
    _ready: &'a mut ProductionReadyEffectEntry,
}

/// Owned lifetime retained through settlement after a known completed boundary.
///
/// This value cannot authorize an entry or stand in for terminal evidence.
/// Its only settlement use is with the observation paired with the same entry.
#[must_use = "move the completion fence into the task that owns settlement"]
pub struct ProductionEffectCompletionFence {
    pub(super) writer: ProductionDurableWriter,
    pub(super) phase: Arc<EffectEntryPhase>,
    _active: Option<FinalUseEffectGuard>,
    _currentness: Option<Box<dyn Send>>,
    _lease: ProductionCurrentLeaseGuard,
}

impl ProductionEffectEntry {
    pub fn request(&self) -> &ProductionDispatchRequest {
        &self.request
    }

    /// Recheck the live writer and original indeterminate operation after all
    /// asynchronous preparation. The returned value still requires `enter`.
    pub async fn revalidate(self) -> Result<ProductionReadyEffectEntry, ProductionWriterError> {
        self.writer.verify_current_authority().await?;
        if self.writer.status(&self.request.occurrence_key).await?
            != LocalOutcomeState::Indeterminate
        {
            return Err(ProductionWriterError::StaleReceipt);
        }
        let bound = StreamingBoundEffectEntry::open(
            &self.writer,
            &self.claim,
            &self.request,
            &self.dispatch_claim_event_id,
        )
        .await?;
        Ok(ProductionReadyEffectEntry {
            bound,
            active: None,
            currentness: None,
            entry_attempted: false,
            entry: self,
        })
    }
}

impl ProductionReadyEffectEntry {
    /// Claim the original nonce at the host's final synchronous entry.
    ///
    /// The current owner and the full entered-claim TTL are checked before the
    /// claim and again after the original active-effect guard is acquired.
    /// No application await may be inserted between this call and transport.
    pub fn enter<'a>(
        &'a mut self,
        currentness: &dyn ProductionEntryCurrentness,
    ) -> Result<ProductionEnteredEffect<'a>, ProductionWriterError> {
        if std::mem::replace(&mut self.entry_attempted, true) {
            return Err(ProductionWriterError::Invalid(
                "the original entry boundary has already been attempted".to_owned(),
            ));
        }
        let entry = &mut self.entry;
        let active = &mut self.active;
        let guard = currentness.enter(&entry.request, &mut || {
            let _lifetime = entry.writer.lifecycle.lock_open()?;
            entry
                .writer
                .authority
                .validate_for_agent(entry.writer.store.owner_agent_id())?;
            let verifier = entry
                .writer
                .live_verifier
                .as_ref()
                .ok_or(ProductionWriterError::LiveVerifierRequired)?;
            verifier
                .verify(&entry.writer.authority, entry.writer.store.owner_agent_id())
                .map_err(ProductionWriterError::AuthorityRejected)?;
            entry.writer.effect_entry_live_check(&entry.claim)?;
            let signed = entry.signed.take().ok_or_else(|| {
                ProductionWriterError::Invalid("entry callback was invoked twice".to_owned())
            })?;
            let final_use: &FinalUseAuthority = &entry.final_use;
            let token = final_use.claim(&signed, &entry.expected)?;
            let entered = final_use.enter_verified_effect_guard(token, &entry.expected)?;
            entry.writer.effect_entry_live_check(&entry.claim)?;
            entry.phase.enter()?;
            *active = Some(entered);
            Ok(())
        })?;
        if active.is_none() {
            return Err(ProductionWriterError::Invalid(
                "host did not consume final-use entry".to_owned(),
            ));
        }
        self.currentness = Some(guard);
        Ok(ProductionEnteredEffect { _ready: self })
    }

    /// Release the original SQLite barrier after the complete bounded effect.
    ///
    /// HTTP callers invoke this only from their validated full-stream terminal
    /// observer, never from headers or an error/EOF path. A runtime caller must
    /// have actually consumed this entry and completed its original bounded
    /// transport observation; this does not assert that an independently
    /// running remote workload has completed.
    /// Unknown/cancelled work drops this value without calling completion.
    ///
    /// The returned fence keeps the same active-effect count and owner lease.
    /// Move it into `settle_effect_entry_with_completion` so cancellation of a
    /// waiter cannot release these guards while its owned settlement continues.
    pub async fn complete_entry_boundary(
        self,
    ) -> Result<ProductionEffectCompletionFence, ProductionWriterError> {
        // The task owns every guard before it can wait for the real SQLite
        // rollback acknowledgement. Dropping the caller's JoinHandle cannot
        // release this entry's active-effect or owner lifetime early.
        tokio::spawn(async move { self.complete_entered_boundary_owned().await })
            .await
            .map_err(|error| {
                ProductionWriterError::Durability(format!(
                    "original completed entry boundary task: {error}"
                ))
            })?
    }

    async fn complete_entered_boundary_owned(
        mut self,
    ) -> Result<ProductionEffectCompletionFence, ProductionWriterError> {
        if self.active.is_none() || !self.entry.phase.is_entered() {
            // A prepared handoff is not evidence that physical entry occurred.
            // Retain every owner guard while its refused cut actually drains.
            if let Some(bound) = self.bound.take() {
                bound.refuse_completion().await?;
            }
            return Err(ProductionWriterError::StaleReceipt);
        }
        if let Some(bound) = self.bound.take() {
            bound.release_after_stream_completion().await?;
        }
        Ok(ProductionEffectCompletionFence {
            writer: self.entry.writer,
            phase: self.entry.phase,
            _active: self.active,
            _currentness: self.currentness,
            _lease: self.entry.lease,
        })
    }

    #[cfg(test)]
    pub(crate) async fn install_completion_progress_for_test<F>(
        &mut self,
        callback: F,
    ) -> Result<(), ProductionWriterError>
    where
        F: FnMut() -> bool + Send + 'static,
    {
        self.bound
            .as_mut()
            .ok_or(ProductionWriterError::CheckpointFenced)?
            .install_completion_progress_for_test(callback)
            .await
    }
}

impl ProductionDurableWriter {
    /// Prepare the original operation for one checked streaming/tool entry.
    ///
    /// This uses the same durable transition and owner-local claim as the
    /// ordinary dispatcher. Once it succeeds, a crash, dropped handoff or lost
    /// acknowledgement can only observe/reconcile that operation, never resend.
    pub async fn begin_effect_entry(
        &self,
        final_use: &FinalUseAuthority,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        destination_id: &str,
        receipt: ProductionQueuedReceipt,
    ) -> Result<(ProductionEffectEntry, ProductionEffectObservation), ProductionWriterError> {
        let writer = self.clone();
        let final_use = final_use.clone();
        let signed = signed.clone();
        let expected = expected.clone();
        let destination_id = destination_id.to_string();
        tokio::spawn(async move {
            writer
                .prepare_effect_entry(final_use, signed, expected, destination_id, receipt)
                .await
        })
        .await
        .map_err(|error| {
            ProductionWriterError::Durability(format!("effect preparation task: {error}"))
        })?
    }

    async fn prepare_effect_entry(
        &self,
        final_use: FinalUseAuthority,
        signed: SignedFinalUseGrant,
        expected: FinalUseBinding,
        destination_id: String,
        receipt: ProductionQueuedReceipt,
    ) -> Result<(ProductionEffectEntry, ProductionEffectObservation), ProductionWriterError> {
        let lease = self.acquire_current_lease().await?;
        self.validate_queued_receipt(&receipt)?;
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
                    | LocalLeaseOutboxError::CasConflict(_) => ProductionWriterError::StaleReceipt,
                    other => ProductionWriterError::Local(other),
                })?;
        }
        let operation = self
            .lease
            .verify_operation_dispatch_binding(&receipt.occurrence_key, &destination_id)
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
            operation_digest: operation_digest(&self.authority, &receipt, &operation),
        };
        super::operation_resolver::require_original_streaming_request(&request)?;
        verify_final_use_dispatch_binding(
            self.store.owner_agent_id(),
            &destination_id,
            &operation.scope_sha256,
            &request,
            &expected,
        )?;
        let owner_claim = self
            .claim_dispatch_lease(&receipt, PRODUCTION_DISPATCH_CLAIM_LEASE_MS)
            .await?;
        let dispatch_claim_event_id = match receipt.inherited_from_generation {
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
        .event_id;
        let entered_claim =
            operation_claims::mark_entered(&self.store, &owner_claim, now_unix_ms()?).await?;
        // The original operation is already indeterminate. Keep the signed
        // grant unclaimed until the final synchronous owner fence; abandoning
        // this handoff must not settle the operation or admit another dispatch.
        let phase = Arc::new(EffectEntryPhase::default());
        let observation = ProductionEffectObservation {
            writer: self.clone(),
            request: request.clone(),
            dispatch_claim_event_id: dispatch_claim_event_id.clone(),
            claim: entered_claim.clone(),
            inherited: receipt.inherited_from_generation.is_some(),
            phase: Arc::clone(&phase),
        };
        Ok((
            ProductionEffectEntry {
                writer: self.clone(),
                request,
                expected,
                final_use,
                signed: Some(signed),
                claim: entered_claim,
                dispatch_claim_event_id,
                lease,
                phase,
            },
            observation,
        ))
    }
}

impl super::ProductionFinalUseOutboxDispatcher {
    /// Whether the registered target uses the original Native receipt protocol.
    /// This observation never grants entry or substitutes for a signed grant.
    pub fn is_original_streaming_destination(&self) -> bool {
        self.target.terminal_receipt_protocol()
            == super::ProductionTerminalReceiptProtocol::OriginalStreamingReceipt
    }

    /// Use this registered destination's existing FinalUse authority for the
    /// original operation; the streaming/native target consumes the handoff.
    pub async fn begin_effect_entry(
        &self,
        writer: &ProductionDurableWriter,
        signed: &SignedFinalUseGrant,
        expected: &FinalUseBinding,
        receipt: ProductionQueuedReceipt,
    ) -> Result<(ProductionEffectEntry, ProductionEffectObservation), ProductionWriterError> {
        if !self.is_original_streaming_destination() {
            return Err(ProductionWriterError::AuthorityRejected(
                "registered destination does not implement the original streaming protocol"
                    .to_owned(),
            ));
        }
        writer
            .begin_effect_entry(
                &self.final_use,
                signed,
                expected,
                self.target.destination_id(),
                receipt,
            )
            .await
    }
}

#[cfg(test)]
#[path = "production_effect_entry_tests.rs"]
mod tests;
