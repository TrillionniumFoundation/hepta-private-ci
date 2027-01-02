//! Host-only preparation through the existing writer's complete V2 provenance.
//! The host authenticates the source notice before calling this method; only
//! the original signed publication and durable ACK commit the returned suffix.
use super::*;
use crate::DatasetRevocationRequest;
use crate::PreparedDatasetRevocation;

impl LearningArtifactOwnerService {
    /// Resolve exact dataset membership from authenticated CURRENT sidecars.
    /// Retain the resulting suffix with the original publication request for
    /// recovery. Re-preparing after revocation is not an exact retry.
    pub fn prepare_dataset_revocation_from_current(
        &self,
        request: &DatasetRevocationRequest,
        now: u64,
    ) -> Result<PreparedDatasetRevocation, LearningArtifactOwnerServiceError> {
        let current = self.current_registry_view(now)?;
        let targets = self
            .registry
            .records()
            .iter()
            .filter_map(|record| match &record.event {
                ArtifactEvent::Register { manifest, .. } => current
                    .has_complete_dataset_binding(manifest, request.dataset_digest)
                    .then(|| manifest.artifact_id.clone()),
                ArtifactEvent::Quarantine(_) | ArtifactEvent::Revoke(_) => None,
            })
            .collect();
        Ok(crate::dataset_revocation::prepare_targets(
            &self.registry,
            current.receipt().head_digest,
            request,
            targets,
            crate::publication_registry_suffix::MAX_PUBLICATION_STATE_CHANGES,
        )?)
    }
}

#[cfg(target_os = "linux")]
impl LearningArtifactOwnerService {
    /// Obtain a complete physical reader from this actual fenced owner.
    ///
    /// The already persisted private withdrawal floor must match before and
    /// after discovery. This is the delivery fence used by the Root withdrawal
    /// route; it does not install a public file or authenticate a new registry.
    /// Non-Root consumers retain the separate authenticated descriptor channel.
    pub fn current_delivery_reader(
        &self,
        now: u64,
    ) -> Result<crate::ArtifactOwnerCurrentReaderV1, LearningArtifactOwnerServiceError> {
        self.require_durable_withdrawal_floor()?;
        if now < self.last_now {
            return Err(LearningArtifactOwnerServiceError::NonMonotonicTime);
        }
        let reader = self
            .host
            .complete_delivery_reader(&self.withdrawal_registry, now)?;
        let view = reader.current_registry_view(now)?;
        self.revalidate_current_registry_view(&view, now)?;
        self.host.require_complete_delivery_writer(now)?;
        Ok(reader)
    }
}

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
            service.require_durable_withdrawal_floor()?;
            service.require_settled_withdrawals()?;
            let retained_frontier = service.signed_withdrawal_frontier.clone();
            let previous = retained_frontier.as_ref();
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
            service.ensure_observation_guard()?;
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
            service.withdrawal_persistence_uncertain = true;
            let persisted = (|| {
                service.host.persist_withdrawal_floor(
                    &service.withdrawal_registry,
                    service.storage_binding,
                )?;
                #[cfg(target_os = "linux")]
                if let Some(before) = &service.original_withdrawal_frontier {
                    service.host.install_original_withdrawal_frontier(
                        before,
                        &service.withdrawal_registry,
                        service.storage_binding,
                    )?;
                    service.original_withdrawal_frontier =
                        Some(service.withdrawal_registry.clone());
                }
                service.persist_withdrawal_frontier()?;
                Ok::<(), LearningArtifactOwnerServiceError>(())
            })();
            if let Err(error) = persisted {
                service.draining = true;
                return Err(error);
            }
            service.withdrawal_persistence_uncertain = false;
            service.last_now = now;
            service.release_settled_observation()?;
            Ok(())
        })
    }
}
