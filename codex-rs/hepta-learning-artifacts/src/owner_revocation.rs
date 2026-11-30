//! Registry-scope administrative revocation by the existing CURRENT authority.
//!
//! This path never authenticates an independent evaluator or activates a model.
//! It accepts one Revoke, derives the successor from the real owner, and keeps
//! pending revocations mutually exclusive with registration publications.

use super::*;
use crate::RegistryAppendDisposition;
use crate::StateChange;

#[path = "owner_revocation_codec.rs"]
mod codec;
#[path = "owner_revocation_store.rs"]
mod store;

use codec::Checkpoint;
use codec::Phase;
use store::HeadTime;

pub(super) use store::receipt_for_head;

/// The event ID is the revoke-operation identity, committed by the head signature.
/// `evaluator_id` must name the actual verified CURRENT signer; it is not a new
/// evaluator credential. The existing producer-self-evaluation refusal applies.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerRevocationRequestV1 {
    pub change: StateChange,
    pub signed_current_head: SignedCurrentArtifactHeadV1,
}

/// A durable operation receipt. Eligibility still requires a fresh CURRENT read.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactOwnerRevocationReceiptV1 {
    pub event_id: StableId,
    pub predecessor_head: Digest32,
    pub registry_receipt: RegistrySnapshotReceipt,
    pub witness_receipt: RegistryHeadWitnessReceipt,
    pub acknowledged_at: u64,
    pub authority: AuthorityPosture,
}

impl LearningArtifactOwnerHost {
    /// Publish exactly one administrative Revoke under the existing writer fence.
    ///
    /// `now` comes from the trusted host clock. Every call, including an exact
    /// acknowledged retry, rechecks the current lease, trust and signed-head
    /// validity. An expired or revoked authorization cannot resume from metadata.
    /// No payload, admission, withdrawal registry or selected model is changed.
    pub fn publish_revocation(
        &mut self,
        request: ArtifactOwnerRevocationRequestV1,
        now: u64,
    ) -> Result<ArtifactOwnerRevocationReceiptV1, ArtifactOwnerHostError> {
        let (mut checkpoint, staged) = self.prepare_revocation(&request, now)?;
        if checkpoint.phase == Phase::Acknowledged {
            // A prior acknowledgement may have returned an uncertain sync.
            // Reconcile the exact file and directory without republishing CURRENT.
            checkpoint.persist(&self.root)?;
            return checkpoint.receipt();
        }
        checkpoint.persist(&self.root)?;
        self.persist_revocation_registry(&mut checkpoint, &staged)?;
        self.persist_revocation_head(&mut checkpoint, now)?;
        self.acknowledge_revocation(&mut checkpoint, now)?;
        checkpoint.receipt()
    }

    /// Inspect the one pending revoke identity without granting resume authority.
    pub fn pending_revocation(&self) -> Result<Option<StableId>, ArtifactOwnerHostError> {
        Ok(codec::scan(&self.root)?
            .into_iter()
            .find(|value| value.phase != Phase::Acknowledged)
            .map(|value| value.request.change.event_id))
    }

    pub(crate) fn require_no_pending_revocation(&self) -> Result<(), ArtifactOwnerHostError> {
        if self.pending_revocation()?.is_some() {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        Ok(())
    }

    fn prepare_revocation(
        &self,
        request: &ArtifactOwnerRevocationRequestV1,
        now: u64,
    ) -> Result<(Checkpoint, ArtifactRegistry), ArtifactOwnerHostError> {
        // Do not use require_current_writer here: that guard deliberately blocks
        // every old publication stage while this exact operation is pending.
        let lease = self.verifier.verify_writer_lease(&self.lease, now)?;
        if !self.recovery_required_operations()?.is_empty() {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        let checkpoints = codec::scan(&self.root)?;
        if checkpoints.iter().any(|value| {
            value.phase != Phase::Acknowledged
                && value.request.change.event_id != request.change.event_id
        }) {
            return Err(ArtifactOwnerHostError::Indeterminate);
        }
        let existing = checkpoints
            .into_iter()
            .find(|value| value.request.change.event_id == request.change.event_id);
        let (view, current) = self.store_reader().current_registry_view(now)?;
        if let Some(checkpoint) = existing {
            if checkpoint.request != *request {
                return Err(ArtifactOwnerHostError::IdentityConflict);
            }
            let staged = store::prove(
                &self.root,
                &self.verifier,
                &checkpoint,
                HeadTime::Current(now),
            )?;
            if checkpoint.phase == Phase::Acknowledged {
                store::require_head_file(&self.root, &self.verifier, &request.signed_current_head)?;
                if !view.registry().records().starts_with(staged.records()) {
                    return Err(ArtifactOwnerHostError::CurrentHeadRollback);
                }
            } else if current.signed != request.signed_current_head
                && (checkpoint.phase >= Phase::HeadDurable
                    || current.signed != checkpoint.predecessor)
            {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
            return Ok((checkpoint, staged));
        }
        let previous_receipt = view.receipt();
        let (staged, registry_receipt, witness_receipt) = store::preview(
            &self.verifier,
            &current.signed,
            view.registry().clone(),
            request,
            HeadTime::Current(now),
        )?;
        let checkpoint = Checkpoint {
            request: request.clone(),
            predecessor: current.signed,
            previous_receipt,
            registry_receipt,
            witness_receipt,
            original_writer_lease_digest: lease.lease_digest,
            phase: Phase::Prepared,
            acknowledged_at: None,
        };
        Ok((checkpoint, staged))
    }

    fn persist_revocation_registry(
        &self,
        checkpoint: &mut Checkpoint,
        staged: &ArtifactRegistry,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase == Phase::Prepared {
            store::ensure_snapshot(&self.root, staged, checkpoint.registry_receipt)?;
            checkpoint.phase = Phase::RegistryDurable;
            checkpoint.persist(&self.root)?;
        }
        Ok(())
    }

    fn persist_revocation_head(
        &self,
        checkpoint: &mut Checkpoint,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase == Phase::RegistryDurable {
            store::ensure_head_files(self, checkpoint, now)?;
            checkpoint.phase = Phase::HeadDurable;
            checkpoint.persist(&self.root)?;
        }
        Ok(())
    }

    fn acknowledge_revocation(
        &self,
        checkpoint: &mut Checkpoint,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.verifier.verify_writer_lease(&self.lease, now)?;
        let (view, current) = self.store_reader().current_registry_view(now)?;
        if checkpoint.phase != Phase::HeadDurable
            || current.signed != checkpoint.request.signed_current_head
            || view.receipt() != checkpoint.registry_receipt
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        checkpoint.phase = Phase::Acknowledged;
        checkpoint.acknowledged_at = Some(now);
        checkpoint.persist(&self.root)
    }
}

#[cfg(test)]
#[path = "owner_revocation_tests.rs"]
mod tests;
