use super::*;

/// The manifest for one child parameter bundle.  `child_bundle_digest` is the
/// digest of bytes owned by the host CAS, not a digest of an invented payload.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellParameterBundleManifestV1 {
    pub artifact_id: StableId,
    pub cell_id: StableId,
    pub parent_artifact_id: StableId,
    pub generation: Generation,
    pub parent_bundle_digest: Digest32,
    pub child_bundle_digest: Digest32,
    pub scope_digest: Digest32,
    pub definition_digest: Digest32,
    pub lineage_digest: Digest32,
    pub objective_digest: Digest32,
    pub compatibility_digest: Digest32,
    pub inheritance_digest: Digest32,
    pub split_digest: Digest32,
    pub producer_id: StableId,
    pub encoded_size_bytes: u64,
    pub manifest_digest: Digest32,
}

impl CellParameterBundleManifestV1 {
    /// Build a child manifest from the validated semantic split.  The payload
    /// digest and encoded byte count must come from the artifact owner that
    /// actually materializes the bundle.
    pub fn from_split(
        split: &CellSplitV1,
        parent_artifact_id: StableId,
        producer_id: StableId,
        child_cell_id: &StableId,
        child_bundle_digest: Digest32,
        encoded_size_bytes: u64,
    ) -> Result<Self, CellArtifactOwnerErrorV1> {
        split.validate_plan()?;
        let split_digest = split.evaluation_subject_digest()?;
        let child = split
            .children
            .iter()
            .find(|value| &value.child_cell_id == child_cell_id)
            .ok_or_else(|| CellArtifactOwnerErrorV1::UnknownChild(child_cell_id.clone()))?;
        let binding = split
            .inheritance
            .children
            .iter()
            .find(|value| &value.child_cell_id == child_cell_id)
            .ok_or_else(|| CellArtifactOwnerErrorV1::UnknownChild(child_cell_id.clone()))?;
        if child_bundle_digest != child.child_bundle_digest || encoded_size_bytes == 0 {
            return Err(CellArtifactOwnerErrorV1::InvalidPayloadReceipt(
                child_cell_id.clone(),
            ));
        }
        let inheritance_digest = digest_binding(binding);
        let mut value = Self {
            artifact_id: child.child_cell_id.clone(),
            cell_id: child.child_cell_id.clone(),
            parent_artifact_id,
            generation: child.child_generation,
            parent_bundle_digest: split.parent_bundle_digest,
            child_bundle_digest,
            scope_digest: child.child_scope_digest,
            definition_digest: child.child_definition_digest,
            lineage_digest: child.lineage_digest,
            objective_digest: child.task_objective_digest,
            compatibility_digest: binding.compatibility_digest,
            inheritance_digest,
            split_digest,
            producer_id,
            encoded_size_bytes,
            manifest_digest: Digest32::ZERO,
        };
        value.manifest_digest = value.content_digest();
        Ok(value)
    }

