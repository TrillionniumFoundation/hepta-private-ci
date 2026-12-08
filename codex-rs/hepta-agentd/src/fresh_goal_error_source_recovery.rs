//! Reuse the exact still-current NEXT session, without signing, granting or
//! replaying any operation. Expired/partial/current-revision changes refuse.
use super::*;
use super::source_history::OriginalSessionRead;
use crate::registered_software_outcome::fresh::source_issue::IssuedReadoutSourceSessionV2;
use std::collections::BTreeMap;

pub(crate) struct RecoveredReadoutSourceSessionV2<'a,'namespace> {
    pub(crate) issued:IssuedReadoutSourceSessionV2<'a,'namespace>,
    originals:BTreeMap<String,Vec<u8>>,report:serde_json::Value,
}
impl RecoveredReadoutSourceSessionV2<'_, '_> {
    pub(crate) fn originals(&self) -> &BTreeMap<String,Vec<u8>> {&self.originals}
    pub(crate) fn report(&self) -> &serde_json::Value {&self.report}
}

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(crate) async fn recover_current_readout_source_session_v2<'a,'namespace>(self:&Arc<Self>,
        decoded:&DecodedFreshReadoutArtifactV1,parent:ReadoutSourceParentV2<'a,'namespace>,memory:&ResearchReadoutMemoryV1,
        pins:&ReadoutSourceSessionRecoveryPinsV2) -> Result<RecoveredReadoutSourceSessionV2<'a,'namespace>> {
        let started=std::time::Instant::now();
        let (prepared,evidence,original)=self.reconstruct_original_source_session(decoded,parent,memory,pins,OriginalSessionRead::CurrentReuse).await?;
        // Ordinary TTL and exact original Evaluator identity are checked again
        // after all original-byte/parent I/O, using the real original writer.
        let signed=self.learning.try_with_writer(|writer|prepared.admit(evidence,writer,self.clock.now_unix_ms()?))??;
        signed.check_current()?;
        let policy_pins=signed.prepared.predecessors.iter().map(|previous|Ok((previous.policy_id.clone(),previous.policy_revision.checked_add(1).ok_or("original successor revision overflow")?)))
            .collect::<Result<Vec<_>>>()?;
        let purpose=signed.prepared.requests.first().ok_or("source-session requests absent")?.purpose.clone();
        // Read the actual latest policies at the recorded returned revision.
        // This is the existing owner read, never a grant/append/renew route.
        let uses=self.memory.read_observed_goal_error_grants(&memory.consumer,&purpose,&policy_pins).await?;
        if uses.len()!=signed.prepared.requests.len() {return Err("current policy read omitted an original source-session grant".into());}
        for (index,((usage,returned),(previous,request))) in uses.iter().zip(&original.grants)
            .zip(signed.prepared.predecessors.iter().zip(&signed.prepared.requests)).enumerate() {
            let (_,_,_,operation)=signed.grant_material(self.memory.as_ref(),index)?;
            let description=serde_json::json!({"policy_id":usage.policy_id().as_str(),"policy_revision":usage.policy_revision(),"owner":usage.owner_id().as_str(),
                "consumer":usage.consumer().agent_id().as_str(),"workspace":usage.consumer().workspace_sha256().as_str(),
                "expires_at_unix_seconds":usage.expires_at_unix_seconds(),"memory":usage.memory()});
            if returned["operation_sha256"]!=operation.as_str() || returned["original_return"]!=description
                || usage.policy_id()!=&previous.policy_id || usage.policy_revision()!=policy_pins[index].1 || usage.owner_id()!=&previous.owner_id
                || usage.consumer()!=&request.consumer || usage.purpose()!=&request.purpose || usage.expires_at_unix_seconds()!=request.expires_at_unix_seconds
                || !signed.prepared.provenance.originals.iter().any(|source|usage.memory()==&source.memory) {
                return Err("exact successful source-session return differs from current SQLite policy; no fallback to revision one".into());
            }
        }
        signed.check_current()?;self.memory.current_anchor().await?;
        let read_manifest=original.raw.iter().map(|(name,bytes)|serde_json::json!({"name":name,"bytes":bytes.len(),"sha256":Digest32::of_bytes(bytes).to_string()})).collect::<Vec<_>>();
        let report=serde_json::json!({"schema":"hepta.readout-source-session.read-only-current-recovery.v2","session_id":pins.session_id.as_str(),
            "signed_intent_sha256":pins.signed_intent_sha256.to_string(),"original_return_sha256":pins.original_return_sha256.to_string(),
            "read_manifest":read_manifest,"actual_current_policy_revisions":uses.iter().map(|v|serde_json::json!({"policy":v.policy_id().as_str(),"revision":v.policy_revision()})).collect::<Vec<_>>(),
            "recovery_elapsed_nanos":started.elapsed().as_nanos(),"new_signatures":0,"new_grants":0,"ttl_extended":false,
            "old_operation_executed":false,"training_steps":0,"adoption":"NO_ADOPTION"});
        Ok(RecoveredReadoutSourceSessionV2 {issued:IssuedReadoutSourceSessionV2 {session:signed,uses},originals:original.raw,report})
    }
}
