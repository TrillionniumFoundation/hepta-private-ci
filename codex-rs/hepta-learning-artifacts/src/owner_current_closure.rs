//! Historical completion of an already-CURRENT publication without an ACK.
//!
//! A closure is neither a publication receipt nor permission to use an artifact.
//! The complete admission is retained so cold reconciliation can validate the
//! original and closing withdrawal cuts without rolling back the live frontier.

use super::file_boundary::read_terminal_record;
use super::*;

#[path = "owner_current_closure_codec.rs"]
mod codec;
#[path = "owner_terminal_records.rs"]
mod terminal_records;
#[path = "owner_current_closure_validation.rs"]
mod validation;
#[path = "owner_withdrawn_current_closure.rs"]
mod withdrawn;

pub use withdrawn::ArtifactCurrentClosureWithdrawalV1;
pub use withdrawn::ArtifactWithdrawnCurrentClosureV1;

use super::pending_retirement::write_retirement_atomically_or_exact as write_terminal_record;
use codec::decode_current_closure;
use codec::encode_current_closure;

/// An owner-recorded historical disposition, permanently distinct from an ACK.
/// It cannot be submitted as publication, selection, use, or reward authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactCurrentClosureV1 {
    pub checkpoint: ArtifactOwnerPublicationCheckpointV1,
    pub admission: WithdrawalBoundArtifactAdmissionV3,
    pub signed_current_head: SignedCurrentArtifactHeadV1,
    pub witness_receipt: RegistryHeadWitnessReceipt,
    pub owner_trust_digest: Digest32,
    pub storage_binding: Digest32,
    pub closing_writer_lease_digest: Digest32,
    pub original_withdrawal_sequence: u64,
    pub closure_withdrawal_sequence: u64,
    pub closure_withdrawal_head: Digest32,
    pub closed_at: u64,
    pub authority: AuthorityPosture,
}

impl LearningArtifactOwnerHost {
    /// Shared with every original publication effect path. A retained old
    /// transaction cannot acknowledge or republish a closed operation.
    pub(super) fn require_unclosed_operation(
        &self,
        operation: &StableId,
    ) -> Result<(), ArtifactOwnerHostError> {
        if self.current_closure_record(operation)?.is_some()
            || self.withdrawn_current_closure_record(operation)?.is_some()
        {
            return Err(ArtifactOwnerHostError::PublicationClosedWithoutAcknowledgement);
        }
        Ok(())
    }

