//! A distinct actual ModelUse for one unqualified research decision. Original
//! shadow/ranking leases cannot match this closed operation and destination.
//! Issuance retains actual Registry returns before any later archive/check.
use super::*;
use super::decision_plan::ResearchReadoutDecisionFeatureAttemptV1;
use crate::registered_software_outcome::fresh::IssuedReadoutSourceSessionV2;
use codex_hepta_contracts::authority_lease::{AuthorityLease,AuthorityLeaseBinding,AuthorityLeaseError,
    AuthorityLeaseReadV1,AuthorityLeaseVerifier,dispatch_authority_lease_with_witness};
use codex_hepta_contracts::VerifiedUseTokenWitnessV1;

const OPERATION:&str="cell.fresh-readout.single-head.research-decision-ModelUse.v1";
const DESTINATION:&str="hepta.agentd.registered-software.research-learned-decision.v1";

pub(crate) struct DecisionReadoutModelUseV1 {
    verifier:AuthorityLeaseVerifier,lease:AuthorityLease,
    plan:Digest32,feature_source:Digest32,source_originals:Digest32,source_evidence:Digest32,
}
pub(crate) struct DecisionModelUseAttemptV1 {
    pub(crate) original_lease:AuthorityLease,pub(crate) original_return:Result<AuthorityLeaseReadV1>,
    pub(crate) archive:Result<()>,pub(crate) admission:Result<DecisionReadoutModelUseV1>,
    pub(crate) original_dispatch:Option<OriginalDecisionModelDispatchV1>,
    pub(crate) completion_archive:Result<()>,pub(crate) elapsed_nanos:u128,
}
pub(crate) struct OriginalDecisionModelDispatchV1 {
    returned:std::result::Result<(Result<()>,VerifiedUseTokenWitnessV1),AuthorityLeaseError>,
}
impl OriginalDecisionModelDispatchV1 {
    fn checked(&self) -> Result<()> {
        let (callback,_)=self.returned.as_ref().map_err(|e|*e)?;
        callback.as_ref().map(|()|()).map_err(|e|format!("actual ModelUse admission write failed; witness retained: {e}").into())
    }
    pub(crate) fn report(&self) -> serde_json::Value {serde_json::json!({
        "schema":"hepta.research-decision.original-ModelUse-dispatch-return.v1",
        "actual_witness":self.returned.as_ref().ok().map(|(_,witness)|witness),
        "callback_error":self.returned.as_ref().ok().and_then(|(callback,_)|callback.as_ref().err()).map(ToString::to_string),
        "dispatch_error":self.returned.as_ref().err().map(ToString::to_string),"authority":false
    })}
}
struct BindingSource {
    binding:AuthorityLeaseBinding,scope:Vec<u8>,source:Vec<u8>,source_evidence:Digest32,
}

