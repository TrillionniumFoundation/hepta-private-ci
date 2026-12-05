//! Commands run under the parent's single command guard. The last trust/time
//! check follows file reads and acquisition of the actual service/keyring lock.

use super::*;
use crate::LearningArtifactPublishRequestV1;
use crate::admit_manifest_at_withdrawal_head_v3;
use crate::read_dataset_withdrawal_snapshot;
use std::fs;
use std::fs::File;

impl LearningArtifactReferenceHostV1 {
    pub(super) fn execute(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
    ) -> Result<OwnerStoredResultV1, ArtifactOwnerCommandError> {
        if self.stopped.load(Ordering::Acquire)
            && !matches!(
                request.action,
                ArtifactOwnerActionV1::Health
                    | ArtifactOwnerActionV1::Ready
                    | ArtifactOwnerActionV1::Status
                    | ArtifactOwnerActionV1::Metrics
            )
        {
            return Err(ArtifactOwnerCommandError::NotReady);
        }
        match request.action {
            ArtifactOwnerActionV1::Health
            | ArtifactOwnerActionV1::Ready
            | ArtifactOwnerActionV1::Status => {
                require_empty_payload(&request.payload)?;
                let status = self.status(
                    self.current_time(time),
                    "authenticated current host observation",
                )?;
                self.authorize(request, time)?;
                let response = match request.action {
                    ArtifactOwnerActionV1::Health => format!(
                        "{{\"schema\":\"hepta.learning-artifactd.health.v1\",\"live\":{},\"phase\":\"{}\"}}",
                        status.phase.is_live(),
                        status.phase.as_str()
                    ),
                    ArtifactOwnerActionV1::Ready => format!(
                        "{{\"schema\":\"hepta.learning-artifactd.ready.v1\",\"ready\":{},\"phase\":\"{}\"}}",
                        status.phase.is_ready(),
                        status.phase.as_str()
                    ),
                    _ => status.response_json(),
                };
                Ok(success(response, false))
            }
            ArtifactOwnerActionV1::Metrics => {
                require_empty_payload(&request.payload)?;
                Ok(success(self.metrics().response_json(), false))
            }
            ArtifactOwnerActionV1::Publish => self.execute_publish(request, time, false),
            ArtifactOwnerActionV1::RecoverPublish => self.execute_publish(request, time, true),
            ArtifactOwnerActionV1::InstallWithdrawalFrontier => {
                self.execute_withdrawal(request, time)
            }
            ArtifactOwnerActionV1::ReloadAuthz => self.execute_reload_authz(request, time),
            ArtifactOwnerActionV1::Backup => {
                require_empty_payload(&request.payload)?;
                let service = self
                    .service
                    .lock()
                    .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
                self.authorize(request, time)?;
                let receipt =
                    backup_owner_root_v1(&service, &self.backup_root, request.request_id.clone())?;
                self.metrics
                    .backups_succeeded
                    .fetch_add(1, Ordering::Relaxed);
                Ok(success(
                    format!(
                        "{{\"schema\":\"hepta.learning-artifactd.backup.v1\",\"backupId\":\"{}\",\"ownerIdentityDigest\":\"{}\",\"manifestDigest\":\"{}\",\"fileCount\":{},\"totalBytes\":{}}}",
                        receipt.backup_id,
                        receipt.owner_identity_digest,
                        receipt.manifest_digest,
                        receipt.file_count,
                        receipt.total_bytes
                    ),
                    false,
                ))
            }
            ArtifactOwnerActionV1::Shutdown => {
                require_empty_payload(&request.payload)?;
                let mut service = self
                    .service
                    .lock()
                    .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
                self.authorize(request, time)?;
                service.begin_drain_durable()?;
                let drained = service.is_drained();
                drop(service);
                self.persist_status(
                    self.current_time(time),
                    "authenticated durable stop; exact pending recovery remains available",
                )?;
                Ok(success(
                    format!(
                        "{{\"schema\":\"hepta.learning-artifactd.shutdown.v1\",\"accepted\":true,\"drained\":{drained}}}"
                    ),
                    drained,
                ))
            }
        }
    }

