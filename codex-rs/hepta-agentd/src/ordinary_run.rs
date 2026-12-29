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
    pub enumeration: codex_hepta_prompt_optimizer::canonical::PromptEnumerationRequestV1,
    pub classified_items: Vec<codex_hepta_context_compiler::ContextItem>,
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
    output: Arc<TurnQueue<AgentdAdmittedTurnV1>>,
}

impl AgentdOrdinaryProviderV1 {
    pub fn bind(
        owner: Arc<dyn AgentdOrdinaryOwnerV1>,
        capacity: usize,
    ) -> Result<(Arc<Self>, mpsc::Receiver<AgentdAdmittedTurnV1>), AgentdError> {
        if !(1..=128).contains(&capacity) {
            return Err(invalid("ordinary handoff capacity"));
        }
        let (output, input) = TurnQueue::bounded(capacity);
        Ok((Arc::new(Self { owner, output }), input))
    }
}

// Opaque external handle. Constructed only by the ordinary provider.
pub struct AgentdOrdinaryPortsV1 {
    mapping:BoundPromptIds,
    evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    text: Box<dyn AgentdSelectedTextOwnerV1>,
    decision: Box<dyn AgentdDecisionEvidenceOwnerV1>,
    output: Arc<TurnQueue<AgentdAdmittedTurnV1>>,
    registry: Digest32,
    guard:oneshot::Receiver<crate::AgentdPromptGuardV1>,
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
        let AgentdOrdinaryInputsV1 { invocation, enumeration, classified_items, evaluation, decision } =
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
        let mapping=bind_actions(
            &invocation.request.legal_candidates.candidates,
            &inputs.intuition_request.candidates,
            &inputs.prompt_request.candidates,
        ).map_err(invalid)?;
        let (text,guard) = crate::prompt_runtime::bind_registry_text(
            material,&inputs.prompt_request,enumeration,classified_items,
        )?;
        Ok((invocation, Some(AgentdOrdinaryPortsV1 {
            mapping,guard,
            evaluation, text, decision, output: self.output.clone(), registry,
        })))
    }
}

pub(crate) struct WorkerPorts {
    pub(crate) evaluation: Box<dyn AgentdSelectedEvaluationPortV1>,
    pub(crate) selected: SelectedWork,
}

pub(crate) struct SelectedWork {
    mapping:BoundPromptIds,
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
        let prompt = self.mapping.get(id).ok_or("selected action has no prompt")?;
        let text = input.compile(prompt, budget, self.owner)?;
        let digest = text.context();
        self.sender.send(text).map_err(|_| "selected run cancelled")?;
        Ok(digest)
    }
}

pub(crate) struct PolicyStage {
    mapping:BoundPromptIds,
    owner: Option<Box<dyn AgentdDecisionEvidenceOwnerV1>>,
    text: oneshot::Receiver<SelectedText>,
    output: Arc<TurnQueue<AgentdAdmittedTurnV1>>,
    pending: Option<Pending>,
    guard:oneshot::Receiver<crate::AgentdPromptGuardV1>,
}

struct Pending {
    exact: NativeTerminalDecisionV1,
    bytes: String,
    permit: tokio::sync::OwnedSemaphorePermit,
    guard:crate::AgentdPromptGuardV1,
}

