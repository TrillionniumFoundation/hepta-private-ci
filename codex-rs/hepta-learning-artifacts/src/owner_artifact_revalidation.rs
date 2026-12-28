//! Revalidation of immutable artifacts during recovery and receipt lookup.
//!
//! Pending recovery retains the current writer lease and head requirements.
//! Settled receipts reopen their committed files at the recorded acknowledgement
//! time without acquiring writer authority or mutating the store.

use std::path::PathBuf;

use codex_hepta_types::Digest32;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerPublicationCheckpointV1;
use super::LearningArtifactOwnerHost;
use super::SignedCurrentArtifactHeadV1;
use super::open_owner_file;
use super::phase_code;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactPublicationTransactionV1;
use crate::ArtifactRegistry;
use crate::RegistryHeadRequirementV1;
use crate::WithdrawalBoundArtifactAdmissionV3;
use crate::read_candidate_payload;
use crate::read_registry_head_witness;

impl LearningArtifactOwnerHost {
    pub fn revalidate_recovered_artifacts(
        &self,
        transaction: &ArtifactPublicationTransactionV1,
        staged_registry: &ArtifactRegistry,
        signed: &SignedCurrentArtifactHeadV1,
        now: u64,
    ) -> Result<(), ArtifactOwnerHostError> {
        self.require_current_writer(now)?;
        let snapshot = transaction.snapshot();
        let manifest = &transaction.intent().admission.validated_manifest.manifest;

        if phase_code(snapshot.phase) >= phase_code(ArtifactPublicationPhaseV1::PayloadDurable) {
            let relative = PathBuf::from("payloads").join(format!(
                "{}-{}.bin",
                manifest.artifact_id, manifest.bytes_digest
            ));
            let payload = read_candidate_payload(
                open_owner_file(&self.root.join(relative))?,
                staged_registry,
                &manifest.artifact_id,
            )?;
            if Digest32::of_bytes(&payload) != manifest.bytes_digest
                || payload.len() as u64 != manifest.encoded_size_bytes
            {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
        }

        if phase_code(snapshot.phase) >= phase_code(ArtifactPublicationPhaseV1::RegistryDurable) {
            let receipt = snapshot
                .registry_receipt
                .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
            if receipt.binding != signed.binding {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            let reopened = self.read_durable_registry(receipt)?;
            if reopened.snapshot() != staged_registry.snapshot() {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
        }

        if phase_code(snapshot.phase) >= phase_code(ArtifactPublicationPhaseV1::WitnessDurable) {
            let receipt = snapshot
                .witness_receipt
                .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
            if receipt.binding != signed.binding {
                return Err(ArtifactOwnerHostError::CheckpointMismatch);
            }
            let requirement = self.witness_requirement(
                signed,
                transaction.intent().expected_registry_predecessor_head,
                now,
            )?;
            let verified = self.verifier.verify_signed_head(
                signed,
                &requirement,
                /*require_current_signer*/ true,
            )?;
            let relative = PathBuf::from("witnesses").join(format!(
                "{}-{}.witness",
                signed.witness.generation.get(),
                verified.witness_digest
            ));
            let reopened = read_registry_head_witness(
                open_owner_file(&self.root.join(relative))?,
                receipt,
                &requirement,
            )?;
            if reopened != signed.witness {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
            let current = self
                .discover_current_head(now)?
                .ok_or(ArtifactOwnerHostError::CurrentHeadConflict)?;
            if current.signed != *signed {
                return Err(ArtifactOwnerHostError::CurrentHeadConflict);
            }
        }
        Ok(())
    }

    fn witness_requirement(
        &self,
        signed: &SignedCurrentArtifactHeadV1,
        expected_predecessor: Digest32,
        now: u64,
    ) -> Result<RegistryHeadRequirementV1, ArtifactOwnerHostError> {
        let current = self.discover_current_head(now)?;
        match current.as_ref() {
            Some(current) if current.signed.witness.head_digest == signed.witness.head_digest => {
                Ok(RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: signed.witness.generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                })
            }
            Some(current) if current.signed.witness.head_digest == expected_predecessor => {
                Ok(RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: current
                        .signed
                        .witness
                        .generation
                        .next()
                        .map_err(|_| ArtifactOwnerHostError::CurrentHeadContext)?,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: current.signed.witness.authority_epoch,
                    now,
                })
            }
            None if expected_predecessor == self.verifier.trust.genesis_predecessor_head_digest => {
                Ok(RegistryHeadRequirementV1 {
                    registry_id: self.verifier.trust.registry_id.clone(),
                    minimum_generation: self.verifier.trust.minimum_registry_generation,
                    expected_predecessor_head_digest: expected_predecessor,
                    minimum_authority_epoch: self.verifier.trust.minimum_authority_epoch,
                    now,
                })
            }
            Some(_) | None => Err(ArtifactOwnerHostError::CurrentHeadConflict),
        }
    }

    pub(crate) fn revalidate_acknowledged_artifacts(
        &self,
        admission: &WithdrawalBoundArtifactAdmissionV3,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
        signed: &SignedCurrentArtifactHeadV1,
    ) -> Result<(), ArtifactOwnerHostError> {
        if checkpoint.phase != ArtifactPublicationPhaseV1::Acknowledged
            || checkpoint.revocation.is_some()
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let acknowledged_at = checkpoint
            .acknowledged_at
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        let registry_receipt = checkpoint
            .registry_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        let witness_receipt = checkpoint
            .witness_receipt
            .ok_or(ArtifactOwnerHostError::CheckpointMismatch)?;
        if registry_receipt.binding != signed.binding
            || registry_receipt.head_digest != signed.witness.head_digest
            || witness_receipt.binding != signed.binding
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        let registry = self.read_durable_registry(registry_receipt)?;
        let manifest = &admission.validated_manifest.manifest;
        let payload_path = self.root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        ));
        let bytes = read_candidate_payload(
            open_owner_file(&payload_path)?,
            &registry,
            &manifest.artifact_id,
        )?;
        if bytes.len() as u64 != manifest.encoded_size_bytes
            || Digest32::of_bytes(&bytes) != manifest.bytes_digest
        {
            return Err(ArtifactOwnerHostError::CheckpointMismatch);
        }
        // The caller authenticated this immutable receipt at its original
        // acknowledgement time. Reading its files grants no current writer
        // authority and does not require it to remain the latest head.
        let requirement = RegistryHeadRequirementV1 {
            registry_id: signed.witness.registry_id.clone(),
            minimum_generation: signed.witness.generation,
            expected_predecessor_head_digest: checkpoint.expected_registry_predecessor_head,
            minimum_authority_epoch: signed.witness.authority_epoch,
            now: acknowledged_at,
        };
        let witness_path = self.root.join(Self::witness_path(
            signed.witness.generation,
            witness_receipt.witness_digest,
        ));
        if read_registry_head_witness(
            open_owner_file(&witness_path)?,
            witness_receipt,
            &requirement,
        )? != signed.witness
        {
            return Err(ArtifactOwnerHostError::CurrentHeadConflict);
        }
        Ok(())
    }
}
