//! In-process published objective -> actual selection -> admitted native turn.
//! The dispatch capability never enters the blocking preparation worker.
use std::sync::Arc;
use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_learning_ledger::{
    RunStartAppendDisposition, RunStartRecordV1, SignedLearningEvidenceV1,
};
use codex_hepta_prompt_optimizer::OptimizationRequest;
use codex_hepta_context_compiler::CompilationRequest;
use codex_hepta_types::{Digest32, StableId};
use tokio::sync::{mpsc, oneshot};
use crate::{
    AgentdCanonicalObjectiveMaterialV1, AgentdError, AgentdIdentity,
    AgentdIntelligenceAdmittedOutcomeV1, AgentdIntelligenceInvocationProviderV1,
    AgentdIntelligenceInvocationV1, AgentdIntelligenceProductOutcomeV1,
    AgentdSelectedEvaluationPortV1, AgentdSelectedTextOwnerV1,
    NativeTerminalDecisionV1, PreparedAgentdIntuitionDecisionV3,
};
use crate::selected_request::{SelectedInput, SelectedText};

fn invalid(reason: &'static str) -> AgentdError {
    AgentdError::Invalid(reason.to_string())
}

/// No keys, signatures or evidence are created by the bridge. The current
/// policy owner must supply the original evidence for this exact preparation.
pub trait AgentdDecisionEvidenceOwnerV1: Send {
    fn evidence(
        self: Box<Self>,
        prepared: &PreparedAgentdIntuitionDecisionV3,
        predecessor: Digest32,
    ) -> Result<SignedLearningEvidenceV1, AgentdError>;
}

pub struct AgentdOrdinaryInputsV1 {
    pub invocation: AgentdIntelligenceInvocationV1,
    pub text: Box<dyn AgentdSelectedTextOwnerV1>,
    pub evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    pub decision: Box<dyn AgentdDecisionEvidenceOwnerV1>,
}

pub trait AgentdOrdinaryOwnerV1: Send + Sync {
    fn open(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        material: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<AgentdOrdinaryInputsV1, AgentdError>;
}

pub struct AgentdOrdinaryProviderV1 {
    owner: Arc<dyn AgentdOrdinaryOwnerV1>,
    output: mpsc::Sender<AgentdAdmittedTurnV1>,
}

impl AgentdOrdinaryProviderV1 {
    pub fn bind(
        owner: Arc<dyn AgentdOrdinaryOwnerV1>,
        capacity: usize,
    ) -> Result<(Arc<Self>, mpsc::Receiver<AgentdAdmittedTurnV1>), AgentdError> {
        if !(1..=128).contains(&capacity) {
            return Err(invalid("ordinary handoff capacity"));
        }
        let (output, input) = mpsc::channel(capacity);
        Ok((Arc::new(Self { owner, output }), input))
    }
}

// Opaque external handle. Constructed only by the ordinary provider.
pub struct AgentdOrdinaryPortsV1 {
    evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    text: Box<dyn AgentdSelectedTextOwnerV1>,
    decision: Box<dyn AgentdDecisionEvidenceOwnerV1>,
    output: mpsc::Sender<AgentdAdmittedTurnV1>,
    registry: Digest32,
}

impl AgentdIntelligenceInvocationProviderV1 for AgentdOrdinaryProviderV1 {
    fn build(
        &self, _: &AgentdIdentity, _: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        Err(invalid("ordinary owner requires authenticated publication"))
    }

    fn build_published(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
        material: &AgentdCanonicalObjectiveMaterialV1<'_>,
    ) -> Result<(AgentdIntelligenceInvocationV1, Option<AgentdOrdinaryPortsV1>), AgentdError> {
        material.require_record(record)?;
        if material.publication().publication.disposition != RunStartAppendDisposition::Appended {
            return Err(invalid("replayed ObjectiveStart requires reconciliation only"));
        }
        let AgentdOrdinaryInputsV1 { invocation, text, evaluation, decision } =
            self.owner.open(identity, record, material)?;
        let inputs = &invocation.inputs;
        material.require_inputs(
            &inputs.objective_envelope,
            &inputs.objective_profile,
            &inputs.objective_context,
        )?;
        let registry = record.snapshot.prompt_registry_digest;
        let product = invocation.intuition_product.as_ref()
            .ok_or_else(|| invalid("ordinary invocation requires authenticated product"))?;
        if registry != inputs.prompt_request.registry_snapshot_digest
            || !inputs.context_request.items.is_empty()
            || inputs.signed_evaluation.is_some()
            || product.decision_evidence.is_some()
        {
            return Err(invalid("ordinary source mismatch or ambiguous evidence"));
        }
        Ok((invocation, Some(AgentdOrdinaryPortsV1 {
            evaluation, text, decision, output: self.output.clone(), registry,
        })))
    }
}

pub(crate) struct WorkerPorts {
    pub(crate) evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    pub(crate) selected: SelectedWork,
}

pub(crate) struct SelectedWork {
    registry: Digest32,
    owner: Box<dyn AgentdSelectedTextOwnerV1>,
    sender: oneshot::Sender<SelectedText>,
    prompts: Option<(OptimizationRequest, Digest32)>,
}

impl SelectedWork {
    pub(crate) fn remember(&mut self, request: OptimizationRequest, receipt: Digest32) {
        self.prompts = Some((request, receipt));
    }

    pub(crate) fn compile(
        self, id: &StableId, context: CompilationRequest, budget: u64,
    ) -> Result<Digest32, &'static str> {
        let (prompts, portfolio) = self.prompts.ok_or("no prompt receipt")?;
        let input = SelectedInput { registry: self.registry, portfolio, prompts, context };
        let text = input.compile(id, budget, self.owner)?;
        let digest = text.context();
        self.sender.send(text).map_err(|_| "selected run cancelled")?;
        Ok(digest)
    }
}

