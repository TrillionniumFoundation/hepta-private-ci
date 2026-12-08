//! Actual bounded successor writes and their complete original returns. A
//! partially completed batch is retained, unavailable, and never auto-retried.
use super::*;
use super::source_session::SignedReadoutSourceSessionV2;
use crate::cognitive_current_cut_host::{ReadoutSourceGrantAttemptV2,ReadoutSourceGrantDispatchV2};
use codex_hepta_memory::SharedExperienceUseV1;

pub(crate) struct ReadoutSourceGrantOriginalV2 {
    pub(crate) returned:ReadoutSourceGrantAttemptV2,
    pub(crate) archive:Result<()>,
}
pub(crate) struct ReadoutSourceSessionIssueAttemptV2<'a,'namespace> {
    pub(crate) grants:Vec<ReadoutSourceGrantOriginalV2>,
    pub(crate) original_return:serde_json::Value,
    pub(crate) original_archive:Result<()>,
    pub(crate) admission:Result<IssuedReadoutSourceSessionV2<'a,'namespace>>,
}
pub(crate) struct IssuedReadoutSourceSessionV2<'a,'namespace> {
    pub(super) session:SignedReadoutSourceSessionV2<'a,'namespace>,
    pub(super) uses:Vec<SharedExperienceUseV1>,
}

pub(super) fn description(original:&ReadoutSourceGrantAttemptV2) -> serde_json::Value {
    let returned=original.returned.as_ref().ok().map(|usage|serde_json::json!({
        "policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),"owner":usage.owner_id().as_str(),
        "consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
        "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()}));
    serde_json::json!({"operation_sha256":original.operation.as_str(),"dispatch":match &original.dispatch {
        ReadoutSourceGrantDispatchV2::NotDispatched=>"NOT_DISPATCHED",ReadoutSourceGrantDispatchV2::Submitted=>"SUBMITTED"},
        "original_return":returned,"return_error":original.returned.as_ref().err().map(ToString::to_string),
        "cut_completion_error":original.cut_completion.as_ref().err().map(ToString::to_string),
        "authority_postcheck_error":original.authority_postcheck.as_ref().err().map(ToString::to_string),
        "elapsed_nanos":original.elapsed_nanos})
}

impl<'a,'namespace> SignedReadoutSourceSessionV2<'a,'namespace> {
    pub(crate) async fn issue_replay(self) -> Result<ReadoutSourceSessionIssueAttemptV2<'a,'namespace>> {
        let started=std::time::Instant::now();
        self.check_current()?;self.memory().current_anchor().await?;
        let mut grants:Vec<ReadoutSourceGrantOriginalV2>=Vec::new();let mut uses=Vec::new();
        let result:Result<()>=async {
            for index in 0..self.prepared.requests.len() {
                let returned=self.memory().append_readout_source_successor_v2(&self,index).await?;
                // Keep the complete typed return before any fallible encoding
                // or archival work after the actual owner transaction.
                grants.push(ReadoutSourceGrantOriginalV2 {returned,archive:Err("not archived".into())});
                let saved=grants.last_mut().ok_or("source grant capture absent")?;
                saved.archive=(|| -> Result<()> {self.prepared.journal.grant(index,&serde_json::to_vec(&description(&saved.returned))?)})();
                if saved.returned.cut_completion.is_err() || saved.returned.authority_postcheck.is_err() || saved.archive.is_err() {
                    return Err("source policy returned with a failed completion/current/archive gate; full originals retained".into());
                }
                let usage=saved.returned.returned.as_ref().map_err(|e|format!("source policy was not returned: {e}"))?;
                let previous=&self.prepared.predecessors[index];let request=&self.prepared.requests[index];
                if usage.policy_id()!=&previous.policy_id || usage.policy_revision()!=previous.policy_revision.checked_add(1).ok_or("policy revision overflow")?
                    || usage.owner_id()!=&previous.owner_id || usage.consumer()!=&request.consumer || usage.purpose()!=&request.purpose
                    || usage.expires_at_unix_seconds()!=request.expires_at_unix_seconds
                    || !self.prepared.provenance.originals.iter().any(|old|usage.memory()==&old.memory) {
                    return Err("actual new policy differs from the complete signed source-session intent".into());
                }
                uses.push(usage.clone());
            }
            self.check_current()?;self.memory().current_anchor().await?;Ok(())
        }.await;
        let original_return=serde_json::json!({"schema":"hepta.readout-source-session.original-return.v2","session_id":self.prepared.session.as_str(),
            "original_evidence_id":self.original.evidence_id.as_str(),"signed_intent_sha256":Digest32::of_bytes(self.prepared.payload()).to_string(),
            "original_signature":self.original.signature.to_vec(),"original_model_sha256":self.prepared.provenance.model.to_string(),
            "original_native_dataset_sha256":self.prepared.provenance.freeze.receipt().snapshot.dataset_digest.to_string(),
            "grant_returns":grants.iter().map(|g|serde_json::json!({"returned":description(&g.returned),"archive_error":g.archive.as_ref().err().map(ToString::to_string)})).collect::<Vec<_>>(),
            "completed_grants":uses.len(),"expected_grants":self.prepared.requests.len(),"batch_error":result.as_ref().err().map(ToString::to_string),
            "elapsed_nanos":started.elapsed().as_nanos(),"scope":"new bounded Replay only; every use rechecks current owners",
            "training_steps":0,"selection":false,"adoption":"NO_ADOPTION"});
        let original_archive=(|| -> Result<()> {self.prepared.journal.completion(&serde_json::to_vec(&original_return)?)})();
        let admission=(|| -> Result<_> {
            result?;
            if let Err(error)=&original_archive {return Err(format!("source session original return archive failed: {error}").into());}
            Ok(IssuedReadoutSourceSessionV2 {session:self,uses})
        })();
        Ok(ReadoutSourceSessionIssueAttemptV2 {grants,original_return,original_archive,admission})
    }
}

impl IssuedReadoutSourceSessionV2<'_, '_> {
    /// Actual realm identity only; the live source scope still independently
    /// verifies each original policy/body and its current owner at use.
    pub(crate) fn require_decision_model_realm(&self,memory:&crate::research_learning_namespace::ResearchReadoutMemoryV1,
        session_id:&codex_hepta_types::StableId) -> Result<()> {
        let prepared=&self.session.prepared;let owner=&prepared.provenance.owner;
        if !std::sync::Arc::ptr_eq(self.session.memory(),&memory.memory) || &prepared.session!=session_id
            || prepared.consumer!=memory.consumer {return Err("actual original decision source session and Memory realm required".into());}
        prepared.parent.require_original_realm(memory,&owner.learning,&owner.clock)?;
        self.session.check_current()
    }
    pub(crate) fn artifact_digest(&self) -> Digest32 {self.session.prepared.provenance.artifact}
    pub(crate) fn model_digest(&self) -> Digest32 {self.session.prepared.provenance.model}
    pub(crate) fn native_dataset_digest(&self) -> Digest32 {self.session.prepared.provenance.freeze.receipt().snapshot.dataset_digest}
    pub(crate) fn preparation_elapsed_nanos(&self) -> u128 {self.session.prepared.preparation_nanos()}
    pub(crate) fn original_evidence(&self) -> &codex_hepta_learning_ledger::SignedLearningEvidenceV1 {&self.session.original}
}
