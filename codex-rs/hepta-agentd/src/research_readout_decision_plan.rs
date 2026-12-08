//! Freeze the distinct research behavior before this object's one feature
//! process. No fixed-left plan or qualified selected-policy token is reused.
//! Real feature returns survive archival/current failures; effects are absent.
use super::*;
use crate::{FrozenSoftwareFeatureProcessV1,RegisteredSoftwareProcessConfigV1,SoftwareInferenceRequestV1};
use crate::cell_semantic_process::read_pinned;
use std::collections::BTreeMap;
use std::time::Duration;

pub(crate) struct ResearchReadoutDecisionTaskV1 {
    pub(crate) actor:RegisteredSoftwareProcessConfigV1,
    pub(crate) run_id:String,pub(crate) episode_id:String,pub(crate) workload:Digest32,
    pub(crate) source_session_id:StableId,pub(crate) model_use_lease_id:String,
    pub(crate) maximum_source_bytes:u64,pub(crate) maximum_source_elapsed_micros:u64,
    pub(crate) model_use_lifetime_ms:u64,
}

/// Private construction retains an actual enrolled owner observation and the
/// create-only protocol FD. This value grants no ModelUse, signing or effect.
pub(crate) struct FrozenResearchReadoutDecisionPlanV1 {
    pub(super) task:ResearchReadoutDecisionTaskV1,pub(super) request:SoftwareInferenceRequestV1,
    pub(super) namespace:ResearchLearningNamespacePinV1,pub(super) consumer:FederationConsumerAccess,
    pub(super) artifact:Digest32,pub(super) readout:Digest32,pub(super) dataset:Digest32,pub(super) manifest:Digest32,
    pub(super) basis:crate::FrozenSoftwareFeatureBasisV1,pub(super) implementation:Vec<u8>,
    pub(super) original:Vec<u8>,pub(super) digest:Digest32,pub(super) journal:File,
    roots:Arc<roots::Roots>,
    learning:Arc<crate::IntuitionPolicyLearningSink>,clock:Arc<codex_hepta_contracts::HostAnchoredAuthorityClockV1>,objective:Digest32,
}

pub(crate) struct ResearchReadoutDecisionFeatureAttemptV1 {
    pub(super) plan:FrozenResearchReadoutDecisionPlanV1,
    pub(super) returned:Result<FrozenSoftwareFeaturesV1>,
    pub(super) archive:Result<()>,pub(super) current:Result<()>,
    pre_feature:crate::file_learning_custody::OriginalReadoutPreFeatureEntryV1,
}

