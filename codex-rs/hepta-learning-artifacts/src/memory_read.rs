//! Formal production-side seam for a `MemoryRead` artifact.
//!
//! The experimental MemoryCell labs may use their own bundle encoding.  This
//! module deliberately does not pretend to load that encoding or to own a
//! cognitive store.  Instead it binds an externally materialized payload to
//! the shared `CellDefinitionV2`, the cell-specific parameter manifest and the
//! existing retrieval role adapter.  Every operation produces a deterministic
//! receipt that can be replayed from the same immutable inputs.

use std::error::Error;
use std::fmt;

use codex_hepta_cell_roles::CellAdapterContextV1;
use codex_hepta_cell_roles::CellRoleAdapterErrorV1;
use codex_hepta_cell_roles::CellRoleGateErrorV1;
use codex_hepta_cell_roles::CellRoleMetricProfileV1;
use codex_hepta_cell_roles::CellRoleMetricReceiptV1;
use codex_hepta_cell_roles::CellRoleStepV1;
use codex_hepta_cell_roles::MemoryReadAdapterV1;
use codex_hepta_cell_roles::MemoryReadResultV1;
use codex_hepta_memory_retrieval::RetrievalReceipt;
use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleContractErrorV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::CellStepReceiptV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::SigningKey;

use crate::ArtifactRegistry;
use crate::CellArtifactOwnerErrorV1;
use crate::CellParameterBundleManifestV1;
use crate::DurableStateError;
use crate::DurableStateOwnerV1;
use crate::StateCheckpointOwnerV1;
use crate::StateCheckpointSnapshotV1;
use crate::StateCommitReceiptV1;
use crate::StateTombstoneReceiptV1;

pub const MEMORY_READ_ARTIFACT_SCHEMA_V1: &str = "hepta.memory-read.artifact.v1";
pub const MEMORY_READ_STEP_SCHEMA_V1: &str = "hepta.memory-read.step.v1";
pub const MEMORY_READ_EVALUATION_SCHEMA_V1: &str = "hepta.memory-read.evaluation.v1";
pub const DURABLE_MEMORY_READ_STATE_OWNER_SCHEMA_V1: &str =
    "hepta.memory-read.durable-state-owner.v1";

#[path = "memory_read_models.rs"]
mod models;

pub use models::MemoryReadArtifactReceiptV1;
pub use models::MemoryReadArtifactV1;
pub use models::MemoryReadEvaluationReceiptV1;
pub use models::MemoryReadExecutionV1;
pub use models::MemoryReadStepReceiptV1;

/// Production-side owner facade. It validates external materialization and
/// delegates retrieval semantics to the existing role adapter.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadArtifactOwnerV1 {
    pub owner_id: StableId,
}

impl MemoryReadArtifactOwnerV1 {
    pub fn new(owner_id: StableId) -> Result<Self, MemoryReadOwnerErrorV1> {
        if owner_id.as_str().is_empty() {
            return Err(MemoryReadOwnerErrorV1::EmptyId("owner"));
        }
        Ok(Self { owner_id })
    }

    pub fn bind(
        &self,
        definition: CellDefinitionV2,
        parameter_manifest: CellParameterBundleManifestV1,
        experimental_bundle_digest: Digest32,
    ) -> Result<(MemoryReadArtifactV1, MemoryReadArtifactReceiptV1), MemoryReadOwnerErrorV1> {
        let mut artifact = MemoryReadArtifactV1 {
            definition,
            parameter_manifest,
            experimental_bundle_digest,
            artifact_digest: Digest32::ZERO,
        };
        artifact.artifact_digest = artifact.content_digest()?;
        artifact.validate()?;
        let mut receipt = MemoryReadArtifactReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            definition_digest: artifact.definition_digest()?,
            parameter_manifest_digest: artifact.parameter_manifest.manifest_digest,
            experimental_bundle_digest,
            owner_id: self.owner_id.clone(),
            receipt_digest: Digest32::ZERO,
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.validate_against(&artifact)?;
        Ok((artifact, receipt))
    }

    /// Bind only after the generic durable registry contains the exact typed
    /// parameter manifest projection. This prevents an unregistered digest
    /// from being treated as a production MemoryRead artifact.
    pub fn bind_registered(
        &self,
        registry: &ArtifactRegistry,
        definition: CellDefinitionV2,
        parameter_manifest: CellParameterBundleManifestV1,
        experimental_bundle_digest: Digest32,
    ) -> Result<(MemoryReadArtifactV1, MemoryReadArtifactReceiptV1), MemoryReadOwnerErrorV1> {
        parameter_manifest.validate()?;
        let projected = parameter_manifest.as_registry_manifest();
        if registry.manifest(&parameter_manifest.artifact_id) != Some(&projected)
            || !registry.is_eligible(&parameter_manifest.artifact_id)
        {
            return Err(MemoryReadOwnerErrorV1::RegistryBinding);
        }
        self.bind(definition, parameter_manifest, experimental_bundle_digest)
    }

