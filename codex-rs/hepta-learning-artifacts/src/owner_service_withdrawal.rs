use super::*;
use crate::SignedDatasetWithdrawalFrontierV1;

impl LearningArtifactOwnerService {
    /// Historical signed identity of this store's installed frontier. It is not
    /// a new installation authorization or a reconstruction of registry rows.
    #[must_use]
    pub fn signed_withdrawal_frontier_v1(&self) -> Option<&SignedDatasetWithdrawalFrontierV1> {
        self.signed_withdrawal_frontier.as_ref()
    }

    /// Authenticate at the current host time, persist under the original writer,
    /// then publish the live read frontier. No successful ACK precedes fsync.
    /// Unix-only durable profile. A store containing this profile cannot reopen
    /// with an older registry or resume unsigned frontier installation.
    pub fn install_signed_withdrawal_frontier_v1(
        &mut self,
        next: DatasetWithdrawalRegistry,
        signed: SignedDatasetWithdrawalFrontierV1,
        now: u64,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        self.with_live_read_excluded(|service| {
            if service.draining {
                return Err(LearningArtifactOwnerServiceError::ShuttingDown);
            }
            if now < service.last_now {
                return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
            }
            service
                .host
                .verify_new_withdrawal_frontier(&signed, service.storage_binding, now)?;
            let old = service.withdrawal_registry.snapshot();
            let new = next.snapshot();
            if new.scope_digest() != old.scope_digest()
                || new.records().len() < old.records().len()
                || &new.records()[..old.records().len()] != old.records()
                || signed.records != new.records().len() as u64
                || signed.withdrawal_head_digest != new.head_digest
            {
                return Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict);
            }
            let previous = service.signed_withdrawal_frontier.as_ref();
            let replay = previous == Some(&signed);
            if (!replay
                && (signed.statement_sequence
                    != previous.map_or(1, |row| row.statement_sequence + 1)
                    || signed.predecessor_statement_digest
                        != previous.map_or(
                            Digest32::ZERO,
                            SignedDatasetWithdrawalFrontierV1::statement_digest,
                        )
                    || previous.is_some_and(|row| signed.issued_at < row.issued_at)))
                || (replay && new != old)
            {
                return Err(LearningArtifactOwnerServiceError::WithdrawalFrontierConflict);
            }
            if let Err(error) = service.host.persist_withdrawal_frontier(
                &service.withdrawal_registry,
                previous,
                &signed,
                now,
            ) {
                // Do not pretend that a failed fsync means nothing was written.
                // Drop/reopen with complete signed data is required. Incomplete
                // or corrupt rows remain fail-closed, with no automatic repair.
                service.draining = true;
                return Err(error.into());
            }
            service.withdrawal_registry = next;
            service.signed_withdrawal_frontier = Some(signed);
            service.last_now = now;
            Ok(())
        })
    }
}