impl ResearchColdReadoutV1 {
    pub(crate) fn freeze_research_decision_plan(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,
        memory:&ResearchReadoutMemoryV1,process:&FrozenSoftwareFeatureProcessV1,task:ResearchReadoutDecisionTaskV1)
        -> Result<FrozenResearchReadoutDecisionPlanV1> {
        owner.current()?;
        if memory.namespace_pin()!=&owner.namespace.pin || memory.parameter_scope()!=format!("authored-goal-error:{}",self.decoded.root().digest())
            || process.basis()!=self.decoded.root().basis() || self.identity_sha256!=owner.expected.identity_sha256
            || !crate::cell_semantic_wire::identifier(&task.run_id) || !crate::cell_semantic_wire::identifier(&task.episode_id)
            || !crate::cell_semantic_wire::identifier(&task.model_use_lease_id) || task.workload.is_zero()
            || !(1_000..=60_000).contains(&task.model_use_lifetime_ms) || !(1..=30_000_000).contains(&task.maximum_source_elapsed_micros)
            || !(1..=16*1024*1024).contains(&task.maximum_source_bytes)
            || memory.admin.read_lease(&task.model_use_lease_id)?.is_some() {
            return Err("same actual readout realm, unused ModelUse identity and bounded new research task required".into());
        }
        let request=load_public_task(&task,process.implementation_pins())?;
        let implementation=crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(
            process.implementation_pins().iter().map(|(p,d)|(p.to_string_lossy().into_owned(),d.to_string())).collect::<BTreeMap<_,_>>())?)?;
        let parent=self.bind_original_source_parent(owner)?.current_description()?;
        let full_ancestry=encode_readout_manifest_chain_v1(&[self.root.clone(),self.trained.clone()])?;
        let original=serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.frozen-readout.research-decision-plan.v1","namespace":owner.namespace.pin,
            "subject":memory.memory.owner_agent_id().as_str(),"consumer":memory.consumer.agent_id().as_str(),
            "workspace":memory.consumer.workspace_sha256().as_str(),"run_id":task.run_id,"episode_id":task.episode_id,
            "objective_sha256":owner.namespace.identity.objective_sha256,"workload_sha256":task.workload.to_string(),
            "public_request":request,"artifact_parent":parent,"complete_full_ancestry_utf8":std::str::from_utf8(&full_ancestry)?,
            "artifact_payload_sha256":self.payload_digest().to_string(),"readout_sha256":self.readout_digest().to_string(),
            "native_dataset_sha256":self.native_dataset_digest()?.to_string(),"basis_sha256":process.basis().digest().to_string(),
            "implementation_utf8":std::str::from_utf8(&implementation)?,"behavior_rule_utf8":std::str::from_utf8(&behavior::rule_bytes()?)?,
            "source_session_id":task.source_session_id.as_str(),"model_use_lease_id":task.model_use_lease_id,
            "maximum_source_bytes":task.maximum_source_bytes,"maximum_source_elapsed_micros":task.maximum_source_elapsed_micros,
            "model_use_lifetime_ms":task.model_use_lifetime_ms,"maximum_actor_elapsed_nanos":task.actor.maximum_elapsed.as_nanos(),
            "feature_calls":1,"encoder_forwards":2,"readout_dots":2,"program_attempts":1,
            "plan_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_plan.rs")).to_string(),
            "pre_feature_generator_source_sha256":Digest32::of_bytes(include_bytes!("file_readout_pre_feature_generator.rs")).to_string(),
            "draw_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_draw.rs")).to_string(),
            "action_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_action.rs")).to_string(),
            "effect_issuer_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_effect.rs")).to_string(),
            "effect_claim_dispatch_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_program_claim.rs")).to_string(),
            "live_program_source_sha256":Digest32::of_bytes(include_bytes!("fresh_goal_error_program_dispatch.rs")).to_string(),
            "program_executor_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_program_execute.rs")).to_string(),
            "ordinary_program_entry_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_program_entry.rs")).to_string(),
            "learned_outcome_join_source_sha256":Digest32::of_bytes(include_bytes!("registered_learned_reception.rs")).to_string(),
            "memory_model_pair_source_sha256":Digest32::of_bytes(include_bytes!("cognitive_readout_model_dispatch.rs")).to_string(),
            "held_actor_source_sha256":Digest32::of_bytes(include_bytes!("registered_software_held.rs")).to_string(),
            "held_terminal_source_sha256":Digest32::of_bytes(include_bytes!("registered_software_held_finish.rs")).to_string(),
            "effect_basis_source_sha256":Digest32::of_bytes(include_bytes!("registered_execution_basis.rs")).to_string(),
            "frozen_at_original_unix_ms":owner.namespace.clock.now_unix_ms()?,"qualified_risk":null,"adoption":"NO_ADOPTION"
        }))?;
        if original.len()>1024*1024 {return Err("bounded complete research plan required".into());}
        let journal=files::create_directory(&owner.namespace._custody,&format!("learned-decision-{}",Digest32::of_bytes(task.run_id.as_bytes())))?;
        files::write_new(&journal,"PROTOCOL.json",&original)?;
        owner.current()?;
        Ok(FrozenResearchReadoutDecisionPlanV1 {task,request,namespace:owner.namespace.pin.clone(),consumer:memory.consumer.clone(),
            artifact:self.payload_digest(),readout:self.readout_digest(),dataset:self.native_dataset_digest()?,manifest:self.manifest_digest(),
            basis:process.basis().clone(),implementation,digest:Digest32::of_bytes(&original),original,journal,roots:owner.namespace.roots.clone(),
            learning:owner.namespace.learning.clone(),clock:owner.namespace.clock.clone(),objective:owner.namespace.identity.objective_sha256.parse()?})
    }
}