impl AgentdOrdinaryPortsV1 {
    pub(crate) fn split(self) -> (WorkerPorts, PolicyStage) {
        let (sender,text) = oneshot::channel();
        let selected = SelectedWork {
            mapping:Arc::clone(&self.mapping), registry:self.registry, owner:self.text, sender, prompts:None,
        };
        (WorkerPorts { evaluation:self.evaluation, selected },
         PolicyStage { mapping:self.mapping,owner:Some(self.decision), text, output:self.output, pending:None, guard:self.guard })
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
        let prompt = self.mapping.get(candidate_id).ok_or_else(|| invalid("policy action has no bound prompt"))?;
        let bytes = self.text.try_recv().map_err(|_| invalid("no selected bytes"))?
            .open(prompt, env.objective_digest, env.snapshot_digest,
                  env.prompt_receipt_digest, env.context_receipt_digest)
            .map_err(invalid)?;
        let guard = self.guard.try_recv().map_err(|_| invalid("registry guard missing"))?;
        guard.refresh()?;
        let permit = self.output.reserve().map_err(invalid)?;
        let evidence = self.owner.take().ok_or_else(|| invalid("decision source already used"))?
            .evidence(prepared, predecessor)?;
        self.pending = Some(Pending {
            exact: NativeTerminalDecisionV1 {
                predecessor, decision:actual.clone(), evidence:evidence.clone(),
            },
            bytes, permit, guard,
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
        pending.guard.refresh()?;
        self.output.enqueue(pending.permit, |_slot| AgentdAdmittedTurnV1 {
            _slot,
            guard:pending.guard,
            agent:identity.agent_id.to_string(), spawn:identity.spawn_generation,
            model:record.snapshot.model_tuple_digest,
            revision:run_receipt.revision,
            context:env.context_receipt_digest, envelope:env.envelope_digest, proof,
            bytes:pending.bytes, exact:pending.exact,
        }).map_err(invalid)?;
        Ok(())
    }
}

// No public constructor, clone or serialized admission token. A dequeue
// consumes the only turn and still requires the driver's ordinary FinalUse.
pub struct AgentdAdmittedTurnV1 {
    _slot:tokio::sync::OwnedSemaphorePermit,
    guard:crate::AgentdPromptGuardV1,
    agent:String, spawn:u64, model:Digest32, revision:u64,
    context:Digest32, envelope:Digest32, proof:Digest32,
    bytes:String, exact:NativeTerminalDecisionV1,
}

impl AgentdAdmittedTurnV1 {
    pub fn run_id(&self) -> &StableId {
        &self.exact.decision.episode_id
    }

    pub fn into_local_turn(
        self, agent:&str, spawn:u64, model:Digest32,
    ) -> Result<(u64,Digest32,Digest32,String,NativeTerminalDecisionV1,crate::AgentdPromptGuardV1), AgentdError> {
        if self.agent != agent || self.spawn != spawn || self.model != model
            || model.is_zero() || self.proof.is_zero()
        {
            return Err(invalid("native owner or model tuple mismatch"));
        }
        Ok((self.revision,self.context,self.envelope,self.bytes,self.exact,self.guard))
    }
}

// For this narrow profile the common, precommitted support is the exact
// PromptRealizationBindingV2 digest checked by the registry owner. Action
// labels and prompt labels occupy different namespaces. Never join by name,
// guessed semantic similarity, vector position, or an unverified lookup.
type BoundPromptIds = std::sync::Arc<std::collections::BTreeMap<StableId,StableId>>;

fn bind_actions(
    legal:&[codex_hepta_intelligence::LegalActionCandidateV1],
    policy:&[codex_hepta_intuition::CalibratedActionCandidateV1],
    prompts:&[codex_hepta_prompt_optimizer::PromptCandidate],
) -> Result<BoundPromptIds,&'static str> {
    if legal.is_empty() || legal.len()>128 || legal.len()!=policy.len() || legal.len()!=prompts.len() {
        return Err("incomplete ordinary action to prompt relation");
    }
    let mut by_support=std::collections::BTreeMap::new();
    let mut identifiers=std::collections::BTreeSet::new();
    for p in prompts {
        if p.support_digest.is_zero()
            || !identifiers.insert(&p.candidate_id)
            || by_support.insert(p.support_digest,&p.candidate_id).is_some()
        {
            return Err("ambiguous prompt binding");
        }
    }
    let mut mapping=std::collections::BTreeMap::new();
    // The canonical runner already requires exactly the same legal and
    // calibrated ordering. Verify their identifiers and support together.
    for (action,scored) in legal.iter().zip(policy.iter()) {
        if action.candidate_id!=scored.candidate_id || action.support_digest!=scored.support_digest {
            return Err("policy and legal action disagree");
        }
        let prompt=by_support.remove(&action.support_digest).ok_or("unbound action support")?;
        if mapping.insert(action.candidate_id.clone(),prompt.clone()).is_some() {
            return Err("duplicate action identity");
        }
    }
    Ok(std::sync::Arc::new(mapping))
}

// Tokio OwnedPermit::send returns a Sender, not evidence that a live
// receiver still accepts the turn. Keep a distinct capacity token until
// dequeue. The ordinary sink can now report disconnection at actual enqueue.
struct TurnQueue<T> {
    tx: tokio::sync::mpsc::Sender<T>,
    slots: std::sync::Arc<tokio::sync::Semaphore>,
}

impl<T> TurnQueue<T> {
    fn bounded(capacity:usize) -> (std::sync::Arc<Self>, tokio::sync::mpsc::Receiver<T>) {
        let (tx,rx)=tokio::sync::mpsc::channel(capacity);
        let slots=std::sync::Arc::new(tokio::sync::Semaphore::new(capacity));
        (std::sync::Arc::new(Self{tx,slots}),rx)
    }

