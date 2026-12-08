//! Storage primitive for explicit same-owner retention. These records are data,
//! never current Replay tokens. The host must independently authorize retention,
//! retain the actual SQL return, finish its external CURRENT cut, and authorize
//! every later use through a separate closed retention profile.
use super::*;
use crate::{CognitiveScope, LedgerSourceKind, MemoryDraft, MemoryRevisionDraft, SourceCitationRecord, SourceDraft};
use serde::{Deserialize, Serialize};
use std::collections::BTreeSet;

const HISTORY: &str = "hepta.memory.retained-replay-history.v1";
const AVAILABILITY: &str = "hepta.memory.retention-availability.v1";
#[path="shared_retained_source.rs"]
mod retained_source;
pub use retained_source::RetainedReplaySourceV1;
#[path="shared_retained_consumer.rs"]
mod retained_consumer;
pub use retained_consumer::{RetainedReplayConsumerEntryV1,RetainedReplayConsumerOutcomeV1};

/// Descriptive input, not authorization. The host binds these complete bytes
/// to its NEW retention-operation lease; the old seven-operation lease cannot.
pub struct RetainedReplayRequestV1 {
    pub operation_key: String,
    pub authorization_record: Vec<u8>,
    pub retain_until_unix_seconds: i64,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct RetainedReplayPinV1 {
    pub memory_id: String,
    pub memory_revision: u64,
    pub availability_sha256: Sha256Digest,
    pub history_sha256: Sha256Digest,
}

/// Whole original storage return. Even a successful read is only a historical
/// inspection; it is not a live source scope and cannot replace owner authority.
pub struct RetainedReplayRecordV1 {
    availability: MemoryRevisionRecord,
    history: SourceCitationRecord,
    sources: Vec<RetainedReplaySourceV1>,
}
impl RetainedReplayRecordV1 {
    pub fn availability(&self) -> &MemoryRevisionRecord { &self.availability }
    pub fn history(&self) -> &SourceCitationRecord { &self.history }
    /// Descriptive original source identities, never renewed Replay grants.
    pub fn sources(&self) -> &[RetainedReplaySourceV1] { &self.sources }
    pub fn pin(&self) -> Result<RetainedReplayPinV1,CognitiveStoreError> {
        Ok(RetainedReplayPinV1 { memory_id:self.availability.id.memory_id.as_str().into(),
            memory_revision:self.availability.id.revision,
            availability_sha256:Sha256Digest::for_bytes(&serde_json::to_vec(&self.availability).map_err(unavailable)?),
            history_sha256:self.history.content_sha256.clone() })
    }
}

/// A prepared SQL result survives commit uncertainty and post-expiry. Only an
/// Ok commit is an ACK; only the host's successful cut can make it recoverable.
pub struct RetainedReplayCommitV1 {
    pub prepared: RetainedReplayRecordV1,
    pub commit: Result<(), CognitiveStoreError>,
    pub original_source_postcheck: Result<(), CognitiveStoreError>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct Index {
    schema:String, owner_id:AgentId, policies:Vec<Sha256Digest>, history_sha256:Sha256Digest,
    authorization_sha256:Sha256Digest, captured_at_unix_seconds:i64, retain_until_unix_seconds:i64,
}
// All twelve immutable columns, in their declared SQLite order. There is no
// synthetic issued_at: the original policy table never recorded that field.
type PolicyRow = (String,i64,i64,String,i64,String,String,String,String,String,String,i64);
#[derive(Serialize)]
struct Original {
    policy_rows:Vec<PolicyRow>, memory:MemoryRevisionRecord, memory_recorded_at_unix_seconds:i64,
    citations:Vec<(SourceCitationRecord,i64)>,
}
#[derive(Serialize)]
struct History<'a> {
    schema:&'a str, owner_id:&'a AgentId, authorization_record:&'a [u8],
    captured_at_unix_seconds:i64, originals:&'a [Original],
}
#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct HistoryRead {
    schema:String, owner_id:AgentId, authorization_record:Vec<u8>,
    captured_at_unix_seconds:i64, originals:Vec<serde_json::Value>,
}

