//! A newly signed, separately bounded source-use session. Original native facts,
//! freeze signatures and prior Replay policies remain byte-for-byte history.
//! Preparation/signing alone issues no Replay policy or ModelUpdate authority.
use super::*;
use super::recorded_provenance::OriginalReadoutProvenanceV2;
use super::super::RegisteredSoftwareOutcomeOwnerV1;
use crate::{IntuitionPolicyLearningSink,HostCurrentCutMemoryV1};
use crate::research_learning_namespace::{ReadoutSourceParentV2,ReadoutSourceSessionJournalV2,ResearchReadoutMemoryV1};
use codex_hepta_contracts::{AuthorityClock,Sha256Digest};
use codex_hepta_learning_ledger::{LedgerWriter,LearningEvidenceRoleV1,SignedLearningEvidenceV1,VerifiedLearningEvidenceV1};
use codex_hepta_memory::{CognitiveAccess,FederationConsumerAccess,SharedExperienceGrantV1,SharedExperiencePurposeV1,SharedReplayPredecessorV1};
use codex_hepta_types::StableId;
use std::collections::BTreeSet;
use std::sync::Arc;

#[path="fresh_goal_error_source_originals.rs"]
mod source_originals;
pub(crate) use source_originals::ReadoutSourceSessionRecoveryPinsV2;
#[path="fresh_goal_error_source_recovery.rs"]
mod source_recovery;
pub(crate) use source_recovery::RecoveredReadoutSourceSessionV2;
#[path="fresh_goal_error_source_history.rs"]
mod source_history;
#[path="fresh_goal_error_source_successor.rs"]
mod source_successor;
#[path="fresh_goal_error_source_capture.rs"]
mod source_capture;

pub(crate) struct PreparedReadoutSourceSessionV2<'a,'namespace> {
    pub(super) provenance:OriginalReadoutProvenanceV2,
    pub(super) parent:ReadoutSourceParentV2<'a,'namespace>,
    pub(super) journal:ReadoutSourceSessionJournalV2,
    pub(super) consumer:FederationConsumerAccess,
    pub(super) predecessors:Vec<SharedReplayPredecessorV1>,
    pub(super) requests:Vec<SharedExperienceGrantV1>,
    pub(super) session:StableId,pub(super) expires:i64,prepared_at:u64,
    payload:Vec<u8>,preparation_nanos:u128,
}
pub(crate) struct SignedReadoutSourceSessionV2<'a,'namespace> {
    pub(super) prepared:PreparedReadoutSourceSessionV2<'a,'namespace>,
    pub(super) authority:VerifiedLearningEvidenceV1,
    pub(super) original:SignedLearningEvidenceV1,
}

/// Only the new signature/window component, not Dataset or source authority.
/// Actual consumers additionally hold the original live Replay and writer.
pub(crate) fn recheck_source_session_window(authority:&VerifiedLearningEvidenceV1,writer:&LedgerWriter,
    prepared_at:u64,expires:i64,now:u64) -> Result<()> {
    authority.revalidate_current(writer.verifier(),now)?;
    if now<prepared_at || now/1000>=u64::try_from(expires)? {
        return Err("new source-session preparation window ended".into());
    }Ok(())
}

// Descriptive operation identity shared by actual dispatch and exact original
// reconstruction. The returned digest supplies no signing or Replay authority.
fn successor_operation(payload:&[u8],evidence:&SignedLearningEvidenceV1,index:usize) -> Result<Sha256Digest> {
    Ok(Sha256Digest::for_bytes(&serde_json::to_vec(&("hepta.readout-source-session.actual-successor.v2",index,
        Digest32::of_bytes(payload).to_string(),evidence.signing_bytes(),evidence.signature.to_vec()))?))
}

