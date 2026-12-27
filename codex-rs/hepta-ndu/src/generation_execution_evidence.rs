//! Passive records emitted only by the existing generation owner.
//! A sealed caller handshake is not a verified decoder or a complete policy law.
//! No dispatcher, device observer, solver, replay, or durable journal is added.

use codex_hepta_types::Digest32;

use super::GenerationCompletionEvidenceV1;
use super::GenerationCompletionModelV1;
use super::GenerationExecutionConfigV1;
use super::GenerationExecutionDecisionV1;
use super::GenerationExecutionPhaseV1;
use super::GenerationExecutionSnapshotV1;
use super::GenerationExecutionStopV1;
use crate::GenerationUtilityV1;

/// The exact successful owner operation; F64 values remain unbounded points.
#[derive(Clone, Copy, Debug, PartialEq)]
pub enum GenerationOwnerEventKindV1 {
    Begun(GenerationExecutionDecisionV1),
    RefinementObserved {
        next_state: usize,
        observation_digest: Digest32,
    },
    EmissionObserved(GenerationCompletionEvidenceV1),
    Stopped(GenerationExecutionStopV1),
}

/// No public constructor or fields: callers cannot insert events into an owner.
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct GenerationOwnerEventV1 {
    before: GenerationExecutionSnapshotV1,
    after: GenerationExecutionSnapshotV1,
    phase_after: GenerationExecutionPhaseV1,
    kind: GenerationOwnerEventKindV1,
}

impl GenerationOwnerEventV1 {
    pub fn before(&self) -> GenerationExecutionSnapshotV1 {
        self.before
    }

    pub fn after(&self) -> GenerationExecutionSnapshotV1 {
        self.after
    }

    pub fn phase_after(&self) -> GenerationExecutionPhaseV1 {
        self.phase_after
    }

    pub fn kind(&self) -> GenerationOwnerEventKindV1 {
        self.kind
    }
}

/// An owner path cannot supply these independent complete-column premises.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationOwnerTraceGapV1 {
    FrozenPolicyInputAndTargetArtifact,
    DispatcherActionCatalog,
    AuthenticatedPublicObservationProjection,
    CompleteCounterfactualJointCountLaw,
    ActualPhysicalMacAndPathBudget,
    ValidatedDecoderBundle,
    BoundRootMomentAndNumericalEvidence,
    DurableExecutorReceipt,
}

const COLUMN_GAPS: &[GenerationOwnerTraceGapV1] = &[
    GenerationOwnerTraceGapV1::FrozenPolicyInputAndTargetArtifact,
    GenerationOwnerTraceGapV1::DispatcherActionCatalog,
    GenerationOwnerTraceGapV1::AuthenticatedPublicObservationProjection,
    GenerationOwnerTraceGapV1::CompleteCounterfactualJointCountLaw,
    GenerationOwnerTraceGapV1::ActualPhysicalMacAndPathBudget,
    GenerationOwnerTraceGapV1::ValidatedDecoderBundle,
    GenerationOwnerTraceGapV1::BoundRootMomentAndNumericalEvidence,
    GenerationOwnerTraceGapV1::DurableExecutorReceipt,
];

/// Immutable borrowed view of one session's observed owner handshakes.
/// Events and internal state indices are not certified public observations.
/// Holding the view borrows the owner; no synthetic physical evidence is added.
#[derive(Clone, Copy, Debug)]
pub struct GenerationOwnerObservedPathV1<'a> {
    config: GenerationExecutionConfigV1,
    finite_model_projection: Digest32,
    utility: GenerationUtilityV1,
    initial: GenerationExecutionSnapshotV1,
    events: &'a [GenerationOwnerEventV1],
    tail: GenerationExecutionSnapshotV1,
    phase: GenerationExecutionPhaseV1,
    completion: Option<GenerationCompletionEvidenceV1>,
}

impl<'a> GenerationOwnerObservedPathV1<'a> {
    pub fn config(&self) -> GenerationExecutionConfigV1 {
        self.config
    }

    /// Digest of the admitted finite planning model, not a neural checkpoint.
    pub fn finite_model_projection_digest(&self) -> Digest32 {
        self.finite_model_projection
    }

    /// Original finite-model utility; an eta F64 word is not a numerical bound.
    pub fn utility(&self) -> GenerationUtilityV1 {
        self.utility
    }

    pub fn initial(&self) -> GenerationExecutionSnapshotV1 {
        self.initial
    }