fn load_public_task(task:&ResearchReadoutDecisionTaskV1,sources:&BTreeMap<PathBuf,Digest32>) -> Result<SoftwareInferenceRequestV1> {
    let config=&task.actor;
    if [&config.python,&config.project_root,&config.workload,&config.attempts_root].iter().any(|p|!p.is_absolute())
        || !std::fs::symlink_metadata(&config.attempts_root)?.is_dir() || !(10..=64).contains(&sources.len())
        || !(Duration::from_secs(1)..=Duration::from_secs(30)).contains(&config.maximum_elapsed) {
        return Err("bounded registered actor and explicit complete feature sources required".into());
    }
    for (name,digest) in sources {
        if name.to_str().is_none() || name.is_absolute() || name.components().any(|v|!matches!(v,std::path::Component::Normal(_))) {
            return Err("research source path escapes its pinned package".into());
        }
        read_pinned(&config.project_root.join(name),*digest,512*1024)?;
    }
    let workload:serde_json::Value=serde_json::from_slice(&read_pinned(&config.workload,task.workload,1024*1024)?)?;
    if workload["schema"]!="hepta.registered-software-workload.v1" {return Err("actual registered software workload required".into());}
    for name in ["software_action.py","software_tasks.py"] {
        let pin=sources.get(&PathBuf::from("experiments/verification_cell_verify1").join(name)).ok_or("original actor source absent")?;
        if workload["source_sha256"][name]!=pin.to_string() {return Err("actor differs from original registered workload".into());}
    }
    let episodes=workload["episodes"].as_array().ok_or("registered episodes absent")?;
    if !(1..=64).contains(&episodes.len()) {return Err("bounded registered task count required".into());}
    let mut matching=episodes.iter().filter(|episode|episode["episode_id"]==task.episode_id);
    let episode=matching.next().ok_or("actual frozen research episode absent")?;
    if matching.next().is_some() {return Err("ambiguous actual research episode".into());}
    // Only this public field leaves the workload reader. Hidden tests, labels
    // and expected outputs never enter the feature process or learned rule.
    let mut request:SoftwareInferenceRequestV1=serde_json::from_value(episode["public_request"].clone())?;
    request.request_id=task.run_id.clone();request.canonical_bytes()?;
    if request.candidates.iter().map(|c|c.candidate_id.as_str()).collect::<Vec<_>>()!=behavior::ACTIONS[..2] {
        return Err("complete ordered public program pair required".into());
    }Ok(request)
}

