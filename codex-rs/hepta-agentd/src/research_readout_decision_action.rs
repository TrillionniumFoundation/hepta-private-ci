//! A new closed learned-research action description from the exact original
//! Decision ACK. It grants no effect, Replay, ModelUse or qualification. The
//! selected right program is supported without relaxing the old fixed profile.
use super::*;
use crate::{NativeTerminalDecisionV1,RegisteredSoftwareActionRequestV1,RegisteredSoftwareProcessConfigV1};
use crate::registered_execution_basis::RegisteredExecutionBasisV1;
use crate::registered_software_process::{RegisteredProcessSourceV1,StagedRegisteredSoftwareV1,stage_registered_process};
use crate::cell_semantic_wire::public_canonical_bytes;
use codex_hepta_contracts::{AgentId,FinalUseBinding};
use codex_hepta_learning_ledger::{LedgerWriter,HistoricalAppendStateV1,LearningEvidenceRoleV1};
use std::collections::BTreeMap;

pub(crate) struct PreparedResearchReadoutActionV1 {
    request:RegisteredSoftwareActionRequestV1,original:NativeTerminalDecisionV1,
    event:Digest32,ledger_binding:Digest32,subject:AgentId,binding:FinalUseBinding,basis:RegisteredExecutionBasisV1,
    plan:Vec<u8>,semantic:Vec<u8>,sources:BTreeMap<PathBuf,Digest32>,config:RegisteredSoftwareProcessConfigV1,
    namespace:ResearchLearningNamespacePinV1,learning:Arc<crate::IntuitionPolicyLearningSink>,
    clock:Arc<codex_hepta_contracts::HostAnchoredAuthorityClockV1>,roots:Arc<roots::Roots>,journal:File,
    original_action:Vec<u8>,maximum_expiry:u64,
}
impl ResearchColdReadoutV1 {
    pub(crate) fn prepare_research_program_action(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,selected:&OriginalResearchReadoutSelectionV1,
        session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1,material:&ResearchReadoutDecisionMaterialV1,
        signature:&CapturedResearchDecisionSignatureV1,append:&ResearchReadoutDecisionAppendAttemptV1) -> Result<PreparedResearchReadoutActionV1> {
        let started=std::time::Instant::now();
        let pending=self.prepare_research_decision_append(owner,memory,features,scores,selected,session,permission,material,signature)?;
        let returned=append.acknowledged_original()?;let original=returned.original();let history=returned.acknowledged_history()?;
        if original.decision!=signature.decision || original.evidence!=signature.original {
            return Err("actual action requires the exact originally admitted research Decision and signature".into());
        }
        let plan=&features.plan;let observed=features.features()?;
        let selected=original.decision.selected_candidate_id.as_str();
        let evidence=observed.activations().iter().find(|value|value.candidate_id()==selected)
            .ok_or("selected learned program has no original public feature/evidence")?.evidence_digest();
        let request=RegisteredSoftwareActionRequestV1 {schema:"hepta.registered-software-action.v1".into(),run_id:plan.task.run_id.clone(),
            action_id:original.decision.record_id.to_string(),episode_id:plan.task.episode_id.clone(),candidate_id:selected.to_owned(),
            public_evidence_sha256:evidence.to_string(),policy_receipt_sha256:history.append.event_digest.to_string()};
        let request_bytes=public_canonical_bytes(&serde_json::to_value(&request)?)?;
        let basis=RegisteredExecutionBasisV1::ResearchLearnedDecision {plan:plan.digest,workload:plan.task.workload};
        let subject=memory.memory.owner_agent_id().clone();
        let binding=FinalUseBinding {subject_id:subject.to_string(),destination_id:format!("registered-pure-software:{}",plan.task.workload),
            request_sha256:Digest32::of_bytes(&request_bytes).into_array(),scope_sha256:basis.effect_scope().into_array(),payload_sha256:evidence.into_array()};
        let mut maximum_expiry=permission.original_expiry_unix_ms().min(original.evidence.expires_at)
            .min(session.original_evidence().expires_at).min(owner.namespace.identity.expires_at_unix_ms);
        for ancestor in pending.parent.complete_manifests() {
            maximum_expiry=maximum_expiry.min(ancestor.manifest.expires_at.checked_mul(1000).ok_or("ancestor effect time overflow")?);
        }
        if owner.namespace.clock.now_unix_ms()?>=maximum_expiry {return Err("original research authorities leave no effect preparation window".into());}
        let manifest:BTreeMap<String,String>=serde_json::from_slice(observed.implementation_manifest())?;
        let sources=manifest.into_iter().map(|(path,sha)|Ok((PathBuf::from(path),sha.parse()?))).collect::<Result<BTreeMap<_,_>>>()?;
        let actor=&plan.task.actor;
        let config=RegisteredSoftwareProcessConfigV1 {python:actor.python.clone(),project_root:actor.project_root.clone(),workload:actor.workload.clone(),
            attempts_root:actor.attempts_root.clone(),maximum_elapsed:actor.maximum_elapsed};
        let original_action=serde_json::to_vec(&serde_json::json!({"schema":"hepta.original-learned-research-action-description.v1",
            "namespace":owner.namespace.pin,"request":request,"binding":binding,"complete_plan_sha256":plan.digest.to_string(),
            "complete_semantic_sha256":material.semantic_digest().to_string(),"actual_selected_mu_q32":original.decision.selected_propensity.raw(),
            "original_decision_event_sha256":history.append.event_digest.to_string(),"original_ledger_binding_sha256":history.ledger_binding_digest.to_string(),
            "maximum_original_authority_expiry_unix_ms":maximum_expiry,"model_use":permission.description(),
            "preparation_elapsed_before_archive_nanos":started.elapsed().as_nanos(),"effect_authority":false,"qualified_risk":null,"adoption":"NO_ADOPTION"}))?;
        let journal=plan.journal.try_clone()?;files::write_new(&journal,"ACTION-DESCRIPTION.json",&original_action)?;
        Ok(PreparedResearchReadoutActionV1 {request,original:original.clone(),event:history.append.event_digest,ledger_binding:history.ledger_binding_digest,
            subject,binding,basis,plan:plan.original.clone(),semantic:material.original_semantic_bytes().to_vec(),sources,config,
            namespace:owner.namespace.pin.clone(),learning:owner.namespace.learning.clone(),clock:owner.namespace.clock.clone(),
            roots:owner.namespace.roots.clone(),journal,original_action,maximum_expiry})
    }
}
impl PreparedResearchReadoutActionV1 {
    pub(crate) fn request(&self) -> &RegisteredSoftwareActionRequestV1 {&self.request}
    pub(crate) fn original(&self) -> &NativeTerminalDecisionV1 {&self.original}
    pub(crate) fn learning(&self) -> &Arc<crate::IntuitionPolicyLearningSink> {&self.learning}
    pub(crate) fn subject(&self) -> &AgentId {&self.subject}
    pub(crate) fn semantic(&self) -> &[u8] {&self.semantic}
    pub(crate) fn decision_event(&self) -> Digest32 {self.event}
    pub(crate) fn ledger_binding(&self) -> Digest32 {self.ledger_binding}
    pub(crate) fn binding(&self) -> &FinalUseBinding {&self.binding}
    pub(crate) fn maximum_effect_expiry(&self) -> u64 {self.maximum_expiry}
    pub(crate) fn basis(&self) -> RegisteredExecutionBasisV1 {self.basis}
    pub(crate) fn require_namespace(&self,namespace:&ResearchLearningNamespaceV1) -> Result<()> {
        if self.namespace!=namespace.pin || !Arc::ptr_eq(&self.learning,&namespace.learning) || !Arc::ptr_eq(&self.clock,&namespace.clock)
            || !Arc::ptr_eq(&self.roots,&namespace.roots) {return Err("learned action belongs to a different actual namespace".into());}
        self.require_original_files()
    }
    pub(crate) fn require_original_files(&self) -> Result<()> {
        self.roots.current()?;
        if files::read(&self.journal,"ACTION-DESCRIPTION.json",1024*1024)?!=self.original_action
            || files::read(&self.journal,"PROTOCOL.json",1024*1024)?!=self.plan
            || files::read(&self.journal,"DECISION-SEMANTIC-SOURCE.bin",1024*1024)?!=self.semantic {
            return Err("original learned action description, frozen protocol or complete source changed".into());
        }self.roots.current()
    }
    /// Original fact routing does not resurrect or extend the old Generator's
    /// effect lease. New effect entry separately checks its current signature.
    pub(crate) fn require_current_decision(&self,writer:&LedgerWriter) -> Result<()> {
        self.roots.current()?;
        let history=writer.historical_decision_receipt(self.original.predecessor,&self.original.decision,&self.original.evidence)?
            .ok_or("original learned Decision missing from its actual owner")?;
        if history.state!=HistoricalAppendStateV1::WitnessAcknowledged || history.ledger_binding_digest!=self.ledger_binding
            || history.append.event_digest!=self.event {return Err("original learned Decision ACK or owner differs".into());}
        writer.verify_active_decision_binding(&self.original.decision.record_id,&self.original.decision.episode_id)?;Ok(())
    }
    pub(crate) fn require_dispatch_time(&self,writer:&LedgerWriter,now:u64) -> Result<()> {
        self.admit_program_generator(writer,now).map(|_|())
    }
    pub(crate) fn recheck_effect_window(&self,now:u64) -> Result<()> {
        if now>=self.maximum_expiry {return Err("original learned effect preparation expired; no renewal".into());}Ok(())
    }
    pub(crate) fn admit_program_generator(&self,writer:&LedgerWriter,now:u64) -> Result<codex_hepta_learning_ledger::VerifiedLearningEvidenceV1> {
        self.recheck_effect_window(now)?;
        Ok(writer.verifier().verify(LearningEvidenceRoleV1::Generator,&self.original.evidence,
            &decision_signing_payload_v2(&self.original.decision)?,now)?)
    }
    pub(crate) fn stage_original(&self) -> Result<StagedRegisteredSoftwareV1> {
        self.require_original_files()?;
        stage_registered_process(&self.config,RegisteredProcessSourceV1 {request:&self.request,binding:&self.binding,
            semantic:&self.semantic,basis:self.basis,provenance:&self.plan,sources:&self.sources})
    }
    #[cfg(target_os="linux")]
    pub(crate) fn prepare_held_program(&self,grant:&codex_hepta_contracts::SignedFinalUseGrant)
        -> Result<crate::registered_software_process::HeldRegisteredSoftwareV1> {
        let staged=self.stage_original()?;staged.record_grant(grant)?;staged.prepare_held(&self.sources)
    }
}