fn source_evidence(session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Digest32 {
    let original=session.original_evidence();let mut bytes=original.signing_bytes();
    bytes.extend_from_slice(&original.signature);Digest32::of_bytes(&bytes)
}
fn bind(cold:&ResearchColdReadoutV1,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
    attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Result<BindingSource> {
    let plan=&attempt.plan;let features=attempt.features()?;owner.current()?;
    session.require_decision_model_realm(memory,&plan.task.source_session_id)?;
    if plan.namespace!=owner.namespace.pin || plan.consumer!=memory.consumer || memory.namespace_pin()!=&plan.namespace
        || plan.artifact!=cold.payload_digest() || plan.readout!=cold.readout_digest() || plan.dataset!=cold.native_dataset_digest()?
        || plan.manifest!=cold.manifest_digest() || &plan.basis!=features.basis()
        || session.artifact_digest()!=plan.artifact || session.model_digest()!=plan.readout || session.native_dataset_digest()!=plan.dataset {
        return Err("one actual cold candidate, pre-feature plan and issued source session required".into());
    }
    let source=session.capture_originals()?;
    let mut framed=b"hepta.research-decision.complete-source-session.v1\0".to_vec();
    framed.extend_from_slice(&(source.len() as u64).to_le_bytes());
    for (name,bytes) in source {for part in [name.as_bytes(),bytes.as_slice()] {
        framed.extend_from_slice(&(part.len() as u64).to_le_bytes());framed.extend_from_slice(part);
    }}
    let scope=serde_json::to_vec(&serde_json::json!({
        "schema":"hepta.research-decision.ModelUse-binding.v1","namespace":plan.namespace,
        "consumer":plan.consumer.agent_id().as_str(),"workspace":plan.consumer.workspace_sha256().as_str(),
        "complete_plan_sha256":plan.digest.to_string(),"source_session_originals_sha256":Digest32::of_bytes(&framed).to_string(),
        "source_evidence_sha256":source_evidence(session).to_string(),"full_manifest_sha256":plan.manifest.to_string(),
        "native_dataset_sha256":plan.dataset.to_string(),"readout_sha256":plan.readout.to_string(),"basis_sha256":plan.basis.digest().to_string(),
        "feature_source_sha256":features.source_digest().to_string(),"public_request_sha256":Digest32::of_bytes(&plan.request.canonical_bytes()?).to_string(),
        "original_pre_feature_entry_sha256":attempt.pre_feature_entry_digest().to_string(),
        "behavior_rule_sha256":Digest32::of_bytes(&behavior::rule_bytes()?).to_string(),
        "use_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_use.rs")).to_string(),
        "consumer_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_cold.rs")).to_string(),
        "scoring_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_scoring.rs")).to_string(),
        "draw_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_draw.rs")).to_string(),
        "append_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_append.rs")).to_string(),
        "append_scope_sha256":Digest32::of_bytes(include_bytes!("research_readout_decision_commit.rs")).to_string(),
        "append_entry_sha256":Digest32::of_bytes(include_bytes!("fresh_goal_error_research_decision.rs")).to_string(),
        "numerical_entry_source_sha256":Digest32::of_bytes(include_bytes!("research_readout_ranking.rs")).to_string(),
        "purpose":"compute and consume this exact learned behavior for one bounded research Decision; separate Generator and FinalUse required",
        "qualified_risk":null,"adoption":"NO_ADOPTION"
    }))?;
    Ok(BindingSource {binding:AuthorityLeaseBinding {principal_id:plan.namespace.namespace.clone(),operation_class:OPERATION.into(),
        destination_id:DESTINATION.into(),scope_sha256:Digest32::of_bytes(&scope).into_array(),payload_sha256:plan.artifact.into_array()},
        scope,source:framed,source_evidence:source_evidence(session)})
}

