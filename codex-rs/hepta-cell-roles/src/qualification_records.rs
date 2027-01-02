use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleGateErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::error::Error as StdError;
use std::fmt;

pub const ROLE_QUALIFICATION_HARNESS_SCHEMA_V1: &str = "hepta.cell-role.qualification-harness.v1";

/// Provenance of a qualification input.  `TargetHostMeasurement` is an
/// origin label only; an independent host/observer verifier must still
/// authenticate the corresponding receipt before production admission.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RoleQualificationEvidenceOriginV1 {
    LocalSimulation,
    RepositoryQualification,
    TargetHostMeasurement,
}

impl RoleQualificationEvidenceOriginV1 {
    pub(crate) const fn tag(self) -> u8 {
        match self {
            Self::LocalSimulation => 0,
            Self::RepositoryQualification => 1,
            Self::TargetHostMeasurement => 2,
        }
    }
}

/// Artifact and reload facts supplied by the existing artifact owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleQualificationArtifactReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub definition_digest: Digest32,
    pub artifact_digest: Digest32,
    pub cas_receipt_digest: Digest32,
    pub registry_receipt_digest: Digest32,
    pub state_checkpoint_digest: Digest32,
    pub reload_receipt_digest: Digest32,
    pub origin: RoleQualificationEvidenceOriginV1,
    pub authority: AuthorityPosture,
}

impl RoleQualificationArtifactReceiptV1 {
    pub fn validate_against(
        &self,
        definition: &CellDefinitionV2,
    ) -> Result<(), RoleQualificationErrorV1> {
        let expected_definition = definition
            .content_digest()
            .map_err(RoleQualificationErrorV1::Definition)?;
        if self.cell_id != definition.cell_id
            || self.generation != definition.generation
            || self.role != definition.role
            || self.definition_digest != expected_definition
        {
            return Err(RoleQualificationErrorV1::Binding("artifact definition"));
        }
        require_id(&self.cell_id, "cell")?;
        for (label, digest) in [
            ("definition", self.definition_digest),
            ("artifact", self.artifact_digest),
            ("CAS receipt", self.cas_receipt_digest),
            ("registry receipt", self.registry_receipt_digest),
            ("state checkpoint", self.state_checkpoint_digest),
            ("reload receipt", self.reload_receipt_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(RoleQualificationErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        digest_parts(
            b"hepta.cell-role.qualification.artifact-receipt.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                &[self.role.tag()],
                self.definition_digest.as_array(),
                self.artifact_digest.as_array(),
                self.cas_receipt_digest.as_array(),
                self.registry_receipt_digest.as_array(),
                self.state_checkpoint_digest.as_array(),
                self.reload_receipt_digest.as_array(),
                &[self.origin.tag()],
            ],
        )
    }
}

/// A bounded fault/recovery observation from the role's real state owner.
/// The booleans report what the owner observed; they do not grant an
/// activation decision.  In particular, a local simulation cannot become a
/// target-host witness merely by changing `origin`.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RoleQualificationFaultKindV1 {
    ArtifactReload,
    CheckpointRestart,
    PowerLossRecovery,
    Rollback,
    StaleGeneration,
    RouteFence,
}

impl RoleQualificationFaultKindV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::ArtifactReload => 0,
            Self::CheckpointRestart => 1,
            Self::PowerLossRecovery => 2,
            Self::Rollback => 3,
            Self::StaleGeneration => 4,
            Self::RouteFence => 5,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleQualificationFaultReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub kind: RoleQualificationFaultKindV1,
    pub recovery_receipt_digest: Digest32,
    pub rollback_receipt_digest: Digest32,
    pub tombstone_receipt_digest: Digest32,
    pub no_resurrection_witness_digest: Digest32,
    pub recovered: bool,
    pub rollback_verified: bool,
    pub no_resurrection_verified: bool,
    pub origin: RoleQualificationEvidenceOriginV1,
    pub authority: AuthorityPosture,
}