    fn execute_publish(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
        recovery: bool,
    ) -> Result<OwnerStoredResultV1, ArtifactOwnerCommandError> {
        let command = PublishArtifactCommandV1::decode(&request.payload)?;
        if (!recovery && command.now != request.issued_at) || command.now > request.issued_at {
            return Err(ArtifactOwnerCommandError::RequestTimeMismatch);
        }
        let mut service = self
            .service
            .lock()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        self.authorize(request, time)?;
        let now = self.current_time(time);
        if !recovery && !service.status(now).ready {
            return Err(ArtifactOwnerCommandError::NotReady);
        }
        if recovery
            && service
                .recovery_required()
                .is_some_and(|pending| pending != &command.operation_id)
        {
            return Err(ArtifactOwnerCommandError::RecoveryOperationMismatch);
        }
        // Admission is part of the original intent. A recovery request may be
        // newly signed, but must retain the original admitted-at identity; live
        // authorization/writer checks use the freshly sampled host time below.
        let admission = admit_manifest_at_withdrawal_head_v3(
            service.withdrawal_registry(),
            command.expected_withdrawal_head,
            command.manifest.manifest,
            command.now,
        )?;
        let publication = LearningArtifactPublishRequestV1 {
            operation_id: command.operation_id,
            admission,
            payload: command.payload,
            signed_current_head: command.signed_current_head,
            expected_registry_predecessor_head: command.expected_registry_predecessor_head,
            now,
        };
        let result = if recovery {
            if service.recovery_required().is_none() {
                // A lost host result after ACK may only look up that exact ACK.
                service
                    .acknowledged_publication_receipt(&publication)?
                    .ok_or(crate::LearningArtifactOwnerServiceError::RecoveryNotRequired)
            } else {
                service.recover_pending_publication(publication)
            }
        } else {
            service.publish(publication)
        };
        match result {
            Ok(receipt) => {
                drop(service);
                self.metrics
                    .publications_succeeded
                    .fetch_add(1, Ordering::Relaxed);
                if recovery {
                    self.metrics
                        .recovery_publications_succeeded
                        .fetch_add(1, Ordering::Relaxed);
                }
                self.persist_status(
                    self.current_time(time),
                    "exact publication acknowledged; service determines readiness",
                )?;
                Ok(success(
                    format!(
                        concat!(
                            "{{\"schema\":\"hepta.learning-artifactd.publication.v1\",",
                            "\"operationId\":\"{}\",\"admissionDigest\":\"{}\",\"registryHeadDigest\":\"{}\",",
                            "\"witnessDigest\":\"{}\",\"stateDigest\":\"{}\",\"acknowledgedAt\":{}}}"
                        ),
                        receipt.operation_id,
                        receipt.admission_digest,
                        receipt.registry_head_digest,
                        receipt.witness_digest,
                        receipt.state_digest,
                        receipt.acknowledged_at
                    ),
                    false,
                ))
            }
            Err(error) => {
                drop(service);
                self.metrics
                    .publications_failed
                    .fetch_add(1, Ordering::Relaxed);
                self.persist_status(
                    self.current_time(time),
                    "publication rejected; existing recovery and drain fences retained",
                )?;
                Err(error.into())
            }
        }
    }

    fn execute_withdrawal(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
    ) -> Result<OwnerStoredResultV1, ArtifactOwnerCommandError> {
        let command = InstallWithdrawalSnapshotCommandV1::decode(&request.payload)?;
        let metadata = fs::symlink_metadata(&command.snapshot_path)?;
        if metadata.file_type().is_symlink() || !metadata.is_file() {
            return Err(ArtifactOwnerCommandError::SnapshotPath);
        }
        let registry =
            read_dataset_withdrawal_snapshot(File::open(command.snapshot_path)?, command.receipt)?;
        let head = registry.head_digest();
        let mut service = self
            .service
            .lock()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        self.authorize(request, time)?;
        service.install_withdrawal_frontier(registry)?;
        drop(service);
        self.metrics
            .withdrawal_frontiers_installed
            .fetch_add(1, Ordering::Relaxed);
        self.persist_status(
            self.current_time(time),
            "authenticated withdrawal floor synchronized",
        )?;
        Ok(success(
            format!(
                "{{\"schema\":\"hepta.learning-artifactd.withdrawal-frontier.v1\",\"headDigest\":\"{head}\"}}"
            ),
            false,
        ))
    }

    fn execute_reload_authz(
        &self,
        request: &SignedArtifactOwnerRequestV1,
        time: &RequestTime,
    ) -> Result<OwnerStoredResultV1, ArtifactOwnerCommandError> {
        require_empty_payload(&request.payload)?;
        let next = super::super::bootstrap::load_keyring(&self.authz_path)?;
        let mut current = self
            .keyring
            .write()
            .map_err(|_| ArtifactOwnerCommandError::Poisoned)?;
        current.verify(request, self.current_time(time))?;
        if next.generation() < current.generation()
            || (next.generation() == current.generation() && next.digest() != current.digest())
        {
            return Err(ArtifactOwnerCommandError::KeyringRollback);
        }
        if next.generation() > current.generation() {
            *current = next;
            self.metrics.authz_reloads.fetch_add(1, Ordering::Relaxed);
        }
        let generation = current.generation();
        drop(current);
        self.persist_status(
            self.current_time(time),
            "current grant generation installed; historical grants carry no execution authority",
        )?;
        Ok(success(
            format!(
                "{{\"schema\":\"hepta.learning-artifactd.authz-reload.v1\",\"generation\":{generation}}}"
            ),
            false,
        ))
    }
}

fn success(mut value: String, should_shutdown: bool) -> OwnerStoredResultV1 {
    value.push('\n');
    OwnerStoredResultV1 {
        response: value.into_bytes(),
        should_shutdown,
        outcome: OwnerCommandOutcomeV1::Success,
    }
}
fn require_empty_payload(value: &[u8]) -> Result<(), ArtifactOwnerCommandError> {
    if value.is_empty() {
        Ok(())
    } else {
        Err(ArtifactOwnerCommandError::UnexpectedPayload)
    }
}
