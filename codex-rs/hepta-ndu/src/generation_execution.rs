//! Solver-owned execution handshake for an admitted finite generation model.
//!
//! Refinement identity and modeled cost survive dispatch. Only a supported
//! observed successor unlocks another decision. Completion evidence comes from
//! a pinned caller validator: this module does not inspect media, authenticate
//! that validator, or authorize physical execution.

use std::error::Error;
use std::fmt;

use codex_hepta_types::Digest32;

use super::execution_evidence::GenerationOwnerEventKindV1;
use super::execution_evidence::GenerationOwnerEventLogV1;
use super::execution_evidence::GenerationOwnerObservedPathV1;

use crate::GenerationActionV1;
use crate::GenerationCompletionModelV1;
use crate::GenerationCompletionSolutionV1;
use crate::GenerationControlError;
use crate::solve_generation_completion_v1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GenerationExecutionConfigV1 {
    pub session_id: u64,
    pub task_digest: Digest32,
    pub validator_digest: Digest32,
    pub initial_state: usize,
    pub initial_observation_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GenerationExecutionSnapshotV1 {
    pub session_id: u64,
    pub version: u64,
    pub state: usize,
    pub remaining_refinements: u16,
    pub remaining_units: u32,
    pub observation_digest: Digest32,
}

#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationExecutionDecisionV1 {
    pub before: GenerationExecutionSnapshotV1,
    pub version: u64,
    pub action: GenerationActionV1,
    pub value: f64,
    pub cost_units: u32,
}

