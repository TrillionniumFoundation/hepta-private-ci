//! Current Replay entry while the original SQLite writers remain excluded.

use super::SharedExperiencePurposeV1;
use super::SharedExperienceUseV1;
use super::now;
use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError as E;
use crate::FederationConsumerAccess;
use crate::cognitive_model::MAX_MEMORY_BYTES;
use crate::cognitive_model::MAX_SOURCE_BYTES;
use crate::cognitive_store::CognitiveCommitGate;
use crate::cognitive_store::unavailable;
use crate::framing::frame_part;
use codex_hepta_contracts::Sha256Digest;
use sha2::Digest;
use sha2::Sha256;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;
use std::collections::BTreeSet;
use std::time::Duration;
use std::time::Instant;

/// One selected real owner database, with all its grants in one transaction.
/// References and expected receipts declare an intended use; they grant nothing.
/// The host must select the actual current store, including its recovery fence.
pub struct SharedReplayOwnerV1<'a> {
    pub store: &'a CognitiveStore,
    pub expected: &'a [SharedExperienceUseV1],
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct SharedReplayConsumerBudgetV1 {
    /// Sum of examined Memory text and full citation bytes, counted per grant.
    /// Metadata, caller-owned inputs, SQLite caches and callback allocation are
    /// not included. The accepted maximum is 16 MiB, with at most 16 grants.
    pub maximum_content_bytes: u64,
    /// Cooperative elapsed limit, including acquisition and reads, at most 30s.
    /// This cannot preempt a synchronous callback or the SQLite worker thread.
    pub maximum_elapsed_micros: u64,
}

/// Current Memory plus a commitment to its owner-validated citation metadata.
/// Referencing a source does not grant access to all that source's text: citation
/// bodies are checked inside the owner and never exposed through this entry.
/// This evidence is not permission to reuse it after the entry is released.
pub struct SharedReplaySourceEvidenceV1 {
    usage: SharedExperienceUseV1,
    citations_digest: Sha256Digest,
}

impl SharedReplaySourceEvidenceV1 {
    pub fn usage(&self) -> &SharedExperienceUseV1 {
        &self.usage
    }
    pub fn citations_digest(&self) -> &Sha256Digest {
        &self.citations_digest
    }
}

/// A non-Clone live borrow available only inside the synchronous consumer.
/// No decoder, public constructor or returned receipt can recreate this entry.
pub struct SharedReplayConsumerEntryV1 {
    sources: Vec<SharedReplaySourceEvidenceV1>,
    owner_gates: Vec<CognitiveCommitGate>,
    deadline: Instant,
}

impl SharedReplayConsumerEntryV1 {
    /// Sources are ordered by actual owner ID, then original policy ID.
    pub fn sources(&self) -> &[SharedReplaySourceEvidenceV1] {
        &self.sources
    }

    /// Check one exact original grant independently while this entry still
    /// excludes all source writers. The shared elapsed deadline and the actual
    /// wall clock are unchanged. An expired different grant does not suppress
    /// this inspection; callers must still require every declared grant.
    /// Every retained original pool generation must remain unfenced.
    pub fn check_source_current(
        &self,
        owner_id: &codex_hepta_contracts::AgentId,
        policy_id: &Sha256Digest,
    ) -> Result<(), E> {
        for gate in &self.owner_gates {
            gate.require_open()?;
        }
        if Instant::now() >= self.deadline {
            return Err(E::Unavailable("shared Replay consumer deadline".into()));
        }
        let source = self
            .sources
            .iter()
            .find(|source| {
                source.usage.owner_id() == owner_id && source.usage.policy_id() == policy_id
            })
            .ok_or_else(|| E::AccessDenied("shared Replay source selection".into()))?;
        source.usage.revalidate_time_window(now()?)
    }

    /// Recheck elapsed and wall-clock windows at an actual nested use boundary.
    /// SQLite excludes Memory/grant mutations until the whole callback returns.
    /// The same original pool generation must also remain unfenced.
    /// This does not grant ModelUpdate or interpret the parameter-scope string.
    pub fn check_current(&self) -> Result<(), E> {
        for gate in &self.owner_gates {
            gate.require_open()?;
        }
        if Instant::now() >= self.deadline {
            return Err(E::Unavailable("shared Replay consumer deadline".into()));
        }
        let at = now()?;
        for source in &self.sources {
            source.usage.revalidate_time_window(at)?;
        }
        Ok(())
    }
}

/// The callback ran exactly once. Its result is retained even when the final
/// time check or transaction release fails; such a failure is not proof of no
/// work and must not trigger an unjournaled retry. Success is not later authority.
pub struct SharedReplayConsumerOutcomeV1<T> {
    pub outcome: T,
    pub source_postcheck: Result<(), E>,
}

