//! Opt-in role binding for existing Cell kernels and witnessed V1 journals.
//! Role names describe responsibilities. They do not authorize side effects.

use std::sync::Arc;

use codex_hepta_types::CellDefinitionV2;
use codex_hepta_types::CellRoleMetricProfileV1;
use codex_hepta_types::CellRoleMetricReceiptV1;
use codex_hepta_types::CellRoleV1;
use codex_hepta_types::Digest32;

use crate::CellDefinitionV1;
use crate::CellExecutionError;
use crate::CellKernelFrontierV1;
use crate::CellKernelSignalV1;
use crate::CellKernelTickV1;
use crate::CellKernelV1;
use crate::CellScopeV1;
use crate::CellStateOwnerV1;
use crate::CellStepInputV1;
use crate::NeuronRuntimeConfigV1;
use crate::canonical_cell_step_request_digest_v1;
use crate::cell_kernel::sealed;

/// Communication is carried by a particular family, never a wildcard at replay.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum CellFamilyV1 {
    Perception,
    Memory,
    Prediction,
    Control,
    Action,
    Verification,
    Learning,
}

impl CellFamilyV1 {
    fn tag(self) -> u8 {
        match self {
            Self::Perception => 1,
            Self::Memory => 2,
            Self::Prediction => 3,
            Self::Control => 4,
            Self::Action => 5,
            Self::Verification => 6,
            Self::Learning => 7,
        }
    }