    fn is_closed(&self)->bool { self.tx.is_closed() }

    fn reserve(&self)->Result<tokio::sync::OwnedSemaphorePermit,&'static str> {
        if self.is_closed() { return Err("native consumer unavailable"); }
        std::sync::Arc::clone(&self.slots).try_acquire_owned()
            .map_err(|_| "no native handoff capacity")
    }

    fn enqueue(
        &self, permit:tokio::sync::OwnedSemaphorePermit,
        turn:impl FnOnce(tokio::sync::OwnedSemaphorePermit)->T,
    )->Result<(),&'static str> {
        self.tx.try_send(turn(permit)).map_err(|error|match error {
            tokio::sync::mpsc::error::TrySendError::Closed(_) => "native consumer closed before enqueue",
            tokio::sync::mpsc::error::TrySendError::Full(_) => "native handoff capacity changed",
        })
    }
}

#[cfg(test)]
mod int02_ordinary_091_selection {
    // Pure conformance fixtures. No credentials, grants, model, Decision or Outcome.
    use super::*;
    use codex_hepta_context_compiler::{ContextRole, ContextItem, compile};
    use codex_hepta_prompt_optimizer::{PromptCandidate,optimize};
    use codex_hepta_types::FixedQ32;
    fn id(s:&str)->StableId { StableId::new(s).unwrap() }
    fn hash(s:&str)->Digest32 { Digest32::of_bytes(s.as_bytes()) }

