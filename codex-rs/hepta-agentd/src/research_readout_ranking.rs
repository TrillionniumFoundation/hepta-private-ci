//! New single-head software scorer. Ranking is an uncalibrated proposal, not
//! Selector qualification, canonical policy admission, or an action permit.
//! The real Registry admits each numerical call under an exact per-task scope;
//! the caller still uses the existing live Dataset/Memory/Artifact composition.
use super::*;
use codex_hepta_contracts::authority_lease::{AuthorityLeaseBinding,AuthorityLeaseVerifier};
use serde::Serialize;

const CONTRACT:&str="hepta.fresh-software.single-qwen1024-readout.rank-two-programs-with-abstain.v1";

pub(crate) struct ResearchReadoutNumericalLeaseV1 {
    verifier:AuthorityLeaseVerifier,lease_id:String,revision:u64,
    namespace_pin:ResearchLearningNamespacePinV1,consumer:FederationConsumerAccess,
}
impl ResearchReadoutNumericalLeaseV1 {
    /// Retain only the Registry belonging to this opaque, opened Memory realm.
    /// This descriptor still requires actual lease/current-source admission.
    pub(crate) fn from_memory(memory:&ResearchReadoutMemoryV1,lease_id:String,revision:u64) -> Self {
        Self {verifier:memory.admin.verifier(),lease_id,revision,
            namespace_pin:memory.namespace_pin().clone(),consumer:memory.consumer.clone()}
    }
}

#[derive(Serialize)]
pub(super) struct Score {
    pub(super) candidate_id:String,pub(super) evidence_sha256:String,
    pub(super) feature_operation:String,pub(super) feature_f32le_sha256:String,
    pub(super) authored_baseline:f64,pub(super) new_uncalibrated_goal_error:f64,
    pub(super) qualified_upper_risk:Option<f64>,
}

/// Closed internal modes. An arbitrary predicate cannot grant numerical use.
pub(super) enum NumericalUse<'a> {
    Shadow,
    Ranking {verifier:&'a AuthorityLeaseVerifier,lease_id:&'a str,revision:u64,binding:AuthorityLeaseBinding,lease_digest:Digest32},
    Decision(&'a super::decision_use::DecisionReadoutModelUseV1),
}
impl NumericalUse<'_> {
    /// Registry verification may wait. Its consumer runs after the Registry
    /// lock has been released, so the final original-source time/authority
    /// check safely reenters that same Registry at the innermost boundary.
    pub(super) fn compute_with_source<T>(&self,source:&crate::registered_software_outcome::fresh::ReadoutNumericalSourceEntryV1<'_>,
        before_time:impl FnOnce()->Result<()>,compute:impl FnOnce(u64)->Result<T>) -> Result<T> {
        self.compute(|| {before_time()?;source.with_current(|now| {
            if let Self::Decision(permission)=self {permission.require_time(now)?;}
            compute(now)
        })?})
    }
    pub(super) fn check_current(&self) -> Result<()> {
        match self {
            Self::Shadow=>Ok(()),
            Self::Ranking {verifier,lease_id,revision,binding,..}=> {verifier.verify_use(lease_id,*revision,binding)?;Ok(())},
            Self::Decision(permission)=>permission.check_current(),
        }
    }
    pub(super) fn compute<T>(&self,compute:impl FnOnce()->Result<T>) -> Result<T> {
        match self {
            Self::Shadow=>compute(),
            Self::Ranking {verifier,lease_id,revision,binding,..}=> {
                let token=verifier.verify_use(lease_id,*revision,binding)?;
                verifier.with_verified_use(token,binding,compute)?
            }
            Self::Decision(permission)=>permission.compute(compute),
        }
    }
    pub(super) fn description(&self) -> serde_json::Value {
        match self {
            Self::Shadow=>serde_json::json!({"mode":"historical-shadow-only","selection":false}),
            Self::Ranking {binding,lease_digest,..}=>serde_json::json!({"mode":"research-ranking-numerical-use-only",
                "binding":binding,"lease_sha256":lease_digest.to_string(),"selection":false}),
            Self::Decision(permission)=>permission.description(),
        }
    }
}

fn contract_digest() -> Digest32 {
    let mut bytes=CONTRACT.as_bytes().to_vec();
    for source in [include_bytes!("research_readout_ranking.rs").as_slice(),include_bytes!("research_readout_cold.rs").as_slice(),
        include_bytes!("research_readout_prediction_sources.rs").as_slice(),
        include_bytes!("fresh_goal_error_numerical_source.rs").as_slice(),
        include_bytes!("fresh_goal_error_model.rs").as_slice(),include_bytes!("fresh_goal_error_numeric_wire.rs").as_slice()] {
        bytes.extend_from_slice(&(source.len() as u64).to_le_bytes());bytes.extend_from_slice(source);
    }Digest32::of_bytes(&bytes)
}

impl ResearchColdReadoutV1 {
    /// Descriptive exact binding for the administrator's real Registry issue.
    /// Returning these bytes grants no use and does not extend any expiry.
    pub(crate) fn ranking_use_binding(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,
        features:&FrozenSoftwareFeaturesV1) -> Result<AuthorityLeaseBinding> {
        owner.current()?;
        if self.identity_sha256!=owner.expected.identity_sha256 || features.basis()!=self.decoded.root().basis() {
            return Err("ranking binding requires this enrolled Artifact owner and frozen basis".into());
        }
        let scope=serde_json::to_vec(&(CONTRACT,contract_digest().to_string(),&owner.namespace.pin,
            &self.identity_sha256,self.root.manifest_digest.to_string(),self.trained.manifest_digest.to_string(),
            self.decoded.readout_digest().to_string(),self.decoded.dataset_digest()?.to_string(),
            features.basis().digest().to_string(),features.source_digest().to_string(),&features.request().request_id))?;
        Ok(AuthorityLeaseBinding {principal_id:owner.namespace.pin.namespace.clone(),
            operation_class:"cell.fresh-readout.single-head.ranking-numerical-use.v1".into(),
            destination_id:"hepta.agentd.fresh-software-readout-research-ranking-proposal.v1".into(),
            scope_sha256:Digest32::of_bytes(&scope).into_array(),payload_sha256:self.decoded.digest().into_array()})
    }