    pub fn execute(
        &self,
        artifact: &MemoryReadArtifactV1,
        context: &CellAdapterContextV1,
        query_digest: Digest32,
        retrieval: &RetrievalReceipt,
    ) -> Result<MemoryReadExecutionV1, MemoryReadOwnerErrorV1> {
        artifact.validate()?;
        if query_digest.is_zero() {
            return Err(MemoryReadOwnerErrorV1::EmptyDigest("query"));
        }
        let capability_digest = artifact.definition.capability_digest()?;
        if context.cell_id != artifact.definition.cell_id
            || context.generation != artifact.definition.generation
            || context.scope_digest != artifact.definition.scope_digest
            || context.capability_digest != capability_digest
        {
            return Err(MemoryReadOwnerErrorV1::ContextBinding);
        }
        let role_step = MemoryReadAdapterV1::adapt(context, retrieval)?;
        let mut receipt = MemoryReadStepReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            query_digest,
            retrieval_receipt_digest: retrieval.receipt_digest,
            cell_step_receipt: role_step.receipt.clone(),
            replay_digest: Digest32::ZERO,
        };
        receipt.replay_digest = receipt.content_digest();
        receipt.validate_against(artifact)?;
        Ok(MemoryReadExecutionV1 {
            result: role_step.result.clone(),
            role_step,
            receipt,
        })
    }

    /// Recompute one step from immutable inputs and compare the resulting
    /// receipt byte-for-byte with the persisted witness. A mismatch is
    /// fail-closed and does not mutate artifact or route state.
    pub fn replay(
        &self,
        artifact: &MemoryReadArtifactV1,
        context: &CellAdapterContextV1,
        query_digest: Digest32,
        retrieval: &RetrievalReceipt,
        expected: &MemoryReadStepReceiptV1,
    ) -> Result<(), MemoryReadOwnerErrorV1> {
        expected.validate_against(artifact)?;
        let actual = self.execute(artifact, context, query_digest, retrieval)?;
        if actual.receipt != *expected {
            return Err(MemoryReadOwnerErrorV1::ReplayMismatch);
        }
        Ok(())
    }
}

#[path = "memory_read_state.rs"]
mod state;

pub use state::DurableMemoryReadStateOwnerErrorV1;
pub use state::DurableMemoryReadStateOwnerV1;

/// Evaluation owner seam. It records evidence but deliberately does not
/// decide retention, activation or promotion.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct MemoryReadEvaluationOwnerV1 {
    pub evaluator_id: StableId,
}

impl MemoryReadEvaluationOwnerV1 {
    pub fn new(evaluator_id: StableId) -> Result<Self, MemoryReadOwnerErrorV1> {
        if evaluator_id.as_str().is_empty() {
            return Err(MemoryReadOwnerErrorV1::EmptyId("evaluator"));
        }
        Ok(Self { evaluator_id })
    }

    pub fn record(
        &self,
        artifact: &MemoryReadArtifactV1,
        profile: &CellRoleMetricProfileV1,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<MemoryReadEvaluationReceiptV1, MemoryReadOwnerErrorV1> {
        artifact.validate()?;
        metrics.validate_structure_against(profile)?;
        if metrics.role != CellRoleV1::MemoryRead || metrics.evaluator_id != self.evaluator_id {
            return Err(MemoryReadOwnerErrorV1::EvaluationBinding);
        }
        if metrics.cell_id != artifact.definition.cell_id
            || metrics.generation != artifact.definition.generation
        {
            return Err(MemoryReadOwnerErrorV1::EvaluationBinding);
        }
        let profile_digest = profile.content_digest()?;
        let metric_receipt_digest = metrics.content_digest(profile)?;
        let mut receipt = MemoryReadEvaluationReceiptV1 {
            artifact_digest: artifact.artifact_digest,
            cell_id: artifact.definition.cell_id.clone(),
            generation: artifact.definition.generation,
            profile_digest,
            metric_receipt_digest,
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
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum MemoryReadOwnerErrorV1 {
    Contract(CellRoleContractErrorV1),
    Adapter(CellRoleAdapterErrorV1),
    Metric(CellRoleGateErrorV1),
    Artifact(CellArtifactOwnerErrorV1),
    EmptyId(&'static str),
    EmptyDigest(&'static str),
    RoleMismatch,
    ArtifactBinding,
    ArtifactDigestMismatch,
    ReceiptBinding,
    StepBinding,
    ContextBinding,
    RegistryBinding,
    ReplayMismatch,
    EvaluationBinding,
}

impl fmt::Display for MemoryReadOwnerErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl Error for MemoryReadOwnerErrorV1 {}

impl From<CellRoleContractErrorV1> for MemoryReadOwnerErrorV1 {
    fn from(value: CellRoleContractErrorV1) -> Self {
        Self::Contract(value)
    }
}

impl From<CellRoleAdapterErrorV1> for MemoryReadOwnerErrorV1 {
    fn from(value: CellRoleAdapterErrorV1) -> Self {
        Self::Adapter(value)
    }
}

impl From<CellRoleGateErrorV1> for MemoryReadOwnerErrorV1 {
    fn from(value: CellRoleGateErrorV1) -> Self {
        Self::Metric(value)
    }
}

impl From<CellArtifactOwnerErrorV1> for MemoryReadOwnerErrorV1 {
    fn from(value: CellArtifactOwnerErrorV1) -> Self {
        Self::Artifact(value)
    }
}

fn append_id(bytes: &mut Vec<u8>, id: &StableId) {
    let value = id.as_str().as_bytes();
    bytes.extend_from_slice(&(value.len() as u64).to_be_bytes());
    bytes.extend_from_slice(value);
}

#[cfg(test)]
#[path = "memory_read_tests.rs"]
mod tests;
