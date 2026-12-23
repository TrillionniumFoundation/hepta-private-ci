use super::*;

/// An immutable binding between a formal cell definition and a materialized
/// parameter bundle.  `experimental_bundle_digest` is only provenance for a
/// lab-produced bundle; it is not treated as a production qualification.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadArtifactV1 {
    pub definition: CellDefinitionV2,
    pub parameter_manifest: CellParameterBundleManifestV1,
    pub experimental_bundle_digest: Digest32,
    pub artifact_digest: Digest32,
}

impl MemoryReadArtifactV1 {
    pub fn validate(&self) -> Result<(), MemoryReadOwnerErrorV1> {
        self.definition.validate()?;
        if self.definition.role != CellRoleV1::MemoryRead {
            return Err(MemoryReadOwnerErrorV1::RoleMismatch);
        }
        self.parameter_manifest.validate()?;
        if self.parameter_manifest.cell_id != self.definition.cell_id
            || self.parameter_manifest.generation != self.definition.generation
            || self.parameter_manifest.scope_digest != self.definition.scope_digest
            || self.parameter_manifest.lineage_digest != self.definition.lineage_digest
            || self.parameter_manifest.objective_digest != self.definition.objective_digest
            || self.parameter_manifest.child_bundle_digest
                != self.definition.parameter_bundle_digest
            || self.parameter_manifest.definition_digest != self.definition_digest()?
            || self.experimental_bundle_digest.is_zero()
        {
            return Err(MemoryReadOwnerErrorV1::ArtifactBinding);
        }
        if self.artifact_digest != self.content_digest()? {
            return Err(MemoryReadOwnerErrorV1::ArtifactDigestMismatch);
        }
        Ok(())
    }

    pub fn definition_digest(&self) -> Result<Digest32, MemoryReadOwnerErrorV1> {
        Ok(self.definition.content_digest()?)
    }

    pub fn content_digest(&self) -> Result<Digest32, MemoryReadOwnerErrorV1> {
        let definition = self
            .definition
            .content_digest()
            .map_err(MemoryReadOwnerErrorV1::Contract)?;
        let manifest = self.parameter_manifest.content_digest();
        let mut bytes = Vec::with_capacity(32 * 3 + MEMORY_READ_ARTIFACT_SCHEMA_V1.len());
        bytes.extend_from_slice(MEMORY_READ_ARTIFACT_SCHEMA_V1.as_bytes());
        bytes.extend_from_slice(definition.as_array());
        bytes.extend_from_slice(manifest.as_array());
        bytes.extend_from_slice(self.experimental_bundle_digest.as_array());
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Receipt for artifact ownership/provenance.  It is a publication-side
/// binding and does not grant activation or route authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadArtifactReceiptV1 {
    pub artifact_digest: Digest32,
    pub definition_digest: Digest32,
    pub parameter_manifest_digest: Digest32,
    pub experimental_bundle_digest: Digest32,
    pub owner_id: StableId,
    pub receipt_digest: Digest32,
}

impl MemoryReadArtifactReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &MemoryReadArtifactV1,
    ) -> Result<(), MemoryReadOwnerErrorV1> {
        artifact.validate()?;
        if self.artifact_digest != artifact.artifact_digest
            || self.definition_digest != artifact.definition_digest()?
            || self.parameter_manifest_digest != artifact.parameter_manifest.manifest_digest
            || self.experimental_bundle_digest != artifact.experimental_bundle_digest
            || self.owner_id.as_str().is_empty()
            || self.receipt_digest != self.content_digest()
        {
            return Err(MemoryReadOwnerErrorV1::ReceiptBinding);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 4 + self.owner_id.as_str().len());
        bytes.extend_from_slice(MEMORY_READ_ARTIFACT_SCHEMA_V1.as_bytes());
        for digest in [
            self.artifact_digest,
            self.definition_digest,
            self.parameter_manifest_digest,
            self.experimental_bundle_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        append_id(&mut bytes, &self.owner_id);
        Digest32::of_bytes(&bytes)
    }
}