fn original_policy_requests(provenance:&OriginalReadoutProvenanceV2,memory:&ResearchReadoutMemoryV1,expires:i64)
    -> Result<(Vec<SharedReplayPredecessorV1>,Vec<SharedExperienceGrantV1>,Vec<serde_json::Value>)> {
    let purpose=SharedExperiencePurposeV1::Replay {parameter_scope:format!("authored-goal-error:{}",provenance.root.digest()),artifact_consumer:memory.consumer.agent_id().clone()};
    let raw:serde_json::Value=serde_json::from_slice(&provenance.original_uses)?;
    let descriptors=raw["sources"].as_array().ok_or("original complete Replay descriptions absent")?;
    if raw["schema"]!="hepta.fresh-readout.original-Replay-uses.v1" || raw["parameter_scope"]!=memory.parameter_scope()
        || raw["artifact_consumer"]!=memory.consumer.agent_id().as_str() || descriptors.len()!=provenance.originals.len() {
        return Err("original Replay family, recipient or source coverage differs".into());
    }
    let mut predecessors=Vec::new();let mut requests=Vec::new();let mut unique=BTreeSet::new();
    for value in descriptors {
        let id=value["memory"]["id"]["memory_id"].as_str().ok_or("original Replay Memory identity absent")?;
        let original=provenance.originals.iter().find(|original|original.memory.id.memory_id.as_str()==id).ok_or("original Replay source omitted")?;
        let revision=value["policy_revision"].as_u64().ok_or("original policy revision absent")?;
        let old_expiry=value["expires_at_unix_seconds"].as_i64().ok_or("original policy expiry absent")?;
        let policy_id=Sha256Digest::parse(value["policy_id"].as_str().ok_or("original policy identity absent")?)?;
        let exact=serde_json::json!({"policy_id":policy_id.as_str(),"policy_revision":revision,"owner":provenance.owner.memory.owner_agent_id().as_str(),
            "consumer":memory.consumer.agent_id().as_str(),"workspace":memory.consumer.workspace_sha256().as_str(),
            "expires_at_unix_seconds":old_expiry,"memory":original.memory});
        if !unique.insert(id) || revision==0 || value!=&exact || expires<=old_expiry {
            return Err("complete original policy and a distinct later bounded authorization required".into());
        }
        let request=SharedExperienceGrantV1 {memory_id:original.memory.id.memory_id.clone(),memory_revision:original.memory.id.revision,
            consumer:memory.consumer.clone(),purpose:purpose.clone(),expires_at_unix_seconds:expires};
        predecessors.push(SharedReplayPredecessorV1 {policy_id,policy_revision:revision,owner_id:provenance.owner.memory.owner_agent_id().clone(),
            original_request:SharedExperienceGrantV1 {expires_at_unix_seconds:old_expiry,..request.clone()},content_sha256:original.memory.content_sha256.clone()});
        requests.push(request);
    }Ok((predecessors,requests,descriptors.clone()))
}

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) async fn prepare_readout_source_session_v2<'a,'namespace>(self:&Arc<Self>,
        decoded:&DecodedFreshReadoutArtifactV1,parent:ReadoutSourceParentV2<'a,'namespace>,memory:&ResearchReadoutMemoryV1,
        session:StableId,lifetime_seconds:u64) -> Result<PreparedReadoutSourceSessionV2<'a,'namespace>> {
        let started=std::time::Instant::now();
        if !(1..=120).contains(&lifetime_seconds) || !Arc::ptr_eq(&self.memory,&memory.memory) {
            return Err("bounded fresh session in this actual original Memory owner required".into());
        }
        parent.require_original_realm(memory,&self.learning,&self.clock)?;
        let journal=parent.reserve_session(&session)?;
        let provenance=self.prepare_original_readout_provenance_v2(decoded,&memory.consumer).await?;
        if parent.artifact_digest()!=provenance.artifact || parent.model_digest()!=provenance.model || parent.root()!=&provenance.root
            || parent.described_native_datasets()!=[provenance.freeze.receipt().snapshot.dataset_digest] {
            return Err("this first source-session profile requires the exact complete native gen2 parent".into());
        }
        let source_expiry=memory.original_source_authority_expiry().await?;
        let now=self.clock.now_unix_ms()?;
        let expiry=now.checked_add(lifetime_seconds*1000).ok_or("source session expiry overflow")?
            .min(source_expiry).min(parent.original_authority_expiry_ms()?);
        let expires=i64::try_from(expiry/1000)?;
        if expires<=i64::try_from(now/1000)? {return Err("original authorities leave no new source-session window".into());}
        let (predecessors,requests,descriptors)=original_policy_requests(&provenance,memory,expires)?;
        let observed_parent=parent.current_description()?;let observed_memory=self.memory.current_anchor().await?;
        let payload=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.Replay-successor-intent.v2","session_id":session.as_str(),
            "artifact_parent_observation":observed_parent,"observed_memory_anchor":observed_memory,
            "original_artifact_sha256":provenance.artifact.to_string(),"original_readout_sha256":provenance.model.to_string(),
            "native_dataset_sha256":provenance.freeze.receipt().snapshot.dataset_digest.to_string(),"original_freeze_payload_sha256":provenance.freeze.payload_digest().to_string(),
            "complete_source_sha256":provenance.originals.iter().map(|v|Digest32::of_bytes(&v.complete_source).to_string()).collect::<Vec<_>>(),
            "original_Replay_uses_sha256":Digest32::of_bytes(&provenance.original_uses).to_string(),"exact_original_policies":descriptors,
            "parameter_scope":memory.parameter_scope(),"consumer":memory.consumer.agent_id().as_str(),"workspace":memory.consumer.workspace_sha256().as_str(),
            "new_expires_at_unix_seconds":expires,"prepared_at_original_unix_ms":now,
            "authorization":"new bounded source use only; no fit, selection or adoption","historical_signatures_renewed":false}))?;
        if payload.len()>1024*1024 {return Err("bounded complete source-session intent required".into());}
        journal.prepared(&payload)?;
        Ok(PreparedReadoutSourceSessionV2 {provenance,parent,journal,consumer:memory.consumer.clone(),predecessors,requests,
            session,expires,prepared_at:now,payload,preparation_nanos:started.elapsed().as_nanos()})
    }
}

