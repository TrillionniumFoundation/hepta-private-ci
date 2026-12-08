//! Closed reconstruction of original session facts. Current reuse and a NEW
//! successor's historical input have distinct entry checks. Neither returns a
//! current authorization; the consumer must separately admit a live signature.
use super::*;
use super::source_originals::SourceSessionOriginalsV2;

#[derive(Clone,Copy)]
pub(super) enum OriginalSessionRead {CurrentReuse,NewSuccessorHistory}

fn same_parent(original:&serde_json::Value,current:&serde_json::Value,signature_time:u64) -> Result<()> {
    let then=original["observed_unix_seconds"].as_u64().ok_or("original parent observation time absent")?;
    let now=current["observed_unix_seconds"].as_u64().ok_or("actual current parent time absent")?;
    let mut expected=current.clone();expected["observed_unix_seconds"]=serde_json::json!(then);
    if original!=&expected || then>signature_time/1000 || then>now {
        return Err("session reuse requires the exact same currently admitted full parent; no inferred successor".into());
    }Ok(())
}

impl RegisteredSoftwareOutcomeOwnerV1 {
    pub(super) async fn reconstruct_original_source_session<'a,'namespace>(self:&Arc<Self>,
        decoded:&DecodedFreshReadoutArtifactV1,parent:ReadoutSourceParentV2<'a,'namespace>,memory:&ResearchReadoutMemoryV1,
        pins:&ReadoutSourceSessionRecoveryPinsV2,purpose:OriginalSessionRead)
        -> Result<(PreparedReadoutSourceSessionV2<'a,'namespace>,SignedLearningEvidenceV1,SourceSessionOriginalsV2)> {
        if !Arc::ptr_eq(&self.memory,&memory.memory) {return Err("original actual Memory owner required for session reuse".into());}
        parent.require_original_realm(memory,&self.learning,&self.clock)?;
        let journal=parent.open_session(&pins.session_id)?;
        let original=SourceSessionOriginalsV2::read(&journal,pins)?;
        let payload=original.raw["PREPARED.json"].clone();
        let evidence=original.signature.original(&pins.session_id,&payload)?;
        // Current reuse checks the ordinary signature now. The distinct
        // successor-history route verifies original bytes at their original
        // issued time, then binds their signer to CURRENT native provenance
        // below. It never returns an admitted old session.
        self.learning.try_with_writer(|writer| -> Result<()> {
            writer.verifier().verify(LearningEvidenceRoleV1::Evaluator,&evidence,&payload,match purpose {
                OriginalSessionRead::CurrentReuse=>self.clock.now_unix_ms()?,OriginalSessionRead::NewSuccessorHistory=>evidence.issued_at })?;Ok(())
        })??;
        let provenance=self.prepare_original_readout_provenance_v2(decoded,&memory.consumer).await?;
        if parent.artifact_digest()!=provenance.artifact || parent.model_digest()!=provenance.model || parent.root()!=&provenance.root
            || parent.described_native_datasets()!=[provenance.freeze.receipt().snapshot.dataset_digest] {
            return Err("first explicit session reuse requires the same complete gen2 native parent".into());
        }
        let expires=original.prepared["new_expires_at_unix_seconds"].as_i64().ok_or("original session expiry absent")?;
        let prepared_at=original.prepared["prepared_at_original_unix_ms"].as_u64().ok_or("original session preparation time absent")?;
        let expires_ms=u64::try_from(expires)?.checked_mul(1000).ok_or("original session expiry overflow")?;
        if expires_ms<=prepared_at || expires_ms>prepared_at.checked_add(120_000).ok_or("original bounded window overflow")?
            || expires_ms>memory.original_source_authority_expiry().await? || expires_ms>parent.original_authority_expiry_ms()? {
            return Err("same original bounded source session no longer fits its actual owners".into());
        }
        let (predecessors,requests,descriptors)=original_policy_requests(&provenance,memory,expires)?;
        if requests.len()!=original.grants.len() {return Err("exact complete original source-session coverage required".into());}
        let current_parent=parent.current_description()?;
        same_parent(&original.prepared["artifact_parent_observation"],&current_parent,evidence.issued_at)?;
        same_parent(&original.reservation["initial_parent_observation"],&current_parent,evidence.issued_at)?;
        // This signed pre-issuance anchor is historical. The new actual current
        // cut can differ because NEXT granted rev2 and another task added rows.
        let then:codex_hepta_memory::CognitiveRecoveryAnchor=serde_json::from_value(original.prepared["observed_memory_anchor"].clone())?;
        let current_memory=self.memory.current_anchor().await?;
        if then.profile!=current_memory.profile || then.owner_agent_id!=current_memory.owner_agent_id || then.schema_digest!=current_memory.schema_digest {
            return Err("original signed Memory anchor belongs to another owner/schema".into());
        }
        let expected=serde_json::to_vec(&serde_json::json!({"schema":"hepta.fresh-readout.Replay-successor-intent.v2","session_id":pins.session_id.as_str(),
            "artifact_parent_observation":original.prepared["artifact_parent_observation"],"observed_memory_anchor":then,
            "original_artifact_sha256":provenance.artifact.to_string(),"original_readout_sha256":provenance.model.to_string(),
            "native_dataset_sha256":provenance.freeze.receipt().snapshot.dataset_digest.to_string(),"original_freeze_payload_sha256":provenance.freeze.payload_digest().to_string(),
            "complete_source_sha256":provenance.originals.iter().map(|v|Digest32::of_bytes(&v.complete_source).to_string()).collect::<Vec<_>>(),
            "original_Replay_uses_sha256":Digest32::of_bytes(&provenance.original_uses).to_string(),"exact_original_policies":descriptors,
            "parameter_scope":memory.parameter_scope(),"consumer":memory.consumer.agent_id().as_str(),"workspace":memory.consumer.workspace_sha256().as_str(),
            "new_expires_at_unix_seconds":expires,"prepared_at_original_unix_ms":prepared_at,
            "authorization":"new bounded source use only; no fit, selection or adoption","historical_signatures_renewed":false}))?;
        if expected!=payload || original.terminal["original_model_sha256"]!=provenance.model.to_string()
            || original.terminal["original_native_dataset_sha256"]!=provenance.freeze.receipt().snapshot.dataset_digest.to_string() {
            return Err("original complete signed intent differs from actual immutable parent/native sources".into());
        }
        let prepared=PreparedReadoutSourceSessionV2 {provenance,parent,journal,consumer:memory.consumer.clone(),predecessors,requests,
            session:pins.session_id.clone(),expires,prepared_at,payload,preparation_nanos:original.signature.preparation_elapsed_nanos};
        if matches!(purpose,OriginalSessionRead::NewSuccessorHistory) {
            // The original Dataset's opaque recorded proof already binds this
            // exact Evaluator to the actual currently trusted owner. Equality
            // is full principal + controller, not a caller role/name claim.
            prepared.check_parent_current()?;
            self.learning.try_with_writer(|writer| -> Result<()> {
                let now=self.clock.now_unix_ms()?;
                let old=writer.verifier().verify(LearningEvidenceRoleV1::Evaluator,&evidence,prepared.payload(),evidence.issued_at)?;
                prepared.provenance.freeze.revalidate_current_owner(writer,now)?;
                for proof in &prepared.provenance.proofs {proof.current(writer,now)?;}
                if now<evidence.issued_at || evidence.issued_at<prepared.prepared_at
                    || evidence.expires_at<u64::try_from(prepared.expires)?.checked_mul(1000).ok_or("original session expiry conversion overflow")?
                    || old.principal()!=prepared.provenance.freeze.principal()
                    || old.controller_id()!=prepared.provenance.freeze.controller_id() {
                    return Err("historical source-session fact is not from the same actual current native Evaluator".into());
                }
                Ok(())
            })??;
        }
        Ok((prepared,evidence,original))
    }
}
