//! One complete learned program attempt. The prestarted worker is always
//! supervised to its original terminal outside Registry/FinalUse/writer locks.
use super::*;
use crate::research_learning_namespace::{ClaimedResearchReadoutProgramV1,OriginalEffectEnrollmentV1};
use crate::registered_software_process::{HeldRegisteredSoftwareV1,CapturedHeldRegisteredProgramV1};
use crate::registered_software_outcome::fresh::{ReadoutProgramPairReturnV1,ReadoutSourceSessionUseV2};
use crate::current_artifact_replay_source::CurrentArtifactReplayOutcomeV1;
use crate::RegisteredSoftwareActionObservationV1;

type SourceReturn=Result<ReadoutSourceSessionUseV2<Result<CurrentArtifactReplayOutcomeV1<Result<()>>>>>;
pub(crate) struct ResearchReadoutProgramAttemptV1 {
    action:Arc<PreparedResearchReadoutActionV1>,claim:Option<ClaimedResearchReadoutProgramV1>,preparation:Result<()>,
    pair:Option<ReadoutProgramPairReturnV1>,source:Option<SourceReturn>,process:Option<CapturedHeldRegisteredProgramV1>,
    model_postcheck:Result<()>,parent_postcheck:Result<()>,archive:Result<()>,report:serde_json::Value,
}
fn checked_pair(pair:&Option<ReadoutProgramPairReturnV1>) -> Result<()> {
    pair.as_ref().ok_or("joint Registry admission absent")?.as_ref().map_err(|e|format!("joint admission preparation: {e}"))?
        .as_ref().map_err(|e|format!("joint Registry admission: {e}"))?.0.as_ref().map_err(|e|format!("original dispatch callback: {e}").into())
}
impl ResearchReadoutProgramAttemptV1 {
    pub(crate) fn action(&self) -> &PreparedResearchReadoutActionV1 {&self.action}
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    /// Historical execution fact only. A later source withdrawal must not erase
    /// an already executed action or suppress its independently signed Outcome.
    /// This method cannot supply a fresh dispatch or a current model permission.
    pub(crate) fn factual_original(&self) -> Result<&RegisteredSoftwareActionObservationV1> {
        self.preparation.as_ref().map_err(|e|format!("original execution preparation: {e}"))?;
        checked_pair(&self.pair)?;
        self.claim.as_ref().ok_or("original claim missing")?.checked_dispatch()?;
        self.archive.as_ref().map_err(|e|format!("complete program original archive: {e}"))?;
        self.process.as_ref().ok_or("original process terminal missing")?.checked_original()
    }
    pub(crate) fn checked(&self) -> Result<()> {
        self.factual_original()?;
        let source=self.source.as_ref().ok_or("actual source entry absent")?.as_ref().map_err(|e|format!("actual source entry: {e}"))?;
        let artifact=source.outcome.as_ref().map_err(|e|format!("actual Artifact entry: {e}"))?;
        artifact.outcome.as_ref().map_err(|e|format!("original program admission: {e}"))?;
        artifact.source_postcheck.as_ref().map_err(|e|format!("Artifact postcheck: {e}"))?;
        source.provenance_postcheck.as_ref().map_err(|e|format!("Dataset/session postcheck: {e}"))?;
        source.memory_postcheck.as_ref().map_err(|e|format!("Memory postcheck: {e}"))?;
        self.model_postcheck.as_ref().map_err(|e|format!("ModelUse postcheck: {e}"))?;
        self.parent_postcheck.as_ref().map_err(|e|format!("complete ancestor postcheck: {e}"))?;Ok(())
    }
}
impl ResearchColdReadoutV1 {
    pub(crate) async fn execute_research_program_once(&mut self,namespace:&Arc<ResearchLearningNamespaceV1>,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,selected:&OriginalResearchReadoutSelectionV1,
        session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1,material:&ResearchReadoutDecisionMaterialV1,
        signature:&CapturedResearchDecisionSignatureV1,append:&ResearchReadoutDecisionAppendAttemptV1) -> Result<ResearchReadoutProgramAttemptV1> {
        let started=std::time::Instant::now();let plan=&features.plan;
        let pending=self.prepare_research_decision_append(owner,memory,features,scores,selected,session,permission,material,signature)?;
        let action=Arc::new(self.prepare_research_program_action(owner,memory,features,scores,selected,session,permission,material,signature,append)?);
        action.require_namespace(namespace)?;
        let mut claim=None;let mut enrollment=None;let mut held:Option<HeldRegisteredSoftwareV1>=None;let mut process=None;let mut pair=None;
        let preparation=(|| -> Result<()> {
            claim=Some(namespace.create_learned_program_effect(action.clone(),&mut enrollment)?.issue_once().claim_once());
            let actual=claim.as_ref().ok_or("original effect issue absent")?;actual.require_prepared()?;
            // Spawn precedes Memory/source entry. Even post-spawn setup errors
            // return the owned worker so that the same PID is always collected.
            held=Some(action.prepare_held_program(actual.original_grant().ok_or("original grant absent")?)?);
            held.as_ref().ok_or("original prestarted worker absent")?.require_prepared()
        })();
        let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:plan.task.maximum_source_bytes,
            maximum_elapsed_micros:plan.task.maximum_source_elapsed_micros};
        let expected_payload=self.decoded.payload();let expected_manifest=manifest::projection(&self.trained);
        let source=&mut self.source;
        let source_return=if preparation.is_ok() {Some(session.with_live(budget,|live| -> Result<_> {
            live.with_artifact(source,|entry| -> Result<()> {
                entry.current_observation_for_owner(&owner.owner)?;
                if entry.payload()!=expected_payload || entry.spec().manifest!=expected_manifest {
                    return Err("program requires the complete original learned readout".into());
                }
                let admission=live.dispatch_research_program(&pending,claim.as_mut().ok_or("original claim absent")?,
                    held.as_mut().ok_or("original worker absent")?,&mut pair);
                // dispatch_research_program has returned: writer and both
                // Registry fences are released. No new worker is ever spawned.
                if let Some(original)=held.take() {process=Some(original.finish());}
                admission
            })
        }).await)} else {None};
        // An outer source gate can refuse before its callback. It cannot drop
        // an already prestarted child without collecting that same terminal.
        if let Some(original)=held.take() {process=Some(original.finish());}
        let model_postcheck=permission.check_current();let parent_postcheck=pending.current_parent();
        let live=source_return.as_ref().and_then(|v|v.as_ref().ok());let artifact=live.and_then(|v|v.outcome.as_ref().ok());
        let pair_original=pair.as_ref().and_then(|v|v.as_ref().ok()).and_then(|v|v.as_ref().ok());
        let mut report=serde_json::json!({"schema":"hepta.original-learned-research-program-attempt.v1",
            "plan_sha256":plan.digest.to_string(),"request":action.request(),"actual_selected_mu_q32":action.original().decision.selected_propensity.raw(),
            "original_effect_enrollment":enrollment.as_ref().map(OriginalEffectEnrollmentV1::report),
            "original_effect":claim.as_ref().map(ClaimedResearchReadoutProgramV1::report),"preparation_error":preparation.as_ref().err().map(ToString::to_string),
            "original_pair_witnesses":pair_original.map(|v|&v.1),"pair_admission_error":checked_pair(&pair).as_ref().err().map(ToString::to_string),
            "original_process":process.as_ref().map(CapturedHeldRegisteredProgramV1::report),
            "source_entry_error":source_return.as_ref().and_then(|v|v.as_ref().err()).map(ToString::to_string),
            "artifact_entry_error":live.and_then(|v|v.outcome.as_ref().err()).map(ToString::to_string),
            "program_entry_error":artifact.and_then(|v|v.outcome.as_ref().err()).map(ToString::to_string),
            "artifact_postcheck_error":artifact.and_then(|v|v.source_postcheck.as_ref().err()).map(ToString::to_string),
            "dataset_session_postcheck_error":live.and_then(|v|v.provenance_postcheck.as_ref().err()).map(ToString::to_string),
            "memory_postcheck_error":live.and_then(|v|v.memory_postcheck.as_ref().err()).map(ToString::to_string),
            "model_postcheck_error":model_postcheck.as_ref().err().map(ToString::to_string),"ancestor_postcheck_error":parent_postcheck.as_ref().err().map(ToString::to_string),
            "actual_source_scope_elapsed_nanos":live.map(|v|v.elapsed_nanos),"artifact_checks":artifact.map(|v|&v.cost),
            "elapsed_before_original_archive_nanos":started.elapsed().as_nanos(),"automatic_retry":false,"qualified_risk":null,"adoption":"NO_ADOPTION"});
        let archive=(|| -> Result<()> {
            if let Some(original)=&process {
                files::write_new(&plan.journal,"PROGRAM-CAPTURED-ORIGINAL.json",&original.original_bytes()?)?;
            }
            files::write_new(&plan.journal,"PROGRAM-ACTUAL-RETURN.json",&serde_json::to_vec(&report)?)?;Ok(())
        })();
        report["original_archive_error"]=serde_json::json!(archive.as_ref().err().map(ToString::to_string));
        report["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        Ok(ResearchReadoutProgramAttemptV1 {action,claim,preparation,pair,source:source_return,process,model_postcheck,parent_postcheck,archive,report})
    }
}