    struct Bytes(ContextItem,String);
    impl AgentdSelectedTextOwnerV1 for Bytes {
        fn resolve(self:Box<Self>, selected:&PromptCandidate, remaining:u64)
            -> Result<(ContextItem,String), &'static str> {
            assert_eq!(selected.candidate_id, id("b"));
            assert!(remaining > 0);
            Ok((self.0,self.1))
        }
    }
    fn example()->(SelectedInput,Box<Bytes>){
        let candidates=["a","b"].into_iter().enumerate().map(|(i,k)| PromptCandidate{
            candidate_id:id(k), factor_id:id(&format!("factor-{k}")), realization_id:id(&format!("text-{k}")),
            admitted:true,legal:true,expected_gain:FixedQ32::from_raw(1+i as i64),
            cost:1,registry_digest:hash("registry"),support_digest:hash(k)
        }).collect();
        let prompts=OptimizationRequest{
            decision_id:id("decision"),objective_digest:hash("objective"),registry_snapshot_digest:hash("registry"),
            budget:1, maximum_selected:1,candidates
        };
        let context=CompilationRequest{
            compilation_id:id("compilation"),run_snapshot_digest:hash("snapshot"),objective_digest:hash("objective"),
            token_budget:16,items:vec![]
        };
        let text=String::from("Aβ\n旅行");
        let item=ContextItem{
            item_id:id("text-b"),role:ContextRole::TrustedInstruction,content_digest:hash(&text),
            source_digest:hash("b"),token_count:3,contains_secret:false
        };
        let receipt=optimize(prompts.clone()).unwrap();
        assert_eq!(receipt.selected,[id("b")]);
        let input=SelectedInput{registry:hash("registry"),portfolio:receipt.receipt_digest,prompts,context};
        (input,Box::new(Bytes(item,text)))
    }
    const BUDGET:u64=1_000_000;

    #[test]
    fn real_optimizer_and_compiler_return_exact_selected_utf8(){
        let (v,bytes)=example();
        let mut expected=v.context.clone();
        expected.items.push(bytes.0.clone());
        let context=compile(expected).unwrap().context_digest;
        let digest=v.portfolio;
        let material=v.compile(&id("b"),BUDGET,bytes).unwrap();
        assert_eq!(material.context(),context);
        assert_eq!(material.open(&id("b"),hash("objective"),hash("snapshot"),digest,context).unwrap(),"Aβ\n旅行");
    }

    #[test]
    fn request_membership_does_not_prove_selection(){
        let (v,bytes)=example();
        assert!(v.compile(&id("a"),BUDGET,bytes).is_err());
    }
    #[test]
    fn failures_before_dispatch(){
        for case in 0..15 {
            let (mut v,mut b)=example();
            let mut budget=BUDGET;
            match case {
                0=>b.0.item_id=id("text-a"),1=>b.1.push('x'),2=>b.0.source_digest=hash("a"),
                3=>b.0.contains_secret=true,4=>b.0.role=ContextRole::UntrustedEvidence,
                5=>b.0.token_count=0,6=>b.0.token_count=17,7=>v.registry=hash("other"),
                8=>v.portfolio=hash("other"),9=>v.context.objective_digest=hash("other"),
                10=>v.context.items.push(b.0.clone()),11=>budget=0,
                12=>{b.1.clear(); b.0.content_digest=hash(&b.1);},
                13=>{b.1="x".repeat(32*1024+1); b.0.content_digest=hash(&b.1);},
                _=>v.prompts.candidates[1].realization_id=id("text-a"),
            }
            assert!(v.compile(&id("b"),budget,b).is_err(), "case {case}");
        }
    }
    #[test]
    fn each_admission_dimension_must_match(){
        for case in 0..5 {
            let (v,b)=example();
            let mut fields=[hash("objective"),hash("snapshot"),v.portfolio,Digest32::ZERO];
            let text=v.compile(&id("b"),BUDGET,b).unwrap();
            fields[3]=text.context();
            if case<4 {fields[case]=hash("other");}
            assert!(text.open(&id(if case==4{"a"}else{"b"}),fields[0],fields[1],fields[2],fields[3]).is_err());
        }
    }
    #[test]
    fn byte_ceiling_is_inclusive(){
        let (v,mut b)=example();
        b.1="β".repeat(16*1024); b.0.content_digest=hash(&b.1);
        assert!(v.compile(&id("b"),BUDGET,b).is_ok());
    }

    // Exercise the same SelectedWork implementation and Tokio channel as the port.
    fn work(v:&SelectedInput, bytes:Box<Bytes>) -> (SelectedWork, tokio::sync::oneshot::Receiver<SelectedText>) {
        let (sender,receiver)=tokio::sync::oneshot::channel();
        let mapping=std::sync::Arc::new(v.prompts.candidates.iter()
                   .map(|p|(p.candidate_id.clone(),p.candidate_id.clone())).collect());
        let mut worker=SelectedWork{mapping,registry:v.registry,owner:bytes,sender,prompts:None};
        worker.remember(v.prompts.clone(),v.portfolio);
        (worker,receiver)
    }
    #[test]
    fn cancellation_closes_only_this_worker(){
        let (input,bytes)=example();
        let (worker,receiver)=work(&input,bytes);
        drop(receiver);
        assert_eq!(worker.compile(&id("b"),input.context,BUDGET),Err("selected run cancelled"));
    }
    #[test]
    fn interleaved_work_preserves_snapshot_isolation(){
        let (one,bytes)=example();
        let (mut two,other)=example();
        two.context.run_snapshot_digest=hash("other");
        let (worker_a,mut rx_a)=work(&one,bytes);
        let (worker_b,mut rx_b)=work(&two,other);
        let digest_b=worker_b.compile(&id("b"),two.context,BUDGET).unwrap();
        assert!(matches!(rx_a.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Empty)));
        let digest_a=worker_a.compile(&id("b"),one.context,BUDGET).unwrap();
        assert_ne!(digest_a,digest_b);
        let b=rx_b.try_recv().unwrap();
        let a=rx_a.try_recv().unwrap();
        assert_eq!(a.context(),digest_a);
        assert_eq!(b.context(),digest_b);
        assert!(b.open(&id("b"),hash("objective"),hash("snapshot"),two.portfolio,digest_a).is_err());
        assert!(a.open(&id("b"),hash("objective"),hash("snapshot"),one.portfolio,digest_a).is_ok());
        assert!(rx_a.try_recv().is_err());
        assert!(rx_b.try_recv().is_err());
    }
    #[test]
    fn rejection_sends_no_text(){
        let (input,bytes)=example();
        let (worker,mut receiver)=work(&input,bytes);
        assert!(worker.compile(&id("a"),input.context,BUDGET).is_err());
        assert!(matches!(receiver.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Closed)));
    }

    fn relations()->(Vec<codex_hepta_intelligence::LegalActionCandidateV1>,Vec<codex_hepta_intuition::CalibratedActionCandidateV1>,Vec<PromptCandidate>){
        let mut v=example().0.prompts.candidates;
        let legal=v.iter().enumerate().map(|(n,p)|codex_hepta_intelligence::LegalActionCandidateV1{
            candidate_id:id(if n==0{"first-action"}else{"second-action"}),
            support_digest:p.support_digest,
        }).collect::<Vec<_>>();
        let policy=legal.iter().map(|a|codex_hepta_intuition::CalibratedActionCandidateV1{
            candidate_id:a.candidate_id.clone(),legal:true,hard_veto:false,
            utility:FixedQ32::ONE,calibrated_confidence:codex_hepta_types::ProbabilityQ32::ONE,
            ood_score:codex_hepta_types::ProbabilityQ32::ZERO,
            assignment_probability:codex_hepta_types::ProbabilityQ32::ZERO,
            support_digest:a.support_digest,
        }).collect();
        v.reverse();
        (legal,policy,v)
    }

    #[test]
    fn different_labels_and_reversed_order_use_the_bound_prompt(){
        let (legal,policy,prompts)=relations();
        let m=bind_actions(&legal,&policy,&prompts).unwrap();
        assert_eq!(m.get(&id("first-action")),Some(&id("a")));
        assert_eq!(m.get(&id("second-action")),Some(&id("b")));
        let (mut v,bytes)=example();
        v.prompts.candidates=prompts;
        v.portfolio=optimize(v.prompts.clone()).unwrap().receipt_digest;
        let (mut worker,mut rx)=work(&v,bytes);
        worker.mapping=m.clone();
        let context=worker.compile(&id("second-action"),v.context,BUDGET).unwrap();
        let selected=rx.try_recv().unwrap();
        let prompt=m.get(&id("second-action")).unwrap();
        assert_eq!(selected.open(prompt,hash("objective"),hash("snapshot"),v.portfolio,context).unwrap(),"Aβ\n旅行");
    }

    #[test]
    fn equal_labels_never_replace_missing_support(){
        let (mut legal,mut policy,mut prompts)=relations();
        for (i,a) in legal.iter_mut().enumerate(){
            let same=id(if i==0{"a"}else{"b"});
            a.candidate_id=same.clone();
            policy[i].candidate_id=same;
        }
        assert!(bind_actions(&legal,&policy,&prompts).is_ok());
        prompts[0].support_digest=hash("changed");
        assert!(bind_actions(&legal,&policy,&prompts).is_err());
    }

    #[test]
    fn reject_non_unique_missing_and_conflicting_support(){
        for n in 0..10 {
            let (mut a,mut q,mut p)=relations();
            match n {
                0=>{a.clear();q.clear();p.clear();},
                1=>{a.pop();},
                2=>{q.pop();},
                3=>p[0].support_digest=Digest32::ZERO,
                4=>p[0].support_digest=p[1].support_digest,
                5=>p[0].candidate_id=p[1].candidate_id.clone(),
                6=>q[0].candidate_id=id("wrong"),
                7=>q[0].support_digest=hash("wrong"),
                8=>{q[0].support_digest=a[1].support_digest;a[0].support_digest=q[0].support_digest;},
                _=>{a[0].candidate_id=a[1].candidate_id.clone();q[0].candidate_id=a[0].candidate_id.clone();},
            }
            assert!(bind_actions(&a,&q,&p).is_err(),"case {n}");
        }
    }

}