impl RoleQualificationFaultReceiptV1 {
    pub fn validate_against(
        &self,
        definition: &CellDefinitionV2,
    ) -> Result<(), RoleQualificationErrorV1> {
        if self.cell_id != definition.cell_id
            || self.generation != definition.generation
            || self.role != definition.role
        {
            return Err(RoleQualificationErrorV1::Binding("fault definition"));
        }
        require_id(&self.cell_id, "cell")?;
        for (label, digest) in [
            ("recovery receipt", self.recovery_receipt_digest),
            ("rollback receipt", self.rollback_receipt_digest),
            ("tombstone receipt", self.tombstone_receipt_digest),
            (
                "no-resurrection witness",
                self.no_resurrection_witness_digest,
            ),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(RoleQualificationErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        digest_parts(
            b"hepta.cell-role.qualification.fault-receipt.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                &[self.role.tag(), self.kind.tag()],
                self.recovery_receipt_digest.as_array(),
                self.rollback_receipt_digest.as_array(),
                self.tombstone_receipt_digest.as_array(),
                self.no_resurrection_witness_digest.as_array(),
                &[u8::from(self.recovered)],
                &[u8::from(self.rollback_verified)],
                &[u8::from(self.no_resurrection_verified)],
                &[self.origin.tag()],
            ],
        )
    }
}

/// Disposition emitted by an evaluator that is independent from the owner
/// which produced the candidate.  A disposition is evidence, not a promotion
/// command; the durable ledger and policy owner still decide retention.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RoleIndependentEvaluatorDispositionV1 {
    Retain,
    Quarantine,
    Reject,
    InsufficientEvidence,
}

impl RoleIndependentEvaluatorDispositionV1 {
    const fn tag(self) -> u8 {
        match self {
            Self::Retain => 0,
            Self::Quarantine => 1,
            Self::Reject => 2,
            Self::InsufficientEvidence => 3,
        }
    }
}

/// Typed evaluator evidence for one harness run.  This is deliberately
/// separate from the role metric receipt: a metric producer may be the role's
/// proposer, while this receipt must be issued by a different evaluator.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleIndependentEvaluatorReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub evaluator_id: StableId,
    pub proposer_id: StableId,
    /// Digest of the artifact/step/metric/fault evidence bundle, before this
    /// evaluator receipt is attached.  This avoids a self-referential digest.
    pub evaluated_receipt_digest: Digest32,
    pub disposition: RoleIndependentEvaluatorDispositionV1,
    pub evidence_digest: Digest32,
    pub authority: AuthorityPosture,
}

impl RoleIndependentEvaluatorReceiptV1 {
    pub fn validate_against(
        &self,
        definition: &CellDefinitionV2,
        expected_evaluated_receipt_digest: Digest32,
    ) -> Result<(), RoleQualificationErrorV1> {
        if self.cell_id != definition.cell_id
            || self.generation != definition.generation
            || self.role != definition.role
        {
            return Err(RoleQualificationErrorV1::Binding("evaluator definition"));
        }
        require_id(&self.cell_id, "cell")?;
        require_id(&self.evaluator_id, "evaluator")?;
        require_id(&self.proposer_id, "proposer")?;
        if self.evaluator_id == self.proposer_id {
            return Err(RoleQualificationErrorV1::EvaluatorIsProposer);
        }
        require_digest(expected_evaluated_receipt_digest, "evaluated receipt")?;
        if self.evaluated_receipt_digest != expected_evaluated_receipt_digest {
            return Err(RoleQualificationErrorV1::Binding("evaluated receipt"));
        }
        require_digest(self.evidence_digest, "evaluator evidence")?;
        if self.authority.grants_any() {
            return Err(RoleQualificationErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        digest_parts(
            b"hepta.cell-role.qualification.independent-evaluator.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                &[self.role.tag()],
                self.evaluator_id.as_str().as_bytes(),
                self.proposer_id.as_str().as_bytes(),
                self.evaluated_receipt_digest.as_array(),
                &[self.disposition.tag()],
                self.evidence_digest.as_array(),
            ],
        )
    }
}

/// Errors an owner can return while the harness asks it to reload, step, or
/// exercise a bounded fault.  The harness intentionally keeps this small so
/// an owner can map its existing runtime/store error without introducing a
/// second runtime abstraction.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum RoleQualificationOwnerErrorV1 {
    ArtifactUnavailable,
    StateUnavailable,
    FaultUnavailable,
}

impl fmt::Display for RoleQualificationOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for RoleQualificationOwnerErrorV1 {}

/// Existing runtime/persistence owners implement this interface.  It is a
/// qualification seam, not an execution engine: the owner remains responsible
/// for actual artifact storage, checkpointing, routing, and target-host
/// observation.
pub trait RoleQualificationOwnerV1 {
    fn definition(&self) -> &CellDefinitionV2;

    fn reload_artifact(
        &mut self,
    ) -> Result<RoleQualificationArtifactReceiptV1, RoleQualificationOwnerErrorV1>;

    fn step(
        &mut self,
        input_frontier_digest: Digest32,
    ) -> Result<CellStepReceiptV1, RoleQualificationOwnerErrorV1>;

    fn exercise_fault(
        &mut self,
        kind: RoleQualificationFaultKindV1,
    ) -> Result<RoleQualificationFaultReceiptV1, RoleQualificationOwnerErrorV1>;
}

