//! Complete actual append attempt, retaining original ledger return separately
//! from every Dataset/Memory/Artifact/current and archival result. No program
//! execution, automatic retry or qualified selection is performed here.
use super::*;
use crate::current_artifact_replay_source::CurrentArtifactReplayOutcomeV1;
use crate::registered_software_outcome::fresh::ReadoutSourceSessionUseV2;

type SourceReturn=Result<ReadoutSourceSessionUseV2<Result<CurrentArtifactReplayOutcomeV1<Result<()>>>>>;

pub(crate) struct ResearchReadoutDecisionAppendAttemptV1 {
    original:Option<OriginalReadoutDecisionAppendV1>,source:SourceReturn,
    model_postcheck:Result<()>,parent_postcheck:Result<()>,archive:Result<()>,completion:Result<()>,report:serde_json::Value,
}
impl ResearchReadoutDecisionAppendAttemptV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    /// Preserve even an unavailable ACK or a refused postcheck for diagnostics.
    /// The original is historical data, never a current or effect permission.
    pub(crate) fn original_return(&self) -> Option<&OriginalReadoutDecisionAppendV1> {self.original.as_ref()}
    fn checked_facts(&self) -> Result<()> {
        let live=self.source.as_ref().map_err(|e|format!("actual live source gate failed: {e}"))?;
        let artifact=live.outcome.as_ref().map_err(|e|format!("actual Artifact entry failed: {e}"))?;
        artifact.outcome.as_ref().map_err(|e|format!("actual Decision admission failed: {e}"))?;
        artifact.source_postcheck.as_ref().map_err(|e|format!("Artifact source postcheck failed: {e}"))?;
        live.provenance_postcheck.as_ref().map_err(|e|format!("Dataset/session postcheck failed: {e}"))?;
        live.memory_postcheck.as_ref().map_err(|e|format!("Memory source postcheck failed: {e}"))?;
        self.model_postcheck.as_ref().map_err(|e|format!("ModelUse postcheck failed: {e}"))?;
        self.parent_postcheck.as_ref().map_err(|e|format!("full ancestor postcheck failed: {e}"))?;
        self.original.as_ref().ok_or("no actual append returned")?.checked_original()
    }
    pub(crate) fn acknowledged_original(&self) -> Result<&OriginalReadoutDecisionAppendV1> {
        self.checked_facts()?;
        self.archive.as_ref().map_err(|e|format!("original append archive failed: {e}"))?;
        self.completion.as_ref().map_err(|e|format!("original append completion archive failed: {e}"))?;
        self.original.as_ref().ok_or_else(||"original append absent".into())
    }
}

fn original_bundle(material:&ResearchReadoutDecisionMaterialV1,returned:&OriginalReadoutDecisionAppendV1) -> Result<Vec<u8>> {
    let original=returned.original();let payload=decision_signing_payload_v2(&original.decision)?;
    let signature=original.evidence.signing_bytes();let receipt=serde_json::to_vec(&returned.report())?;
    let mut bytes=b"hepta.research-readout.original-Decision-append-bundle.v1\0".to_vec();
    let parts=[("complete-semantic-source",material.original_semantic_bytes()),("native-Decision-payload",payload.as_slice()),
        ("original-signed-evidence-bytes",signature.as_slice()),("original-signature",original.evidence.signature.as_slice()),
        ("actual-append-return-and-history",receipt.as_slice())];
    bytes.extend_from_slice(&(parts.len() as u64).to_le_bytes());
    for (name,raw) in parts {for part in [name.as_bytes(),raw] {
        bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
    }}
    if bytes.len()>2*1024*1024 {return Err("complete original Decision bundle exceeds its declared bound".into());}Ok(bytes)
}

