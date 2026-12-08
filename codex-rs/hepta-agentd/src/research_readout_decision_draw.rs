//! One journaled OS word under the actual research ModelUse and live sources.
//! This prepares an exact unqualified behavior choice, never an effect grant.
//! After the first entropy read every returned byte and error is retained.
use super::*;
use super::decision_plan::ResearchReadoutDecisionFeatureAttemptV1;
use super::decision_scoring::ResearchReadoutDecisionScoreAttemptV1;
use super::decision_use::DecisionReadoutModelUseV1;
use crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2;
use std::io::Read;
use std::os::unix::fs::{FileTypeExt,MetadataExt,OpenOptionsExt};

struct EntropyReturn {
    bytes:[u8;4],length:usize,read_calls:u32,error:Option<String>,elapsed_nanos:u128,
}
impl EntropyReturn {
    fn complete(&self) -> Result<[u8;4]> {
        if self.length!=4 || self.error.is_some() {return Err("original OS word incomplete; no additional read or redraw is permitted".into());}
        Ok(self.bytes)
    }
    fn report(&self) -> serde_json::Value {serde_json::json!({
        "actual_returned_bytes":&self.bytes[..self.length],"actual_returned_bytes_count":self.length,
        "actual_read_calls":self.read_calls,"original_read_error":self.error,"read_elapsed_nanos":self.elapsed_nanos,
        "complete_words":u32::from(self.length==4 && self.error.is_none()),"automatic_retry":false
    })}
}
fn capture_entropy(reader:&mut impl Read) -> EntropyReturn {
    let started=std::time::Instant::now();
    let mut value=EntropyReturn {bytes:[0;4],length:0,read_calls:0,error:None,elapsed_nanos:0};
    // Interrupted syscalls are part of this same bounded four-byte operation;
    // no subsequent invocation may finish an incomplete original operation.
    while value.length<4 && value.read_calls<8 {
        value.read_calls+=1;
        match reader.read(&mut value.bytes[value.length..]) {
            Ok(0)=> {value.error=Some("OS entropy returned EOF".into());break;}
            Ok(n)=>value.length+=n,
            Err(error) if error.kind()==std::io::ErrorKind::Interrupted=>{}
            Err(error)=> {value.error=Some(error.to_string());break;}
        }
    }
    if value.length!=4 && value.error.is_none() {value.error=Some("bounded original entropy operation incomplete".into());}
    value.elapsed_nanos=started.elapsed().as_nanos();value
}

pub(crate) struct OriginalResearchReadoutSelectionV1 {
    original:Vec<u8>,plan:Digest32,feature_source:Digest32,proposal:Digest32,
    selected:&'static str,propensity:codex_hepta_types::ProbabilityQ32,
}
impl OriginalResearchReadoutSelectionV1 {
    /// Original unqualified selection data, not a current or effect token.
    pub(crate) fn original_bytes(&self) -> &[u8] {&self.original}
    pub(crate) fn digest(&self) -> Digest32 {Digest32::of_bytes(&self.original)}
    pub(super) fn selected_candidate(&self) -> &'static str {self.selected}
    pub(super) fn selected_propensity(&self) -> codex_hepta_types::ProbabilityQ32 {self.propensity}
    pub(super) fn require_original(&self,features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1) -> Result<()> {
        scores.require_original_attempt(features)?;
        if self.plan!=features.plan.digest || self.feature_source!=features.features()?.source_digest()
            || self.proposal!=scores.original_proposal()?.digest() {return Err("original entropy choice belongs to another actual score/source".into());}
        if files::read(&features.plan.journal,"BEHAVIOR-SELECTION.json",1024*1024)?!=self.original {
            return Err("original behavior selection bytes changed".into());
        }Ok(())
    }
}
pub(crate) struct ResearchReadoutDrawAttemptV1 {
    report:serde_json::Value,admission:Result<OriginalResearchReadoutSelectionV1>,
}
impl ResearchReadoutDrawAttemptV1 {
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    pub(crate) fn original_selection(&self) -> Result<&OriginalResearchReadoutSelectionV1> {
        self.admission.as_ref().map_err(|e|format!("original draw retained; selection admission refused: {e}").into())
    }
}

