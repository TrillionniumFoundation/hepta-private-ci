//! A new explicit authorization after a complete original V2 source session.
//! Old ordinary evidence and Replay expiry remain history; this is never a
//! recovery/renewal of an old token. Real SQL must still verify and append the
//! exact immediate predecessor before any new Replay scope can be constructed.
use super::*;
use super::source_history::OriginalSessionRead;

impl RegisteredSoftwareOutcomeOwnerV1 {
    /// The current implementation accepts an original complete V2 session
    /// over the same gen2 parent. It deliberately rejects V3/other profiles
    /// until their complete lineage has a separately implemented decoder.
    pub(crate) async fn prepare_readout_source_successor_v3<'a,'namespace>(self:&Arc<Self>,
        decoded:&DecodedFreshReadoutArtifactV1,parent:ReadoutSourceParentV2<'a,'namespace>,memory:&ResearchReadoutMemoryV1,
        prior:&ReadoutSourceSessionRecoveryPinsV2,session:StableId,lifetime_seconds:u64)
        -> Result<PreparedReadoutSourceSessionV2<'a,'namespace>> {
        let started=std::time::Instant::now();
        if session==prior.session_id || !(1..=120).contains(&lifetime_seconds) {
            return Err("a distinct explicit bounded source-successor session is required".into());
        }
        let (previous,evidence,original)=self.reconstruct_original_source_session(decoded,parent,memory,prior,
            OriginalSessionRead::NewSuccessorHistory).await?;
        let source_expiry=memory.original_source_authority_expiry().await?;
        let now=self.clock.now_unix_ms()?;
        let expiry=now.checked_add(lifetime_seconds*1000).ok_or("new source-successor expiry overflow")?
            .min(source_expiry).min(previous.parent.original_authority_expiry_ms()?);
        let expires=i64::try_from(expiry/1000)?;
        if expires<=previous.expires || expires<=i64::try_from(now/1000)? {
            return Err("original authorities leave no distinct later bounded source authorization".into());
        }
        let mut predecessors=Vec::new();let mut requests=Vec::new();let mut descriptions=Vec::new();
        for (index,((old,request),returned)) in previous.predecessors.iter().zip(&previous.requests).zip(&original.grants).enumerate() {
            let memory_record=previous.provenance.originals.iter().find(|source|source.memory.id.memory_id==request.memory_id
                && source.memory.id.revision==request.memory_revision).ok_or("complete predecessor source Memory is absent")?;
            let revision=old.policy_revision.checked_add(1).ok_or("original source policy revision overflow")?;
            let expected=serde_json::json!({"policy_id":old.policy_id.as_str(),"policy_revision":revision,"owner":old.owner_id.as_str(),
                "consumer":request.consumer.agent_id().as_str(),"workspace":request.consumer.workspace_sha256().as_str(),
                "expires_at_unix_seconds":request.expires_at_unix_seconds,"memory":memory_record.memory});
            if returned["operation_sha256"]!=successor_operation(previous.payload(),&evidence,index)?.as_str()
                || returned["original_return"]!=expected || request.expires_at_unix_seconds!=previous.expires {
                return Err("complete successful original session does not bind its exact returned policy".into());
            }
            // These are exact historical pins, not current SharedExperienceUse.
            // The owner transaction checks every field and actual latest/MAX,
            // and refuses any tombstone before appending this new revision.
            predecessors.push(SharedReplayPredecessorV1 {policy_id:old.policy_id.clone(),policy_revision:revision,
                owner_id:old.owner_id.clone(),original_request:request.clone(),content_sha256:memory_record.memory.content_sha256.clone()});
            requests.push(SharedExperienceGrantV1 {expires_at_unix_seconds:expires,..request.clone()});
            descriptions.push(expected);
        }
        if requests.len()!=previous.requests.len() || requests.len()!=original.grants.len() {
            return Err("complete exact predecessor policy coverage is required".into());
        }
        let journal=previous.parent.reserve_session(&session)?;
        let read_manifest=original.raw.iter().map(|(name,bytes)|serde_json::json!({"name":name,"bytes":bytes.len(),"sha256":Digest32::of_bytes(bytes).to_string()})).collect::<Vec<_>>();
        let observed_parent=previous.parent.current_description()?;let observed_memory=self.memory.current_anchor().await?;
        let provenance=previous.provenance;let parent=previous.parent;
        let payload=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.Replay-successor-intent.v3","session_id":session.as_str(),
            "predecessor_session_id":prior.session_id.as_str(),"predecessor_signed_intent_sha256":prior.signed_intent_sha256.to_string(),
            "predecessor_original_return_sha256":prior.original_return_sha256.to_string(),"predecessor_complete_originals":read_manifest,
            "predecessor_policy_status":"original returned descriptions; actual latest/MAX and all revocation history must pass the new SQL transaction",
            "artifact_parent_observation":observed_parent,"observed_memory_anchor":observed_memory,
            "original_artifact_sha256":provenance.artifact.to_string(),"original_readout_sha256":provenance.model.to_string(),
            "native_dataset_sha256":provenance.freeze.receipt().snapshot.dataset_digest.to_string(),"original_freeze_payload_sha256":provenance.freeze.payload_digest().to_string(),
            "complete_source_sha256":provenance.originals.iter().map(|v|Digest32::of_bytes(&v.complete_source).to_string()).collect::<Vec<_>>(),
            "exact_predecessor_policies":descriptions,"parameter_scope":memory.parameter_scope(),"consumer":memory.consumer.agent_id().as_str(),
            "workspace":memory.consumer.workspace_sha256().as_str(),"new_expires_at_unix_seconds":expires,"prepared_at_original_unix_ms":now,
            "authorization":"new explicit bounded successor only; historical source evidence is not a current-use token","historical_signatures_renewed":false}))?;
        if payload.len()>1024*1024 {return Err("bounded full source-successor intent required".into());}
        for (name,bytes) in &original.raw {journal.predecessor_original(name,bytes)?;}
        journal.prepared(&payload)?;
        Ok(PreparedReadoutSourceSessionV2 {provenance,parent,journal,consumer:memory.consumer.clone(),predecessors,requests,
            session,expires,prepared_at:now,payload,preparation_nanos:started.elapsed().as_nanos()})
    }
}
