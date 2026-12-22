//! Generic artifact, reload, execution and evaluation owner for learned roles.
//!
//! This module is intentionally a thin owner around the existing runtime and
//! role adapters.  It does not create a second runtime, a second store, or an
//! activation path.  A caller supplies the already materialized parameter
//! manifest, checkpoint/reload receipts and the typed role step produced by
//! the existing owner.  The owner binds those facts to one replayable record
//! for Representation, Predictor, Value, Decision or Evaluator roles.
//!
//! `MemoryRead` has a dedicated owner because its retrieval snapshot and
//! provenance have additional semantics.  `Plasticity` remains an update
//! proposal owner and is deliberately not admitted by this generic facade.

use std::error::Error;
use std::fmt;

use codex_hepta_cell_roles::CellRoleGateErrorV1;
use codex_hepta_cell_roles::CellRoleMetricProfileV1;
use codex_hepta_cell_roles::CellRoleMetricReceiptV1;
use codex_hepta_cell_roles::CellRoleStepV1;
use codex_hepta_cell_roles::RoleMetricAcceptancePolicyV1;
use codex_hepta_cell_roles::RoleMetricDecisionReceiptV1;
use codex_hepta_cell_roles::RoleMetricPolicyErrorV1;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::VerifyingKey;

use crate::ArtifactLoadReceiptV1;
use crate::ArtifactRegistry;
use crate::ArtifactWriteReceiptV1;
use crate::CellArtifactOwnerErrorV1;
use crate::CellParameterBundleManifestV1;
use crate::StateCommitReceiptV1;

pub const TYPED_ROLE_ARTIFACT_SCHEMA_V1: &str = "hepta.typed-role.artifact.v1";
pub const TYPED_ROLE_STEP_SCHEMA_V1: &str = "hepta.typed-role.step.v1";
pub const TYPED_ROLE_EVALUATION_SCHEMA_V1: &str = "hepta.typed-role.evaluation.v1";

/// External owner facts that accompany a typed artifact.  Keeping these
/// receipts in one value object prevents callers from accidentally omitting
/// a CAS, registry, checkpoint or reload witness.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct TypedRoleArtifactEvidenceV1 {
    pub provenance_digest: Digest32,
    pub cas_receipt_digest: Digest32,
    pub registry_receipt_digest: Digest32,
    pub state_checkpoint_digest: Digest32,
    pub reload_receipt_digest: Digest32,
}

impl TypedRoleArtifactEvidenceV1 {
    fn validate(&self) -> Result<(), TypedRoleOwnerErrorV1> {
        for (label, digest) in [
            ("provenance", self.provenance_digest),
            ("CAS receipt", self.cas_receipt_digest),
            ("registry receipt", self.registry_receipt_digest),
            ("state checkpoint", self.state_checkpoint_digest),
            ("reload receipt", self.reload_receipt_digest),
        ] {
            require_digest(digest, label)?;
        }
        Ok(())
    }
}

/// Roles whose model/state owner can use the generic facade.  MemoryRead has
/// a specialized retrieval owner and Plasticity has a candidate/update owner.
#[must_use]
pub const fn is_generic_learned_role(role: CellRoleV1) -> bool {
    matches!(
        role,
        CellRoleV1::Representation
            | CellRoleV1::Predictor
            | CellRoleV1::Value
            | CellRoleV1::Decision
            | CellRoleV1::Evaluator
    )
}

#[path = "typed_role_models.rs"]
mod models;

pub use models::TypedRoleArtifactV1;
pub use models::TypedRoleArtifactReceiptV1;
pub use models::TypedRoleStepReceiptV1;
pub use models::TypedRoleEvaluationReceiptV1;

/// Reusable owner facade for Representation/Predictor/Value/Decision/Evaluator.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleArtifactOwnerV1 {
    pub owner_id: StableId,
}

