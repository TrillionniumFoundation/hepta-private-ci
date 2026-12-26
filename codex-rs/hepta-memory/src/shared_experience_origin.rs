//! Owner-only historical source identity checks for a separately authorized
//! derived use. This module grants no Replay, ParentUse or model authority.

use super::SharedExperiencePurposeV1;
use super::SharedReplayConsumerBudgetV1;
use super::SharedReplayConsumerEntryV1;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError as E;
use crate::MemoryLifecycleState;
use crate::MemoryVerification;
use crate::StableMemoryId;
use crate::cognitive_store::unavailable;
use crate::cognitive_store::CognitiveCommitGate;
use crate::framing::frame_part;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;
use sha2::Digest;
use sha2::Sha256;
use sqlx::Row;
use std::collections::BTreeSet;
use std::time::Duration;
use std::time::Instant;

/// Descriptive identity only. Decoding this record never creates a live grant.
/// The separate derived-use issuer must authenticate its original live preview.
#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SharedReplayOriginV1 {
    sources: Vec<OriginSource>,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
struct OriginSource {
    owner_id: AgentId,
    policy_id: Sha256Digest,
    policy_revision: u64,
    consumer_agent_id: AgentId,
    consumer_workspace: Sha256Digest,
    parameter_scope: String,
    artifact_consumer: AgentId,
    original_policy_expiry: i64,
    memory_id: String,
    memory_revision: u64,
    memory_record_digest: Sha256Digest,
    citations_digest: Sha256Digest,
}

impl SharedReplayOriginV1 {
    pub fn require_owner_consumer(
        &self,
        owner: &AgentId,
        consumer: &crate::FederationConsumerAccess,
    ) -> Result<(), E> {
        if self.sources.is_empty()
            || self.sources.len() > 16
            || self.sources.iter().any(|source| {
                &source.owner_id != owner
                    || &source.consumer_agent_id != consumer.agent_id()
                    || &source.consumer_workspace != consumer.workspace_sha256()
                    || &source.artifact_consumer != owner
            })
        {
            return Err(E::AccessDenied("derived origin owner or consumer".into()));
        }
        Ok(())
    }

    pub fn original_policy_expiry(&self) -> Option<i64> {
        self.sources
            .iter()
            .map(|source| source.original_policy_expiry)
            .min()
    }
}

impl SharedReplayConsumerEntryV1 {
    /// Snapshot actual checked source identities while original Replay is live.
    /// No source text or borrowed current permission escapes this operation.
    pub fn snapshot_origin(&self) -> Result<SharedReplayOriginV1, E> {
        self.check_current()?;
        let sources = self
            .sources()
            .iter()
            .map(|source| {
                let usage = source.usage();
                let SharedExperiencePurposeV1::Replay {
                    parameter_scope,
                    artifact_consumer,
                } = usage.purpose()
                else {
                    return Err(E::AccessDenied("origin requires original Replay".into()));
                };
                Ok(OriginSource {
                    owner_id: usage.owner_id().clone(),
                    policy_id: usage.policy_id().clone(),
                    policy_revision: usage.policy_revision(),
                    consumer_agent_id: usage.consumer().agent_id().clone(),
                    consumer_workspace: usage.consumer().workspace_sha256().clone(),
                    parameter_scope: parameter_scope.clone(),
                    artifact_consumer: artifact_consumer.clone(),
                    original_policy_expiry: usage.expires_at_unix_seconds(),
                    memory_id: usage.memory().id.memory_id.as_str().to_owned(),
                    memory_revision: usage.memory().id.revision,
                    memory_record_digest: Sha256Digest::for_bytes(
                        &serde_json::to_vec(usage.memory()).map_err(unavailable)?,
                    ),
                    citations_digest: source.citations_digest().clone(),
                })
            })
            .collect::<Result<Vec<_>, E>>()?;
        self.check_current()?;
        Ok(SharedReplayOriginV1 { sources })
    }
}

/// Identity evidence under original SQL writer exclusion, not a permission.
pub struct CurrentSharedOriginMetadataV1<'a> {
    origin: &'a SharedReplayOriginV1,
    deadline: Instant,
    owner_gate: CognitiveCommitGate,
}

impl CurrentSharedOriginMetadataV1<'_> {
    pub fn origin(&self) -> &SharedReplayOriginV1 {
        self.origin
    }

    pub fn check_current(&self) -> Result<(), E> {
        self.owner_gate.require_open()?;
        if Instant::now() >= self.deadline {
            return Err(E::Unavailable("derived origin metadata deadline".into()));
        }
        Ok(())
    }
}

