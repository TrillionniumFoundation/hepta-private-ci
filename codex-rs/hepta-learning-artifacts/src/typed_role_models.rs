use super::*;

/// Immutable binding between a formal role definition and its externally
/// materialized parameter/state facts.  The payload itself remains owned by
/// the CAS; this object only binds its digest to the durable manifest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleArtifactV1 {
    pub definition: CellDefinitionV2,
    pub parameter_manifest: CellParameterBundleManifestV1,
    pub provenance_digest: Digest32,
    pub cas_receipt_digest: Digest32,
    pub registry_receipt_digest: Digest32,
    pub state_checkpoint_digest: Digest32,
    pub reload_receipt_digest: Digest32,
    pub artifact_digest: Digest32,
}

impl TypedRoleArtifactV1 {
    pub fn validate(&self) -> Result<(), TypedRoleOwnerErrorV1> {
        self.definition.validate()?;
        if !is_generic_learned_role(self.definition.role) {
            return Err(TypedRoleOwnerErrorV1::UnsupportedRole(self.definition.role));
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
        {
            return Err(TypedRoleOwnerErrorV1::ArtifactBinding);
        }
        TypedRoleArtifactEvidenceV1 {
            provenance_digest: self.provenance_digest,
            cas_receipt_digest: self.cas_receipt_digest,
            registry_receipt_digest: self.registry_receipt_digest,
            state_checkpoint_digest: self.state_checkpoint_digest,
            reload_receipt_digest: self.reload_receipt_digest,
        }
        .validate()?;
        if self.artifact_digest != self.content_digest()? {
            return Err(TypedRoleOwnerErrorV1::ArtifactDigestMismatch);
        }
        Ok(())
    }

    pub fn definition_digest(&self) -> Result<Digest32, TypedRoleOwnerErrorV1> {
        self.definition
            .content_digest()
            .map_err(TypedRoleOwnerErrorV1::Contract)
    }

    pub fn content_digest(&self) -> Result<Digest32, TypedRoleOwnerErrorV1> {
        let definition = self.definition_digest()?;
        let mut bytes = Vec::with_capacity(32 * 7 + TYPED_ROLE_ARTIFACT_SCHEMA_V1.len());
        bytes.extend_from_slice(TYPED_ROLE_ARTIFACT_SCHEMA_V1.as_bytes());
        bytes.extend_from_slice(definition.as_array());
        bytes.extend_from_slice(self.parameter_manifest.manifest_digest.as_array());
        bytes.extend_from_slice(self.provenance_digest.as_array());
        bytes.extend_from_slice(self.cas_receipt_digest.as_array());
        bytes.extend_from_slice(self.registry_receipt_digest.as_array());
        bytes.extend_from_slice(self.state_checkpoint_digest.as_array());
        bytes.extend_from_slice(self.reload_receipt_digest.as_array());
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Publication/reload receipt.  It records that a real owner supplied the
/// manifest, checkpoint and reload witness; it does not grant activation.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleArtifactReceiptV1 {
    pub artifact_digest: Digest32,
    pub definition_digest: Digest32,
    pub parameter_manifest_digest: Digest32,
    pub provenance_digest: Digest32,
    pub cas_receipt_digest: Digest32,
    pub registry_receipt_digest: Digest32,
    pub state_checkpoint_digest: Digest32,
    pub reload_receipt_digest: Digest32,
    pub owner_id: StableId,
    pub receipt_digest: Digest32,
}

impl TypedRoleArtifactReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &TypedRoleArtifactV1,
    ) -> Result<(), TypedRoleOwnerErrorV1> {
        artifact.validate()?;
        if self.artifact_digest != artifact.artifact_digest
            || self.definition_digest != artifact.definition_digest()?
            || self.parameter_manifest_digest != artifact.parameter_manifest.manifest_digest
            || self.provenance_digest != artifact.provenance_digest
            || self.cas_receipt_digest != artifact.cas_receipt_digest
            || self.registry_receipt_digest != artifact.registry_receipt_digest
            || self.state_checkpoint_digest != artifact.state_checkpoint_digest
            || self.reload_receipt_digest != artifact.reload_receipt_digest
            || self.owner_id.as_str().is_empty()
            || self.receipt_digest != self.content_digest()
        {
            return Err(TypedRoleOwnerErrorV1::ReceiptBinding);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 8 + self.owner_id.as_str().len());
        bytes.extend_from_slice(TYPED_ROLE_ARTIFACT_SCHEMA_V1.as_bytes());
        for digest in [
            self.artifact_digest,
            self.definition_digest,
            self.parameter_manifest_digest,
            self.provenance_digest,
            self.cas_receipt_digest,
            self.registry_receipt_digest,
            self.state_checkpoint_digest,
            self.reload_receipt_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        append_id(&mut bytes, &self.owner_id);
        Digest32::of_bytes(&bytes)
    }
}

/// A generic role-step receipt.  The role adapter remains the source of the
/// typed result; this wrapper binds it to the immutable artifact and records
/// a deterministic replay digest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleStepReceiptV1 {
    pub artifact_digest: Digest32,
    pub cell_step_receipt: CellStepReceiptV1,
    pub replay_digest: Digest32,
}