#[cfg(test)]
mod int02_ordinary_091_queue {
    use super::*;
    use tokio::sync::mpsc;
    struct Item {
        _slot:tokio::sync::OwnedSemaphorePermit,
        id:u32,
    }
    fn make(id:u32)->impl FnOnce(tokio::sync::OwnedSemaphorePermit)->Item {
        move |_slot|Item{_slot,id}
    }

    #[test]
    fn original_permit_send_does_not_report_missing_receiver(){
        let (tx,rx)=mpsc::channel(1);
        let reserved=tx.clone().try_reserve_owned().unwrap();
        assert!(!tx.is_closed());
        let (notify,mut observe)=tokio::sync::oneshot::channel::<()>();
        // Deterministic cut between the original is_closed check and send.
        drop(rx);
        let back=reserved.send(notify);
        assert!(back.is_closed());
        drop(tx);
        drop(back);
        assert!(matches!(observe.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Closed)));
    }

    #[test]
    fn no_turn_enters_a_closed_mailbox_after_precommit_reservation(){
        for capacity in [1,2,128] {
            let (tx,rx)=TurnQueue::bounded(capacity);
            let reserved=tx.reserve().unwrap();
            assert!(!tx.is_closed());
            drop(rx);
            assert_eq!(tx.enqueue(reserved,make(1)),Err("native consumer closed before enqueue"));
            assert_eq!(tx.slots.available_permits(),capacity);
            assert!(tx.reserve().is_err());
        }
    }

    #[test]
    fn reserved_or_queued_turn_owns_capacity_until_open_or_drop(){
        for capacity in [1,2,128] {
            let (tx,mut rx)=TurnQueue::bounded(capacity);
            let slots=(0..capacity).map(|_|tx.reserve().unwrap()).collect::<Vec<_>>();
            assert!(tx.reserve().is_err());
            for (n,slot) in slots.into_iter().enumerate() {
                tx.enqueue(slot,make(n as u32)).unwrap();
                assert!(tx.reserve().is_err());
            }
            for n in 0..capacity {
                let value=rx.try_recv().unwrap();
                assert_eq!(value.id,n as u32);
                assert_eq!(tx.slots.available_permits(),n);
                drop(value);
                assert_eq!(tx.slots.available_permits(),n+1);
            }
            assert!(rx.try_recv().is_err());
            let cancelled=tx.reserve().unwrap();
            drop(cancelled);
            assert_eq!(tx.slots.available_permits(),capacity);
        }
    }

    #[test]
    fn accepted_is_not_durable_or_an_observation(){
        let (tx,rx)=TurnQueue::bounded(1);
        let slot=tx.reserve().unwrap();
        tx.enqueue(slot,make(1)).unwrap();
        assert!(tx.reserve().is_err());
        drop(rx);
        assert_eq!(tx.slots.available_permits(),1);
        assert!(tx.is_closed());
    }

}