impl CognitiveStore {
    /// One BEGIN IMMEDIATE checks actual current Replay, full citations and no
    /// historical revocation, then writes immutable H plus a distinct A record.
    /// No original Memory/grant is revised; no U or learned parameter is issued.
    /// This low-level method requires the host's explicit retention admission.
    pub async fn retain_current_replay_history_v1(&self, owner:&CognitiveAccess,
        expected:&[SharedExperienceUseV1], request:&RetainedReplayRequestV1,
    ) -> Result<RetainedReplayCommitV1,CognitiveStoreError> {
        self.authorize(owner,&CognitiveScope::AgentPrivate)?;
        crate::cognitive_store::validate_key(&request.operation_key,"retention operation")?;
        let at=now()?;
        if expected.is_empty() || expected.len()>16 || request.authorization_record.is_empty()
            || request.authorization_record.len()>16*1024 || request.retain_until_unix_seconds<=at
            || request.retain_until_unix_seconds.saturating_sub(at)>3600 {
            return Err(CognitiveStoreError::Invalid("retention bounds".into()));
        }
        let mut policies=BTreeSet::new();
        for usage in expected {
            if usage.owner_id()!=self.owner_agent_id() || usage.memory().scope!=CognitiveScope::AgentPrivate
                || !matches!(usage.purpose(),SharedExperiencePurposeV1::Replay {..})
                || !policies.insert(usage.policy_id().clone()) {
                return Err(CognitiveStoreError::AccessDenied("retention owner/purpose/duplicate policy".into()));
            }
        }
        let mut tx=self.pool.begin_with("BEGIN IMMEDIATE").await.map_err(unavailable)?;
        let mut originals=Vec::with_capacity(expected.len());
        let mut original_bytes=0usize;
        for usage in expected {
            let row=self.read_shared_policy_tx(&mut tx,usage.consumer(),usage.policy_id(),usage.purpose()).await?;
            let actual=self.read_shared_memory_tx(&mut tx,usage.consumer(),usage.policy_id(),usage.purpose(),row).await?;
            if actual!=*usage { return Err(CognitiveStoreError::Conflict("retention current source differs".into())); }
            let original=self.retention_original_tx(&mut tx,owner,usage.policy_id()).await?;
            original_bytes+=serde_json::to_vec(&original).map_err(unavailable)?.len();
            if original_bytes>crate::cognitive_model::MAX_SOURCE_BYTES {return Err(CognitiveStoreError::Invalid("complete retention source budget".into()));}
            originals.push(original);
        }
        let captured=now()?;
        for usage in expected { usage.revalidate_time_window(captured)?; }
        let bytes=serde_json::to_vec(&History {schema:HISTORY,owner_id:self.owner_agent_id(),
            authorization_record:&request.authorization_record,captured_at_unix_seconds:captured,originals:&originals}).map_err(unavailable)?;
        if bytes.len()>crate::cognitive_model::MAX_SOURCE_BYTES {
            return Err(CognitiveStoreError::Invalid("complete retention history exceeds 1 MiB".into()));
        }
        let index=Index {schema:AVAILABILITY.into(),owner_id:self.owner_agent_id().clone(),
            policies:expected.iter().map(|u|u.policy_id().clone()).collect(),history_sha256:Sha256Digest::for_bytes(&bytes),
            authorization_sha256:Sha256Digest::for_bytes(&request.authorization_record),captured_at_unix_seconds:captured,
            retain_until_unix_seconds:request.retain_until_unix_seconds};
        let source=self.append_source_tx(&mut tx,owner,&SourceDraft {scope:CognitiveScope::AgentPrivate,
            kind:LedgerSourceKind::ExplicitMemoryDirective,event_key:request.operation_key.clone(),content:bytes,
            observed_at_unix_seconds:captured}).await?;
        let availability=self.create_memory_revision_tx(&mut tx,owner,&MemoryDraft {stable_key:request.operation_key.clone(),
            revision:MemoryRevisionDraft {scope:CognitiveScope::AgentPrivate,content:serde_json::to_string(&index).map_err(unavailable)?,
                verification:MemoryVerification::Verified,lifecycle:MemoryLifecycleState::Active,valid_from_unix_seconds:captured,
                valid_to_unix_seconds:Some(request.retain_until_unix_seconds),citations:vec![source.clone()]}}).await?;
        self.publish_legacy_zero_fact_projection_tx(&mut tx,&availability).await?;
        let history=self.read_citation_tx(&mut tx,owner,&source).await?;
        let sources=originals.iter().map(|original|original.retained_source(self.owner_agent_id())).collect::<Result<_,_>>()?;
        for usage in expected { usage.revalidate_time_window(now()?)?; }
        let commit=tx.commit().await.map_err(unavailable);
        let original_source_postcheck=now().and_then(|at|expected.iter().try_for_each(|u|u.revalidate_time_window(at)));
        Ok(RetainedReplayCommitV1 {prepared:RetainedReplayRecordV1 {availability,history,sources},commit,original_source_postcheck})
    }