impl ResearchColdReadoutV1 {
    pub(crate) async fn draw_research_decision_once(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        features:&ResearchReadoutDecisionFeatureAttemptV1,scores:&ResearchReadoutDecisionScoreAttemptV1,
        session:&IssuedReadoutSourceSessionV2<'_, '_>,permission:&DecisionReadoutModelUseV1) -> Result<ResearchReadoutDrawAttemptV1> {
        let started=std::time::Instant::now();
        permission.require_inputs(self,owner,memory,features,session)?;scores.require_original_attempt(features)?;
        let proposal=scores.original_proposal()?;let plan=&features.plan;
        let parent=self.bind_original_source_parent(owner)?;
        let mut random=std::fs::OpenOptions::new().read(true)
            .custom_flags((rustix::fs::OFlags::NOFOLLOW|rustix::fs::OFlags::CLOEXEC).bits() as i32).open("/dev/urandom")?;
        let metadata=random.metadata()?;
        if !metadata.file_type().is_char_device() {return Err("actual OS entropy character device required".into());}
        let intent=serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.original-OS-draw-intent.v1","complete_plan_sha256":plan.digest.to_string(),
            "feature_source_sha256":features.features()?.source_digest().to_string(),"proposal_sha256":proposal.digest().to_string(),
            "complete_model_use":permission.description(),"requested_bytes":4,"maximum_read_calls":8,
            "OS_device":{"path":"/dev/urandom","dev":metadata.dev(),"ino":metadata.ino(),"rdev":metadata.rdev()},
            "rule_sha256":Digest32::of_bytes(&behavior::rule_bytes()?).to_string(),"complete_behavior_q32_masses":proposal.behavior_masses(),
            "same_features_authored_behavior_q32_masses":proposal.authored_behavior_masses(),
            "source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_draw.rs")).to_string(),
            "status":"PENDING; interrupted or missing original remains UNKNOWN, never redraw","effect_authority":false
        }))?;
        // This exclusive durable intent is the sole operation identity. There
        // is no path that treats an incomplete existing intent as a fresh run.
        files::write_new(&plan.journal,"BEHAVIOR-DRAW-INTENT.json",&intent)?;
        let sources=prediction_sources::Sources::Session(session);
        let budget=SharedReplayConsumerBudgetV1 {maximum_content_bytes:plan.task.maximum_source_bytes,
            maximum_elapsed_micros:plan.task.maximum_source_elapsed_micros};
        let mode=NumericalUse::Decision(permission);
        let mut original=None;let mut raw_archive:Result<()>=Ok(());let mut entry_time=None;
        let source=&mut self.source;
        let scope=sources.with_live(budget,|live| -> Result<_> {
            let returned=live.with_artifact(source,|entry| -> Result<()> {
                parent.current_description_for_owner(owner)?;
                entry.current_observation_for_owner(&owner.owner)?;
                if entry.payload()!=parent.original_artifact_bytes() || entry.spec().manifest!=manifest::projection(&self.trained) {
                    return Err("draw source differs from the actual complete current readout".into());
                }
                live.with_numerical_source(|source_entry|mode.compute_with_source(source_entry,|| {
                    owner.namespace.roots.current()?;owner.roots.current()
                },|fresh| -> Result<()> {
                    parent.recheck_observed_time_for_owner(owner,fresh)?;
                    entry_time=Some(fresh);
                    original=Some(capture_entropy(&mut random));
                    // Capture happens before this first fallible post-read I/O.
                    raw_archive=(|| -> Result<()> {
                        let value=original.as_ref().ok_or("original entropy return absent")?;
                        files::write_new(&plan.journal,"BEHAVIOR-DRAW-RAW.bin",&value.bytes[..value.length])?;
                        files::write_new(&plan.journal,"BEHAVIOR-DRAW-RAW-RETURN.json",&serde_json::to_vec(&value.report())?)?;Ok(())
                    })();Ok(())
                }))??;
                Ok(())
            })?;
            Ok((returned.outcome,returned.source_postcheck,returned.cost))
        }).await;
        // Pure interpretation remains evidence even when a subsequent current
        // or archive gate refuses admission. It never causes another draw.
        let comparison=original.as_ref().map(|value| -> Result<Vec<u8>> {
            proposal.interpret_supplied_bytes(value.complete()?)?.original_bytes()
        });
        let mut report=serde_json::json!({"schema":"hepta.research-readout.original-OS-draw-return.v1",
            "plan_sha256":plan.digest.to_string(),"proposal_sha256":proposal.digest().to_string(),
            "original_intent_sha256":Digest32::of_bytes(&intent).to_string(),"actual_entry_original_unix_ms":entry_time,
            "original_entropy_return":original.as_ref().map(EntropyReturn::report),
            "same_word_comparison_original_bytes":comparison.as_ref().and_then(|value|value.as_ref().ok()),
            "same_word_comparison_error":comparison.as_ref().and_then(|value|value.as_ref().err()).map(ToString::to_string),
            "raw_archive_error":raw_archive.as_ref().err().map(ToString::to_string),
            "live_entry_error":scope.as_ref().err().map(ToString::to_string),"source_use":sources.description(),
            "actual_programs":0,"actual_decisions":0,"automatic_retry":false,"qualified_risk":null,"adoption":"NO_ADOPTION"});
        let admission=(|| -> Result<_> {
            let scope=scope?;
            report["live_scope_elapsed_nanos"]=serde_json::json!(scope.elapsed_nanos);
            report["dataset_postcheck_error"]=serde_json::json!(scope.dataset_postcheck.as_ref().err().map(ToString::to_string));
            report["memory_postcheck_error"]=serde_json::json!(scope.source_postcheck.as_ref().err().map(ToString::to_string));
            let (outcome,postcheck,cost)=scope.outcome?;
            report["artifact_postcheck_error"]=serde_json::json!(postcheck.as_ref().err().map(ToString::to_string));
            report["artifact_checks"]=serde_json::to_value(cost)?;
            outcome?;postcheck?;scope.dataset_postcheck?;scope.source_postcheck?;raw_archive?;
            permission.check_current()?;
            let value=original.as_ref().ok_or("source gate refused before any OS draw")?;
            let sample=proposal.interpret_supplied_bytes(value.complete()?)?;
            let raw=serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-readout.original-unqualified-behavior-choice.v1",
                "complete_plan_sha256":plan.digest.to_string(),"feature_source_sha256":features.features()?.source_digest().to_string(),
                "complete_proposal_utf8":std::str::from_utf8(proposal.original_bytes())?,"proposal_sha256":proposal.digest().to_string(),
                "original_draw_intent_utf8":std::str::from_utf8(&intent)?,"original_draw_return":report,
                "sample_interpretation_utf8":std::str::from_utf8(&sample.original_bytes()?)?,
                "actual_OS_returned_word":value.bytes,"actual_entropy_words":1,
                "effect_authority":false,"selection_qualified":false,"adoption":"NO_ADOPTION"
            }))?;
            files::write_new(&plan.journal,"BEHAVIOR-SELECTION.json",&raw)?;
            Ok(OriginalResearchReadoutSelectionV1 {original:raw,plan:plan.digest,feature_source:features.features()?.source_digest(),
                proposal:proposal.digest(),selected:sample.candidate_id(),propensity:sample.propensity()})
        })();
        report["selection_admission_error"]=serde_json::json!(admission.as_ref().err().map(ToString::to_string));
        report["elapsed_before_completion_archive_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        let completion=(|| -> Result<()> {files::write_new(&plan.journal,"BEHAVIOR-DRAW-COMPLETION.json",&serde_json::to_vec(&report)?)?;Ok(())})();
        report["completion_archive_error"]=serde_json::json!(completion.as_ref().err().map(ToString::to_string));
        report["actual_total_elapsed_nanos"]=serde_json::json!(started.elapsed().as_nanos());
        let admission=admission.and_then(|selection| {completion?;Ok(selection)});
        Ok(ResearchReadoutDrawAttemptV1 {report,admission})
    }
}

#[cfg(test)]
#[path="research_readout_decision_draw_tests.rs"]
mod tests;