    pub(crate) async fn rank_current(&mut self,owner:&ResearchReadoutArtifactOwnerV1<'_>,outcomes:&Arc<RegisteredSoftwareOutcomeOwnerV1>,
        consumer:&FederationConsumerAccess,features:&FrozenSoftwareFeaturesV1,budget:SharedReplayConsumerBudgetV1,
        authority:&ResearchReadoutNumericalLeaseV1) -> Result<ResearchReadoutRankingAttemptV1> {
        if authority.namespace_pin!=owner.namespace.pin || authority.consumer.agent_id()!=consumer.agent_id()
            || authority.consumer.workspace_sha256()!=consumer.workspace_sha256() {
            return Err("ModelUse must come from this actual Memory namespace and consumer".into());
        }
        let binding=self.ranking_use_binding(owner,features)?;
        let token=authority.verifier.verify_use(&authority.lease_id,authority.revision,&binding)?;
        let lease_digest=Digest32::of_bytes(&serde_json::to_vec(token.lease())?);
        let use_scope=NumericalUse::Ranking {verifier:&authority.verifier,lease_id:&authority.lease_id,
            revision:authority.revision,binding,lease_digest};
        let numerical=self.predict_with_use(owner,outcomes,consumer,features,budget,&use_scope).await?;
        let proposal=(|| -> Result<ResearchReadoutRankingProposalV1> {
            numerical.checked()?;use_scope.check_current()?;
            let preferred=preferred_program(&numerical.scores)?;
            for (value,activation) in numerical.scores.iter().zip(features.activations()) {
                if value.candidate_id!=activation.candidate_id() || value.evidence_sha256!=activation.evidence_digest().to_string()
                    || value.feature_f32le_sha256!=activation.tensor_digest().to_string() || value.feature_operation!=activation.feature_operation_id() {
                    return Err("ranking output differs from the original complete feature source".into());
                }
            }
            let report=serde_json::json!({"schema":CONTRACT,"scorer_contract_sha256":contract_digest().to_string(),
                "artifact_payload_sha256":self.payload_digest().to_string(),"full_manifest_sha256":self.manifest_digest().to_string(),
                "readout_sha256":self.readout_digest().to_string(),"training_dataset_sha256":self.native_dataset_digest()?.to_string(),
                "feature_source_sha256":features.source_digest().to_string(),"request_id":features.request().request_id,
                "proposed_complete_actions":["program.left","program.right","abstain"],"preferred_program":preferred,
                "program_scores":&numerical.scores,"abstain_risk":null,"qualified_risk":null,
                "tie_rule":"minimum uncalibrated probability; then public evidence SHA; then candidate id",
                "probability_bits":numerical.scores.iter().map(|s|s.new_uncalibrated_goal_error.to_bits()).collect::<Vec<_>>(),
                "model_use_lease_sha256":lease_digest.to_string(),"selection_qualified":false,"action_authorized":false,"adoption":"NO_ADOPTION"});
            // The public-input codec accepts string leaves only. This report
            // contains exact probability bits plus numeric/bool/null fields.
            let raw=serde_json::to_vec(&report)?;
            Ok(ResearchReadoutRankingProposalV1 {preferred:preferred.to_owned(),report,digest:Digest32::of_bytes(&raw)})
        })();
        // Never discard completed dot products when a later owner gate refuses.
        Ok(ResearchReadoutRankingAttemptV1 {numerical,proposal})
    }
}

pub(super) fn preferred_program(scores:&[Score]) -> Result<&str> {
    if scores.len()!=2 || scores[0].candidate_id!="program.left" || scores[1].candidate_id!="program.right" {
        return Err("exact two programs required; abstain remains a separate unscored legal action".into());
    }
    for score in scores {
        if !score.new_uncalibrated_goal_error.is_finite() || !(0.0..=1.0).contains(&score.new_uncalibrated_goal_error)
            || score.qualified_upper_risk.is_some() {return Err("only finite uncalibrated new-head outputs enter this proposal".into());}
        crate::cell_semantic_wire::require_digest(&score.evidence_sha256)?;
    }
    Ok(scores.iter().min_by(|left,right|left.new_uncalibrated_goal_error.total_cmp(&right.new_uncalibrated_goal_error)
        .then_with(||left.evidence_sha256.cmp(&right.evidence_sha256)).then_with(||left.candidate_id.cmp(&right.candidate_id)))
        .ok_or("complete programs absent")?.candidate_id.as_str())
}

pub(crate) struct ResearchReadoutRankingProposalV1 {preferred:String,report:serde_json::Value,digest:Digest32}
impl ResearchReadoutRankingProposalV1 {
    pub(crate) fn preferred_program(&self) -> &str {&self.preferred}
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
    pub(crate) fn digest(&self) -> Digest32 {self.digest}
}
pub(crate) struct ResearchReadoutRankingAttemptV1 {
    pub(crate) numerical:ResearchReadoutShadowV1,
    pub(crate) proposal:Result<ResearchReadoutRankingProposalV1>,
}

#[cfg(test)]
#[path="research_readout_ranking_tests.rs"]
mod tests;