/// Revalidate every declared Replay grant and keep the original write locks
/// through one bounded synchronous consumer. Recall never enters this profile.
/// Owner batches must be unique; put repeated-owner grants in the same batch.
/// Acquisition follows owner ID order, independent of the caller's input order.
///
/// The authenticated local consumer and intended exact purpose come from the
/// host, not from Memory text. The consumer must independently bind actual rows,
/// parameter scope and ModelUpdate, and call `check_current` at that entry.
/// It must not reenter a held Memory writer, await, spawn work using this entry,
/// or rely on a timeout to interrupt synchronous work. A hard process deadline
/// remains the host's responsibility. Cancellation/panic drops transactions and
/// queues SQLite rollback; neither path asserts a hard release deadline. A host
/// cancelling after callback entry must preserve its original durable attempt
/// as UNKNOWN until that journal resolves it; this source API never journals it.
pub async fn with_shared_replay_sources_v1<T>(
    consumer: &FederationConsumerAccess,
    purpose: &SharedExperiencePurposeV1,
    owners: &[SharedReplayOwnerV1<'_>],
    budget: SharedReplayConsumerBudgetV1,
    consume: impl FnOnce(&SharedReplayConsumerEntryV1) -> T,
) -> Result<SharedReplayConsumerOutcomeV1<T>, E> {
    let started = Instant::now();
    if owners.is_empty()
        || owners.len() > 16
        || !(1..=16 * 1024 * 1024).contains(&budget.maximum_content_bytes)
        || !(1..=30_000_000).contains(&budget.maximum_elapsed_micros)
        || !matches!(purpose, SharedExperiencePurposeV1::Replay { .. })
    {
        return Err(E::Invalid("shared Replay consumer bounds/purpose".into()));
    }
    purpose.parts()?;
    let deadline = started + Duration::from_micros(budget.maximum_elapsed_micros);
    let mut ordered: Vec<_> = owners.iter().collect();
    ordered.sort_by(|left, right| {
        left.store
            .owner_agent_id()
            .as_str()
            .cmp(right.store.owner_agent_id().as_str())
    });
    let mut ids = BTreeSet::new();
    let mut total = 0;
    let mut owner_gates = Vec::with_capacity(ordered.len());
    for owner in &ordered {
        owner.store.commit_gate.require_open()?;
        owner_gates.push(owner.store.commit_gate.clone());
        if owner.expected.is_empty() || owner.expected.len() > 16 {
            return Err(E::Invalid("shared Replay grant count".into()));
        }
        total += owner.expected.len();
        if total > 16 || !ids.insert(owner.store.owner_agent_id().as_str()) {
            return Err(E::Invalid(
                "duplicate owner or shared Replay grant count".into(),
            ));
        }
        let mut policies = BTreeSet::new();
        for expected in owner.expected {
            if expected.owner_id() != owner.store.owner_agent_id()
                || expected.consumer() != consumer
                || expected.purpose() != purpose
                || !policies.insert(expected.policy_id().as_str())
            {
                return Err(E::AccessDenied("shared Replay expected binding".into()));
            }
        }
    }
    // Keep acquired transactions outside the timed future so an ordinary
    // pre-entry failure explicitly awaits release of every acquired owner.
    let mut transactions = Vec::with_capacity(ordered.len());
    let prepared = tokio::time::timeout_at(deadline.into(), async {
        let mut sources = Vec::with_capacity(total);
        let mut remaining = budget.maximum_content_bytes;
        for owner in ordered {
            // The existing managed barrier owns this same database's real
            // writer lock without acquiring a Dirty ACK or granting commits.
            // Legacy stores retain their original BEGIN IMMEDIATE behavior.
            transactions.push(owner.store.begin_checkpoint_barrier().await?);
            let tx = transactions
                .last_mut()
                .ok_or_else(|| E::Unavailable("shared Replay transaction missing".into()))?;
            let mut expected: Vec<_> = owner.expected.iter().collect();
            expected
                .sort_by(|left, right| left.policy_id().as_str().cmp(right.policy_id().as_str()));
            for usage in expected {
                sources.push(
                    read_evidence(owner.store, tx, consumer, purpose, usage, &mut remaining)
                        .await?,
                );
            }
        }
        let entry = SharedReplayConsumerEntryV1 {
            sources,
            owner_gates,
            deadline,
        };
        entry.check_current()?;
        Ok::<_, E>(entry)
    })
    .await
    .unwrap_or_else(|_| Err(E::Unavailable("shared Replay acquisition deadline".into())));
    let entry = match prepared.and_then(|entry| {
        entry.check_current()?;
        Ok(entry)
    }) {
        Ok(entry) => entry,
        Err(error) => {
            for tx in transactions.into_iter().rev() {
                let _ = tx.rollback().await;
            }
            return Err(error);
        }
    };
    // No await between this last check and entry. Output cannot borrow `entry`.
    let outcome = consume(&entry);
    let mut source_postcheck = entry.check_current();
    for tx in transactions.into_iter().rev() {
        if let Err(error) = tx.rollback().await
            && source_postcheck.is_ok()
        {
            source_postcheck = Err(unavailable(error));
        }
    }
    Ok(SharedReplayConsumerOutcomeV1 {
        outcome,
        source_postcheck,
    })
}

async fn read_evidence(
    store: &CognitiveStore,
    tx: &mut Transaction<'_, Sqlite>,
    consumer: &FederationConsumerAccess,
    purpose: &SharedExperiencePurposeV1,
    expected: &SharedExperienceUseV1,
    remaining: &mut u64,
) -> Result<SharedReplaySourceEvidenceV1, E> {
    // Use the original owner authorization check before exposing even a content
    // budget error. Then bound bodies before the original current-Memory read.
    let policy = store
        .read_shared_policy_tx(tx, consumer, expected.policy_id(), purpose)
        .await?;
    if policy
        .try_get::<String, _>("memory_id")
        .map_err(unavailable)?
        != expected.memory().id.memory_id.as_str()
        || policy
            .try_get::<i64, _>("memory_revision")
            .map_err(unavailable)?
            != i64::try_from(expected.memory().id.revision).map_err(unavailable)?
    {
        return Err(E::Conflict("shared Replay source binding changed".into()));
    }
    let memory_bytes: i64 = sqlx::query_scalar(
        "SELECT length(CAST(r.content AS BLOB)) FROM memory_heads h JOIN memory_revisions r
         ON r.memory_id = h.memory_id AND r.revision = h.revision
         WHERE h.memory_id = ? AND h.revision = ?",
    )
    .bind(expected.memory().id.memory_id.as_str())
    .bind(i64::try_from(expected.memory().id.revision).map_err(unavailable)?)
    .fetch_optional(&mut **tx)
    .await
    .map_err(unavailable)?
    .ok_or_else(|| E::Conflict("shared Replay Memory revision changed".into()))?;
    let sizes: Vec<Option<i64>> = sqlx::query_scalar(
        "SELECT length(s.content) FROM memory_citations c LEFT JOIN source_ledger s
         ON s.source_id = c.source_id AND s.source_revision = c.source_revision
         WHERE c.memory_id = ? AND c.memory_revision = ? ORDER BY c.ordinal LIMIT 33",
    )
    .bind(expected.memory().id.memory_id.as_str())
    .bind(i64::try_from(expected.memory().id.revision).map_err(unavailable)?)
    .fetch_all(&mut **tx)
    .await
    .map_err(unavailable)?;
    if !(1..=MAX_MEMORY_BYTES as i64).contains(&memory_bytes)
        || sizes.is_empty()
        || sizes.len() > 32
        || sizes
            .iter()
            .any(|size| size.is_none_or(|n| !(1..=MAX_SOURCE_BYTES as i64).contains(&n)))
    {
        return Err(E::Corrupt("shared Replay source content bounds".into()));
    }
    let bytes = memory_bytes as u64
        + sizes
            .iter()
            .map(|n| n.unwrap_or(/*default*/ 0) as u64)
            .sum::<u64>();
    *remaining = remaining
        .checked_sub(bytes)
        .ok_or_else(|| E::Invalid("shared Replay content budget".into()))?;
    let usage = store
        .read_shared_memory_tx(tx, consumer, expected.policy_id(), purpose, policy)
        .await?;
    if usage != *expected {
        return Err(E::Conflict("shared Replay use changed".into()));
    }
    let access = match &usage.memory().scope {
        CognitiveScope::AgentPrivate => {
            CognitiveAccess::agent_private(store.owner_agent_id().clone())
        }
        CognitiveScope::WorkspacePrivate { workspace_sha256 } => {
            CognitiveAccess::workspace_private(
                store.owner_agent_id().clone(),
                workspace_sha256.clone(),
            )
        }
    };
    let mut hash = Sha256::new();
    frame_part(&mut hash, b"hepta.shared-replay.citations.v1");
    for id in &usage.memory().citations {
        let citation = store.read_citation_tx(tx, &access, id).await?;
        if citation.scope != usage.memory().scope {
            return Err(E::Corrupt("shared Replay citation scope".into()));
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
        frame_part(&mut hash, &metadata);
    }
    Ok(SharedReplaySourceEvidenceV1 {
        usage,
        citations_digest: Sha256Digest::from_sha256_output(hash.finalize()),
    })
}

#[cfg(test)]
#[path = "shared_experience_consumer_tests.rs"]
mod tests;

#[cfg(unix)]
#[path = "shared_experience_consumer_pair.rs"]
mod pair;
#[cfg(unix)]
pub use pair::with_shared_replay_pair_v1;

#[cfg(unix)]
#[path = "shared_experience_origin_replay_pair.rs"]
mod origin_pair;
#[cfg(unix)]
pub use origin_pair::SharedOriginOwnerV1;
#[cfg(unix)]
pub use origin_pair::SharedOriginReplayOutcomeV1;
#[cfg(unix)]
pub use origin_pair::with_shared_origin_replay_pair_v1;

#[cfg(unix)]
#[path = "shared_experience_origins_replay.rs"]
mod origins_replay;
#[cfg(unix)]
pub use origins_replay::SharedOriginsReplayOutcomeV1;
#[cfg(unix)]
pub use origins_replay::with_shared_origins_replay_v1;