impl ResearchColdReadoutV1 {
    pub(crate) fn issue_decision_model_use(&self,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Result<DecisionModelUseAttemptV1> {
        let started=std::time::Instant::now();let source=bind(self,owner,memory,attempt,session)?;
        let plan=&attempt.plan;let admin=&memory.admin;
        if admin.read_lease(&plan.task.model_use_lease_id)?.is_some() {return Err("decision ModelUse was already attempted; no reissue".into());}
        // Full source I/O precedes the short model window. These create-only
        // files also prevent another issuance attempt after a partial failure.
        files::write_new(&plan.journal,"MODEL-USE-SOURCE.bin",&source.source)?;
        files::write_new(&plan.journal,"MODEL-USE-SCOPE.json",&source.scope)?;
        session.require_decision_model_realm(memory,&plan.task.source_session_id)?;owner.current()?;
        let epoch=admin.frontier()?.authority_epoch;let issued=owner.namespace.clock.now_unix_ms()?;
        let expires=issued.checked_add(plan.task.model_use_lifetime_ms).ok_or("decision ModelUse expiry overflow")?
            .min(owner.namespace.identity.expires_at_unix_ms).min(session.original_evidence().expires_at);
        if expires<=issued {return Err("original source/namespace leaves no decision ModelUse window".into());}
        let lease=AuthorityLease {schema_version:1,lease_id:plan.task.model_use_lease_id.clone(),authority_epoch:epoch,revision:1,
            binding:source.binding,issued_at_unix_ms:issued,expires_at_unix_ms:expires};
        files::write_new(&plan.journal,"MODEL-USE-INTENT.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-decision.ModelUse-intent.v1","actual_registry_owner":admin.owner_id(),
            "lease":lease,"expected_revision":0,"status":"PENDING; no automatic retry"}))?)?;
        let original_return:Result<AuthorityLeaseReadV1>=admin.put_lease(lease.clone(),0).map_err(Into::into);
        let archive=(|| -> Result<()> {files::write_new(&plan.journal,"MODEL-USE-RETURN.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-decision.original-ModelUse-return.v1","declared_lease":lease,
            "original_return":original_return.as_ref().ok(),"error":original_return.as_ref().err().map(ToString::to_string),
            "automatic_retry":false,"actual_numeric_calls":0,"adoption":"NO_ADOPTION"}))?)?;Ok(())})();
        let mut original_dispatch=None;
        let admission=(|| -> Result<DecisionReadoutModelUseV1> {
            archive.as_ref().map_err(|e|format!("original ModelUse archive failed: {e}"))?;
            if original_return.as_ref().map_err(|e|format!("actual ModelUse put failed or is unknown: {e}"))?.lease!=lease {
                return Err("actual ModelUse return differs from its original intent".into());
            }
            let verifier=admin.verifier();let token=verifier.verify_use(&lease.lease_id,lease.revision,&lease.binding)?;
            original_dispatch=Some(OriginalDecisionModelDispatchV1 {returned:dispatch_authority_lease_with_witness(&verifier,token,&lease.binding,|witness| -> Result<()> {
                files::write_new(&plan.journal,"MODEL-USE-ADMITTED.json",&serde_json::to_vec(&serde_json::json!({
                    "schema":"hepta.research-decision.original-ModelUse-admission.v1","actual_witness":witness,
                    "plan_sha256":plan.digest.to_string(),"lease_sha256":Digest32::of_bytes(&serde_json::to_vec(&lease)?).to_string(),
                    "effect_permission":false,"original_evidence_only":true}))?)?;Ok(())
            })});
            original_dispatch.as_ref().ok_or("actual ModelUse dispatch return absent")?.checked()?;
            session.require_decision_model_realm(memory,&plan.task.source_session_id)?;owner.current()?;plan.check_original()?;
            let permission=DecisionReadoutModelUseV1 {verifier,lease:lease.clone(),plan:plan.digest,
                feature_source:attempt.features()?.source_digest(),source_originals:Digest32::of_bytes(&source.source),source_evidence:source.source_evidence};
            permission.check_current()?;Ok(permission)
        })();
        let completion_archive=(|| -> Result<()> {files::write_new(&plan.journal,"MODEL-USE-COMPLETION.json",&serde_json::to_vec(&serde_json::json!({
            "schema":"hepta.research-decision.ModelUse-completion.v1","plan_sha256":plan.digest.to_string(),
            "original_return_archive_error":archive.as_ref().err().map(ToString::to_string),
            "admission_error":admission.as_ref().err().map(ToString::to_string),
            "original_dispatch_return":original_dispatch.as_ref().map(OriginalDecisionModelDispatchV1::report),
            "elapsed_before_completion_archive_nanos":started.elapsed().as_nanos(),"actual_numeric_calls":0,
            "effect_authority":false,"automatic_retry":false}))?)?;Ok(())})();
        let admission=admission.and_then(|permission| {
            completion_archive.as_ref().map_err(|e|format!("ModelUse completion archive failed: {e}"))?;Ok(permission)
        });
        Ok(DecisionModelUseAttemptV1 {original_lease:lease,original_return,archive,admission,original_dispatch,completion_archive,elapsed_nanos:started.elapsed().as_nanos()})
    }
}