pub struct SharedOriginMetadataOutcomeV1<T> {
    pub outcome: T,
    pub metadata_postcheck: Result<(), E>,
}

/// Read only exact owner metadata under BEGIN IMMEDIATE. Original expiry is a
/// historical field here, never reinterpreted as live Replay. The caller must
/// supply a separate actual derived-purpose authority before any model use.
/// No raw source body is returned. The bounded callback must not await/reenter.
pub async fn with_current_shared_origin_metadata_v1<T>(
    store: &CognitiveStore,
    access: &CognitiveAccess,
    origin: &SharedReplayOriginV1,
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&CurrentSharedOriginMetadataV1<'_>) -> T,
) -> Result<SharedOriginMetadataOutcomeV1<T>, E> {
    let started = Instant::now();
    if access.agent_id() != store.owner_agent_id()
        || origin.sources.is_empty()
        || origin.sources.len() > 16
        || !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
    {
        return Err(E::Invalid("derived origin metadata bounds/owner".into()));
    }
    store.commit_gate.require_open()?;
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut tx = tokio::time::timeout_at(deadline.into(), store.begin_checkpoint_barrier())
        .await
        .map_err(|_| E::Unavailable("derived origin acquisition deadline".into()))??;
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut remaining = budget.maximum_content_bytes;
        read_current_metadata(store, &mut tx, access, origin, &mut remaining, deadline).await
    })
    .await
    .unwrap_or_else(|_| Err(E::Unavailable("derived origin read deadline".into())));
    let entry = match prepared {
        Ok(entry) => entry,
        Err(error) => {
            let _ = tx.rollback().await;
            return Err(error);
        }
    };
    if let Err(error) = entry.check_current() {
        let _ = tx.rollback().await;
        return Err(error);
    }
    let outcome = consume(&entry);
    let mut metadata_postcheck = entry.check_current();
    if let Err(error) = tx.rollback().await
        && metadata_postcheck.is_ok()
    {
        metadata_postcheck = Err(unavailable(error));
    }
    Ok(SharedOriginMetadataOutcomeV1 {
        outcome,
        metadata_postcheck,
    })
}

/// Internal shared admission for the distinct metadata + Replay pair. The
/// origin supplies identity only; this never supplies a derived-use lease.
pub(super) async fn read_current_metadata<'a>(
    store: &CognitiveStore,
    tx: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    access: &CognitiveAccess,
    origin: &'a SharedReplayOriginV1,
    remaining: &mut u64,
    deadline: Instant,
) -> Result<CurrentSharedOriginMetadataV1<'a>, E> {
    if access.agent_id() != store.owner_agent_id()
        || origin.sources.is_empty()
        || origin.sources.len() > 16
    {
        return Err(E::Invalid("derived origin metadata bounds/owner".into()));
    }
    store.commit_gate.require_open()?;
    let mut policies = BTreeSet::new();
    for source in &origin.sources {
        if source.owner_id != *store.owner_agent_id() || !policies.insert(source.policy_id.as_str())
        {
            return Err(E::AccessDenied(
                "derived origin source owner/duplicate".into(),
            ));
        }
        check_source(store, tx, access, source, remaining).await?;
    }
    let entry = CurrentSharedOriginMetadataV1 {
        origin,
        deadline,
        owner_gate: store.commit_gate.clone(),
    };
    entry.check_current()?;
    Ok(entry)
}

impl SharedReplayOriginV1 {
    pub(super) fn source_count(&self) -> usize {
        self.sources.len()
    }
}

