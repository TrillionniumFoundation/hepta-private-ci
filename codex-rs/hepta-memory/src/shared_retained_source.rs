//! Original source data reconstructed from actual SQL, not a renewed use.
use super::*;

pub struct RetainedReplaySourceV1 {
    identity:(Sha256Digest,u64,Sha256Digest),memory:MemoryRevisionRecord,
    consumer:FederationConsumerAccess,purpose:SharedExperiencePurposeV1,citations_digest:Sha256Digest,
}
impl RetainedReplaySourceV1 {
    pub fn identity(&self) -> &(Sha256Digest,u64,Sha256Digest) {&self.identity}
    pub fn memory(&self) -> &MemoryRevisionRecord {&self.memory}
    pub fn consumer(&self) -> &FederationConsumerAccess {&self.consumer}
    pub fn purpose(&self) -> &SharedExperiencePurposeV1 {&self.purpose}
    pub fn citations_digest(&self) -> &Sha256Digest {&self.citations_digest}
}
impl SharedExperienceUseV1 {
    /// Pure full-original identity. Neither the digest nor this receipt is a
    /// current permission; normal Replay still checks its original expiry.
    pub fn retention_identity_v1(&self) -> Result<(Sha256Digest,u64,Sha256Digest),CognitiveStoreError> {
        let SharedExperiencePurposeV1::Replay {parameter_scope,artifact_consumer}=&self.purpose else {
            return Err(CognitiveStoreError::Invalid("retention requires original Replay purpose".into()));
        };
        let raw=serde_json::to_vec(&("hepta.host.retention.original-use.v1",&self.owner_id,&self.policy_id,self.policy_revision,
            self.consumer.agent_id(),self.consumer.workspace_sha256(),parameter_scope,artifact_consumer,self.expires_at_unix_seconds,&self.memory)).map_err(unavailable)?;
        Ok((self.policy_id.clone(),self.policy_revision,Sha256Digest::for_bytes(&raw)))
    }
}
impl Original {
    pub(super) fn retained_source(&self,owner:&AgentId) -> Result<RetainedReplaySourceV1,CognitiveStoreError> {
        let row=self.policy_rows.last().ok_or_else(||CognitiveStoreError::Corrupt("retention original policy absent".into()))?;
        let original=SharedExperienceUseV1 {owner_id:owner.clone(),policy_id:row.0.parse().map_err(unavailable)?,
            policy_revision:u64::try_from(row.1).map_err(unavailable)?,
            consumer:FederationConsumerAccess::new(AgentId::parse(&row.6).map_err(unavailable)?,row.7.parse().map_err(unavailable)?),
            purpose:SharedExperiencePurposeV1::Replay {parameter_scope:row.9.clone(),artifact_consumer:AgentId::parse(&row.10).map_err(unavailable)?},
            expires_at_unix_seconds:row.11,memory:self.memory.clone()};
        let identity=original.retention_identity_v1()?;
        let mut hash=Sha256::new();frame_part(&mut hash,b"hepta.shared-replay.citations.v1");
        for (citation,_) in &self.citations {
            let raw=serde_json::to_vec(&(&citation.id,&citation.scope,citation.kind,&citation.content_sha256,
                citation.content.len() as u64,citation.observed_at_unix_seconds)).map_err(unavailable)?;
            frame_part(&mut hash,&raw);
        }
        Ok(RetainedReplaySourceV1 {identity,memory:original.memory,consumer:original.consumer,purpose:original.purpose,
            citations_digest:Sha256Digest::from_sha256_output(hash.finalize())})
    }
}