impl ResearchColdReadoutV1 {
    pub(crate) async fn append_research_decision_once(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
        selected:&OriginalResearchReadoutSelectionV1,session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1,
        material:&ResearchReadoutDecisionMaterialV1,signature:&CapturedResearchDecisionSignatureV1) -> Result<ResearchReadoutDecisionAppendAttemptV1> {
        let started=std::time::Instant::now();
        let pending=self.prepare_research_decision_append(owner,memory,features,scores,selected,session,permission,material,signature)?;
        let mut original=None;let plan=&features.plan;
        let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:plan.task.maximum_source_bytes,
            maximum_elapsed_micros:plan.task.maximum_source_elapsed_micros};
        let source=&mut self.source;let expected_payload=self.decoded.payload();let expected_manifest=manifest::projection(&self.trained);
        let source_return=session.with_live(budget,|live| -> Result<CurrentArtifactReplayOutcomeV1<Result<()>>> {
            live.with_artifact(source,|entry| -> Result<()> {
                entry.current_observation_for_owner(&owner.owner)?;
                if entry.payload()!=expected_payload || entry.spec().manifest!=expected_manifest {
                    return Err("actual Decision source differs from the complete pinned readout".into());
                }
                // The original capture is outside all fallible enclosing
                // source gates, so no later postcheck can erase that return.
                live.append_research_decision(&pending,&mut original)
            })
        }).await;
        let model_postcheck=permission.check_current();let parent_postcheck=pending.current_parent();
        let live=source_return.as_ref().ok();let artifact=live.and_then(|v|v.outcome.as_ref().ok());
        let mut report=serde_json::json!({"schema":"hepta.research-readout.actual-Decision-append-attempt.v1",
            "plan_sha256":plan.digest.to_string(),"complete_semantic_sha256":material.semantic_digest().to_string(),
            "original_generator_elapsed_nanos":signature.elapsed_nanos,"actual_append":original.as_ref().map(OriginalReadoutDecisionAppendV1::report),
            "live_entry_error":source_return.as_ref().err().map(ToString::to_string),
            "artifact_entry_error":live.and_then(|v|v.outcome.as_ref().err()).map(ToString::to_string),
            "append_admission_error":artifact.and_then(|v|v.outcome.as_ref().err()).map(ToString::to_string),
            "artifact_postcheck_error":artifact.and_then(|v|v.source_postcheck.as_ref().err()).map(ToString::to_string),
            "dataset_session_postcheck_error":live.and_then(|v|v.provenance_postcheck.as_ref().err()).map(ToString::to_string),
            "memory_postcheck_error":live.and_then(|v|v.memory_postcheck.as_ref().err()).map(ToString::to_string),
            "model_postcheck_error":model_postcheck.as_ref().err().map(ToString::to_string),
            "full_parent_postcheck_error":parent_postcheck.as_ref().err().map(ToString::to_string),
            "actual_live_scope_elapsed_nanos":live.map(|v|v.elapsed_nanos),"actual_artifact_checks":artifact.map(|v|&v.cost),
            "actual_elapsed_before_original_archive_nanos":started.elapsed().as_nanos(),
            "actual_programs_in_this_phase":0,"actual_new_draws_in_this_phase":0,"actual_numerical_calls_in_this_phase":0,
            "effect_authority":false,"qualified_risk":null,"automatic_retry":false,"adoption":"NO_ADOPTION"});
        let archive=(|| -> Result<()> {
            if let Some(returned)=&original {
                let bundle=original_bundle(material,returned)?;
                files::write_new(&plan.journal,"DECISION-APPEND-ORIGINAL.bin",&bundle)?;
                report["complete_original_bundle_sha256"]=serde_json::json!(Digest32::of_bytes(&bundle).to_string());
            }
            files::write_new(&plan.journal,"DECISION-APPEND-RETURN.json",&serde_json::to_vec(&report)?)?;Ok(())
        })();
        report["original_archive_error"]=serde_json::json!(archive.as_ref().err().map(ToString::to_string));
        let mut attempt=ResearchReadoutDecisionAppendAttemptV1 {original,source:source_return,model_postcheck,parent_postcheck,archive,
            completion:Err("completion not yet archived".into()),report};
        attempt.report["observed_source_admission_error"]=serde_json::json!(attempt.checked_facts().as_ref().err().map(ToString::to_string));
        attempt.report["elapsed_before_completion_archive_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        attempt.completion=(|| -> Result<()> {files::write_new(&plan.journal,"DECISION-APPEND-COMPLETION.json",&serde_json::to_vec(&attempt.report)?)?;Ok(())})();
        attempt.report["completion_archive_error"]=serde_json::json!(attempt.completion.as_ref().err().map(ToString::to_string));
        attempt.report["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        Ok(attempt)
    }
}
