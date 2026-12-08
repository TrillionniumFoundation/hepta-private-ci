//! Complete new research semantic source and exact Decision description.
//! Private construction uses the actual feature/scoring/OS-draw objects. The
//! result is not admitted to a ledger and carries no effect permission.
use super::*;
use super::decision_plan::ResearchReadoutDecisionFeatureAttemptV1;
use super::decision_scoring::ResearchReadoutDecisionScoreAttemptV1;
use super::decision_draw::OriginalResearchReadoutSelectionV1;
use super::decision_use::DecisionReadoutModelUseV1;
use crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2;
use codex_hepta_learning_ledger::{AuthenticatedPrincipalV1,ProductionDecisionV2,CandidateSetCompletenessReceiptV1,
    candidate_ids_digest_v2,candidate_order_digest_v2,decision_signing_payload_v2};
use codex_hepta_types::ProbabilityQ32;

pub(crate) const SEMANTIC_DOMAIN:&[u8]=b"hepta.agentd.learned-software-research-semantic-source.v1\0";

fn semantic_source(features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
    selected:&OriginalResearchReadoutSelectionV1,scope:&[u8]) -> Result<Vec<u8>> {
    let original_scores=serde_json::to_vec(scores.report())?;let mut semantic=SEMANTIC_DOMAIN.to_vec();
    let originals=[("frozen-plan",features.plan.original_bytes()),("pre-feature-entry",features.pre_feature_entry_bytes()),
        ("complete-features",features.features()?.source_bytes()),("complete-ModelUse-source",scope),
        ("original-scores",original_scores.as_slice()),("original-selection",selected.original_bytes())];
    semantic.extend_from_slice(&(originals.len() as u64).to_le_bytes());
    for (name,bytes) in originals {for part in [name.as_bytes(),bytes] {
        semantic.extend_from_slice(&(part.len() as u64).to_le_bytes());semantic.extend_from_slice(part);
    }}
    if semantic.len()>1024*1024 {return Err("complete learned research semantic source exceeds its explicit Memory source bound".into());}
    Ok(semantic)
}

struct DecisionPins {
    run:StableId,plan:Digest32,objective:Digest32,workload:Digest32,semantic:Digest32,
    policy:Digest32,selected:StableId,propensity:ProbabilityQ32,masses:[u64;3],
}
fn decision(pins:&DecisionPins,generator:StableId) -> Result<ProductionDecisionV2> {
    let complete=behavior::ACTIONS.iter().map(|id|StableId::new(*id)).collect::<std::result::Result<Vec<_>,_>>()?;
    let selected=complete.iter().position(|id|id==&pins.selected).ok_or("selected program is outside complete research support")?;
    if [pins.plan,pins.objective,pins.workload,pins.semantic,pins.policy].into_iter().any(Digest32::is_zero)
        || ![[3_u64<<30,1_u64<<30,0],[1_u64<<30,3_u64<<30,0]].contains(&pins.masses)
        || selected>=2 || pins.propensity.raw()!=pins.masses[selected] {
        return Err("exact result-before-outcome research distribution and selected propensity required".into());
    }
    let support=Digest32::of_bytes(&serde_json::to_vec(&("hepta.learned-research-decision-support.v1",
        pins.plan.to_string(),pins.semantic.to_string(),pins.policy.to_string(),pins.masses))?);
    Ok(ProductionDecisionV2 {record_id:StableId::new(format!("research-learned:{support}"))?,episode_id:pins.run.clone(),
        run_snapshot_digest:pins.plan,objective_digest:pins.objective,policy_digest:pins.policy,candidate_ids:complete.clone(),
        selected_candidate_id:pins.selected.clone(),selected_propensity:pins.propensity,
        completeness:CandidateSetCompletenessReceiptV1 {set_id:StableId::new(format!("research-learned-set:{support}"))?,
            state_digest:pins.semantic,generator_id:generator,generator_code_digest:pins.policy,
            grammar_digest:Digest32::of_bytes(b"research software left/right/abstain; Q32 winner 3/4, other 1/4, abstain 0; no qualification"),
            hard_filter_digest:pins.workload,truncation_digest:Digest32::of_bytes(b"full declared pair plus explicit abstain; no truncation"),
            candidates_digest:candidate_ids_digest_v2(&complete),candidate_count:3,omitted_count_bound:0,
            canonical_order_digest:candidate_order_digest_v2(&complete),complete_for_generator:true},support_digest:support})
}