    /// Same-store historical inspection, never current use. Expiry of original
    /// Replay/Memory is deliberately historical here; every original row, head,
    /// citation and revocation dependency must still equal the retained bytes.
    /// The separate A window must remain active. Host CURRENT/U remain external.
    pub async fn inspect_retained_replay_history_v1(&self,owner:&CognitiveAccess,pin:&RetainedReplayPinV1)
        -> Result<RetainedReplayRecordV1,CognitiveStoreError> {
        self.authorize(owner,&CognitiveScope::AgentPrivate)?;
        let mut tx=self.pool.begin().await.map_err(unavailable)?;
        let record=self.retained_replay_history_tx(&mut tx,owner,pin).await?;
        tx.commit().await.map_err(unavailable)?;
        if !valid_memory(record.availability(),now()?) {return Err(CognitiveStoreError::AccessDenied("retention A expired during inspection".into()));}
        Ok(record)
    }
    // Shared by historical inspection and the real held-transaction entry.
    async fn retained_replay_history_tx(&self,tx:&mut Transaction<'_,Sqlite>,owner:&CognitiveAccess,pin:&RetainedReplayPinV1)
        -> Result<RetainedReplayRecordV1,CognitiveStoreError> {
        self.authorize(owner,&CognitiveScope::AgentPrivate)?;
        let id=StableMemoryId::try_from(pin.memory_id.as_str()).map_err(CognitiveStoreError::Invalid)?;
        let availability=self.latest_memory_tx(tx,owner,&id).await?;
        if pin.memory_revision!=1 || availability.id.revision!=pin.memory_revision
            || Sha256Digest::for_bytes(&serde_json::to_vec(&availability).map_err(unavailable)?)!=pin.availability_sha256
            || availability.scope!=CognitiveScope::AgentPrivate || !valid_memory(&availability,now()?) || availability.citations.len()!=1 {
            return Err(CognitiveStoreError::AccessDenied("retention A changed/withdrawn/expired".into()));
        }
        let index:Index=serde_json::from_str(&availability.content).map_err(unavailable)?;
        let unique:BTreeSet<_>=index.policies.iter().collect();
        if index.schema!=AVAILABILITY || index.owner_id!=*self.owner_agent_id() || index.policies.is_empty()
            || index.policies.len()>16 || unique.len()!=index.policies.len() || index.history_sha256!=pin.history_sha256
            || index.retain_until_unix_seconds.saturating_sub(index.captured_at_unix_seconds)>3600
            || availability.valid_from_unix_seconds!=index.captured_at_unix_seconds
            || availability.valid_to_unix_seconds!=Some(index.retain_until_unix_seconds)
            || serde_json::to_string(&index).map_err(unavailable)?!=availability.content {
            return Err(CognitiveStoreError::Corrupt("retention A identity".into()));
        }
        let history=self.read_citation_tx(tx,owner,&availability.citations[0]).await?;
        let header:HistoryRead=serde_json::from_slice(&history.content).map_err(unavailable)?;
        if history.content_sha256!=pin.history_sha256 || history.scope!=CognitiveScope::AgentPrivate
            || history.kind!=LedgerSourceKind::ExplicitMemoryDirective || history.observed_at_unix_seconds!=index.captured_at_unix_seconds
            || header.schema!=HISTORY || header.owner_id!=index.owner_id || header.captured_at_unix_seconds!=index.captured_at_unix_seconds
            || header.authorization_record.is_empty() || header.authorization_record.len()>16*1024
            || header.originals.len()!=index.policies.len() || Sha256Digest::for_bytes(&header.authorization_record)!=index.authorization_sha256 {
            return Err(CognitiveStoreError::Corrupt("retention H identity".into()));
        }
        let mut originals=Vec::with_capacity(index.policies.len());
        let mut original_bytes=0usize;
        for policy in &index.policies {
            let original=self.retention_original_tx(tx,owner,policy).await?;
            if !valid_memory(&original.memory,index.captured_at_unix_seconds)
                || original.policy_rows.last().is_none_or(|row|row.11<=index.captured_at_unix_seconds) {
                return Err(CognitiveStoreError::Corrupt("retention capture was outside original source window".into()));
            }
            original_bytes+=serde_json::to_vec(&original).map_err(unavailable)?.len();
            if original_bytes>crate::cognitive_model::MAX_SOURCE_BYTES {return Err(CognitiveStoreError::Corrupt("retention source budget".into()));}
            originals.push(original);
        }
        let rebuilt=serde_json::to_vec(&History {schema:HISTORY,owner_id:self.owner_agent_id(),authorization_record:&header.authorization_record,
            captured_at_unix_seconds:index.captured_at_unix_seconds,originals:&originals}).map_err(unavailable)?;
        if rebuilt!=history.content { return Err(CognitiveStoreError::Conflict("retained original dependency changed".into())); }
        let sources=originals.iter().map(|original|original.retained_source(self.owner_agent_id())).collect::<Result<_,_>>()?;
        Ok(RetainedReplayRecordV1 {availability,history,sources})
    }

    async fn retention_original_tx(&self,tx:&mut Transaction<'_,Sqlite>,owner:&CognitiveAccess,key:&Sha256Digest)
        -> Result<Original,CognitiveStoreError> {
        let rows:Vec<PolicyRow>=sqlx::query_as("SELECT policy_id,revision,revoked,memory_id,memory_revision,content_sha256,consumer_agent_id,consumer_workspace_sha256,purpose,parameter_scope,artifact_consumer_id,expires_at FROM shared_experience_use_events WHERE policy_id=? ORDER BY revision LIMIT 1026")
            .bind(key.as_str()).fetch_all(&mut **tx).await.map_err(unavailable)?;
        if rows.is_empty() || rows.len()>1024 || rows.iter().any(|row|row.2!=0 || row.8!="replay") {
            return Err(CognitiveStoreError::AccessDenied("retention original policy missing/revoked".into()));
        }
        let last=rows.last().ok_or_else(||CognitiveStoreError::Corrupt("retention policy head".into()))?;
        let id=StableMemoryId::try_from(last.3.as_str()).map_err(CognitiveStoreError::Corrupt)?;
        let memory=self.latest_memory_tx(tx,owner,&id).await?;
        if memory.scope!=CognitiveScope::AgentPrivate || memory.lifecycle!=MemoryLifecycleState::Active || memory.verification!=MemoryVerification::Verified
            || i64::try_from(memory.id.revision).map_err(unavailable)?!=last.4 || memory.content_sha256.as_str()!=last.5 {
            return Err(CognitiveStoreError::Conflict("retention original Memory changed/withdrawn".into()));
        }
        let memory_recorded_at_unix_seconds=sqlx::query_scalar("SELECT recorded_at_unix_seconds FROM memory_revisions WHERE memory_id=? AND revision=?")
            .bind(id.as_str()).bind(last.4).fetch_one(&mut **tx).await.map_err(unavailable)?;
        let sizes:Vec<Option<i64>>=sqlx::query_scalar("SELECT length(s.content) FROM memory_citations c LEFT JOIN source_ledger s ON s.source_id=c.source_id AND s.source_revision=c.source_revision WHERE c.memory_id=? AND c.memory_revision=? ORDER BY c.ordinal LIMIT 33")
            .bind(id.as_str()).bind(last.4).fetch_all(&mut **tx).await.map_err(unavailable)?;
        if sizes.is_empty() || sizes.len()>32 || sizes.iter().any(|n|n.is_none_or(|n|!(1..=crate::cognitive_model::MAX_SOURCE_BYTES as i64).contains(&n)))
            || sizes.iter().map(|n|n.unwrap_or(0) as u64).sum::<u64>()+memory.content.len() as u64>crate::cognitive_model::MAX_SOURCE_BYTES as u64 {
            return Err(CognitiveStoreError::Invalid("complete retention citation budget".into()));
        }
        let mut citations=Vec::with_capacity(memory.citations.len());
        for id in &memory.citations {
            let citation=self.read_citation_tx(tx,owner,id).await?;
            if citation.scope!=memory.scope {return Err(CognitiveStoreError::Corrupt("retention citation scope".into()));}
            let recorded_at=sqlx::query_scalar("SELECT recorded_at_unix_seconds FROM source_ledger WHERE source_id=? AND source_revision=?")
                .bind(id.source_id.as_str()).bind(i64::try_from(id.revision).map_err(unavailable)?).fetch_one(&mut **tx).await.map_err(unavailable)?;
            citations.push((citation,recorded_at));
        }
        Ok(Original {policy_rows:rows,memory,memory_recorded_at_unix_seconds,citations})
    }
}

#[cfg(test)]
#[path="shared_experience_retention_tests.rs"]
mod tests;