    pub fn validate(&self) -> Result<(), CellArtifactOwnerErrorV1> {
        for (label, digest) in [
            ("parent bundle", self.parent_bundle_digest),
            ("child bundle", self.child_bundle_digest),
            ("scope", self.scope_digest),
            ("definition", self.definition_digest),
            ("lineage", self.lineage_digest),
            ("objective", self.objective_digest),
            ("compatibility", self.compatibility_digest),
            ("inheritance", self.inheritance_digest),
            ("split", self.split_digest),
        ] {
            if digest.is_zero() {
                return Err(CellArtifactOwnerErrorV1::EmptyDigest(label));
            }
        }
        if self.encoded_size_bytes == 0 {
            return Err(CellArtifactOwnerErrorV1::InvalidPayloadReceipt(
                self.cell_id.clone(),
            ));
        }
        if self.artifact_id != self.cell_id || self.artifact_id == self.parent_artifact_id {
            return Err(CellArtifactOwnerErrorV1::ManifestBinding(
                self.cell_id.clone(),
            ));
        }
        if self.content_digest() != self.manifest_digest {
            return Err(CellArtifactOwnerErrorV1::ManifestDigestMismatch(
                self.cell_id.clone(),
            ));
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-parameter-bundle-manifest.v1".to_vec();
        for id in [
            &self.artifact_id,
            &self.cell_id,
            &self.parent_artifact_id,
            &self.producer_id,
        ] {
            push_id(&mut bytes, id);
        }
        bytes.extend_from_slice(&self.generation.get().to_be_bytes());
        for digest in [
            self.parent_bundle_digest,
            self.child_bundle_digest,
            self.scope_digest,
            self.definition_digest,
            self.lineage_digest,
            self.objective_digest,
            self.compatibility_digest,
            self.inheritance_digest,
            self.split_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.encoded_size_bytes.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    /// A compatibility projection into the existing V1 registry.  The generic
    /// registry requires a child objective to equal its predecessor objective;
    /// heterogeneous task objectives remain in the typed sidecar until that
    /// registry constraint is widened.
    #[must_use]
    pub fn as_registry_manifest(&self) -> ArtifactManifest {
        ArtifactManifest {
            artifact_id: self.artifact_id.clone(),
            kind: ArtifactKind::Parameters,
            generation: self.generation,
            predecessor_id: Some(self.parent_artifact_id.clone()),
            content_digest: self.child_bundle_digest,
            objective_digest: self.objective_digest,
            support_digest: self.lineage_digest,
            producer_id: self.producer_id.clone(),
            compatibility_digest: self.compatibility_digest,
            encoded_size_bytes: self.encoded_size_bytes,
        }
    }
}

/// Component-level evidence supplied by the materializer. It identifies the
/// exact base, organ adapter, cell adapter and head outputs used to assemble a
/// child bundle; the bytes themselves remain in the host CAS.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellParameterBundleMaterializationV1 {
    pub child_cell_id: StableId,
    pub base_digest: Digest32,
    pub organ_adapter_digest: Digest32,
    pub cell_adapter_digest: Digest32,
    pub head_digest: Digest32,
    pub output_bundle_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub materialization_receipt_digest: Digest32,
}

impl CellParameterBundleMaterializationV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-parameter-materialization.v1".to_vec();
        push_id(&mut bytes, &self.child_cell_id);
        for digest in [
            self.base_digest,
            self.organ_adapter_digest,
            self.cell_adapter_digest,
            self.head_digest,
            self.output_bundle_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.encoded_size_bytes.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    pub fn validate_against(
        &self,
        split: &CellSplitV1,
        manifest: &CellParameterBundleManifestV1,
    ) -> Result<(), CellArtifactOwnerErrorV1> {
        split.validate_plan()?;
        let binding = split
            .inheritance
            .children
            .iter()
            .find(|binding| binding.child_cell_id == self.child_cell_id)
            .ok_or_else(|| CellArtifactOwnerErrorV1::UnknownChild(self.child_cell_id.clone()))?;
        if self.child_cell_id != manifest.cell_id
            || self.base_digest != binding.base_digest
            || self.organ_adapter_digest != binding.organ_adapter_digest
            || self.cell_adapter_digest != binding.cell_adapter_digest
            || self.head_digest != binding.head_digest
            || self.output_bundle_digest != manifest.child_bundle_digest
            || self.encoded_size_bytes != manifest.encoded_size_bytes
            || self.materialization_receipt_digest != self.content_digest()
        {
            return Err(CellArtifactOwnerErrorV1::ManifestBinding(
                self.child_cell_id.clone(),
            ));
        }
        Ok(())
    }
}

/// Receipt from the host CAS.  A receipt is accepted only for the exact
/// operation fence, child digest and size named by the manifest.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellArtifactCasReceiptV1 {
    pub operation_id: StableId,
    pub child_artifact_id: StableId,
    pub payload_digest: Digest32,
    pub encoded_size_bytes: u64,
    pub predecessor_cas_head_digest: Digest32,
    pub fence_digest: Digest32,
    pub receipt_digest: Digest32,
}

impl CellArtifactCasReceiptV1 {
    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        let mut bytes = b"hepta.learning.cell-artifact-cas-receipt.v1".to_vec();
        push_id(&mut bytes, &self.operation_id);
        push_id(&mut bytes, &self.child_artifact_id);
        for digest in [
            self.payload_digest,
            self.predecessor_cas_head_digest,
            self.fence_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&self.encoded_size_bytes.to_be_bytes());
        Digest32::of_bytes(&bytes)
    }

    pub(super) fn validate(&self) -> Result<(), CellArtifactOwnerErrorV1> {
        if self.payload_digest.is_zero()
            || self.fence_digest.is_zero()
            || self.encoded_size_bytes == 0
            || self.receipt_digest != self.content_digest()
        {
            return Err(CellArtifactOwnerErrorV1::InvalidPayloadReceipt(
                self.child_artifact_id.clone(),
            ));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellArtifactRegistryReceiptV1 {
    pub operation_id: StableId,
    pub predecessor_head_digest: Digest32,
    pub head_digest: Digest32,
    pub child_event_digests: Vec<Digest32>,
    pub records: usize,
    pub receipt_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellArtifactPublicationReceiptV1 {
    pub operation_id: StableId,
    pub split_digest: Digest32,
    pub fence_digest: Digest32,
    pub registry: CellArtifactRegistryReceiptV1,
    pub cas_receipt_digests: Vec<Digest32>,
    pub rollback_predecessor_id: StableId,
    pub state: CellArtifactPublicationStateV1,
    pub receipt_digest: Digest32,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellArtifactOwnerErrorV1 {
    Contract(CellSplitContractErrorV1),
    EmptyDigest(&'static str),
    UnknownChild(StableId),
    ChildCount,
    DuplicateChild(StableId),
    ManifestBinding(StableId),
    ManifestDigestMismatch(StableId),
    ParentManifestMismatch,
    GenerationMismatch,
    InvalidPayloadReceipt(StableId),
    MissingPayloadReceipt(StableId),
    ReceiptOperationMismatch(StableId),
    ReceiptFenceMismatch(StableId),
    ReceiptPayloadMismatch(StableId),
    RegistryHeadMismatch,
    RegistryProjection(ArtifactRegistryError),
    Storage(ArtifactStorageError),
    DurabilityReceiptMismatch,
    Io(std::io::ErrorKind),
    InvalidState,
    InvalidRollback(StableId),
    SelfEvaluate(StableId),
}

impl fmt::Display for CellArtifactOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for CellArtifactOwnerErrorV1 {}

impl From<CellSplitContractErrorV1> for CellArtifactOwnerErrorV1 {
    fn from(error: CellSplitContractErrorV1) -> Self {
        Self::Contract(error)
    }
}

impl From<ArtifactRegistryError> for CellArtifactOwnerErrorV1 {
    fn from(error: ArtifactRegistryError) -> Self {
        Self::RegistryProjection(error)
    }
}

impl From<ArtifactStorageError> for CellArtifactOwnerErrorV1 {
    fn from(error: ArtifactStorageError) -> Self {
        Self::Storage(error)
    }
}