/// A caller validator's completion binding for this exact output and step.
/// Matching nonzero digests are integrity checks, not semantic validation.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GenerationCompletionEvidenceV1 {
    pub session_id: u64,
    pub version: u64,
    pub task_digest: Digest32,
    pub validator_digest: Digest32,
    pub output_digest: Digest32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationExecutionStopV1 {
    Rejected,
    Failed,
    Indeterminate,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationExecutionPhaseV1 {
    Ready,
    AwaitRefinement,
    AwaitOutputs,
    Sealed,
    Stopped(GenerationExecutionStopV1),
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationExecutionError {
    Model(GenerationControlError),
    InvalidConfiguration,
    SnapshotMismatch,
    PendingExecution,
    NoPendingExecution,
    NoPendingRefinement,
    NoPendingEmission,
    UnsupportedSuccessor,
    InvalidObservation,
    NoFeasibleCompletion,
    Sealed,
    Stopped,
}

impl From<GenerationControlError> for GenerationExecutionError {
    fn from(error: GenerationControlError) -> Self {
        Self::Model(error)
    }
}

impl fmt::Display for GenerationExecutionError {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl Error for GenerationExecutionError {}

#[derive(Debug)]
pub struct GenerationExecutionSessionV1 {
    config: GenerationExecutionConfigV1,
    solution: GenerationCompletionSolutionV1,
    snapshot: GenerationExecutionSnapshotV1,
    phase: GenerationExecutionPhaseV1,
    pending: Option<GenerationExecutionDecisionV1>,
    completion: Option<GenerationCompletionEvidenceV1>,
    observed: GenerationOwnerEventLogV1,
}

impl GenerationExecutionSessionV1 {
    pub fn new(
        config: GenerationExecutionConfigV1,
        model: GenerationCompletionModelV1,
    ) -> Result<Self, GenerationExecutionError> {
        if config.session_id == 0
            || config.task_digest.is_zero()
            || config.validator_digest.is_zero()
            || config.initial_observation_digest.is_zero()
        {
            return Err(GenerationExecutionError::InvalidConfiguration);
        }
        let snapshot = GenerationExecutionSnapshotV1 {
            session_id: config.session_id,
            version: 0,
            state: config.initial_state,
            remaining_refinements: model.horizon,
            remaining_units: model.budget_units,
            observation_digest: config.initial_observation_digest,
        };
        let solution = solve_generation_completion_v1(model)?;
        let observed = GenerationOwnerEventLogV1::new(config, &solution.model, snapshot);
        let owner = Self {
            config,
            solution,
            snapshot,
            phase: GenerationExecutionPhaseV1::Ready,
            pending: None,
            completion: None,
            observed,
        };
        owner.plan(snapshot)?;
        Ok(owner)
    }

    pub fn snapshot(&self) -> GenerationExecutionSnapshotV1 {
        self.snapshot
    }

    pub fn phase(&self) -> GenerationExecutionPhaseV1 {
        self.phase
    }

    pub fn completion(&self) -> Option<GenerationCompletionEvidenceV1> {
        self.completion
    }

    /// Passive facts from this owner only; not physical execution or full support.
    pub fn observed_path(&self) -> GenerationOwnerObservedPathV1<'_> {
        self.observed
            .view(self.snapshot, self.phase, self.completion)
    }

    /// Read-only planning permits request preparation before modeled spending.
    pub fn plan(
        &self,
        snapshot: GenerationExecutionSnapshotV1,
    ) -> Result<GenerationExecutionDecisionV1, GenerationExecutionError> {
        match self.phase {
            GenerationExecutionPhaseV1::Ready => {}
            GenerationExecutionPhaseV1::Sealed => return Err(GenerationExecutionError::Sealed),
            GenerationExecutionPhaseV1::Stopped(_) => {
                return Err(GenerationExecutionError::Stopped);
            }
            GenerationExecutionPhaseV1::AwaitRefinement
            | GenerationExecutionPhaseV1::AwaitOutputs => {
                return Err(GenerationExecutionError::PendingExecution);
            }
        }
        if snapshot != self.snapshot {
            return Err(GenerationExecutionError::SnapshotMismatch);
        }
        let action = self
            .solution
            .decision(
                snapshot.remaining_refinements,
                snapshot.remaining_units,
                snapshot.state,
            )?
            .ok_or(GenerationExecutionError::NoFeasibleCompletion)?;
        Ok(GenerationExecutionDecisionV1 {
            before: snapshot,
            version: snapshot.version + 1,
            action: action.action,
            value: action.value,
            cost_units: action.cost_units,
        })
    }

    /// Charge the declared action once before dispatch. A stopped execution
    /// retains this modeled charge; it is not measured device resource usage.
    pub fn begin(
        &mut self,
        snapshot: GenerationExecutionSnapshotV1,
    ) -> Result<GenerationExecutionDecisionV1, GenerationExecutionError> {
        let decision = self.plan(snapshot)?;
        self.snapshot.version = decision.version;
        self.snapshot.remaining_units -= decision.cost_units;
        self.phase = match decision.action {
            GenerationActionV1::Emit => GenerationExecutionPhaseV1::AwaitOutputs,
            GenerationActionV1::Refine(_) => {
                self.snapshot.remaining_refinements -= 1;
                GenerationExecutionPhaseV1::AwaitRefinement
            }
        };
        self.pending = Some(decision);
        self.observed.record(
            decision.before,
            self.snapshot,
            self.phase,
            GenerationOwnerEventKindV1::Begun(decision),
        );
        Ok(decision)
    }

    pub fn observe_refinement(
        &mut self,
        version: u64,
        next_state: usize,
        observation_digest: Digest32,
    ) -> Result<(), GenerationExecutionError> {
        let decision = self
            .pending
            .ok_or(GenerationExecutionError::NoPendingRefinement)?;
        let GenerationActionV1::Refine(action) = decision.action else {
            return Err(GenerationExecutionError::NoPendingRefinement);
        };
        if version != decision.version {
            return Err(GenerationExecutionError::SnapshotMismatch);
        }
        if observation_digest.is_zero() {
            return Err(GenerationExecutionError::InvalidObservation);
        }
        if !self.solution.model.states[decision.before.state].refinements[action]
            .outcomes
            .iter()
            .any(|outcome| outcome.probability > 0.0 && outcome.next_state == next_state)
        {
            return Err(GenerationExecutionError::UnsupportedSuccessor);
        }
        let before = self.snapshot;
        self.snapshot.state = next_state;
        self.snapshot.observation_digest = observation_digest;
        self.pending = None;
        self.phase = GenerationExecutionPhaseV1::Ready;
        self.observed.record(
            before,
            self.snapshot,
            self.phase,
            GenerationOwnerEventKindV1::RefinementObserved {
                next_state,
                observation_digest,
            },
        );
        Ok(())
    }

    pub fn observe_emission(
        &mut self,
        evidence: GenerationCompletionEvidenceV1,
    ) -> Result<(), GenerationExecutionError> {
        let decision = self
            .pending
            .ok_or(GenerationExecutionError::NoPendingEmission)?;
        if decision.action != GenerationActionV1::Emit {
            return Err(GenerationExecutionError::NoPendingEmission);
        }
        if evidence.session_id != self.config.session_id || evidence.version != decision.version {
            return Err(GenerationExecutionError::SnapshotMismatch);
        }
        if evidence.task_digest != self.config.task_digest
            || evidence.validator_digest != self.config.validator_digest
            || evidence.output_digest.is_zero()
        {
            return Err(GenerationExecutionError::InvalidObservation);
        }
        let before = self.snapshot;
        self.completion = Some(evidence);
        self.pending = None;
        self.phase = GenerationExecutionPhaseV1::Sealed;
        self.observed.record(
            before,
            self.snapshot,
            self.phase,
            GenerationOwnerEventKindV1::EmissionObserved(evidence),
        );
        Ok(())
    }

    /// Failure or unknown physical terminality ends this session without retry.
    pub fn stop(
        &mut self,
        version: u64,
        reason: GenerationExecutionStopV1,
    ) -> Result<(), GenerationExecutionError> {
        let pending = self
            .pending
            .ok_or(GenerationExecutionError::NoPendingExecution)?;
        if pending.version != version {
            return Err(GenerationExecutionError::SnapshotMismatch);
        }
        let before = self.snapshot;
        self.pending = None;
        self.phase = GenerationExecutionPhaseV1::Stopped(reason);
        self.observed.record(
            before,
            self.snapshot,
            self.phase,
            GenerationOwnerEventKindV1::Stopped(reason),
        );
        Ok(())
    }
}