    pub(crate) fn close_current_after_withdrawal(
        &mut self,
        operation: &StableId,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactCurrentClosureV1, ArtifactOwnerHostError> {
        if !cfg!(unix) {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        self.require_current_writer(now)?;
        self.require_settled_revocations()?;
        self.validate_terminal_inventory()?;
        if let Some(existing) = self.current_closure_record(operation)? {
            if &existing.admission != admission || &existing.signed_current_head != signed {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
            self.validate_current_closure(&existing, withdrawals, storage_binding, now)?;
            self.persist_current_closure(&existing)?;
            return Ok(existing);
        }
        let record = self.prepare_current_closure_record(
            operation,
            admission,
            signed,
            withdrawals,
            storage_binding,
            now,
        )?;
        // The bound is the actual canonical record size. A legal large manifest
        // may not fit this small-record profile; refuse without truncating it.
        encode_current_closure(&record)?;
        self.validate_current_closure(&record, withdrawals, storage_binding, now)?;
        self.require_terminal_record_capacity()?;
        self.persist_current_closure(&record)?;
        Ok(record)
    }

    fn prepare_current_closure_record(
        &self,
        operation: &StableId,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactCurrentClosureV1, ArtifactOwnerHostError> {
        // Both private callers revalidate this Host's immutable signed lease at
        // `now` before reaching this constructor. Reuse its identical identity;
        // this helper constructs evidence and performs no publication effect.
        let writer = &self.verified_lease;
        self.require_unretired_operation(operation)?;
        if admission.validated_manifest.manifest.producer_id != writer.producer_id {
            return Err(ArtifactOwnerHostError::WriterLeaseContext);
        }
        let checkpoint = self
            .recover_publication(operation)?
            .ok_or(ArtifactOwnerHostError::CheckpointMissing)?
            .checkpoint;
        if !matches!(
            checkpoint.phase,
            ArtifactPublicationPhaseV1::RegistryDurable
                | ArtifactPublicationPhaseV1::WitnessDurable
        ) || checkpoint.acknowledged_at.is_some()
        {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        let current = self
            .discover_current_head(now)?
            .ok_or(ArtifactOwnerHostError::CurrentClosureNotPermitted)?;
        if &current.signed != signed {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        let frontier = withdrawals.snapshot();
        let original_withdrawal_sequence = frontier
            .records()
            .iter()
            .position(|record| record.predecessor_chain_digest == checkpoint.withdrawal_head_digest)
            .and_then(|position| u64::try_from(position).ok())
            .ok_or(ArtifactOwnerHostError::CurrentClosureFrontierConflict)?;
        let encoded_witness = encode_head_witness(&signed.witness, storage_binding)?;
        Ok(ArtifactCurrentClosureV1 {
            checkpoint,
            admission: admission.clone(),
            signed_current_head: signed.clone(),
            witness_receipt: RegistryHeadWitnessReceipt {
                binding: storage_binding,
                witness_digest: current.witness_digest,
                file_digest: Digest32::of_bytes(&encoded_witness),
                encoded_bytes: encoded_witness.len(),
            },
            owner_trust_digest: self.trust_digest(),
            storage_binding,
            closing_writer_lease_digest: writer.lease_digest,
            original_withdrawal_sequence,
            closure_withdrawal_sequence: u64::try_from(frontier.records().len())
                .map_err(|_| ArtifactOwnerHostError::Capacity)?,
            closure_withdrawal_head: frontier.head_digest,
            closed_at: now,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    /// Finish historical dispositions under the original lifetime OS lock and
    /// exclusive Host borrow. A visible canonical file alone is not a sync ACK.
    pub(crate) fn reconcile_current_closures(
        &mut self,
        pending: Vec<ArtifactOwnerPublicationCheckpointV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        // Startup must retain pending revocations as recovery fences. Validate
        // and resync only exact historical closures here; fresh closure and
        // publication entrances still require settled revocations.
        self.validate_terminal_inventory()?;
        let mut closed = std::collections::BTreeSet::new();
        for entry in fs::read_dir(self.root.join("transactions"))? {
            let entry = entry?;
            if entry.path().extension().and_then(|value| value.to_str()) != Some("current-closed") {
                continue;
            }
            if closed.len() >= MAX_HEAD_RECORDS {
                return Err(ArtifactOwnerHostError::Capacity);
            }
            let record = decode_current_closure(&read_terminal_record(
                &entry.path(),
                MAX_SMALL_RECORD_BYTES,
            )?)?;
            let operation = &record.checkpoint.operation_id;
            if entry.path() != self.current_closure_path(operation)
                || !closed.insert(operation.clone())
                || pending
                    .iter()
                    .find(|checkpoint| &checkpoint.operation_id == operation)
                    != Some(&record.checkpoint)
                || self.current_closure_record(operation)?.as_ref() != Some(&record)
            {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
            self.validate_current_closure(&record, withdrawals, storage_binding, now)?;
            self.persist_current_closure(&record)?;
        }
        Ok(pending
            .into_iter()
            .filter(|checkpoint| !closed.contains(&checkpoint.operation_id))
            .collect())
    }

    fn current_closure_record(
        &self,
        operation: &StableId,
    ) -> Result<Option<ArtifactCurrentClosureV1>, ArtifactOwnerHostError> {
        let bytes = match read_terminal_record(
            &self.current_closure_path(operation),
            MAX_SMALL_RECORD_BYTES,
        ) {
            Ok(bytes) => bytes,
            Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => return Ok(None),
            Err(error) => return Err(error),
        };
        if !cfg!(unix) {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        let record = decode_current_closure(&bytes)?;
        self.require_exclusive_terminal(operation, "current-closed")?;
        if record.checkpoint.operation_id != *operation
            || self.retirement_record(operation)?.is_some()
            || record.checkpoint.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
            || record.owner_trust_digest.is_zero()
            || record.storage_binding.is_zero()
            || record.closing_writer_lease_digest.is_zero()
            || record.closure_withdrawal_head.is_zero()
            || record.closure_withdrawal_sequence <= record.original_withdrawal_sequence
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        self.validate_current_closure_checkpoints(&record)?;
        Ok(Some(record))
    }

    fn persist_current_closure(
        &self,
        record: &ArtifactCurrentClosureV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        // Reuse the qualified create-only hard-link/fsync protocol unchanged.
        // Its `.retiring` name remains disposable per-operation staging. The
        // original OS fence and mutually exclusive terminal guards prevent a
        // retirement and CURRENT closure from racing for that staging path.
        write_terminal_record(
            &self.current_closure_path(&record.checkpoint.operation_id),
            &encode_current_closure(record)?,
        )?;
        if self
            .current_closure_record(&record.checkpoint.operation_id)?
            .as_ref()
            != Some(record)
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        Ok(())
    }

    fn current_closure_path(&self, operation: &StableId) -> PathBuf {
        let digest = Digest32::of_bytes(operation.as_str().as_bytes());
        self.root
            .join("transactions")
            .join(format!("{digest}.current-closed"))
    }
}