/// A projection-only execution receipt for one memory lookup.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadStepReceiptV1 {
    pub artifact_digest: Digest32,
    pub query_digest: Digest32,
    pub retrieval_receipt_digest: Digest32,
    pub cell_step_receipt: CellStepReceiptV1,
    pub replay_digest: Digest32,
}

impl MemoryReadStepReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &MemoryReadArtifactV1,
    ) -> Result<(), MemoryReadOwnerErrorV1> {
        artifact.validate()?;
        if self.artifact_digest != artifact.artifact_digest
            || self.query_digest.is_zero()
            || self.retrieval_receipt_digest.is_zero()
            || self.cell_step_receipt.role != CellRoleV1::MemoryRead
            || self.cell_step_receipt.cell_id != artifact.definition.cell_id
            || self.cell_step_receipt.generation != artifact.definition.generation
            || self.cell_step_receipt.scope_digest != artifact.definition.scope_digest
            || self.replay_digest != self.content_digest()
        {
            return Err(MemoryReadOwnerErrorV1::StepBinding);
        }
        self.cell_step_receipt.validate()?;
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 4 + 32);
        bytes.extend_from_slice(MEMORY_READ_STEP_SCHEMA_V1.as_bytes());
        bytes.extend_from_slice(self.artifact_digest.as_array());
        bytes.extend_from_slice(self.query_digest.as_array());
        bytes.extend_from_slice(self.retrieval_receipt_digest.as_array());
        bytes.extend_from_slice(
            self.cell_step_receipt
                .content_digest()
                .unwrap_or(Digest32::ZERO)
                .as_array(),
        );
        Digest32::of_bytes(&bytes)
    }
}

/// Result of one formal owner execution.  The role-specific result remains
/// available beside the replayable production-side receipt.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadExecutionV1 {
    pub result: MemoryReadResultV1,
    pub role_step: CellRoleStepV1<MemoryReadResultV1>,
    pub receipt: MemoryReadStepReceiptV1,
}

/// Minimal evaluation binding.  The metric receipt performs the complete
/// structural role-profile check; this record joins it to the exact artifact.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadEvaluationReceiptV1 {
    pub artifact_digest: Digest32,
    pub cell_id: StableId,
    pub generation: Generation,
    pub profile_digest: Digest32,
    pub metric_receipt_digest: Digest32,
    pub baseline_digest: Digest32,
    pub future_window_digest: Digest32,
    pub evaluator_id: StableId,
    pub evidence_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl MemoryReadEvaluationReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &MemoryReadArtifactV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<(), MemoryReadOwnerErrorV1> {
        artifact.validate()?;
        metrics.validate_structure_against(profile)?;
        if profile.role != CellRoleV1::MemoryRead
            || self.artifact_digest != artifact.artifact_digest
            || self.cell_id != artifact.definition.cell_id
            || self.generation != artifact.definition.generation
            || self.profile_digest != profile.content_digest()?
            || self.metric_receipt_digest != metrics.content_digest(profile)?
            || self.baseline_digest != profile.no_change_baseline_digest
            || self.future_window_digest != profile.future_window_digest
            || self.evaluator_id != metrics.evaluator_id
            || self.evidence_digest.is_zero()
            || self.receipt_digest != self.content_digest()
        {
            return Err(MemoryReadOwnerErrorV1::EvaluationBinding);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 7 + self.cell_id.as_str().len());
        bytes.extend_from_slice(MEMORY_READ_EVALUATION_SCHEMA_V1.as_bytes());
        for digest in [
            self.artifact_digest,
            self.profile_digest,
            self.metric_receipt_digest,
            self.baseline_digest,
            self.future_window_digest,
            self.evidence_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        append_id(&mut bytes, &self.cell_id);
        append_id(&mut bytes, &self.evaluator_id);
        Digest32::of_bytes(&bytes)
    }
}