impl TypedRoleArtifactOwnerV1 {
    pub fn new(owner_id: StableId) -> Result<Self, TypedRoleOwnerErrorV1> {
        if owner_id.as_str().is_empty() {
            return Err(TypedRoleOwnerErrorV1::EmptyId("owner"));
        }
        Ok(Self { owner_id })
    }

    pub fn bind(
        &self,
        definition: CellDefinitionV2,
        parameter_manifest: CellParameterBundleManifestV1,
        evidence: TypedRoleArtifactEvidenceV1,
    ) -> Result<(TypedRoleArtifactV1, TypedRoleArtifactReceiptV1), TypedRoleOwnerErrorV1> {
        evidence.validate()?;
        let mut artifact = TypedRoleArtifactV1 {
            definition,
            parameter_manifest,
            provenance_digest: evidence.provenance_digest,
            cas_receipt_digest: evidence.cas_receipt_digest,
            registry_receipt_digest: evidence.registry_receipt_digest,
            state_checkpoint_digest: evidence.state_checkpoint_digest,
            reload_receipt_digest: evidence.reload_receipt_digest,
            artifact_digest: Digest32::ZERO,
        };
        artifact.artifact_digest = artifact.content_digest()?;
        artifact.validate()?;
        let mut receipt = TypedRoleArtifactReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            definition_digest: artifact.definition_digest()?,
            parameter_manifest_digest: artifact.parameter_manifest.manifest_digest,
            provenance_digest: evidence.provenance_digest,
            cas_receipt_digest: evidence.cas_receipt_digest,
            registry_receipt_digest: evidence.registry_receipt_digest,
            state_checkpoint_digest: evidence.state_checkpoint_digest,
            reload_receipt_digest: evidence.reload_receipt_digest,
            owner_id: self.owner_id.clone(),
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate_against(&artifact)?;
        Ok((artifact, receipt))
    }

    /// Require an exact durable-registry projection before accepting the
    /// typed artifact as production-side input.
    pub fn bind_registered(
        &self,
        registry: &ArtifactRegistry,
        definition: CellDefinitionV2,
        parameter_manifest: CellParameterBundleManifestV1,
        evidence: TypedRoleArtifactEvidenceV1,
    ) -> Result<(TypedRoleArtifactV1, TypedRoleArtifactReceiptV1), TypedRoleOwnerErrorV1> {
        parameter_manifest.validate()?;
        if registry.manifest(&parameter_manifest.artifact_id)
            != Some(&parameter_manifest.as_registry_manifest())
            || !registry.is_eligible(&parameter_manifest.artifact_id)
        {
            return Err(TypedRoleOwnerErrorV1::RegistryBinding);
        }
        self.bind(definition, parameter_manifest, evidence)
    }

    /// Bind a learned-role artifact from the signed CAS/load/state owners.
    /// This is the production path: the generic facade cannot be satisfied by
    /// manually supplying five unrelated digests.  The host and independent
    /// observer evidence gates are applied before the role artifact is
    /// admitted to the registry projection.
    #[allow(clippy::too_many_arguments)]
    pub fn bind_production(
        &self,
        registry: &ArtifactRegistry,
        key: &VerifyingKey,
        definition: CellDefinitionV2,
        parameter_manifest: CellParameterBundleManifestV1,
        write: &ArtifactWriteReceiptV1,
        load: &ArtifactLoadReceiptV1,
        state: &StateCommitReceiptV1,
    ) -> Result<(TypedRoleArtifactV1, TypedRoleArtifactReceiptV1), TypedRoleOwnerErrorV1> {
        write
            .verify_production(key)
            .map_err(|_| TypedRoleOwnerErrorV1::ArtifactBinding)?;
        load.verify_production(key)
            .map_err(|_| TypedRoleOwnerErrorV1::ArtifactBinding)?;
        state
            .verify_production(key)
            .map_err(|_| TypedRoleOwnerErrorV1::ArtifactBinding)?;
        if write.artifact_id != parameter_manifest.artifact_id
            || write.artifact_digest != load.artifact_digest
            || write.artifact_digest != parameter_manifest.child_bundle_digest
            || load.artifact_id != parameter_manifest.artifact_id
            || load.registry_head_digest != write.registry_head_digest
            || state.cell_id != definition.cell_id
            || state.generation != definition.generation
            || state.state_schema_digest != definition.state_schema_digest
        {
            return Err(TypedRoleOwnerErrorV1::ArtifactBinding);
        }
        let evidence = TypedRoleArtifactEvidenceV1 {
            provenance_digest: Digest32::of_parts(&[
                b"hepta.typed-role.production-provenance.v1",
                write.content_digest().as_array(),
                load.content_digest().as_array(),
                state.content_digest().as_array(),
            ]),
            cas_receipt_digest: write.content_digest(),
            registry_receipt_digest: load.registry_head_digest,
            state_checkpoint_digest: state.content_digest(),
            reload_receipt_digest: load.content_digest(),
        };
        self.bind_registered(registry, definition, parameter_manifest, evidence)
    }

