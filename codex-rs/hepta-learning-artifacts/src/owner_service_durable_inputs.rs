//! Validate actual immutable objects before advancing a recovered publication.

use crate::ArtifactOwnerHostError;
use crate::ArtifactOwnerPublicationCheckpointV1;
use crate::ArtifactPublicationPhaseV1;
use crate::ArtifactRegistry;
use crate::LearningArtifactOwnerServiceError;
use crate::LearningArtifactPublishRequestV1;
use crate::RegistryHeadRequirementV1;
use crate::read_candidate_payload;
use crate::read_registry_head_witness;
use crate::read_registry_snapshot;

impl super::LearningArtifactOwnerHost {
    pub(crate) fn verify_source16d_durable_inputs(
        &self,
        staged: &ArtifactRegistry,
        request: &LearningArtifactPublishRequestV1,
        checkpoint: &ArtifactOwnerPublicationCheckpointV1,
    ) -> Result<(), LearningArtifactOwnerServiceError> {
        let root = &self.root;
        if checkpoint.phase == ArtifactPublicationPhaseV1::Prepared {
            return Ok(());
        }
        let manifest = &request.admission.validated_manifest.manifest;
        let payload = root.join("payloads").join(format!(
            "{}-{}.bin",
            manifest.artifact_id, manifest.bytes_digest
        ));
        let payload_file = super::open_owner_file(&payload)?;
        read_candidate_payload(
            payload_file
                .try_clone()
                .map_err(ArtifactOwnerHostError::from)?,
            staged,
            &manifest.artifact_id,
        )
        .map_err(ArtifactOwnerHostError::from)?;
        super::verify_owner_file(&payload_file, &payload)?;
        if checkpoint.phase == ArtifactPublicationPhaseV1::PayloadDurable {
            return Ok(());
        }
        let receipt = checkpoint
            .registry_receipt
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        let path = root.join("registries").join(format!(
            "{}-{}.snapshot",
            receipt.head_digest, receipt.file_digest
        ));
        let registry_file = super::open_owner_file(&path)?;
        let reopened = read_registry_snapshot(
            registry_file
                .try_clone()
                .map_err(ArtifactOwnerHostError::from)?,
            receipt,
        )
        .map_err(ArtifactOwnerHostError::from)?;
        super::verify_owner_file(&registry_file, &path)?;
        if reopened.snapshot() != staged.snapshot() {
            return Err(LearningArtifactOwnerServiceError::CheckpointMismatch);
        }
        if checkpoint.phase == ArtifactPublicationPhaseV1::RegistryDurable {
            return Ok(());
        }
        let receipt = checkpoint
            .witness_receipt
            .ok_or(LearningArtifactOwnerServiceError::CheckpointShape)?;
        let witness = &request.signed_current_head.witness;
        let path = root.join("witnesses").join(format!(
            "{}-{}.witness",
            witness.generation.get(),
            receipt.witness_digest
        ));
        let requirement = RegistryHeadRequirementV1 {
            registry_id: witness.registry_id.clone(),
            minimum_generation: witness.generation,
            expected_predecessor_head_digest: request.expected_registry_predecessor_head,
            minimum_authority_epoch: witness.authority_epoch,
            now: request.now,
        };
        let witness_file = super::open_owner_file(&path)?;
        let reopened = read_registry_head_witness(
            witness_file
                .try_clone()
                .map_err(ArtifactOwnerHostError::from)?,
            receipt,
            &requirement,
        )
        .map_err(ArtifactOwnerHostError::from)?;
        super::verify_owner_file(&witness_file, &path)?;
        if reopened != *witness {
            return Err(LearningArtifactOwnerServiceError::CheckpointMismatch);
        }
        Ok(())
    }
}