impl TypedRoleStepReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &TypedRoleArtifactV1,
    ) -> Result<(), TypedRoleOwnerErrorV1> {
        artifact.validate()?;
        let step = &self.cell_step_receipt;
        if self.artifact_digest != artifact.artifact_digest
            || !is_generic_learned_role(step.role)
            || step.role != artifact.definition.role
            || step.cell_id != artifact.definition.cell_id
            || step.generation != artifact.definition.generation
            || step.scope_digest != artifact.definition.scope_digest
            || step.capability_digest != artifact.definition.capability_digest()?
            || self.replay_digest != self.content_digest()
        {
            return Err(TypedRoleOwnerErrorV1::StepBinding);
        }
        step.validate()?;
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 3 + TYPED_ROLE_STEP_SCHEMA_V1.len());
        bytes.extend_from_slice(TYPED_ROLE_STEP_SCHEMA_V1.as_bytes());
        bytes.extend_from_slice(self.artifact_digest.as_array());
        bytes.extend_from_slice(
            self.cell_step_receipt
                .content_digest()
                .unwrap_or(Digest32::ZERO)
                .as_array(),
        );
        Digest32::of_bytes(&bytes)
    }
}

/// Generic role evaluation receipt.  It deliberately carries no retain,
/// promote or production-qualified bit.  Those decisions remain with the
/// independent evaluator and durable learning ledger.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleEvaluationReceiptV1 {
    pub artifact_digest: Digest32,
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub profile_digest: Digest32,
    pub metric_receipt_digest: Digest32,
    pub baseline_digest: Digest32,
    pub future_window_digest: Digest32,
    pub evaluator_id: StableId,
    pub evidence_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl TypedRoleEvaluationReceiptV1 {
    pub fn validate_against(
        &self,
        artifact: &TypedRoleArtifactV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<(), TypedRoleOwnerErrorV1> {
        artifact.validate()?;
        metrics.validate_structure_against(profile)?;
        if !is_generic_learned_role(profile.role)
            || self.artifact_digest != artifact.artifact_digest
            || self.cell_id != artifact.definition.cell_id
            || self.generation != artifact.definition.generation
            || self.role != artifact.definition.role
            || self.role != profile.role
            || self.profile_digest != profile.content_digest()?
            || self.metric_receipt_digest != metrics.content_digest(profile)?
            || self.baseline_digest != profile.no_change_baseline_digest
            || self.future_window_digest != profile.future_window_digest
            || self.evaluator_id != metrics.evaluator_id
            || self.evidence_digest != metrics.evidence_digest
            || self.evidence_digest.is_zero()
            || self.receipt_digest != self.content_digest()
        {
            return Err(TypedRoleOwnerErrorV1::EvaluationBinding);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = Vec::with_capacity(32 * 7 + self.cell_id.as_str().len());
        bytes.extend_from_slice(TYPED_ROLE_EVALUATION_SCHEMA_V1.as_bytes());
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
        bytes.push(self.role.tag());
        append_id(&mut bytes, &self.cell_id);
        append_id(&mut bytes, &self.evaluator_id);
        Digest32::of_bytes(&bytes)
    }
}