impl<'a,'namespace> PreparedReadoutSourceSessionV2<'a,'namespace> {
    pub(crate) fn payload(&self) -> &[u8] {&self.payload}
    pub(crate) fn preparation_nanos(&self) -> u128 {self.preparation_nanos}
    /// Archive the returned signature even when its immediate current gate
    /// failed. These complete original bytes are history, not a usable token.
    pub(crate) fn record_signature_return(&self,original:&SignedLearningEvidenceV1,current:&Result<()>) -> Result<()> {
        self.journal.signature(&serde_json::to_vec(&serde_json::json!({"schema":"hepta.readout-source-session.signature-return.v2",
            "session_id":self.session.as_str(),"evidence_id":original.evidence_id.as_str(),"principal_id":original.principal_id.as_str(),
            "role":format!("{:?}",original.role),"trust_digest":original.trust_digest.to_string(),"scope_digest":original.scope_digest.to_string(),
            "objective_digest":original.objective_digest.to_string(),"authority_epoch":original.authority_epoch,
            "issued_at_original_unix_ms":original.issued_at,"expires_at_original_unix_ms":original.expires_at,
            "payload_digest":original.payload_digest.to_string(),"signature":original.signature.to_vec(),
            "current_error":current.as_ref().err().map(ToString::to_string),"preparation_elapsed_nanos":self.preparation_nanos}))?)
    }
    pub(crate) fn require_signer_owner(&self,learning:&Arc<IntuitionPolicyLearningSink>,clock:Arc<dyn AuthorityClock>) -> Result<()> {
        if !Arc::ptr_eq(learning,&self.provenance.owner.learning) || !Arc::ptr_eq(&clock,&self.provenance.owner.clock) {
            return Err("source-session signer must use the actual original ledger and protected clock".into());
        }Ok(())
    }
    /// Call outside the learning-writer lock: Artifact namespace checks use the
    /// same writer. Actual native checks below are then safe inside that lock.
    pub(crate) fn check_parent_current(&self) -> Result<()> {self.parent.current_description().map(|_|())}
    fn require_new_window(&self,now:u64) -> Result<()> {
        if now<self.prepared_at || now/1000>=u64::try_from(self.expires)? {return Err("new source-session preparation window ended".into());}
        Ok(())
    }
    pub(crate) fn check_native_current(&self,writer:&LedgerWriter,now:u64) -> Result<()> {
        self.require_new_window(now)?;
        self.provenance.freeze.revalidate_current_owner(writer,now)?;
        for proof in &self.provenance.proofs {proof.current(writer,now)?;}Ok(())
    }
    pub(crate) fn admit(self,evidence:SignedLearningEvidenceV1,writer:&LedgerWriter,now:u64) -> Result<SignedReadoutSourceSessionV2<'a,'namespace>> {
        self.check_native_current(writer,now)?;
        let authority=writer.verifier().verify(LearningEvidenceRoleV1::Evaluator,&evidence,&self.payload,now)?;
        if evidence.issued_at<self.prepared_at || evidence.expires_at<u64::try_from(self.expires)?.checked_mul(1000).ok_or("session expiry conversion overflow")?
            || authority.principal()!=self.provenance.freeze.principal() || authority.controller_id()!=self.provenance.freeze.controller_id() {
            return Err("fresh distinct original-owner Evaluator proof must cover the entire new source window".into());
        }
        Ok(SignedReadoutSourceSessionV2 {prepared:self,authority,original:evidence})
    }
}

