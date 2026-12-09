//! Host-owned construction of inputs whose predecessor does not exist at ingress.
//!
//! Builders run inside the same bounded, read-only cognition worker as the owner
//! algorithms. They may read owner state and obtain independently signed evidence;
//! they must not publish checkpoints, dispatch work, or append learning facts.
//! No wire request can install a builder, evaluator trust, or a state writer.

use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_context_compiler::ContextCompilationReceipt;
use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
use codex_hepta_intelligence::CanonicalPortFailureV1;
use codex_hepta_intelligence::CanonicalPortInputV1;
use codex_hepta_intuition::CalibratedDecisionRequestV1;
use codex_hepta_intuition::CalibratedIntuitionReceiptV1;
use codex_hepta_ndu::ContributionSet;
use codex_hepta_ndu::EvaluationPolicyV1;
use codex_hepta_ndu::NduEvaluationReceiptV2;
use codex_hepta_ndu::ScalarizationProfile;
use codex_hepta_ndu::UtilityProfile;
use codex_hepta_neuron::SparseCheckpoint;
use codex_hepta_neuron::SparseConfig;
use codex_hepta_neuron::SparseSignalReceipt;
use codex_hepta_neuron::SparseTick;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceEnvelopeV1;
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

/// Initial owner inputs require neither the future NDU digest nor a selected
/// candidate or signed context-use attestation. Policy inputs stay frozen before
/// decision, preserving the existing observation and authenticated-policy path.
pub struct AgentdStagedOwnerInputsV1 {
    pub objective_envelope: ObjectiveSourceEnvelopeV1,
    pub objective_profile: ObjectiveAdmissionProfileV1,
    pub objective_context: ObjectiveAdmissionContextV1,
    pub utility_contributions: ContributionSet,
    pub utility_profile: UtilityProfile,
    pub utility_scalarization: Option<ScalarizationProfile>,
    pub utility_policy: EvaluationPolicyV1,
    pub prompt_request: OptimizationRequest,
    pub intuition_request: CalibratedDecisionRequestV1,
    pub context_request: CompilationRequest,
    pub builder: Box<dyn AgentdIntelligenceStageInputBuilderV1>,
}

pub struct AgentdNeuralStageInputsV1 {
    pub config: SparseConfig,
    pub tick: SparseTick,
    pub previous: Option<SparseCheckpoint>,
}

/// Numerical compatibility inputs or a request to the existing durable owner.
/// The owned path executes the owner's actual inference-control adapter; a
/// numerical checkpoint is never promoted to that owner's write capability.
pub enum AgentdNeuralStagePlanV1 {
    Numerical(AgentdNeuralStageInputsV1),
    Owned(crate::AgentdCanonicalNeuronRequestV1),
}

/// Evidence is still consumed by the existing purpose-specific evaluator. A
/// builder cannot replace that evaluator with a boolean or an unsigned receipt.
pub enum AgentdEvaluationStageInputV1 {
    Independent(crate::AgentdSignedEvaluationV1),
    Bounded(crate::SignedBoundedExecutionReadinessV1),
}

/// Trusted owner construction after real predecessor receipts become available.
/// Implementations must return read-only inputs and independently signed evidence;
/// they must not publish state or dispatch actions from these worker callbacks.
pub trait AgentdIntelligenceStageInputBuilderV1: Send {
    /// Existing builders keep their numerical behavior. Owner-aware builders
    /// override this method and return input features through an enrolled owner.
    fn build_neural_plan(
        &mut self,
        input: &CanonicalPortInputV1,
        utility: &NduEvaluationReceiptV2,
    ) -> Result<AgentdNeuralStagePlanV1, CanonicalPortFailureV1> {
        self.build_neural(input, utility)
            .map(AgentdNeuralStagePlanV1::Numerical)
    }

    fn build_neural(
        &mut self,
        input: &CanonicalPortInputV1,
        utility: &NduEvaluationReceiptV2,
    ) -> Result<AgentdNeuralStageInputsV1, CanonicalPortFailureV1>;

    fn build_evaluation(
        &mut self,
        input: &CanonicalPortInputV1,
        selection: &CalibratedIntuitionReceiptV1,
        context: &ContextCompilationReceipt,
        prediction: Option<&crate::SoftwarePredictionObservationV1>,
    ) -> Result<AgentdEvaluationStageInputV1, CanonicalPortFailureV1>;
}

pub struct AgentdStagedIntelligenceInvocationV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdStagedOwnerInputsV1,
    pub intuition_product: Option<crate::AgentdIntuitionProductInvocationV1>,
    pub semantic_prediction: Option<crate::SoftwarePredictionObservationV1>,
}

/// The original preloaded V1 remains an explicit compatibility path.
pub enum AgentdIntelligenceInvocationPlanV1 {
    Prepared(crate::AgentdIntelligenceInvocationV1),
    Staged(AgentdStagedIntelligenceInvocationV1),
}

impl AgentdIntelligenceInvocationPlanV1 {
    pub(crate) fn validate(
        &self,
        identity: &crate::AgentdIdentity,
        record: &codex_hepta_learning_ledger::RunStartRecordV1,
    ) -> Result<(), crate::AgentdError> {
        match self {
            Self::Prepared(invocation) => invocation.validate(identity, record),
            Self::Staged(invocation) => crate::intelligence_ingress::validate_invocation_parts(
                &invocation.request,
                &invocation.inputs.intuition_request,
                invocation.intuition_product.as_ref(),
                invocation.semantic_prediction.as_ref(),
                identity,
                record,
            ),
        }
    }

