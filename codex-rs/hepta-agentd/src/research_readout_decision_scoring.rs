//! Connect the new decision ModelUse to the original complete cold numerical
//! consumer and actual issued source session. No random draw or effect occurs.
//! Failed gates retain the complete original partial numerical/authority cost.
use super::*;
use super::behavior::{DescriptiveBehaviorContextV1,ResearchReadoutBehaviorProposalV1};
use super::decision_plan::ResearchReadoutDecisionFeatureAttemptV1;
use super::decision_use::DecisionReadoutModelUseV1;
use crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2;

pub(crate) struct ResearchReadoutDecisionScoreAttemptV1 {
    numerical:Result<ResearchReadoutShadowV1>,proposal:Result<ResearchReadoutBehaviorProposalV1>,
    archive:Result<()>,report:serde_json::Value,plan:Digest32,feature_source:Digest32,
}
impl ResearchReadoutDecisionScoreAttemptV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    /// Historical complete output only. Current signing/Decision/effect use
    /// must reenter the same actual source and distinct ModelUse owners.
    pub(crate) fn original_proposal(&self) -> Result<&ResearchReadoutBehaviorProposalV1> {
        self.archive.as_ref().map_err(|e|format!("original scoring archive failed: {e}"))?;
        self.numerical.as_ref().map_err(|e|format!("original scoring entry refused: {e}"))?.checked()?;
        self.proposal.as_ref().map_err(|e|format!("original behavior proposal unavailable: {e}").into())
    }
    pub(super) fn require_original_attempt(&self,attempt:&ResearchReadoutDecisionFeatureAttemptV1) -> Result<()> {
        self.original_proposal()?;
        if self.plan!=attempt.plan.digest || self.feature_source!=attempt.features()?.source_digest() {
            return Err("original learned scores differ from the pre-frozen feature producer".into());
        }Ok(())
    }
}

impl ResearchColdReadoutV1 {
    pub(crate) async fn score_research_decision(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1)
        -> Result<ResearchReadoutDecisionScoreAttemptV1> {
        let started=std::time::Instant::now();
        permission.require_inputs(self,owner,memory,attempt,session)?;
        let plan=&attempt.plan;let features=attempt.features()?;
        files::write_new(&plan.journal,"DECISION-SCORING-INTENT.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-decision.scoring-intent.v1","complete_plan_sha256":plan.digest.to_string(),
            "feature_source_sha256":features.source_digest().to_string(),"model_use":permission.description(),
            "status":"PENDING; original invocation only, no automatic rescore"}))?)?;
        let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:plan.task.maximum_source_bytes,
            maximum_elapsed_micros:plan.task.maximum_source_elapsed_micros};
        let mode=NumericalUse::Decision(permission);
        let numerical=self.predict_with_sources(owner,features,budget,&mode,prediction_sources::Sources::Session(session),started).await;
        let proposal=(|| -> Result<ResearchReadoutBehaviorProposalV1> {
            let original=numerical.as_ref().map_err(|e|format!("original numerical consumer refused: {e}"))?;
            original.checked()?;permission.check_current()?;
            ResearchReadoutBehaviorProposalV1::describe(DescriptiveBehaviorContextV1 {request:features.request(),
                feature_source:features.source_digest(),artifact_payload:self.payload_digest(),source_session:permission.source_originals_digest()},&original.scores)
        })();
        let mut report=serde_json::json!({"schema":"hepta.original-research-readout-decision-scores.v1",
            "plan_sha256":plan.digest.to_string(),"feature_source_sha256":features.source_digest().to_string(),
            "model_use":permission.description(),"actual_numerical_return":numerical.as_ref().ok().map(|v|v.report()),
            "numerical_entry_error":numerical.as_ref().err().map(ToString::to_string),
            "proposal_original_bytes":proposal.as_ref().ok().map(|v|v.original_bytes()),
            "proposal_sha256":proposal.as_ref().ok().map(|v|v.digest().to_string()),"proposal_error":proposal.as_ref().err().map(ToString::to_string),
            "actual_elapsed_before_archive_nanos":started.elapsed().as_nanos(),"actual_entropy_draws":0,
            "actual_decisions":0,"actual_programs":0,"qualified_risk":null,"adoption":"NO_ADOPTION"});
        // Neither numerical return nor proposal is discarded if these original
        // create-only writes fail. The enclosing attempt remains inspectable.
        let archive=(|| -> Result<()> {
            if let Ok(original)=&numerical {files::write_new(&plan.journal,"DECISION-SCORING-NUMERICAL.json",&serde_json::to_vec(original.report())?)?;}
            if let Ok(original)=&proposal {files::write_new(&plan.journal,"DECISION-BEHAVIOR-PROPOSAL.json",original.original_bytes())?;}
            files::write_new(&plan.journal,"DECISION-SCORING-RETURN.json",&serde_json::to_vec(&report)?)?;Ok(())
        })();
        report["archive_error"]=serde_json::json!(archive.as_ref().err().map(ToString::to_string));
        report["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        Ok(ResearchReadoutDecisionScoreAttemptV1 {numerical,proposal,archive,report,plan:plan.digest,feature_source:features.source_digest()})
    }
}