/// Replayable join of role owner, artifact/reload, step, metric, fault, and
/// evaluator evidence.  This receipt has no `accepted`, `retained`, or
/// `production_qualified` field.  Independent signed admission remains the
/// responsibility of the learning-ledger/evaluator owner.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleQualificationReceiptV1 {
    pub cell_id: StableId,
    pub generation: Generation,
    pub role: CellRoleV1,
    pub definition_digest: Digest32,
    pub artifact_receipt_digest: Digest32,
    pub step_receipt_digest: Digest32,
    pub metric_receipt_digest: Digest32,
    pub fault_receipt_digest: Digest32,
    pub evaluator_receipt_digest: Digest32,
    pub origin: RoleQualificationEvidenceOriginV1,
    pub authority: AuthorityPosture,
}

impl RoleQualificationReceiptV1 {
    /// Identity of the five owner records evaluated before the evaluator's
    /// own receipt is attached. This digest conveys no authentication or authority.
    #[must_use]
    pub fn pre_evaluator_evidence_digest(&self) -> Digest32 {
        qualification_evidence_digest(
            self.definition_digest,
            self.artifact_receipt_digest,
            self.step_receipt_digest,
            self.metric_receipt_digest,
            self.fault_receipt_digest,
        )
    }

    pub fn validate(&self) -> Result<(), RoleQualificationErrorV1> {
        require_id(&self.cell_id, "cell")?;
        for (label, digest) in [
            ("definition", self.definition_digest),
            ("artifact receipt", self.artifact_receipt_digest),
            ("step receipt", self.step_receipt_digest),
            ("metric receipt", self.metric_receipt_digest),
            ("fault receipt", self.fault_receipt_digest),
            ("evaluator receipt", self.evaluator_receipt_digest),
        ] {
            require_digest(digest, label)?;
        }
        if self.authority.grants_any() {
            return Err(RoleQualificationErrorV1::AuthorityGrant);
        }
        Ok(())
    }

    #[must_use]
    pub fn content_digest(&self) -> Digest32 {
        digest_parts(
            b"hepta.cell-role.qualification.receipt.v1",
            &[
                self.cell_id.as_str().as_bytes(),
                &self.generation.get().to_be_bytes(),
                &[self.role.tag()],
                self.definition_digest.as_array(),
                self.artifact_receipt_digest.as_array(),
                self.step_receipt_digest.as_array(),
                self.metric_receipt_digest.as_array(),
                self.fault_receipt_digest.as_array(),
                self.evaluator_receipt_digest.as_array(),
                &[self.origin.tag()],
            ],
        )
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RoleQualificationErrorV1 {
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    AuthorityGrant,
    Binding(&'static str),
    RoleMismatch {
        expected: CellRoleV1,
        actual: CellRoleV1,
    },
    Definition(CellRoleContractErrorV1),
    Contract(CellRoleContractErrorV1),
    Metric(CellRoleGateErrorV1),
    Owner(RoleQualificationOwnerErrorV1),
    EvaluatorIsProposer,
}

impl fmt::Display for RoleQualificationErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl StdError for RoleQualificationErrorV1 {}

fn require_id(id: &StableId, label: &'static str) -> Result<(), RoleQualificationErrorV1> {
    if id.as_str().is_empty() {
        Err(RoleQualificationErrorV1::EmptyId(label))
    } else {
        Ok(())
    }
}

pub(super) fn require_digest(
    digest: Digest32,
    label: &'static str,
) -> Result<(), RoleQualificationErrorV1> {
    if digest.is_zero() {
        Err(RoleQualificationErrorV1::EmptyDigest(label))
    } else {
        Ok(())
    }
}

pub(super) fn digest_parts(domain: &[u8], parts: &[&[u8]]) -> Digest32 {
    let mut bytes = domain.to_vec();
    for part in parts {
        bytes.extend_from_slice(&(part.len() as u64).to_be_bytes());
        bytes.extend_from_slice(part);
    }
    Digest32::of_bytes(&bytes)
}

pub(super) fn qualification_evidence_digest(
    definition_digest: Digest32,
    artifact_receipt_digest: Digest32,
    step_receipt_digest: Digest32,
    metric_receipt_digest: Digest32,
    fault_receipt_digest: Digest32,
) -> Digest32 {
    digest_parts(
        b"hepta.cell-role.qualification.evidence-bundle.v1",
        &[
            definition_digest.as_array(),
            artifact_receipt_digest.as_array(),
            step_receipt_digest.as_array(),
            metric_receipt_digest.as_array(),
            fault_receipt_digest.as_array(),
        ],
    )
}
