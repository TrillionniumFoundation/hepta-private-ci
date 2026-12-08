//! One exact learned-research Decision's source-admission preparation. This
//! private object cannot append without the actual session's locked source
//! entry, and a returned ledger ACK never grants FinalUse or qualification.
use super::*;
use super::decision_plan::{FrozenResearchReadoutDecisionPlanV1,ResearchReadoutDecisionFeatureAttemptV1};
use super::decision_scoring::ResearchReadoutDecisionScoreAttemptV1;
use super::decision_draw::OriginalResearchReadoutSelectionV1;
use super::decision_material::ResearchReadoutDecisionMaterialV1;
use super::decision_use::DecisionReadoutModelUseV1;
use crate::file_learning_custody::CapturedResearchDecisionSignatureV1;
use crate::registered_software_outcome::fresh::{IssuedReadoutSourceSessionV2,ReadoutDecisionSourceEntryV1,OriginalReadoutDecisionAppendV1};
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_learning_ledger::{SignedLearningEvidenceV1,decision_signing_payload_v2};

#[path="research_readout_decision_commit.rs"]
mod commit;
pub(crate) use commit::ResearchReadoutDecisionAppendAttemptV1;
#[path="research_readout_decision_action.rs"]
mod action;
pub(crate) use action::PreparedResearchReadoutActionV1;
#[cfg(target_os="linux")]
#[path="research_readout_program_execute.rs"]
mod program_execute;
#[cfg(target_os="linux")]
pub(crate) use program_execute::ResearchReadoutProgramAttemptV1;

pub(crate) struct PreparedReadoutDecisionAppendV1<'a,'namespace> {
    owner:&'a ResearchReadoutArtifactOwnerV1<'namespace>,parent:ReadoutSourceParentV2<'a,'namespace>,
    plan:&'a FrozenResearchReadoutDecisionPlanV1,material:&'a ResearchReadoutDecisionMaterialV1,
    signature:&'a CapturedResearchDecisionSignatureV1,permission:&'a DecisionReadoutModelUseV1,
}
impl ResearchColdReadoutV1 {
    pub(crate) fn prepare_research_decision_append<'a,'namespace>(&self,owner:&'a ResearchReadoutArtifactOwnerV1<'namespace>,memory:&ResearchReadoutMemoryV1,
        features:&'a ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
        selected:&OriginalResearchReadoutSelectionV1,session:&IssuedReadoutSourceSessionV2<'_, '_>,
        permission:&'a DecisionReadoutModelUseV1,material:&'a ResearchReadoutDecisionMaterialV1,
        signature:&'a CapturedResearchDecisionSignatureV1) -> Result<PreparedReadoutDecisionAppendV1<'a,'namespace>> {
        material.require_inputs(self,owner,memory,features,scores,selected,session,permission)?;
        signature.generator_current.as_ref().map_err(|e|format!("original Generator postcheck failed: {e}"))?;
        signature.original_archive.as_ref().map_err(|e|format!("original Generator archive failed: {e}"))?;
        let payload=decision_signing_payload_v2(&signature.decision)?;
        if Digest32::of_bytes(&payload)!=signature.original.payload_digest {return Err("original Generator signed a different exact Decision".into());}
        let parent=self.bind_original_source_parent(owner)?;
        Ok(PreparedReadoutDecisionAppendV1 {owner,parent,plan:&features.plan,material,signature,permission})
    }
}
impl PreparedReadoutDecisionAppendV1<'_, '_> {
    pub(crate) fn model_permission(&self) -> &DecisionReadoutModelUseV1 {self.permission}
    pub(crate) fn require_program_action(&self,action:&PreparedResearchReadoutActionV1) -> Result<()> {
        action.require_namespace(self.owner.namespace)?;
        if action.original().decision!=self.signature.decision || action.original().evidence!=self.signature.original
            || action.semantic()!=self.material.original_semantic_bytes() {
            return Err("actual learned program differs from the exact signed Decision and complete source".into());
        }Ok(())
    }
    pub(crate) fn recheck_program_time(&self,action:&PreparedResearchReadoutActionV1,now:u64) -> Result<()> {
        self.permission.require_time(now)?;self.parent.recheck_observed_time_for_owner(self.owner,now)?;
        action.recheck_effect_window(now)
    }
    pub(crate) fn require_actual_source(&self,learning:&Arc<crate::IntuitionPolicyLearningSink>,clock:&Arc<dyn AuthorityClock>,
        evidence:&SignedLearningEvidenceV1,artifact:Digest32,model:Digest32,dataset:Digest32) -> Result<()> {
        let expected_clock:Arc<dyn AuthorityClock>=self.owner.namespace.clock.clone();
        if !Arc::ptr_eq(learning,&self.owner.namespace.learning) || !Arc::ptr_eq(clock,&expected_clock)
            || (artifact,model,dataset)!=(self.plan.artifact,self.plan.readout,self.plan.dataset) {
            return Err("actual source, clock and original learning writer differ from the frozen research Decision".into());
        }
        self.permission.require_session_evidence(evidence)
    }
    pub(crate) fn current_parent(&self) -> Result<()> {self.parent.current_description_for_owner(self.owner).map(|_|())}
    pub(crate) fn require_roots(&self) -> Result<()> {self.owner.namespace.roots.current()?;self.owner.roots.current()}
    pub(crate) fn with_model_admission<T>(&self,consume:impl FnOnce()->Result<T>) -> Result<T> {self.permission.compute(consume)}
    /// Under the actual writer lock, before the final source clock. Existing
    /// intent is terminal for this caller; it never triggers another append.
    pub(crate) fn record_intent(&self,predecessor:Digest32) -> Result<()> {
        self.plan.check_original()?;
        self.material.require_signer_owner(&self.owner.namespace.learning,&self.owner.namespace.clock)?;
        let payload=decision_signing_payload_v2(&self.signature.decision)?;
        files::write_new(&self.plan.journal,"DECISION-APPEND-INTENT.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.actual-Decision-append-intent.v1","predecessor_sha256":predecessor.to_string(),
            "plan_sha256":self.plan.digest.to_string(),"complete_semantic_sha256":self.material.semantic_digest().to_string(),
            "payload_sha256":Digest32::of_bytes(&payload).to_string(),"signed_evidence_bytes":self.signature.original.signing_bytes(),
            "original_signature":self.signature.original.signature.to_vec(),"actual_model_use":self.permission.description(),
            "status":"PENDING; no automatic retry, re-sign or redraw","effect_authority":false,"adoption":"NO_ADOPTION"
        }))?)?;Ok(())
    }
    pub(crate) fn consume_actual_entry(&self,entry:ReadoutDecisionSourceEntryV1<'_>,captured:&mut Option<OriginalReadoutDecisionAppendV1>) -> Result<()> {
        self.permission.require_time(entry.timestamp())?;
        self.parent.recheck_observed_time_for_owner(self.owner,entry.timestamp())?;
        let principal=entry.verify_generator(&self.signature.decision,&self.signature.original)?;
        if self.material.expected_decision(&principal)?!=self.signature.decision {
            return Err("actual Generator, complete original semantic source and exact selected Decision differ".into());
        }
        entry.capture(&self.signature.decision,&self.signature.original,captured)?;
        captured.as_ref().ok_or("actual append return missing")?.checked_original()
    }
}