impl FrozenResearchReadoutDecisionPlanV1 {
    pub(crate) fn original_bytes(&self) -> &[u8] {&self.original}
    pub(crate) fn digest(&self) -> Digest32 {self.digest}
    pub(crate) fn require_signer_owner(&self,learning:&Arc<crate::IntuitionPolicyLearningSink>,
        clock:&Arc<codex_hepta_contracts::HostAnchoredAuthorityClockV1>) -> Result<()> {
        self.check_original()?;
        if !Arc::ptr_eq(learning,&self.learning) || !Arc::ptr_eq(clock,&self.clock) {
            return Err("frozen research plan requires its actual original learning owner and protected clock".into());
        }Ok(())
    }
    pub(crate) fn require_signer_writer(&self,writer:&codex_hepta_learning_ledger::LedgerWriter) -> Result<()> {
        if writer.verifier().objective_digest()!=self.objective {
            return Err("actual Generator objective differs from the frozen plan".into());
        }Ok(())
    }
    pub(crate) fn record_signature_return(&self,record:&[u8],current:&Result<()>) -> Result<()> {
        files::write_new(&self.journal,"PRE-FEATURE-GENERATOR.json",record)?;
        files::write_new(&self.journal,"PRE-FEATURE-GENERATOR-RETURN.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-readout.pre-feature-signature-return.v1","plan_sha256":self.digest.to_string(),
            "original_signature_sha256":Digest32::of_bytes(record).to_string(),"current_error":current.as_ref().err().map(ToString::to_string),
            "actual_feature_calls":0,"decision_authority":false,"automatic_resign":false
        }))?)?;Ok(())
    }
    pub(super) fn check_original(&self) -> Result<()> {
        self.roots.current()?;
        if files::read(&self.journal,"PROTOCOL.json",1024*1024)?!=self.original {return Err("original frozen behavior protocol changed".into());}
        self.roots.current()
    }
    /// Consuming this non-Clone value and create-only FEATURE-INTENT prevents
    /// a second dispatch through this plan. Failure recovery is not a redraw.
    pub(crate) fn execute_features_once(self,authorization:crate::file_learning_custody::SignedReadoutPreFeaturePlanV1,
        process:&FrozenSoftwareFeatureProcessV1,attempt:&Path)
        -> Result<ResearchReadoutDecisionFeatureAttemptV1> {
        self.check_original()?;
        let implementation=crate::cell_semantic_wire::public_canonical_bytes(&serde_json::to_value(
            process.implementation_pins().iter().map(|(p,d)|(p.to_string_lossy().into_owned(),d.to_string())).collect::<BTreeMap<_,_>>())?)?;
        if process.basis()!=&self.basis || implementation!=self.implementation || !attempt.is_absolute() {
            return Err("feature producer differs from the actual pre-frozen research plan".into());
        }
        files::write_new(&self.journal,"FEATURE-INTENT.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-decision.feature-intent.v1","plan_sha256":self.digest.to_string(),"attempt":attempt,
            "original_generator_signature_sha256":Digest32::of_bytes(authorization.original_bytes()).to_string(),
            "request_sha256":Digest32::of_bytes(&self.request.canonical_bytes()?).to_string(),"status":"PENDING; no automatic redispatch"}))?)?;
        let started=std::time::Instant::now();
        let pre_feature=authorization.admit_feature(&self)?;
        let returned=process.execute_once(self.request.clone(),attempt);
        // Preserve the real result before every fallible post-dispatch action.
        let archive=(|| -> Result<()> {
            files::write_new(&self.journal,"PRE-FEATURE-ENTRY.json",pre_feature.original_bytes())?;
            if let Ok(original)=&returned {files::write_new(&self.journal,"FEATURE-SOURCE.bin",original.source_bytes())?;}
            files::write_new(&self.journal,"FEATURE-RETURN.json",&serde_json::to_vec(&serde_json::json!({
                "schema":"hepta.research-decision.original-feature-return.v1","plan_sha256":self.digest.to_string(),
                "source_sha256":returned.as_ref().ok().map(|f|f.source_digest().to_string()),
                "original_pre_feature_entry_sha256":pre_feature.digest().to_string(),
                "error":returned.as_ref().err().map(ToString::to_string),"elapsed_before_return_archive_nanos":started.elapsed().as_nanos(),
                "source_process_originals":attempt,"automatic_retry":false,"adoption":"NO_ADOPTION"}))?)?;Ok(())
        })();
        let current=self.check_original();
        Ok(ResearchReadoutDecisionFeatureAttemptV1 {plan:self,returned,archive,current,pre_feature})
    }
}
impl ResearchReadoutDecisionFeatureAttemptV1 {
    pub(super) fn pre_feature_entry_digest(&self) -> Digest32 {self.pre_feature.digest()}
    pub(super) fn pre_feature_entry_bytes(&self) -> &[u8] {self.pre_feature.original_bytes()}
    pub(crate) fn features(&self) -> Result<&FrozenSoftwareFeaturesV1> {
        self.archive.as_ref().map_err(|e|format!("original feature archive failed: {e}"))?;
        self.current.as_ref().map_err(|e|format!("original feature postcheck failed: {e}"))?;
        self.plan.check_original()?;
        if files::read(&self.plan.journal,"PRE-FEATURE-ENTRY.json",32*1024)?!=self.pre_feature.original_bytes() {
            return Err("original pre-feature Generator entry changed".into());
        }
        let features=self.returned.as_ref().map_err(|e|format!("actual feature request failed or is unknown: {e}"))?;
        if features.request()!=&self.plan.request || features.basis()!=&self.plan.basis || features.implementation_manifest()!=self.plan.implementation.as_slice() {
            return Err("actual feature return differs from this pre-frozen protocol".into());
        }Ok(features)
    }
}

#[cfg(test)]
#[path="research_readout_decision_plan_tests.rs"]
mod tests;