    fn admits(self, role: CellRoleV1) -> bool {
        self == match role {
            CellRoleV1::Representation => Self::Perception,
            CellRoleV1::MemoryRead => Self::Memory,
            CellRoleV1::Predictor => Self::Prediction,
            CellRoleV1::Value | CellRoleV1::Decision | CellRoleV1::Planner | CellRoleV1::Router => {
                Self::Control
            }
            CellRoleV1::ActionProposal => Self::Action,
            CellRoleV1::Evaluator => Self::Verification,
            CellRoleV1::Plasticity => Self::Learning,
            CellRoleV1::Communication => return true,
        }
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RoleSeal {
    pub(crate) original: Digest32,
    pub(crate) bound: Digest32,
    family: CellFamilyV1,
    pub(crate) role: CellDefinitionV2,
    profile: CellRoleMetricProfileV1,
}

impl RoleSeal {
    pub(crate) fn classification(&self) -> (CellFamilyV1, CellRoleV1) {
        (self.family, self.role.role)
    }

    pub(crate) fn check_scope(&self, scope: &CellScopeV1) -> Result<(), CellExecutionError> {
        if self.role.scope_digest != scope.digest() {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(())
    }

    fn check_step(
        &self,
        scope: Digest32,
        objective: Digest32,
        body: Digest32,
    ) -> Result<(), CellExecutionError> {
        if self.role.scope_digest != scope
            || self.role.objective_digest != objective
            || self.role.parameter_bundle_digest != body
        {
            return Err(CellExecutionError::StateTransitionRejected);
        }
        Ok(())
    }
}

/// An immutable extension of the existing definition identity. The underlying
/// state machine retains its own validation, checkpoint type and calibration.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellRoleKernelV1<K: CellKernelV1> {
    kernel: K,
    seal: Arc<RoleSeal>,
}

impl<K: CellKernelV1> CellRoleKernelV1<K> {
    pub(crate) fn kernel(&self) -> &K {
        &self.kernel
    }

    pub fn family(&self) -> CellFamilyV1 {
        self.seal.family
    }

    pub fn role(&self) -> &CellDefinitionV2 {
        &self.seal.role
    }

    pub fn metric_profile(&self) -> &CellRoleMetricProfileV1 {
        &self.seal.profile
    }
}

impl<K: CellKernelV1> CellDefinitionV1<K> {
    /// The host must authenticate this configuration and resolve its ports and
    /// budgets. The join here checks internal consistency before any admission.
    pub fn bind_role(
        self,
        family: CellFamilyV1,
        scope: &CellScopeV1,
        role: CellDefinitionV2,
        profile: CellRoleMetricProfileV1,
    ) -> Result<CellDefinitionV1<CellRoleKernelV1<K>>, CellExecutionError> {
        if self.native.gaussian_worker_binding().is_some() {
            // This numeric-only family has no role-decision receipt adapter yet.
            // Do not hide its required external-worker route in a legacy wrapper.
            return Err(CellExecutionError::IncompatibleBundle);
        }
        let original = self.semantic_digest()?;
        let typed = role
            .content_digest()
            .map_err(|_| CellExecutionError::InvalidDefinition)?;
        let evaluation = profile
            .content_digest()
            .map_err(|_| CellExecutionError::InvalidDefinition)?;
        if scope.principal_digest.is_zero()
            || self.cell_id != scope.cell_id
            || role.scope_digest != scope.digest()
        {
            return Err(CellExecutionError::ScopeMismatch);
        }
        if self.native.role_seal().is_some()
            || !family.admits(role.role)
            || self.cell_id != role.cell_id
            || self.runtime.generation != role.generation
            || self.bundle_digest != role.parameter_bundle_digest
            || self.state_schema_digest != role.state_schema_digest
            || profile.role != role.role
            || profile.objective_digest != role.objective_digest
            || role.capability_profile.objective_digest != role.objective_digest
            || role.capability_profile.evaluation_profile_digest != evaluation
            || role.evidence_owner == role.owner_module
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        let mut bytes = b"hepta.cell.role-definition.v1".to_vec();
        bytes.push(family.tag());
        bytes.extend_from_slice(original.as_array());
        bytes.extend_from_slice(typed.as_array());
        let seal = RoleSeal {
            original,
            bound: Digest32::of_bytes(&bytes),
            family,
            role,
            profile,
        };
        Ok(CellDefinitionV1 {
            cell_id: self.cell_id,
            bundle_digest: self.bundle_digest,
            state_schema_digest: self.state_schema_digest,
            runtime: self.runtime,
            native: CellRoleKernelV1 {
                kernel: self.native,
                seal: Arc::new(seal),
            },
            candidates: self.candidates,
            max_input_bytes: self.max_input_bytes,
            max_queue_age_micros: self.max_queue_age_micros,
            max_resident_bytes: self.max_resident_bytes,
        })
    }
}

impl<K: CellKernelV1> sealed::Kernel for CellRoleKernelV1<K> {
    fn uses_sparse_checkpoint(&self) -> bool {
        self.kernel.uses_sparse_checkpoint()
    }

    fn role_seal(&self) -> Option<&RoleSeal> {
        Some(&self.seal)
    }
}

impl<K: CellKernelV1> CellKernelV1 for CellRoleKernelV1<K> {
    type Checkpoint = K::Checkpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        self.kernel.validate_runtime(runtime)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        self.seal
            .check_step(frontier.scope, frontier.objective, frontier.body)?;
        self.kernel.validate_frontier(frontier, previous)
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        self.seal.check_step(
            input.scope_digest,
            input.objective_digest,
            input.body_digest,
        )?;
        self.kernel.step(input, previous)
    }
}

impl<K: CellKernelV1> CellDefinitionV1<CellRoleKernelV1<K>> {
    /// Join a host-verified observation artifact to the owner's committed decision.
    /// A proposal, including one that missed its delivery deadline, is insufficient.
    pub fn role_evidence_digest(
        &self,
        owner: &impl CellStateOwnerV1<CellRoleKernelV1<K>>,
        input: &CellStepInputV1,
        observation_artifact: Digest32,
    ) -> Result<Digest32, CellExecutionError> {
        if observation_artifact.is_zero() {
            return Err(CellExecutionError::InvalidInput);
        }
        self.native.seal.check_step(
            input.scope.digest(),
            input.objective_digest,
            self.bundle_digest,
        )?;
        let request = canonical_cell_step_request_digest_v1(self, input)?;
        let committed = owner
            .lookup(&input.scope, &input.operation_id, request)?
            .ok_or(CellExecutionError::InferenceNotAdmitted)?;
        if committed.scope != input.scope
            || committed.operation_id != input.operation_id
            || committed.semantic_request_digest != request
            || committed.bundle_digest != self.bundle_digest
            || committed.source_frontier != input.source_frontier
            || committed.authority.grants_any()
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let mut bytes = b"hepta.cell.role-observation.v1".to_vec();
        for digest in [
            request,
            committed.operation_digest,
            committed.model_output_digest,
            committed.checkpoint_before,
            committed.checkpoint_after,
            observation_artifact,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.push(u8::from(committed.deadline_exceeded));
        bytes.extend_from_slice(committed.selected_candidate.as_str().as_bytes());
        Ok(Digest32::of_bytes(&bytes))
    }

    /// Check measurement identity and structure only. Authentication, independent
    /// measurement and any acceptance decision remain with the external owner.
    pub fn check_role_metrics(
        &self,
        owner: &impl CellStateOwnerV1<CellRoleKernelV1<K>>,
        input: &CellStepInputV1,
        observation_artifact: Digest32,
        metrics: &CellRoleMetricReceiptV1,
    ) -> Result<Digest32, CellExecutionError> {
        let role = self.native.role();
        if metrics.cell_id != role.cell_id
            || metrics.generation != role.generation
            || metrics.proposer_id != role.owner_module
            || metrics.evaluator_id != role.evidence_owner
            || metrics.evidence_digest
                != self.role_evidence_digest(owner, input, observation_artifact)?
        {
            return Err(CellExecutionError::InvalidInput);
        }
        metrics
            .content_digest(self.native.metric_profile())
            .map_err(|_| CellExecutionError::InvalidInput)
    }
}

/// Borrow the original encoder without erasing its checkpoint type.
pub struct CellRoleEncoderV1<'a, E>(pub &'a E);

impl<K: CellKernelV1, E: crate::CellInputEncoderV1<K>>
    crate::CellInputEncoderV1<CellRoleKernelV1<K>> for CellRoleEncoderV1<'_, E>
{
    fn encode(
        &self,
        request: &crate::CellEncodingRequestV1<'_, CellRoleKernelV1<K>>,
    ) -> Result<crate::CellEncodedInputV1, CellExecutionError> {
        self.0.encode(&crate::CellEncodingRequestV1 {
            scope: request.scope,
            source_frontier: request.source_frontier,
            encoder_digest: request.encoder_digest,
            observation: request.observation,
            checkpoint: request.checkpoint,
        })
    }
}
