//! Historical completion of a real CURRENT after a source was withdrawn.
//! This profile never creates an ACK or permission to use that artifact.

use super::validation::ClosureQualification;
use super::validation::first_closure_withdrawal;
use super::*;

#[path = "owner_withdrawn_current_closure_codec.rs"]
mod codec;
use codec::decode_withdrawn_current_closure;
use codec::encode_withdrawn_current_closure;

/// The first matching notice in the fully revalidated closing withdrawal cut.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ArtifactCurrentClosureWithdrawalV1 {
    pub dataset_digest: Digest32,
    pub sequence: u64,
    pub event_digest: Digest32,
}

/// Owner-produced history only. Its fields cannot become a publication receipt.
/// The inner evidence uses the original bounded codec, not its admissibility
/// disposition: only the separate withdrawn profile can encode this result.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactWithdrawnCurrentClosureV1 {
    evidence: ArtifactCurrentClosureV1,
    withdrawal: ArtifactCurrentClosureWithdrawalV1,
}

impl ArtifactWithdrawnCurrentClosureV1 {
    #[must_use]
    pub fn checkpoint(&self) -> &ArtifactOwnerPublicationCheckpointV1 {
        &self.evidence.checkpoint
    }

    #[must_use]
    pub fn admission(&self) -> &WithdrawalBoundArtifactAdmissionV3 {
        &self.evidence.admission
    }

    #[must_use]
    pub const fn withdrawal(&self) -> ArtifactCurrentClosureWithdrawalV1 {
        self.withdrawal
    }

    #[must_use]
    pub const fn closed_at(&self) -> u64 {
        self.evidence.closed_at
    }

    #[must_use]
    pub const fn authority(&self) -> AuthorityPosture {
        AuthorityPosture::DENY_ALL
    }
}

impl LearningArtifactOwnerHost {
    pub(crate) fn close_withdrawn_current(
        &mut self,
        operation: &StableId,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        signed: &SignedCurrentArtifactHeadV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactWithdrawnCurrentClosureV1, ArtifactOwnerHostError> {
        if !cfg!(unix) {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        self.require_current_writer(now)?;
        self.validate_terminal_inventory()?;
        if let Some(existing) = self.withdrawn_current_closure_record(operation)? {
            if &existing.evidence.admission != admission
                || &existing.evidence.signed_current_head != signed
            {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
            self.validate_withdrawn_current_closure(&existing, withdrawals, storage_binding, now)?;
            self.persist_withdrawn_current_closure(&existing)?;
            return Ok(existing);
        }
        let evidence = self.prepare_current_closure_record(
            operation,
            admission,
            signed,
            withdrawals,
            storage_binding,
            now,
        )?;
        let withdrawal = first_closure_withdrawal(&evidence, withdrawals)?;
        let record = ArtifactWithdrawnCurrentClosureV1 {
            evidence,
            withdrawal,
        };
        encode_withdrawn_current_closure(&record)?;
        self.validate_withdrawn_current_closure(&record, withdrawals, storage_binding, now)?;
        self.require_terminal_record_capacity()?;
        self.persist_withdrawn_current_closure(&record)?;
        Ok(record)
    }

    pub(crate) fn reconcile_withdrawn_current_closures(
        &mut self,
        pending: Vec<ArtifactOwnerPublicationCheckpointV1>,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<Vec<ArtifactOwnerPublicationCheckpointV1>, ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        self.validate_terminal_inventory()?;
        let mut closed = std::collections::BTreeSet::new();
        for entry in fs::read_dir(self.root.join("transactions"))? {
            let entry = entry?;
            if entry.path().extension().and_then(|value| value.to_str())
                != Some("current-withdrawn")
            {
                continue;
            }
            let record = decode_withdrawn_current_closure(&read_terminal_record(
                &entry.path(),
                MAX_SMALL_RECORD_BYTES,
            )?)?;
            let operation = &record.evidence.checkpoint.operation_id;
            if entry.path() != self.withdrawn_current_closure_path(operation)
                || !closed.insert(operation.clone())
                || pending
                    .iter()
                    .find(|checkpoint| &checkpoint.operation_id == operation)
                    != Some(&record.evidence.checkpoint)
                || self.withdrawn_current_closure_record(operation)?.as_ref() != Some(&record)
            {
                return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
            }
            self.validate_withdrawn_current_closure(&record, withdrawals, storage_binding, now)?;
            self.persist_withdrawn_current_closure(&record)?;
        }
        Ok(pending
            .into_iter()
            .filter(|checkpoint| !closed.contains(&checkpoint.operation_id))
            .collect())
    }

    pub(super) fn withdrawn_current_closure_record(
        &self,
        operation: &StableId,
    ) -> Result<Option<ArtifactWithdrawnCurrentClosureV1>, ArtifactOwnerHostError> {
        let bytes = match read_terminal_record(
            &self.withdrawn_current_closure_path(operation),
            MAX_SMALL_RECORD_BYTES,
        ) {
            Ok(bytes) => bytes,
            Err(ArtifactOwnerHostError::Io(std::io::ErrorKind::NotFound)) => return Ok(None),
            Err(error) => return Err(error),
        };
        if !cfg!(unix) {
            return Err(ArtifactOwnerHostError::CurrentClosureNotPermitted);
        }
        self.require_exclusive_terminal(operation, "current-withdrawn")?;
        let record = decode_withdrawn_current_closure(&bytes)?;
        let evidence = &record.evidence;
        if evidence.checkpoint.operation_id != *operation
            || evidence.checkpoint.withdrawal_scope_digest
                != self.verifier.trust.withdrawal_scope_digest
            || evidence.owner_trust_digest.is_zero()
            || evidence.storage_binding.is_zero()
            || evidence.closing_writer_lease_digest.is_zero()
            || evidence.closure_withdrawal_head.is_zero()
            || evidence.closure_withdrawal_sequence <= evidence.original_withdrawal_sequence
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        self.validate_current_closure_checkpoints(evidence)?;
        Ok(Some(record))
    }

    fn validate_withdrawn_current_closure(
        &self,
        record: &ArtifactWithdrawnCurrentClosureV1,
        withdrawals: &DatasetWithdrawalRegistry,
        storage_binding: Digest32,
        now: u64,
    ) -> Result<ArtifactRegistry, ArtifactOwnerHostError> {
        self.validate_current_closure_evidence(
            &record.evidence,
            withdrawals,
            storage_binding,
            now,
            ClosureQualification::Withdrawn(&record.withdrawal),
        )
    }

    fn persist_withdrawn_current_closure(
        &self,
        record: &ArtifactWithdrawnCurrentClosureV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        write_terminal_record(
            &self.withdrawn_current_closure_path(&record.evidence.checkpoint.operation_id),
            &encode_withdrawn_current_closure(record)?,
        )?;
        if self
            .withdrawn_current_closure_record(&record.evidence.checkpoint.operation_id)?
            .as_ref()
            != Some(record)
        {
            return Err(ArtifactOwnerHostError::CurrentClosureMismatch);
        }
        Ok(())
    }

    fn withdrawn_current_closure_path(&self, operation: &StableId) -> PathBuf {
        let digest = Digest32::of_bytes(operation.as_str().as_bytes());
        self.root
            .join("transactions")
            .join(format!("{digest}.current-withdrawn"))
    }
}