impl SignedReadoutSourceSessionV2<'_, '_> {
    /// Pure current proof/time checks after native or Artifact I/O. Only this
    /// already admitted signature can reach here; no historical TTL is renewed.
    pub(super) fn recheck_issued_time(&self,writer:&LedgerWriter,now:u64) -> Result<()> {
        self.recheck_native_issued_time(writer,now)?;
        self.prepared.parent.recheck_observed_time(now)
    }
    /// Native/session part only. Publication separately checks the same actual
    /// mutable Artifact owner by reference, avoiding a RefCell reborrow.
    pub(super) fn recheck_native_issued_time(&self,writer:&LedgerWriter,now:u64) -> Result<()> {
        recheck_source_session_window(&self.authority,writer,self.prepared.prepared_at,self.prepared.expires,now)?;
        for proof in &self.prepared.provenance.proofs {proof.current(writer,now)?;}
        Ok(())
    }
    /// Fresh proof TTL is enforced normally. Historical verification is used
    /// only for the immutable original facts, never for this new authorization.
    pub(crate) fn check_current(&self) -> Result<()> {
        self.prepared.check_parent_current()?;
        self.prepared.provenance.owner.learning.try_with_writer(|writer| -> Result<()> {
            let now=self.prepared.provenance.owner.clock.now_unix_ms()?;
            self.authority.revalidate_current(writer.verifier(),now)?;
            self.prepared.check_native_current(writer,now)?;
            // The real Dataset/witness read above can perform I/O. Recheck
            // this NEW evidence and original role times on a fresh protected
            // clock while the same writer still excludes Dataset mutation.
            let fresh=self.prepared.provenance.owner.clock.now_unix_ms()?;
            self.recheck_issued_time(writer,fresh)
        })??;
        self.prepared.check_parent_current()?;
        // Parent CURRENT/ancestry I/O must not leave the new session's use
        // window stale. Recheck the actual Dataset under its writer lock too,
        // then finish with a fresh clock and only immutable time/role checks.
        self.prepared.provenance.owner.learning.try_with_writer(|writer| -> Result<()> {
            let now=self.prepared.provenance.owner.clock.now_unix_ms()?;
            self.prepared.check_native_current(writer,now)?;
            let fresh=self.prepared.provenance.owner.clock.now_unix_ms()?;
            self.recheck_issued_time(writer,fresh)
        })?
    }
    pub(crate) fn memory(&self) -> &Arc<HostCurrentCutMemoryV1> {&self.prepared.provenance.owner.memory}
    pub(crate) fn grant_material(&self,owner:&HostCurrentCutMemoryV1,index:usize)
        -> Result<(&CognitiveAccess,&SharedReplayPredecessorV1,&SharedExperienceGrantV1,Sha256Digest)> {
        if !std::ptr::eq(owner,self.memory().as_ref()) {return Err("new source grant requires the exact original Memory owner".into());}
        let previous=self.prepared.predecessors.get(index).ok_or("original source-session index absent")?;
        let request=self.prepared.requests.get(index).ok_or("new source-session request absent")?;
        let operation=successor_operation(&self.prepared.payload,&self.original,index)?;
        Ok((&self.prepared.provenance.owner.access,previous,request,operation))
    }
}