    /// Join a role adapter's immutable step to the artifact owner.  The
    /// runtime and adapter remain external; this method only creates the
    /// durable boundary receipt.
    pub fn record_step(
        &self,
        artifact: &TypedRoleArtifactV1,
        step: &CellStepReceiptV1,
    ) -> Result<TypedRoleStepReceiptV1, TypedRoleOwnerErrorV1> {
        artifact.validate()?;
        step.validate()?;
        if !is_generic_learned_role(step.role)
            || step.role != artifact.definition.role
            || step.cell_id != artifact.definition.cell_id
            || step.generation != artifact.definition.generation
            || step.scope_digest != artifact.definition.scope_digest
            || step.capability_digest != artifact.definition.capability_digest()?
        {
            return Err(TypedRoleOwnerErrorV1::StepBinding);
        }
        let mut receipt = TypedRoleStepReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            cell_step_receipt: step.clone(),
            replay_digest: Digest32::ZERO,
        };
        receipt.replay_digest = receipt.content_digest();
        receipt.validate_against(artifact)?;
        Ok(receipt)
    }

    /// Accept a step directly from any existing typed role adapter.  The
    /// generic result is intentionally ignored by this persistence owner: the
    /// role adapter remains responsible for its typed value, while this owner
    /// binds the immutable receipt to artifact/state evidence.
    pub fn record_adapter_step<T>(
        &self,
        artifact: &TypedRoleArtifactV1,
        step: &CellRoleStepV1<T>,
    ) -> Result<TypedRoleStepReceiptV1, TypedRoleOwnerErrorV1> {
        self.record_step(artifact, &step.receipt)
    }

    /// Re-run the existing adapter/runtime and compare its new immutable step
    /// with the prior owner receipt.  No state or route mutation occurs here.
    pub fn replay_step(
        &self,
        artifact: &TypedRoleArtifactV1,
        expected: &TypedRoleStepReceiptV1,
        actual_step: &CellStepReceiptV1,
    ) -> Result<(), TypedRoleOwnerErrorV1> {
        expected.validate_against(artifact)?;
        let actual = self.record_step(artifact, actual_step)?;
        if actual != *expected {
            return Err(TypedRoleOwnerErrorV1::ReplayMismatch);
        }
        Ok(())
    }

    /// Replay helper for callers that have re-run an existing typed adapter.
    pub fn replay_adapter_step<T>(
        &self,
        artifact: &TypedRoleArtifactV1,
        expected: &TypedRoleStepReceiptV1,
        actual_step: &CellRoleStepV1<T>,
    ) -> Result<(), TypedRoleOwnerErrorV1> {
        self.replay_step(artifact, expected, &actual_step.receipt)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TypedRoleEvaluationOwnerV1 {
    pub evaluator_id: StableId,
}

impl TypedRoleEvaluationOwnerV1 {
    pub fn new(evaluator_id: StableId) -> Result<Self, TypedRoleOwnerErrorV1> {
        if evaluator_id.as_str().is_empty() {
            return Err(TypedRoleOwnerErrorV1::EmptyId("evaluator"));
        }
        Ok(Self { evaluator_id })
    }

    pub fn record(
        &self,
        artifact: &TypedRoleArtifactV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<TypedRoleEvaluationReceiptV1, TypedRoleOwnerErrorV1> {
        artifact.validate()?;
        metrics.validate_structure_against(profile)?;
        if metrics.role != artifact.definition.role
            || metrics.cell_id != artifact.definition.cell_id
            || metrics.generation != artifact.definition.generation
            || metrics.evaluator_id != self.evaluator_id
        {
            return Err(TypedRoleOwnerErrorV1::EvaluationBinding);
        }
        let mut receipt = TypedRoleEvaluationReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            cell_id: artifact.definition.cell_id.clone(),
            generation: artifact.definition.generation,
            role: artifact.definition.role,
            profile_digest: profile.content_digest()?,
            metric_receipt_digest: metrics.content_digest(profile)?,
            baseline_digest: profile.no_change_baseline_digest,
            future_window_digest: profile.future_window_digest,
            evaluator_id: self.evaluator_id.clone(),
            evidence_digest: metrics.evidence_digest,
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate_against(artifact, profile, metrics)?;
        Ok(receipt)
    }

    /// Execute the frozen role policy as an independent evaluator and return
    /// both the artifact-bound evaluation receipt and the authority-free
    /// threshold decision.  Retain/quarantine/activation remains outside
    /// this owner.
    pub fn evaluate_policy(
        &self,
        artifact: &TypedRoleArtifactV1,
        profile: &CellRoleMetricProfileV1,
        policy: &RoleMetricAcceptancePolicyV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<(TypedRoleEvaluationReceiptV1, RoleMetricDecisionReceiptV1), TypedRoleOwnerErrorV1>
    {
        let evaluation = self.record(artifact, profile, metrics)?;
        let decision = policy
            .evaluate(profile, metrics)
            .map_err(TypedRoleOwnerErrorV1::Policy)?;
        Ok((evaluation, decision))
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum TypedRoleOwnerErrorV1 {
    Contract(CellRoleContractErrorV1),
    Metric(CellRoleGateErrorV1),
    Policy(RoleMetricPolicyErrorV1),
    Artifact(CellArtifactOwnerErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    UnsupportedRole(CellRoleV1),
    ArtifactBinding,
    ArtifactDigestMismatch,
    ReceiptBinding,
    StepBinding,
    RegistryBinding,
    ReplayMismatch,
    EvaluationBinding,
}

impl fmt::Display for TypedRoleOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for TypedRoleOwnerErrorV1 {}

impl From<CellRoleContractErrorV1> for TypedRoleOwnerErrorV1 {
    fn from(value: CellRoleContractErrorV1) -> Self {
        Self::Contract(value)
    }
}

impl From<CellRoleGateErrorV1> for TypedRoleOwnerErrorV1 {
    fn from(value: CellRoleGateErrorV1) -> Self {
        Self::Metric(value)
    }
}

impl From<RoleMetricPolicyErrorV1> for TypedRoleOwnerErrorV1 {
    fn from(value: RoleMetricPolicyErrorV1) -> Self {
        Self::Policy(value)
    }
}

impl From<CellArtifactOwnerErrorV1> for TypedRoleOwnerErrorV1 {
    fn from(value: CellArtifactOwnerErrorV1) -> Self {
        Self::Artifact(value)
    }
}

fn require_digest(value: Digest32, label: &'static str) -> Result<(), TypedRoleOwnerErrorV1> {
    if value.is_zero() {
        Err(TypedRoleOwnerErrorV1::EmptyDigest(label))
    } else {
        Ok(())
    }
}

fn append_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "typed_role_tests.rs"]
mod tests;