async fn check_source(
    store: &CognitiveStore,
    tx: &mut sqlx::Transaction<'_, sqlx::Sqlite>,
    access: &CognitiveAccess,
    source: &OriginSource,
    remaining: &mut u64,
) -> Result<(), E> {
    let policy = sqlx::query(
        "SELECT * FROM shared_experience_use_events WHERE policy_id = ? ORDER BY revision DESC LIMIT 1")
        .bind(source.policy_id.as_str()).fetch_optional(&mut **tx).await.map_err(unavailable)?
        .ok_or_else(|| E::AccessDenied("derived origin policy unavailable".into()))?;
    let strings = [
        ("consumer_agent_id", source.consumer_agent_id.as_str()),
        (
            "consumer_workspace_sha256",
            source.consumer_workspace.as_str(),
        ),
        ("purpose", "replay"),
        ("parameter_scope", source.parameter_scope.as_str()),
        ("artifact_consumer_id", source.artifact_consumer.as_str()),
        ("memory_id", source.memory_id.as_str()),
    ];
    for (column, expected) in strings {
        if policy.try_get::<String, _>(column).map_err(unavailable)? != expected {
            return Err(E::AccessDenied("derived origin policy changed".into()));
        }
    }
    if policy.try_get::<i64, _>("revoked").map_err(unavailable)? != 0
        || u64::try_from(policy.try_get::<i64, _>("revision").map_err(unavailable)?)
            .map_err(unavailable)?
            != source.policy_revision
        || u64::try_from(
            policy
                .try_get::<i64, _>("memory_revision")
                .map_err(unavailable)?,
        )
        .map_err(unavailable)?
            != source.memory_revision
        || policy
            .try_get::<i64, _>("expires_at")
            .map_err(unavailable)?
            != source.original_policy_expiry
    {
        return Err(E::AccessDenied(
            "derived origin policy revoked or changed".into(),
        ));
    }
    let memory_id = StableMemoryId::parse(&source.memory_id).map_err(E::Invalid)?;
    let length: i64 = sqlx::query_scalar(
        "SELECT length(CAST(r.content AS BLOB)) FROM memory_heads h JOIN memory_revisions r
         ON r.memory_id=h.memory_id AND r.revision=h.revision WHERE h.memory_id=? AND h.revision=?",
    )
    .bind(memory_id.as_str())
    .bind(i64::try_from(source.memory_revision).map_err(unavailable)?)
    .fetch_optional(&mut **tx)
    .await
    .map_err(unavailable)?
    .ok_or_else(|| E::Conflict("derived origin Memory head changed".into()))?;
    if !(1..=crate::cognitive_model::MAX_MEMORY_BYTES as i64).contains(&length) {
        return Err(E::Corrupt("derived origin Memory bounds".into()));
    }
    *remaining = remaining
        .checked_sub(length as u64)
        .ok_or_else(|| E::Invalid("derived origin content budget".into()))?;
    let memory = store.latest_memory_tx(tx, access, &memory_id).await?;
    if memory.id.revision != source.memory_revision
        || memory.lifecycle != MemoryLifecycleState::Active
        || memory.verification != MemoryVerification::Verified
        || memory.scope != CognitiveScope::AgentPrivate
        || memory.content_sha256.as_str()
            != policy
                .try_get::<String, _>("content_sha256")
                .map_err(unavailable)?
        || Sha256Digest::for_bytes(&serde_json::to_vec(&memory).map_err(unavailable)?)
            != source.memory_record_digest
        || memory.citations.is_empty()
        || memory.citations.len() > 32
    {
        return Err(E::Conflict(
            "derived origin Memory changed or withdrawn".into(),
        ));
    }
    let mut digest = Sha256::new();
    frame_part(&mut digest, b"hepta.shared-replay.citations.v1");
    for id in &memory.citations {
        let size: i64 = sqlx::query_scalar(
            "SELECT length(content) FROM source_ledger WHERE source_id=? AND source_revision=?",
        )
        .bind(id.source_id.as_str())
        .bind(i64::try_from(id.revision).map_err(unavailable)?)
        .fetch_optional(&mut **tx)
        .await
        .map_err(unavailable)?
        .ok_or_else(|| E::Corrupt("derived origin citation unavailable".into()))?;
        if !(1..=crate::cognitive_model::MAX_SOURCE_BYTES as i64).contains(&size) {
            return Err(E::Corrupt("derived origin citation bounds".into()));
        }
        *remaining = remaining
            .checked_sub(size as u64)
            .ok_or_else(|| E::Invalid("derived origin citation budget".into()))?;
        let citation = store.read_citation_tx(tx, access, id).await?;
        if citation.scope != memory.scope {
            return Err(E::Corrupt("derived origin citation scope".into()));
        }
        let metadata = serde_json::to_vec(&(
            &citation.id,
            &citation.scope,
            citation.kind,
            &citation.content_sha256,
            citation.content.len() as u64,
            citation.observed_at_unix_seconds,
        ))
        .map_err(unavailable)?;
        frame_part(&mut digest, &metadata);
    }
    if Sha256Digest::from_sha256_output(digest.finalize()) != source.citations_digest {
        return Err(E::Conflict("derived origin citations changed".into()));
    }
    Ok(())
}

#[cfg(test)]
#[path = "shared_experience_origin_tests.rs"]
mod tests;

#[cfg(unix)]
#[path = "shared_experience_origins.rs"]
mod aggregate;
#[cfg(unix)]
pub use aggregate::SharedOriginsMetadataOutcomeV1;
#[cfg(unix)]
pub use aggregate::with_current_shared_origins_metadata_v1;
