//! Frozen, contextual auxiliary values consumed by the existing Cell owner.
//! Values are declarations about one model, not evidence of physical net return.

use std::sync::Arc;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CellCheckpointV1;
use crate::CellKernelV1;
use crate::NeuronRuntimeConfigV1;
use crate::cell_binding::semantic_request_digest;
use crate::cell_kernel::CellKernelFrontierV1;
use crate::cell_kernel::CellKernelSignalV1;
use crate::cell_kernel::CellKernelTickV1;
use crate::cell_kernel::sealed;
use crate::cell_types::*;
use crate::runtime_types::calibrate_kernel_signal;

/// Signed outward bounds, in exact multiples of 2^-32, for the declared
/// conditional auxiliary value of this action followed by the frozen policy.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellAuxiliaryValueV1 {
    pub candidate_id: StableId,
    pub lower_q32: i64,
    pub upper_q32: i64,
}

/// One fixed global-terminal quadratic auxiliary objective:
/// E[(1 + 2 * rate * center) * Y - rate * Y^2].
/// The common additive constant is omitted. Parameters are exact Q32 values;
/// rate must be positive. The payoff contract names terminal units and costs.
/// These identities do not prove a joint law, paid costs, or physical bounds.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellDeclaredAuxiliaryV1 {
    pub continuation_policy_digest: Digest32,
    pub payoff_contract_digest: Digest32,
    pub center_q32: i64,
    pub rate_q32: u64,
    pub values: Vec<CellAuxiliaryValueV1>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AuxiliarySeal {
    pub(crate) original: Digest32,
    pub(crate) bound: Digest32,
    request: Digest32,
    input: CellStepInputV1,
    checkpoint_before: Digest32,
    declared: CellDeclaredAuxiliaryV1,
}

/// The original state kernel and calibration remain unchanged. This immutable
/// wrapper changes the decision policy for exactly the bound request/context.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellAuxiliaryKernelV1<K: CellKernelV1> {
    kernel: K,
    seal: Arc<AuxiliarySeal>,
}

impl<K: CellKernelV1> CellAuxiliaryKernelV1<K> {
    pub fn declared_auxiliary(&self) -> &CellDeclaredAuxiliaryV1 {
        &self.seal.declared
    }
}