pub(crate) struct PolicyStage {
    owner: Option<Box<dyn AgentdDecisionEvidenceOwnerV1>>,
    text: oneshot::Receiver<SelectedText>,
    output: mpsc::Sender<AgentdAdmittedTurnV1>,
    pending: Option<Pending>,
}

struct Pending {
    exact: NativeTerminalDecisionV1,
    bytes: String,
    permit: mpsc::OwnedPermit<AgentdAdmittedTurnV1>,
}

impl AgentdOrdinaryPortsV1 {
    pub(crate) fn split(self) -> (WorkerPorts, PolicyStage) {
        let (sender,text) = oneshot::channel();
        let selected = SelectedWork {
            registry:self.registry, owner:self.text, sender, prompts:None,
        };
        (WorkerPorts { evaluation:self.evaluation, selected },
         PolicyStage { owner:Some(self.decision), text, output:self.output, pending:None })
    }
}

impl PolicyStage {
    pub(crate) fn prepare(
        &mut self,
        prepared: &PreparedAgentdIntuitionDecisionV3,
        predecessor: Digest32,
        canonical: &AgentdIntelligenceProductOutcomeV1,
    ) -> Result<Option<SignedLearningEvidenceV1>, AgentdError> {
        let Some(actual) = prepared.production_decision() else {
            if matches!(canonical, AgentdIntelligenceProductOutcomeV1::Ready(_)) {
                return Err(invalid("missing selected production decision"));
            }
            return Ok(None);
        };
        let AgentdIntelligenceProductOutcomeV1::Ready(run) = canonical else {
            return Err(invalid("selection without prepared run"));
        };
        let env = &run.envelope;
        let AdvisoryDecisionV1::Selected { candidate_id, propensity } = &env.decision.decision else {
            return Err(invalid("production decision without selection"));
        };
        if actual.episode_id != env.run_id || actual.objective_digest != env.objective_digest
            || actual.run_snapshot_digest != env.snapshot_digest
            || actual.selected_candidate_id != *candidate_id
            || actual.selected_propensity != *propensity
            || env.evaluation_receipt_digest.is_zero() || env.envelope_digest.is_zero()
        {
            return Err(invalid("selected decision identity mismatch"));
        }
        let bytes = self.text.try_recv().map_err(|_| invalid("no selected bytes"))?
            .open(candidate_id, env.objective_digest, env.snapshot_digest,
                  env.prompt_receipt_digest, env.context_receipt_digest)
            .map_err(invalid)?;
        let permit = self.output.clone().try_reserve_owned()
            .map_err(|_| invalid("no native handoff capacity"))?;
        let evidence = self.owner.take().ok_or_else(|| invalid("decision source already used"))?
            .evidence(prepared, predecessor)?;
        self.pending = Some(Pending {
            exact: NativeTerminalDecisionV1 {
                predecessor, decision:actual.clone(), evidence:evidence.clone(),
            },
            bytes, permit,
        });
        Ok(Some(evidence))
    }

    pub(crate) fn deliver(
        self, identity: &AgentdIdentity, record: &RunStartRecordV1,
        admitted: &crate::intuition_policy_service::CanonicalIntuitionAdmissionV2,
    ) -> Result<(), AgentdError> {
        let AgentdIntelligenceAdmittedOutcomeV1::Ready { prepared, run_receipt } =
            admitted.outcome() else {
            if self.pending.is_some() {
                return Err(invalid("unexpected terminal decision"));
            }
            return Ok(());
        };
        let policy = admitted.policy_receipt().ok_or_else(|| invalid("missing admitted policy"))?;
        let pending = self.pending.ok_or_else(|| invalid("unavailable exact turn"))?;
        let decision = &pending.exact.decision;
        let env = &prepared.envelope;
        if policy.production_record_id.as_ref() != Some(&decision.record_id)
            || policy.learning.is_none() || run_receipt.idempotent
            || decision.episode_id != record.snapshot.run_id
            || decision.run_snapshot_digest != env.snapshot_digest
            || decision.objective_digest != record.snapshot.objective_digest
            || self.output.is_closed()
        {
            return Err(invalid("unavailable or replayed admitted turn"));
        }
        let proof = admitted.binding_digest().filter(|d| !d.is_zero())
            .ok_or_else(|| invalid("missing admitted binding"))?;
        let _sender = pending.permit.send(AgentdAdmittedTurnV1 {
            agent:identity.agent_id.to_string(), spawn:identity.spawn_generation,
            model:record.snapshot.model_tuple_digest,
            revision:run_receipt.revision,
            context:env.context_receipt_digest, envelope:env.envelope_digest, proof,
            bytes:pending.bytes, exact:pending.exact,
        });
        Ok(())
    }
}

// No public constructor, clone or serialized admission token. A dequeue
// consumes the only turn and still requires the driver's ordinary FinalUse.
pub struct AgentdAdmittedTurnV1 {
    agent:String, spawn:u64, model:Digest32, revision:u64,
    context:Digest32, envelope:Digest32, proof:Digest32,
    bytes:String, exact:NativeTerminalDecisionV1,
}

impl AgentdAdmittedTurnV1 {
    pub fn into_local_turn(
        self, agent:&str, spawn:u64, model:Digest32,
    ) -> Result<(u64,Digest32,Digest32,String,NativeTerminalDecisionV1), AgentdError> {
        if self.agent != agent || self.spawn != spawn || self.model != model
            || model.is_zero() || self.proof.is_zero()
        {
            return Err(invalid("native owner or model tuple mismatch"));
        }
        Ok((self.revision,self.context,self.envelope,self.bytes,self.exact))
    }
}