impl DecisionReadoutModelUseV1 {
    pub(crate) fn original_dispatch_token(&self)
        -> Result<(codex_hepta_contracts::authority_lease::LeaseVerifiedUseToken,&AuthorityLeaseBinding)> {
        let token=self.verifier.verify_use(&self.lease.lease_id,self.lease.revision,&self.lease.binding)?;
        if token.lease()!=&self.lease {return Err("actual decision ModelUse differs from its complete original lease".into());}
        Ok((token,&self.lease.binding))
    }
    pub(super) fn require_session_evidence(&self,original:&codex_hepta_learning_ledger::SignedLearningEvidenceV1) -> Result<()> {
        let mut bytes=original.signing_bytes();bytes.extend_from_slice(&original.signature);
        if self.source_evidence!=Digest32::of_bytes(&bytes) {return Err("actual current source signature differs from the original decision ModelUse".into());}
        Ok(())
    }
    pub(super) fn source_originals_digest(&self) -> Digest32 {self.source_originals}
    pub(super) fn original_expiry_unix_ms(&self) -> u64 {self.lease.expires_at_unix_ms}
    pub(super) fn require_inputs(&self,cold:&ResearchColdReadoutV1,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Result<()> {
        self.current_binding(cold,owner,memory,attempt,session).map(|_|())
    }
    fn current_binding(&self,cold:&ResearchColdReadoutV1,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Result<BindingSource> {
        let actual=bind(cold,owner,memory,attempt,session)?;
        if self.plan!=attempt.plan.digest || self.feature_source!=attempt.features()?.source_digest()
            || self.source_originals!=Digest32::of_bytes(&actual.source) || self.source_evidence!=actual.source_evidence
            || self.lease.binding!=actual.binding {return Err("decision numerical use was rebound to another source or task".into());}
        self.check_current()?;Ok(actual)
    }
    pub(super) fn complete_original_binding(&self,cold:&ResearchColdReadoutV1,owner:&ResearchReadoutArtifactOwnerV1<'_>,memory:&ResearchReadoutMemoryV1,
        attempt:&ResearchReadoutDecisionFeatureAttemptV1,session:&IssuedReadoutSourceSessionV2<'_, '_>) -> Result<Vec<u8>> {
        let actual=self.current_binding(cold,owner,memory,attempt,session)?;
        let lease=serde_json::to_vec(&self.lease)?;
        let mut bytes=b"hepta.research-decision.complete-ModelUse-source.v1\0".to_vec();
        for part in [&actual.scope,&actual.source,&lease] {
            bytes.extend_from_slice(&(part.len() as u64).to_le_bytes());bytes.extend_from_slice(part);
        }Ok(bytes)
    }
    pub(super) fn check_current(&self) -> Result<()> {
        self.verifier.verify_use(&self.lease.lease_id,self.lease.revision,&self.lease.binding)?;Ok(())
    }
    pub(super) fn compute<T>(&self,consume:impl FnOnce()->Result<T>) -> Result<T> {
        let token=self.verifier.verify_use(&self.lease.lease_id,self.lease.revision,&self.lease.binding)?;
        self.verifier.with_verified_use(token,&self.lease.binding,consume)?
    }
    /// Tighten this immutable actual model window at the source's final real
    /// clock, after all Registry/source I/O. No new token or later expiry.
    pub(super) fn require_time(&self,now:u64) -> Result<()> {
        if now<self.lease.issued_at_unix_ms {return Err(AuthorityLeaseError::NotYetValid.into());}
        if now>=self.lease.expires_at_unix_ms {return Err(AuthorityLeaseError::Expired.into());}Ok(())
    }
    pub(super) fn description(&self) -> serde_json::Value {serde_json::json!({
        "mode":"bounded-research-decision-ModelUse","complete_original_lease":self.lease,
        "plan_sha256":self.plan.to_string(),"feature_source_sha256":self.feature_source.to_string(),
        "complete_source_originals_sha256":self.source_originals.to_string(),"source_evidence_sha256":self.source_evidence.to_string(),
        "qualified_risk":null,"selection_qualified":false,"effect_authority":false})}
}

#[cfg(test)]
#[path="research_readout_decision_use_tests.rs"]
mod tests;