    pub fn events(&self) -> &'a [GenerationOwnerEventV1] {
        self.events
    }

    pub fn tail(&self) -> GenerationExecutionSnapshotV1 {
        self.tail
    }

    pub fn phase(&self) -> GenerationExecutionPhaseV1 {
        self.phase
    }

    /// Original caller evidence only; Sealed does not authenticate its contents.
    pub fn caller_completion(&self) -> Option<GenerationCompletionEvidenceV1> {
        self.completion
    }

    /// Never relabel modeled spending as physical MAC or an expected cost.
    pub fn spent_modeled_units(&self) -> u32 {
        self.initial.remaining_units - self.tail.remaining_units
    }

    /// Remains nonempty even after a successful emission handshake.
    pub fn missing_complete_policy_evidence(&self) -> &'static [GenerationOwnerTraceGapV1] {
        COLUMN_GAPS
    }
}

/// Internal append-only record, not a second control or execution owner.
/// Admitted horizon <=32 implies at most 2*(32+1)=66 successful transitions:
/// each begin has one observe/stop; failed API calls and plan append nothing.
#[derive(Debug)]
pub(super) struct GenerationOwnerEventLogV1 {
    config: GenerationExecutionConfigV1,
    finite_model_projection: Digest32,
    utility: GenerationUtilityV1,
    initial: GenerationExecutionSnapshotV1,
    events: Vec<GenerationOwnerEventV1>,
}

impl GenerationOwnerEventLogV1 {
    /// Called only after solve_generation_completion_v1 admitted the model.
    pub(super) fn new(
        config: GenerationExecutionConfigV1,
        model: &GenerationCompletionModelV1,
        initial: GenerationExecutionSnapshotV1,
    ) -> Self {
        Self {
            config,
            finite_model_projection: finite_model_projection(model),
            utility: model.utility,
            initial,
            events: Vec::with_capacity(66),
        }
    }

    pub(super) fn record(
        &mut self,
        before: GenerationExecutionSnapshotV1,
        after: GenerationExecutionSnapshotV1,
        phase_after: GenerationExecutionPhaseV1,
        kind: GenerationOwnerEventKindV1,
    ) {
        self.events.push(GenerationOwnerEventV1 {
            before,
            after,
            phase_after,
            kind,
        });
    }

    pub(super) fn view(
        &self,
        tail: GenerationExecutionSnapshotV1,
        phase: GenerationExecutionPhaseV1,
        completion: Option<GenerationCompletionEvidenceV1>,
    ) -> GenerationOwnerObservedPathV1<'_> {
        GenerationOwnerObservedPathV1 {
            config: self.config,
            finite_model_projection: self.finite_model_projection,
            utility: self.utility,
            initial: self.initial,
            events: &self.events,
            tail,
            phase,
            completion,
        }
    }
}

/// Canonical exact words of an already-admitted model in original vector order.
/// F64 words are preserved; this does not attach error bounds or physical law.
/// At most 256*(14 + 8*(13 + 16*12)) + 64 <512 KiB temporary bytes.
fn finite_model_projection(model: &GenerationCompletionModelV1) -> Digest32 {
    let mut bytes = Vec::with_capacity(512 * 1024);
    bytes.extend_from_slice(b"hepta.generation.finite-owner-model.words.v1");
    bytes.extend_from_slice(&model.budget_units.to_be_bytes());
    bytes.extend_from_slice(&model.horizon.to_be_bytes());
    match model.utility {
        GenerationUtilityV1::ExpectedValue => bytes.push(0),
        GenerationUtilityV1::Entropic { risk_aversion } => {
            bytes.push(1);
            bytes.extend_from_slice(&risk_aversion.to_bits().to_be_bytes());
        }
    }
    bytes.extend_from_slice(&(model.states.len() as u32).to_be_bytes());
    for state in &model.states {
        match state.emission {
            None => bytes.push(0),
            Some(emission) => {
                bytes.push(1);
                bytes.extend_from_slice(&emission.cost_units.to_be_bytes());
                bytes.extend_from_slice(&emission.utility.to_bits().to_be_bytes());
            }
        }
        bytes.push(state.refinements.len() as u8);
        for refinement in &state.refinements {
            bytes.extend_from_slice(&refinement.cost_units.to_be_bytes());
            bytes.extend_from_slice(&refinement.utility_charge.to_bits().to_be_bytes());
            bytes.push(refinement.outcomes.len() as u8);
            for outcome in &refinement.outcomes {
                bytes.extend_from_slice(&(outcome.next_state as u32).to_be_bytes());
                bytes.extend_from_slice(&outcome.probability.to_bits().to_be_bytes());
            }
        }
    }
    Digest32::of_bytes(&bytes)
}

#[cfg(test)]
#[path = "generation_execution_evidence_tests.rs"]
mod tests;