impl<K: CellKernelV1> CellDefinitionV1<K> {
    /// Bind before owner admission. The caller supplies the exact original
    /// checkpoint digest (ZERO for no checkpoint), full request and every
    /// candidate, including Abstain. Rebinding requires a new owner lifecycle.
    /// This consumes declared intervals; it does not evaluate or certify them.
    pub fn bind_declared_auxiliary(
        self,
        input: &CellStepInputV1,
        checkpoint_before: Digest32,
        mut declared: CellDeclaredAuxiliaryV1,
    ) -> Result<CellDefinitionV1<CellAuxiliaryKernelV1<K>>, CellExecutionError> {
        let original = self.semantic_digest()?;
        if self.native.auxiliary_seal().is_some()
            || declared.rate_q32 == 0
            || declared.continuation_policy_digest.is_zero()
            || declared.payoff_contract_digest.is_zero()
            || input.objective_digest.is_zero()
            || input.ndu_snapshot_digest.is_zero()
            || input.source_frontier.is_zero()
            || input.scope.principal_digest.is_zero()
            || input.scope.cell_id != self.cell_id
            || input.monotonic_micros == 0
            || input.deadline_micros <= input.monotonic_micros
            || input.observation.len() > self.max_input_bytes
        {
            return Err(CellExecutionError::InvalidDefinition);
        }
        if input.candidates.len() != self.candidates.len()
            || declared.values.len() != self.candidates.len()
            || self.candidates
                .iter()
                .zip(&input.candidates)
                .zip(&declared.values)
                .any(|((candidate, mask), value)| {
                    candidate.candidate_id != mask.candidate_id
                        || candidate.candidate_id != value.candidate_id
                        || value.lower_q32 > value.upper_q32
                        || (candidate.kind == CellCandidateKindV1::Abstain && !mask.allowed)
                })
        {
            return Err(CellExecutionError::IncompleteCandidates);
        }
        // Retain only the bounded logical table, not a caller's spare capacity.
        declared.values = declared.values.into_boxed_slice().into_vec();
        let mut bytes = b"hepta.cell.declared-global-auxiliary.v1".to_vec();
        for digest in [
            original,
            semantic_request_digest(original, input),
            checkpoint_before,
            declared.continuation_policy_digest,
            declared.payoff_contract_digest,
        ] {
            bytes.extend_from_slice(digest.as_array());
        }
        bytes.extend_from_slice(&declared.center_q32.to_be_bytes());
        bytes.extend_from_slice(&declared.rate_q32.to_be_bytes());
        for value in &declared.values {
            // Candidate identities and order are already in the original definition.
            bytes.extend_from_slice(&value.lower_q32.to_be_bytes());
            bytes.extend_from_slice(&value.upper_q32.to_be_bytes());
        }
        let bound = Digest32::of_bytes(&bytes);
        let seal = AuxiliarySeal {
            original,
            bound,
            request: semantic_request_digest(bound, input),
            input: input.clone(),
            checkpoint_before,
            declared,
        };
        Ok(CellDefinitionV1 {
            cell_id: self.cell_id,
            bundle_digest: self.bundle_digest,
            state_schema_digest: self.state_schema_digest,
            runtime: self.runtime,
            native: CellAuxiliaryKernelV1 {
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

impl AuxiliarySeal {
    pub(crate) fn check_owner(
        &self,
        scope: &CellScopeV1,
        source_frontier: Digest32,
    ) -> Result<(), CellExecutionError> {
        if scope != &self.input.scope || source_frontier != self.input.source_frontier {
            return Err(CellExecutionError::ScopeMismatch);
        }
        Ok(())
    }

    pub(crate) fn check_input(
        &self,
        input: &CellStepInputV1,
        checkpoint_before: Digest32,
    ) -> Result<(), CellExecutionError> {
        if input != &self.input || checkpoint_before != self.checkpoint_before {
            return Err(CellExecutionError::OperationConflict);
        }
        Ok(())
    }

    pub(crate) fn selected_index(&self) -> Result<usize, CellExecutionError> {
        let mut best: Option<(usize, i64)> = None;
        for (index, (value, mask)) in self.declared.values
            .iter()
            .zip(&self.input.candidates)
            .enumerate()
        {
            if mask.allowed && best.is_none_or(|(_, lower)| value.lower_q32 > lower) {
                best = Some((index, value.lower_q32));
            }
        }
        best.map(|(index, _)| index)
            .ok_or(CellExecutionError::IncompleteCandidates)
    }

    pub(crate) fn check_commit<K: CellKernelV1>(
        &self,
        definition: &CellDefinitionV1<K>,
        tick: &CellKernelTickV1,
        signal: &CellKernelSignalV1,
        receipt: &CellDecisionReceiptV1,
        deadline_micros: u64,
    ) -> Result<(), CellExecutionError> {
        if receipt.semantic_request_digest != self.request
            || receipt.operation_id != self.input.operation_id
            || receipt.scope != self.input.scope
            || receipt.source_frontier != self.input.source_frontier
            || receipt.checkpoint_before != self.checkpoint_before
            || tick.objective_digest != self.input.objective_digest
            || tick.ndu_digest != self.input.ndu_snapshot_digest
            || tick.monotonic_micros != self.input.monotonic_micros
            || deadline_micros != self.input.deadline_micros
            || receipt.policy.len() != self.input.candidates.len()
            || receipt.policy
                .iter()
                .zip(&self.input.candidates)
                .any(|(entry, mask)| {
                    entry.candidate_id != mask.candidate_id || entry.allowed != mask.allowed
                })
        {
            return Err(CellExecutionError::OperationConflict);
        }
        let (confidence, ood, calibrated_abstain) = calibrate_kernel_signal(
            &definition.runtime.calibration,
            signal.prediction_error_q24,
            signal.active_fraction_ppm,
            signal.projection_count,
            tick.sequence,
        )
        .map_err(|_| CellExecutionError::StateTransitionRejected)?;
        let limits = &definition.runtime.resource_envelope;
        let cost = &receipt.cost;
        let forced = calibrated_abstain
            || receipt.deadline_exceeded
            || cost.model_latency_micros > limits.p99_latency_micros
            || cost.resident_bytes > definition.max_resident_bytes
            || cost.queue_age_micros > definition.max_queue_age_micros
            || cost.transient_allocation_bytes > limits.transient_allocation_bytes
            || cost.checkpoint_bytes > limits.checkpoint_bytes;
        let index = if forced {
            definition.candidates
                .iter()
                .position(|candidate| candidate.kind == CellCandidateKindV1::Abstain)
                .ok_or(CellExecutionError::InvalidDefinition)?
        } else {
            self.selected_index()?
        };
        if receipt.confidence_ppm != confidence
            || receipt.ood_ppm != ood
            || receipt.selected_candidate != definition.candidates[index].candidate_id
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }
}

impl<K: CellKernelV1> sealed::Kernel for CellAuxiliaryKernelV1<K> {
    fn uses_sparse_checkpoint(&self) -> bool {
        self.kernel.uses_sparse_checkpoint()
    }

    fn role_seal(&self) -> Option<&crate::cell_role::RoleSeal> {
        self.kernel.role_seal()
    }

    fn auxiliary_seal(&self) -> Option<&AuxiliarySeal> {
        Some(&self.seal)
    }
}

impl<K: CellKernelV1> CellKernelV1 for CellAuxiliaryKernelV1<K> {
    type Checkpoint = K::Checkpoint;

    fn validate_runtime(&self, runtime: &NeuronRuntimeConfigV1) -> Result<(), CellExecutionError> {
        self.kernel.validate_runtime(runtime)
    }

    fn validate_frontier(
        &self,
        frontier: &CellKernelFrontierV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(), CellExecutionError> {
        self.kernel.validate_frontier(frontier, previous)
    }

    fn step(
        &self,
        input: &CellKernelTickV1,
        previous: Option<&Self::Checkpoint>,
    ) -> Result<(Self::Checkpoint, CellKernelSignalV1), CellExecutionError> {
        self.kernel.step(input, previous)
    }
}

/// Adapt the original encoder without changing its checkpoint or feature type.
pub struct CellAuxiliaryEncoderV1<'a, E>(pub &'a E);

impl<K: CellKernelV1, E: CellInputEncoderV1<K>> CellInputEncoderV1<CellAuxiliaryKernelV1<K>>
    for CellAuxiliaryEncoderV1<'_, E>
{
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, CellAuxiliaryKernelV1<K>>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.encode(&CellEncodingRequestV1::<K> {
            scope: request.scope,
            source_frontier: request.source_frontier,
            encoder_digest: request.encoder_digest,
            observation: request.observation,
            checkpoint: request.checkpoint,
        })
    }
}