    pub(crate) fn into_parts(self) -> AgentdInvocationPartsV1 {
        match self {
            Self::Prepared(value) => AgentdInvocationPartsV1 {
                request: value.request,
                inputs: AgentdOwnerInputPlanV1::Prepared(value.inputs),
                intuition_product: value.intuition_product,
                semantic_prediction: value.semantic_prediction.map(std::sync::Arc::new),
            },
            Self::Staged(value) => {
                let prediction = value.semantic_prediction.map(std::sync::Arc::new);
                AgentdInvocationPartsV1 {
                    request: value.request,
                    inputs: AgentdOwnerInputPlanV1::Staged {
                        inputs: value.inputs,
                        prediction: prediction.clone(),
                        has_intuition_product: value.intuition_product.is_some(),
                    },
                    intuition_product: value.intuition_product,
                    semantic_prediction: prediction,
                }
            }
        }
    }
}

pub(crate) struct AgentdInvocationPartsV1 {
    pub request: CanonicalIntelligenceRunRequestV1,
    pub inputs: AgentdOwnerInputPlanV1,
    pub intuition_product: Option<crate::AgentdIntuitionProductInvocationV1>,
    pub semantic_prediction: Option<std::sync::Arc<crate::SoftwarePredictionObservationV1>>,
}

pub(crate) enum AgentdOwnerInputPlanV1 {
    Prepared(crate::AgentdIntelligenceOwnerInputsV1),
    Staged {
        inputs: AgentdStagedOwnerInputsV1,
        prediction: Option<std::sync::Arc<crate::SoftwarePredictionObservationV1>>,
        has_intuition_product: bool,
    },
}

impl AgentdOwnerInputPlanV1 {
    pub(crate) fn intuition_request(&self) -> &CalibratedDecisionRequestV1 {
        match self {
            Self::Prepared(inputs) => &inputs.intuition_request,
            Self::Staged { inputs, .. } => &inputs.intuition_request,
        }
    }
}

/// Complete computation evidence, bound by the runner only after every owner
/// and the final currentness fence succeed. This carries no publication right.
/// It is not an `AgentdNeuronOwner` model-feature receipt or journal write token.
/// The separate owned stage preserves model-adapter validation, witness,
/// authorization and current frontier; it never imports this numerical state.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct AgentdPreparedNeuralStateV1 {
    pub(crate) run_id: StableId,
    pub(crate) snapshot_digest: Digest32,
    pub(crate) candidate_set_digest: Digest32,
    pub(crate) envelope_digest: Digest32,
    pub(crate) config: SparseConfig,
    pub(crate) tick: SparseTick,
    pub(crate) receipt: SparseSignalReceipt,
    pub(crate) checkpoint: SparseCheckpoint,
}

impl AgentdPreparedNeuralStateV1 {
    pub fn run_id(&self) -> &StableId {
        &self.run_id
    }
    pub fn snapshot_digest(&self) -> Digest32 {
        self.snapshot_digest
    }
    pub fn candidate_set_digest(&self) -> Digest32 {
        self.candidate_set_digest
    }
    pub fn envelope_digest(&self) -> Digest32 {
        self.envelope_digest
    }
    pub fn config(&self) -> &SparseConfig {
        &self.config
    }
    pub fn tick(&self) -> &SparseTick {
        &self.tick
    }
    pub fn receipt(&self) -> &SparseSignalReceipt {
        &self.receipt
    }
    pub fn checkpoint(&self) -> &SparseCheckpoint {
        &self.checkpoint
    }
}

pub(crate) struct AgentdNeuralStageComputationV1 {
    pub input: CanonicalPortInputV1,
    pub config: SparseConfig,
    pub tick: SparseTick,
    pub receipt: SparseSignalReceipt,
    pub checkpoint: SparseCheckpoint,
}

impl AgentdNeuralStageComputationV1 {
    pub(crate) fn bind(
        self,
        envelope: &codex_hepta_intelligence::IntelligenceHostEnvelopeV1,
    ) -> Result<AgentdPreparedNeuralStateV1, crate::AgentdIntelligenceProductError> {
        if self.input.run_id != envelope.run_id
            || self.input.snapshot_digest != envelope.snapshot_digest
            || self.input.candidate_set_digest != envelope.candidate_set_digest
            || self.input.objective_digest != envelope.objective_digest
            || self.input.predecessor_digest != envelope.utility_receipt_digest
            || self.tick.objective_digest != envelope.objective_digest
            || self.tick.ndu_digest != envelope.utility_receipt_digest
            || self.receipt.checkpoint_after != envelope.neural_receipt_digest
            || self.checkpoint.digest() != envelope.neural_receipt_digest
            || self.receipt.authority.grants_any()
        {
            return Err(crate::AgentdIntelligenceProductError::NeuralStateMismatch);
        }
        Ok(AgentdPreparedNeuralStateV1 {
            run_id: envelope.run_id.clone(),
            snapshot_digest: envelope.snapshot_digest,
            candidate_set_digest: envelope.candidate_set_digest,
            envelope_digest: envelope.envelope_digest,
            config: self.config,
            tick: self.tick,
            receipt: self.receipt,
            checkpoint: self.checkpoint,
        })
    }
}
