use super::*;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum DecisionCellPhaseV1 {
    Unloaded,
    Ready,
    Running,
    Retired,
    Tombstoned,
}

/// External artifact facts required to load a Decision policy.  The write
/// receipt is verified by `ArtifactCasOwnerV1`; this type additionally binds
/// its payload digest to the canonical policy profile.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionPolicyArtifactBindingV1 {
    pub artifact_id: StableId,
    pub expected_write: ArtifactWriteReceiptV1,
    pub state_checkpoint_digest: Digest32,
    pub source_owner: StableId,
    pub origin: RoleQualificationEvidenceOriginV1,
}

impl DecisionPolicyArtifactBindingV1 {
    pub(super) fn validate(&self) -> Result<(), DecisionCellOwnerErrorV1> {
        if self.artifact_id.as_str().is_empty() || self.source_owner.as_str().is_empty() {
            return Err(DecisionCellOwnerErrorV1::EmptyId("artifact owner binding"));
        }
        if self.state_checkpoint_digest.is_zero() {
            return Err(DecisionCellOwnerErrorV1::EmptyDigest("state checkpoint"));
        }
        if self.expected_write.artifact_id != self.artifact_id {
            return Err(DecisionCellOwnerErrorV1::Binding("artifact id"));
        }
        Ok(())
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionArtifactLoadReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub definition_digest: Digest32,
    pub profile_digest: Digest32,
    pub artifact_load_digest: Digest32,
    pub cas_load_receipt_digest: Digest32,
    pub registry_head_digest: Digest32,
    pub observer_evidence_digest: Option<Digest32>,
    pub origin: RoleQualificationEvidenceOriginV1,
    pub authority: AuthorityPosture,
}

impl DecisionArtifactLoadReceiptV1 {
    pub fn validate(&self) -> Result<(), DecisionCellOwnerErrorV1> {
        if self.cell_id.as_str().is_empty() {
            return Err(DecisionCellOwnerErrorV1::EmptyId("cell"));
        }
        for (label, digest) in [
            ("definition", self.definition_digest),
            ("profile", self.profile_digest),
            ("artifact load", self.artifact_load_digest),
            ("CAS load", self.cas_load_receipt_digest),
            ("registry head", self.registry_head_digest),
        ] {
            if digest.is_zero() {
                return Err(DecisionCellOwnerErrorV1::EmptyDigest(label));
            }
        }
        if self.observer_evidence_digest.is_some_and(Digest32::is_zero)
            || self.authority.grants_any()
        {
            return Err(DecisionCellOwnerErrorV1::InvalidReceipt);
        }
        Ok(())
    }

    pub fn content_digest(&self) -> Digest32 {
        Digest32::of_parts(&[
            DECISION_CELL_OWNER_SCHEMA_V1.as_bytes(),
            self.cell_id.as_str().as_bytes(),
            &self.generation.get().to_be_bytes(),
            self.definition_digest.as_array(),
            self.profile_digest.as_array(),
            self.artifact_load_digest.as_array(),
            self.cas_load_receipt_digest.as_array(),
            self.registry_head_digest.as_array(),
            self.observer_evidence_digest
                .unwrap_or(Digest32::ZERO)
                .as_array(),
        ])
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionStateRecoveryReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub restored_state_digest: Digest32,
    pub checkpoint_receipt_digest: Digest32,
    pub recovered: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionRollbackReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub from_state_digest: Digest32,
    pub restored_state_digest: Digest32,
    pub predecessor_receipt_digest: Digest32,
    pub rolled_back: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct DecisionTombstoneReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub state_tombstone_digest: Digest32,
    pub no_resurrection_witness_digest: Digest32,
    pub tombstoned: bool,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum DecisionCellOwnerErrorV1 {
    Adapter(DecisionAdapterErrorV1),
    Calibrated(CalibratedError),
    Artifact(ProductionOwnerError),
    Durable(String),
    Policy(QualifiedCalibratedError),
    Definition(CellRoleContractErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    Binding(&'static str),
    InvalidPhase(DecisionCellPhaseV1),
    InvalidReceipt,
    MissingStep,
    Tombstoned,
    ReplayMismatch,
}

impl fmt::Display for DecisionCellOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for DecisionCellOwnerErrorV1 {}

impl From<DecisionAdapterErrorV1> for DecisionCellOwnerErrorV1 {
    fn from(error: DecisionAdapterErrorV1) -> Self {
        Self::Adapter(error)
    }
}

impl From<ProductionOwnerError> for DecisionCellOwnerErrorV1 {
    fn from(error: ProductionOwnerError) -> Self {
        Self::Artifact(error)
    }
}

impl From<crate::DurableStateError> for DecisionCellOwnerErrorV1 {
    fn from(error: crate::DurableStateError) -> Self {
        Self::Durable(error.to_string())
    }
}

impl From<QualifiedCalibratedError> for DecisionCellOwnerErrorV1 {
    fn from(error: QualifiedCalibratedError) -> Self {
        Self::Policy(error)
    }
}

impl From<CalibratedError> for DecisionCellOwnerErrorV1 {
    fn from(error: CalibratedError) -> Self {
        Self::Calibrated(error)
    }
}