pub(crate) struct ResearchReadoutDecisionMaterialV1 {
    pins:DecisionPins,semantic:Vec<u8>,journal:File,roots:Arc<roots::Roots>,
    learning:Arc<crate::IntuitionPolicyLearningSink>,clock:Arc<codex_hepta_contracts::HostAnchoredAuthorityClockV1>,
}
impl ResearchReadoutDecisionMaterialV1 {
    pub(crate) fn original_semantic_bytes(&self) -> &[u8] {&self.semantic}
    pub(crate) fn semantic_digest(&self) -> Digest32 {self.pins.semantic}
    pub(super) fn require_inputs(&self,cold:&ResearchColdReadoutV1,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
        selected:&OriginalResearchReadoutSelectionV1,session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1) -> Result<()> {
        self.require_signer_owner(&owner.namespace.learning,&owner.namespace.clock)?;selected.require_original(features,scores)?;
        let scope=permission.complete_original_binding(cold,owner,memory,features,session)?;
        if semantic_source(features,scores,selected,&scope)?!=self.semantic {
            return Err("actual append inputs differ from the complete original semantic source".into());
        }Ok(())
    }
    pub(crate) fn expected_decision(&self,generator:&AuthenticatedPrincipalV1) -> Result<ProductionDecisionV2> {
        let original=decision(&self.pins,generator.principal_id.clone())?;
        decision_signing_payload_v2(&original)?;Ok(original)
    }
    pub(crate) fn require_signer_owner(&self,learning:&Arc<crate::IntuitionPolicyLearningSink>,
        clock:&Arc<codex_hepta_contracts::HostAnchoredAuthorityClockV1>) -> Result<()> {
        self.roots.current()?;
        if !Arc::ptr_eq(learning,&self.learning) || !Arc::ptr_eq(clock,&self.clock)
            || files::read(&self.journal,"DECISION-SEMANTIC-SOURCE.bin",1024*1024)?!=self.semantic {
            return Err("exact original semantic source and actual Generator owner required".into());
        }self.roots.current()
    }
    pub(crate) fn require_signer_writer(&self,writer:&codex_hepta_learning_ledger::LedgerWriter) -> Result<()> {
        if writer.verifier().objective_digest()!=self.pins.objective {
            return Err("research Decision objective differs from this actual Generator".into());
        }Ok(())
    }
    pub(crate) fn record_generator_return(&self,payload:&[u8],record:&[u8],current:&Result<()>) -> Result<()> {
        files::write_new(&self.journal,"RESEARCH-DECISION-PAYLOAD.bin",payload)?;
        files::write_new(&self.journal,"RESEARCH-DECISION-GENERATOR.json",record)?;
        files::write_new(&self.journal,"RESEARCH-DECISION-GENERATOR-RETURN.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.original-unadmitted-Decision-signature.v1","complete_semantic_sha256":self.pins.semantic.to_string(),
            "original_signature_sha256":Digest32::of_bytes(record).to_string(),"payload_sha256":Digest32::of_bytes(payload).to_string(),
            "generator_current_error":current.as_ref().err().map(ToString::to_string),"source_admission":"NOT_PERFORMED",
            "ledger_appends":0,"effect_authority":false,"adoption":"NO_ADOPTION"
        }))?)?;Ok(())
    }
}
impl ResearchColdReadoutV1 {
    pub(crate) fn prepare_research_decision_material(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
        selected:&OriginalResearchReadoutSelectionV1,session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1)
        -> Result<ResearchReadoutDecisionMaterialV1> {
        let started=std::time::Instant::now();let plan=&features.plan;
        plan.require_signer_owner(&owner.namespace.learning,&owner.namespace.clock)?;
        selected.require_original(features,scores)?;
        let scope=permission.complete_original_binding(self,owner,memory,features,session)?;
        let semantic=semantic_source(features,scores,selected,&scope)?;
        let policy=Digest32::of_bytes(&serde_json::to_vec(&("hepta.learned-research-exact-generator.v1",
            Digest32::of_bytes(&behavior::rule_bytes()?).to_string(),
            Digest32::of_bytes(include_bytes!("research_readout_decision_material.rs")).to_string(),
            Digest32::of_bytes(include_bytes!("file_readout_research_generator.rs")).to_string()))?);
        let pins=DecisionPins {run:StableId::new(&plan.task.run_id)?,plan:plan.digest,objective:owner.namespace.identity.objective_sha256.parse()?,
            workload:plan.task.workload,semantic:Digest32::of_bytes(&semantic),policy,
            selected:StableId::new(selected.selected_candidate())?,propensity:selected.selected_propensity(),masses:scores.original_proposal()?.behavior_masses()};
        let journal=plan.journal.try_clone()?;
        files::write_new(&journal,"DECISION-SEMANTIC-SOURCE.bin",&semantic)?;
        files::write_new(&journal,"DECISION-MATERIAL.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.unadmitted-Decision-material.v1","complete_semantic_sha256":pins.semantic.to_string(),
            "policy_sha256":pins.policy.to_string(),"complete_actions":behavior::ACTIONS,"behavior_q32_masses":pins.masses,
            "selected_candidate":pins.selected.as_str(),"actual_selected_mu_q32":pins.propensity.raw(),
            "preparation_elapsed_before_archive_nanos":started.elapsed().as_nanos(),"source_current_token":false,"adoption":"NO_ADOPTION"
        }))?)?;
        Ok(ResearchReadoutDecisionMaterialV1 {pins,semantic,journal,roots:owner.namespace.roots.clone(),
            learning:owner.namespace.learning.clone(),clock:owner.namespace.clock.clone()})
    }
}

#[cfg(test)]
#[path="research_readout_decision_material_tests.rs"]
mod tests;
