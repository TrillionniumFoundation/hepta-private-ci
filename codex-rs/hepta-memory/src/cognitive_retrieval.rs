use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::future::Future;

use codex_hepta_contracts::Sha256Digest;
use codex_hepta_kg::KnowledgeRelationQueryV2;
use codex_hepta_kg::VerifiedKnowledgeGenerationV2;
use codex_hepta_types::StableId;
use serde::Serialize;
use sqlx::Row;
use sqlx::Sqlite;
use sqlx::Transaction;
use unicode_segmentation::UnicodeSegmentation;

use crate::CognitiveAccess;
use crate::CognitiveScope;
use crate::CognitiveStore;
use crate::CognitiveStoreError;
use crate::KgRelationSemanticV1;
use crate::LedgerSourceKind;
use crate::MemoryLifecycleState;
use crate::MemoryRevisionId;
use crate::MemoryRevisionRecord;
use crate::MemoryVerification;
use crate::ProjectionGeneration;
use crate::SourceRevisionId;
use crate::StableMemoryId;
use crate::cognitive_kg_store::load_canonical_generation_tx;
use crate::cognitive_kg_store::load_compact_edge_support_index_tx;
use crate::cognitive_store::decode_scope;
use crate::cognitive_store::unavailable;

#[path = "cognitive_retrieval_observation.rs"]
mod observation;
#[cfg(feature = "hia-native")]
#[path = "cognitive_retrieval_rank_native.rs"]
mod rank_native;
#[cfg(feature = "hia-native")]
#[path = "cognitive_revalidation_native.rs"]
mod revalidation_native;
use observation::ChannelOutput;
pub use observation::ObservedRetrievalCandidate;
pub use observation::RetrievalChannelObservation;
pub use observation::RetrievalLimitObservation;
pub use observation::RetrievalObservation;

pub const MAX_RETRIEVAL_QUERY_BYTES: usize = 2 * 1024;
pub const MAX_RETRIEVAL_CHANNEL_CANDIDATES: usize = 32;
pub const MAX_RETRIEVAL_RESULTS: usize = 4;
pub(crate) const MAX_RETRIEVAL_OWNER_CHANNELS: usize = 7;

struct RetrievalGeneration {
    verified: VerifiedKnowledgeGenerationV2,
    // Outer None is not yet loaded; Some(None) is a legacy projection.
    compact_supports: Option<Option<BTreeMap<String, (String, i64)>>>,
}

// Scratch space for one SQLite read transaction, never shared across requests.
// Each scope/generation and its support index are prepared once across channels.
type RetrievalGenerations = BTreeMap<(String, i64), RetrievalGeneration>;

const RRF_K: u64 = 60;
const RRF_SCALE: u64 = 1_000_000;
const MAX_FTS_TERMS: usize = 64;

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct SourceCitationRecord {
    pub id: SourceRevisionId,
    pub scope: CognitiveScope,
    pub kind: LedgerSourceKind,
    pub content: Vec<u8>,
    pub content_sha256: Sha256Digest,
    pub observed_at_unix_seconds: i64,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct MemoryExplanation {
    pub memory: MemoryRevisionRecord,
    pub citations: Vec<SourceCitationRecord>,
    pub kg_projection_generation: Option<ProjectionGeneration>,
    pub kg_projection_generation_sha256: Option<Sha256Digest>,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RetrievalChannel {
    MemoryFts,
    EntityFts,
    GraphOneHop,
    Recency,
    Causal,
    Procedural,
    ContradictionSupport,
}

#[derive(Clone, Copy, Debug, Eq, Ord, PartialEq, PartialOrd, Serialize)]
pub struct RetrievalChannelRank {
    pub channel: RetrievalChannel,
    pub rank: u32,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct SourceRevalidationBinding {
    pub id: SourceRevisionId,
    pub scope: CognitiveScope,
    pub content_sha256: Sha256Digest,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct MemoryRevalidationBinding {
    pub memory: MemoryRevisionId,
    pub scope: CognitiveScope,
    pub content_sha256: Sha256Digest,
    pub verification: MemoryVerification,
    pub lifecycle: MemoryLifecycleState,
    pub valid_from_unix_seconds: i64,
    pub valid_to_unix_seconds: Option<i64>,
    pub citations: Vec<SourceRevalidationBinding>,
    pub kg_projection_generation: Option<ProjectionGeneration>,
    pub kg_projection_generation_sha256: Option<Sha256Digest>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct RetrievalCandidate {
    pub memory: MemoryRevisionRecord,
    pub reciprocal_rank_score: u64,
    pub channels: Vec<RetrievalChannel>,
    pub channel_ranks: Vec<RetrievalChannelRank>,
    pub revalidation: MemoryRevalidationBinding,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct RetrievalBatch {
    pub query_sha256: Sha256Digest,
    pub candidates: Vec<RetrievalCandidate>,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalRequest {
    query: String,
    now_unix_seconds: i64,
}

impl RetrievalRequest {
    pub fn new(query: impl Into<String>, now_unix_seconds: i64) -> Self {
        Self {
            query: query.into(),
            now_unix_seconds,
        }
    }

    pub fn query(&self) -> &str {
        &self.query
    }

    pub fn now_unix_seconds(&self) -> i64 {
        self.now_unix_seconds
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum RevalidationDrift {
    HeadRevision,
    Scope,
    ContentHash,
    Verification,
    Lifecycle,
    Validity,
    CitationSet,
    SourceHash,
    KgProjectionGeneration,
    KgProjectionGenerationDigest,
    NotEligible,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum RevalidationStatus {
    Current(Box<MemoryExplanation>),
    Stale(RevalidationDrift),
}

#[derive(Clone, Debug, Eq, Ord, PartialEq, PartialOrd)]
struct MemoryKey {
    memory_id: String,
    revision: u64,
}

#[derive(Default)]
struct AggregatedRank {
    score: u64,
    channels: BTreeSet<RetrievalChannel>,
    ranks: BTreeMap<RetrievalChannel, u32>,
}

struct EntitySeed {
    projection_scope: String,
    generation: i64,
    generation_sha256: Option<Sha256Digest>,
    canonical_entity_id: String,
    memory: MemoryKey,
}

impl CognitiveStore {
    pub async fn read_memory_head(
        &self,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
    ) -> Result<MemoryRevisionRecord, CognitiveStoreError> {
        self.latest_memory(access, memory_id).await
    }

    pub async fn read_citation(
        &self,
        access: &CognitiveAccess,
        citation: &SourceRevisionId,
    ) -> Result<SourceCitationRecord, CognitiveStoreError> {
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let citation = self
            .read_citation_tx(&mut transaction, access, citation)
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(citation)
    }

    pub(crate) async fn read_citation_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        citation: &SourceRevisionId,
    ) -> Result<SourceCitationRecord, CognitiveStoreError> {
        let row =
            sqlx::query("SELECT * FROM source_ledger WHERE source_id = ? AND source_revision = ?")
                .bind(citation.source_id.as_str())
                .bind(to_i64(citation.revision, "source revision")?)
                .fetch_optional(&mut **transaction)
                .await
                .map_err(unavailable)?
                .ok_or_else(|| {
                    CognitiveStoreError::Invalid("citation does not exist".to_string())
                })?;
        let owner: String = row.try_get("owner_agent_id").map_err(unavailable)?;
        let scope = decode_scope(&row)?;
        self.authorize(access, &scope)?;
        if owner != self.owner_agent_id.as_str() {
            return Err(CognitiveStoreError::Corrupt(
                "citation owner does not match its cognitive store".to_string(),
            ));
        }
        let content: Vec<u8> = row.try_get("content").map_err(unavailable)?;
        let content_sha256 = Sha256Digest::parse(
            row.try_get::<String, _>("content_sha256")
                .map_err(unavailable)?,
        )
        .map_err(CognitiveStoreError::Corrupt)?;
        if content_sha256 != Sha256Digest::for_bytes(&content) {
            return Err(CognitiveStoreError::Corrupt(
                "citation content digest does not match stored content".to_string(),
            ));
        }
        Ok(SourceCitationRecord {
            id: citation.clone(),
            scope,
            kind: LedgerSourceKind::parse(row.try_get("source_kind").map_err(unavailable)?)
                .map_err(CognitiveStoreError::Corrupt)?,
            content,
            content_sha256,
            observed_at_unix_seconds: row
                .try_get("observed_at_unix_seconds")
                .map_err(unavailable)?,
        })
    }

    pub async fn explain_memory_head(
        &self,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
    ) -> Result<MemoryExplanation, CognitiveStoreError> {
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let explanation = self
            .explain_memory_head_tx(&mut transaction, access, memory_id)
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(explanation)
    }

    async fn explain_memory_head_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        memory_id: &StableMemoryId,
    ) -> Result<MemoryExplanation, CognitiveStoreError> {
        let memory = self
            .latest_memory_tx(transaction, access, memory_id)
            .await?;
        let mut citations = Vec::with_capacity(memory.citations.len());
        for citation in &memory.citations {
            let source = self.read_citation_tx(transaction, access, citation).await?;
            if source.scope != memory.scope {
                return Err(CognitiveStoreError::Corrupt(
                    "memory head and citation scope diverged".to_string(),
                ));
            }
            citations.push(source);
        }
        let (kg_projection_generation, kg_projection_generation_sha256) = self
            .projection_binding_for_scope_tx(transaction, &memory.scope)
            .await?;
        let current_head: i64 =
            sqlx::query_scalar("SELECT revision FROM memory_heads WHERE memory_id = ?")
                .bind(memory.id.memory_id.as_str())
                .fetch_one(&mut **transaction)
                .await
                .map_err(unavailable)?;
        if current_head != to_i64(memory.id.revision, "memory revision")? {
            return Err(CognitiveStoreError::Conflict(
                "memory head changed while its explanation was read".to_string(),
            ));
        }
        Ok(MemoryExplanation {
            memory,
            citations,
            kg_projection_generation,
            kg_projection_generation_sha256,
        })
    }

    /// Performs bounded automatic retrieval without attaching content to a model request.
    pub async fn retrieve_memory_candidates(
        &self,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
    ) -> Result<RetrievalBatch, CognitiveStoreError> {
        let fts_query = self.validate_retrieval_request(access, request)?;
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let batch = self
            .retrieve_memory_candidates_tx(&mut transaction, access, request, &fts_query)
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        Ok(batch)
    }

    /// Retrieves one exact scope and its memory frontier from the same SQLite
    /// read snapshot. Federation receipts use this owner data frontier rather
    /// than substituting a capability revision for memory state.
    pub(crate) async fn retrieve_memory_candidates_for_scope(
        &self,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        request: &RetrievalRequest,
    ) -> Result<(RetrievalBatch, u64, bool), CognitiveStoreError> {
        self.authorize(access, scope)?;
        let fts_query = self.validate_retrieval_request(access, request)?;
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let generated = self
            .generate_retrieval_for_scope_tx(&mut transaction, access, scope, request, &fts_query)
            .await?;
        let channels_exhausted = generated.exhausted();
        let mut candidates = self
            .resolve_retrieval_tx(
                &mut transaction,
                access,
                request,
                generated.ranked,
                MAX_RETRIEVAL_OWNER_CHANNELS * MAX_RETRIEVAL_CHANNEL_CANDIDATES,
            )
            .await?;
        let owner_exhausted = channels_exhausted && candidates.len() <= MAX_RETRIEVAL_RESULTS;
        candidates.truncate(MAX_RETRIEVAL_RESULTS);
        let batch = RetrievalBatch {
            query_sha256: Sha256Digest::for_bytes(request.query.as_bytes()),
            candidates,
        };

        let (scope_kind, workspace_sha256) = scope.database_parts();
        let memory_frontier: i64 = sqlx::query_scalar(
            "SELECT count(*) FROM memory_revisions
             WHERE owner_agent_id = ? AND scope_kind = ? AND workspace_sha256 IS ?",
        )
        .bind(self.owner_agent_id.as_str())
        .bind(scope_kind)
        .bind(workspace_sha256)
        .fetch_one(&mut *transaction)
        .await
        .map_err(unavailable)?;
        let memory_frontier = u64::try_from(memory_frontier).map_err(|_| {
            CognitiveStoreError::Corrupt(
                "negative exact-scope memory federation frontier".to_string(),
            )
        })?;
        transaction.commit().await.map_err(unavailable)?;
        Ok((batch, memory_frontier, owner_exhausted))
    }

    async fn retrieve_memory_candidates_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
        fts_query: &str,
    ) -> Result<RetrievalBatch, CognitiveStoreError> {
        let generated = self
            .generate_retrieval_tx(transaction, access, request, fts_query)
            .await?;
        let candidates = self
            .resolve_retrieval_tx(
                transaction,
                access,
                request,
                generated.ranked,
                MAX_RETRIEVAL_RESULTS,
            )
            .await?;
        Ok(RetrievalBatch {
            query_sha256: Sha256Digest::for_bytes(request.query.as_bytes()),
            candidates,
        })
    }

    pub async fn revalidate_memory_candidate(
        &self,
        access: &CognitiveAccess,
        binding: &MemoryRevalidationBinding,
        now_unix_seconds: i64,
    ) -> Result<RevalidationStatus, CognitiveStoreError> {
        self.revalidate_memory_candidates(access, std::slice::from_ref(binding), now_unix_seconds)
            .await?
            .pop()
            .ok_or_else(|| {
                CognitiveStoreError::Corrupt(
                    "single-memory revalidation returned no status".to_string(),
                )
            })
    }

    /// Revalidates an ordered attachment set against one SQLite read snapshot.
    ///
    /// Physical-send callers must use this batch API rather than opening one
    /// transaction per memory: a projection mutation between two independent
    /// reads could otherwise produce an attachment assembled from different KG
    /// generations.
    pub async fn revalidate_memory_candidates(
        &self,
        access: &CognitiveAccess,
        bindings: &[MemoryRevalidationBinding],
        now_unix_seconds: i64,
    ) -> Result<Vec<RevalidationStatus>, CognitiveStoreError> {
        self.revalidate_memory_candidates_with_after_each(
            access,
            bindings,
            now_unix_seconds,
            |_| async {},
        )
        .await
    }

    async fn revalidate_memory_candidates_with_after_each<F, Fut>(
        &self,
        access: &CognitiveAccess,
        bindings: &[MemoryRevalidationBinding],
        now_unix_seconds: i64,
        mut after_each: F,
    ) -> Result<Vec<RevalidationStatus>, CognitiveStoreError>
    where
        F: FnMut(usize) -> Fut,
        Fut: Future<Output = ()>,
    {
        for binding in bindings {
            self.authorize(access, &binding.scope)?;
        }
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let mut statuses = Vec::with_capacity(bindings.len());
        for (index, binding) in bindings.iter().enumerate() {
            statuses.push(
                self.revalidate_memory_candidate_tx(
                    &mut transaction,
                    access,
                    binding,
                    now_unix_seconds,
                )
                .await?,
            );
            after_each(index).await;
        }
        transaction.commit().await.map_err(unavailable)?;
        Ok(statuses)
    }

    #[cfg(test)]
    pub(crate) async fn revalidate_memory_candidates_with_test_hook<F, Fut>(
        &self,
        access: &CognitiveAccess,
        bindings: &[MemoryRevalidationBinding],
        now_unix_seconds: i64,
        after_each: F,
    ) -> Result<Vec<RevalidationStatus>, CognitiveStoreError>
    where
        F: FnMut(usize) -> Fut,
        Fut: Future<Output = ()>,
    {
        self.revalidate_memory_candidates_with_after_each(
            access,
            bindings,
            now_unix_seconds,
            after_each,
        )
        .await
    }

    async fn revalidate_memory_candidate_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        binding: &MemoryRevalidationBinding,
        now_unix_seconds: i64,
    ) -> Result<RevalidationStatus, CognitiveStoreError> {
        let head =
            sqlx::query_scalar::<_, i64>("SELECT revision FROM memory_heads WHERE memory_id = ?")
                .bind(binding.memory.memory_id.as_str())
                .fetch_optional(&mut **transaction)
                .await
                .map_err(unavailable)?;
        if head != Some(to_i64(binding.memory.revision, "memory revision")?) {
            return Ok(RevalidationStatus::Stale(RevalidationDrift::HeadRevision));
        }
        let explanation = self
            .explain_memory_head_tx(transaction, access, &binding.memory.memory_id)
            .await?;
        #[cfg(feature = "hia-native")]
        {
            let drift = revalidation_native::revalidate(&explanation, binding, now_unix_seconds)?;
            Ok(match drift {
                Some(drift) => RevalidationStatus::Stale(drift),
                None => RevalidationStatus::Current(Box::new(explanation)),
            })
        }
        #[cfg(not(feature = "hia-native"))]
        {
            let memory = &explanation.memory;
            if memory.scope != binding.scope {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::Scope));
            }
            if memory.content_sha256 != binding.content_sha256 {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::ContentHash));
            }
            if memory.verification != binding.verification {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::Verification));
            }
            if memory.lifecycle != binding.lifecycle {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::Lifecycle));
            }
            if memory.valid_from_unix_seconds != binding.valid_from_unix_seconds
                || memory.valid_to_unix_seconds != binding.valid_to_unix_seconds
            {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::Validity));
            }
            let source_bindings = explanation
                .citations
                .iter()
                .map(|source| SourceRevalidationBinding {
                    id: source.id.clone(),
                    scope: source.scope.clone(),
                    content_sha256: source.content_sha256.clone(),
                })
                .collect::<Vec<_>>();
            if source_bindings
                .iter()
                .map(|source| &source.id)
                .collect::<Vec<_>>()
                != binding
                    .citations
                    .iter()
                    .map(|source| &source.id)
                    .collect::<Vec<_>>()
            {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::CitationSet));
            }
            if source_bindings != binding.citations {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::SourceHash));
            }
            if explanation.kg_projection_generation != binding.kg_projection_generation {
                return Ok(RevalidationStatus::Stale(
                    RevalidationDrift::KgProjectionGeneration,
                ));
            }
            if explanation.kg_projection_generation_sha256
                != binding.kg_projection_generation_sha256
            {
                return Ok(RevalidationStatus::Stale(
                    RevalidationDrift::KgProjectionGenerationDigest,
                ));
            }
            if !eligible(memory, now_unix_seconds) {
                return Ok(RevalidationStatus::Stale(RevalidationDrift::NotEligible));
            }
            Ok(RevalidationStatus::Current(Box::new(explanation)))
        }
    }

    async fn projection_binding_for_scope_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        scope: &CognitiveScope,
    ) -> Result<(Option<ProjectionGeneration>, Option<Sha256Digest>), CognitiveStoreError> {
        let row = sqlx::query(
            "SELECT p.generation, s.generation_sha256
             FROM kg_projection p
             LEFT JOIN kg_projection_generation_semantics s
               ON s.projection_scope = p.projection_scope
              AND s.generation = p.generation
             WHERE p.projection_scope = ?",
        )
        .bind(scope.projection_key())
        .fetch_optional(&mut **transaction)
        .await
        .map_err(unavailable)?;
        let Some(row) = row else {
            return Ok((None, None));
        };
        let generation: i64 = row.try_get("generation").map_err(unavailable)?;
        let generation = u64::try_from(generation)
            .map(ProjectionGeneration)
            .map_err(|_| CognitiveStoreError::Corrupt("negative KG generation".to_string()))?;
        let generation_sha256 = row
            .try_get::<Option<String>, _>("generation_sha256")
            .map_err(unavailable)?
            .map(Sha256Digest::parse)
            .transpose()
            .map_err(CognitiveStoreError::Corrupt)?;
        Ok((Some(generation), generation_sha256))
    }

    async fn memory_fts_channel_scoped_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        fts_query: &str,
        now: i64,
        exact_scope: Option<&CognitiveScope>,
    ) -> Result<ChannelOutput<MemoryKey>, CognitiveStoreError> {
        let exact_scope_kind = exact_scope.map(|scope| scope.database_parts().0);
        let exact_workspace = exact_scope.and_then(|scope| scope.database_parts().1);
        let rows = sqlx::query(
            "SELECT f.memory_id, f.revision FROM memory_fts f
             JOIN memory_heads h ON h.memory_id = f.memory_id AND h.revision = f.revision
             JOIN memory_revisions r ON r.memory_id = f.memory_id AND r.revision = f.revision
             WHERE memory_fts MATCH ? AND r.owner_agent_id = ?
               AND (
                    (? IS NULL AND (
                        r.scope_kind = 'agent_private' OR
                        (r.scope_kind = 'workspace_private' AND r.workspace_sha256 = ?)
                    ))
                    OR
                    (? IS NOT NULL AND r.scope_kind = ? AND r.workspace_sha256 IS ?)
               )
               AND r.verification = 'verified' AND r.lifecycle = 'active'
               AND r.valid_from_unix_seconds <= ?
               AND (r.valid_to_unix_seconds IS NULL OR ? < r.valid_to_unix_seconds)
             ORDER BY bm25(memory_fts), f.memory_id, f.revision LIMIT ?",
        )
        .bind(fts_query)
        .bind(self.owner_agent_id.as_str())
        .bind(exact_scope_kind)
        .bind(access.workspace_sha256().map(Sha256Digest::as_str))
        .bind(exact_scope_kind)
        .bind(exact_scope_kind)
        .bind(exact_workspace)
        .bind(now)
        .bind(now)
        .bind(channel_limit())
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)?;
        let limit =
            RetrievalLimitObservation::for_rows(rows.len(), MAX_RETRIEVAL_CHANNEL_CANDIDATES);
        Ok(ChannelOutput {
            values: decode_memory_keys(rows)?,
            limit,
        })
    }

    #[cfg(test)]
    async fn entity_fts_channel_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        fts_query: &str,
        now: i64,
    ) -> Result<ChannelOutput<EntitySeed>, CognitiveStoreError> {
        self.entity_fts_channel_scoped_tx(
            transaction,
            access,
            fts_query,
            now,
            /*exact_scope*/ None,
        )
        .await
    }

    async fn entity_fts_channel_scoped_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        fts_query: &str,
        now: i64,
        exact_scope: Option<&CognitiveScope>,
    ) -> Result<ChannelOutput<EntitySeed>, CognitiveStoreError> {
        let exact_projection_scope = exact_scope.map(CognitiveScope::projection_key);
        let workspace_scope = access
            .workspace_sha256()
            .map(|workspace_sha256| CognitiveScope::WorkspacePrivate {
                workspace_sha256: workspace_sha256.clone(),
            })
            .map(|scope| scope.projection_key());
        let rows = sqlx::query(
            "SELECT p.projection_scope, p.generation,
                    f.canonical_entity_id, f.memory_id, f.memory_revision,
                    s.generation_sha256
             FROM kg_revision_entity_fts f
             JOIN memory_heads h
               ON h.memory_id = f.memory_id AND h.revision = f.memory_revision
             JOIN memory_revisions r
               ON r.memory_id = f.memory_id AND r.revision = f.memory_revision
             JOIN kg_revision_entities k
               ON k.memory_id = f.memory_id
              AND k.memory_revision = f.memory_revision
              AND k.entity_key = f.entity_key
              AND k.canonical_entity_id = f.canonical_entity_id
             JOIN kg_projection p
               ON p.projection_scope = CASE
                    WHEN r.scope_kind = 'agent_private' THEN 'agent_private'
                    ELSE 'workspace_private:' || r.workspace_sha256
                  END
             LEFT JOIN kg_projection_generation_semantics s
               ON s.projection_scope = p.projection_scope
              AND s.generation = p.generation
             WHERE kg_revision_entity_fts MATCH ?
               AND (
                    (? IS NULL AND (p.projection_scope = 'agent_private' OR p.projection_scope = ?))
                    OR
                    (? IS NOT NULL AND p.projection_scope = ?)
               )
               AND k.valid_from_unix_seconds <= ?
               AND (k.valid_to_unix_seconds IS NULL OR ? < k.valid_to_unix_seconds)
               AND r.owner_agent_id = ? AND r.verification = 'verified'
               AND r.lifecycle = 'active' AND r.valid_from_unix_seconds <= ?
               AND (r.valid_to_unix_seconds IS NULL OR ? < r.valid_to_unix_seconds)
             ORDER BY bm25(kg_revision_entity_fts), p.projection_scope,
                      f.memory_id, f.memory_revision, f.entity_key LIMIT ?",
        )
        .bind(fts_query)
        .bind(exact_projection_scope.as_deref())
        .bind(workspace_scope)
        .bind(exact_projection_scope.as_deref())
        .bind(exact_projection_scope.as_deref())
        .bind(now)
        .bind(now)
        .bind(self.owner_agent_id.as_str())
        .bind(now)
        .bind(now)
        .bind(channel_limit())
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)?;
        let limit =
            RetrievalLimitObservation::for_rows(rows.len(), MAX_RETRIEVAL_CHANNEL_CANDIDATES);
        let mut seen = BTreeSet::new();
        let values = rows
            .into_iter()
            .filter_map(|row| {
                let result = (|| {
                    let memory = decode_memory_key(&row, "memory_id", "memory_revision")?;
                    let projection_scope: String =
                        row.try_get("projection_scope").map_err(unavailable)?;
                    let generation: i64 = row.try_get("generation").map_err(unavailable)?;
                    let canonical_entity_id: String =
                        row.try_get("canonical_entity_id").map_err(unavailable)?;
                    let generation_sha256 = row
                        .try_get::<Option<String>, _>("generation_sha256")
                        .map_err(unavailable)?
                        .map(Sha256Digest::parse)
                        .transpose()
                        .map_err(CognitiveStoreError::Corrupt)?;
                    if !seen.insert((
                        projection_scope.clone(),
                        generation,
                        canonical_entity_id.clone(),
                        memory.clone(),
                    )) {
                        return Ok(None);
                    }
                    Ok(Some(EntitySeed {
                        projection_scope,
                        generation,
                        generation_sha256,
                        canonical_entity_id,
                        memory,
                    }))
                })();
                result.transpose()
            })
            .collect::<Result<Vec<_>, _>>()?;
        Ok(ChannelOutput { values, limit })
    }

    async fn graph_channel_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        seeds: &[EntitySeed],
        generations: &mut RetrievalGenerations,
        now: i64,
    ) -> Result<ChannelOutput<MemoryKey>, CognitiveStoreError> {
        self.relation_channel_tx(transaction, seeds, generations, now, /*semantic*/ None)
            .await
    }

    async fn typed_relation_channel_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        seeds: &[EntitySeed],
        generations: &mut RetrievalGenerations,
        now: i64,
        semantic: KgRelationSemanticV1,
    ) -> Result<ChannelOutput<MemoryKey>, CognitiveStoreError> {
        self.relation_channel_tx(transaction, seeds, generations, now, Some(semantic))
            .await
    }

    async fn relation_channel_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        seeds: &[EntitySeed],
        generations: &mut RetrievalGenerations,
        now: i64,
        semantic: Option<KgRelationSemanticV1>,
    ) -> Result<ChannelOutput<MemoryKey>, CognitiveStoreError> {
        let mut queried_canonical_entities = BTreeSet::new();
        let mut seen = BTreeSet::new();
        let mut result = Vec::new();
        let mut limit = RetrievalLimitObservation::Exhausted;
        'seeds: for seed in seeds {
            if result.len() >= MAX_RETRIEVAL_CHANNEL_CANDIDATES {
                limit = RetrievalLimitObservation::LimitReached;
                break;
            }
            if !queried_canonical_entities.insert((
                seed.projection_scope.clone(),
                seed.generation,
                seed.canonical_entity_id.clone(),
            )) {
                continue;
            }

            let generation_sha256 = match &seed.generation_sha256 {
                Some(digest) => Some(digest.clone()),
                None => sqlx::query_scalar::<_, String>(
                    "SELECT generation_sha256
                     FROM kg_projection_generation_semantics
                     WHERE projection_scope = ? AND generation = ?",
                )
                .bind(&seed.projection_scope)
                .bind(seed.generation)
                .fetch_optional(&mut **transaction)
                .await
                .map_err(unavailable)?
                .map(Sha256Digest::parse)
                .transpose()
                .map_err(CognitiveStoreError::Corrupt)?,
            };
            let Some(generation_sha256) = generation_sha256 else {
                // Legacy projections without a canonical V2 receipt remain
                // available to lexical/entity channels, but cannot drive graph
                // expansion until a canonical generation has been published.
                continue;
            };

            let prepared = match generations.entry((seed.projection_scope.clone(), seed.generation))
            {
                std::collections::btree_map::Entry::Vacant(entry) => {
                    let generation = load_canonical_generation_tx(
                        transaction,
                        &seed.projection_scope,
                        seed.generation,
                    )
                    .await?;
                    let verified =
                        VerifiedKnowledgeGenerationV2::new(generation).map_err(|error| {
                            CognitiveStoreError::from_knowledge_generation(
                                error,
                                "persisted KG generation failed canonical V2 validation",
                            )
                        })?;
                    entry.insert(RetrievalGeneration {
                        verified,
                        compact_supports: None,
                    })
                }
                std::collections::btree_map::Entry::Occupied(entry) => entry.into_mut(),
            };
            let generation = prepared.verified.generation();
            if generation.generation_digest.to_string() != generation_sha256.as_str() {
                return Err(CognitiveStoreError::Corrupt(
                    "KG product query generation digest diverged from persisted semantics"
                        .to_string(),
                ));
            }
            let seed_node_id =
                StableId::new(seed.canonical_entity_id.clone()).map_err(|error| {
                    CognitiveStoreError::Corrupt(format!(
                        "invalid canonical KG query seed identity: {error}"
                    ))
                })?;
            let remaining = MAX_RETRIEVAL_CHANNEL_CANDIDATES - result.len();
            let typed_kinds = [
                KgRelationSemanticV1::Causes,
                KgRelationSemanticV1::ProcedureStep,
                KgRelationSemanticV1::Contradicts,
            ]
            .into_iter()
            .map(|kind| crate::cognitive_kg_store::canonical_relation_kind(kind.relation()))
            .collect::<Result<BTreeSet<_>, _>>()?;
            let relation_kinds = match semantic {
                Some(kind) => vec![crate::cognitive_kg_store::canonical_relation_kind(
                    kind.relation(),
                )?],
                None => prepared
                    .verified
                    .relation_kinds()
                    .iter()
                    .filter(|kind| !typed_kinds.contains(*kind))
                    .cloned()
                    .collect(),
            };
            // An empty KG query filter means all relations; an empty generic
            // channel must instead stay empty so typed support cannot leak in.
            if relation_kinds.is_empty() {
                continue;
            }
            let query_result = prepared
                .verified
                .query_relations(KnowledgeRelationQueryV2 {
                    query_id: StableId::new("query:cognitive-retrieval-graph-v2").map_err(
                        |error| {
                            CognitiveStoreError::Corrupt(format!(
                                "invalid canonical KG retrieval query identity: {error}"
                            ))
                        },
                    )?,
                    generation_digest: generation.generation_digest,
                    seed_node_ids: vec![seed_node_id],
                    relation_kinds,
                    valid_at_unix_seconds: Some(now),
                    maximum_edges: u32::try_from(remaining).map_err(|_| {
                        CognitiveStoreError::Invalid(
                            "graph retrieval limit exceeds u32".to_string(),
                        )
                    })?,
                })
                .map_err(|error| {
                    CognitiveStoreError::from_knowledge_generation(
                        error,
                        "persisted KG generation failed canonical V2 query",
                    )
                })?;
            if query_result.omitted_count != 0 {
                limit = RetrievalLimitObservation::LimitReached;
            }

            let compact_supports = match &mut prepared.compact_supports {
                Some(index) => index,
                unloaded @ None => unloaded.insert(
                    load_compact_edge_support_index_tx(
                        transaction,
                        &seed.projection_scope,
                        seed.generation,
                    )
                    .await?,
                ),
            };
            for edge in query_result.edges {
                for support in edge.supports {
                    let (memory_id, revision) = if let Some(index) = compact_supports.as_ref() {
                        index
                            .get(support.source_id.as_str())
                            .cloned()
                            .ok_or_else(|| {
                                CognitiveStoreError::Corrupt(
                                    "canonical compact KG edge support has no immutable revision occurrence"
                                        .to_string(),
                                )
                            })?
                    } else {
                        let row = sqlx::query(
                            "SELECT memory_id, memory_revision
                             FROM kg_edges
                             WHERE projection_scope = ? AND generation = ? AND edge_id = ?",
                        )
                        .bind(&seed.projection_scope)
                        .bind(seed.generation)
                        .bind(support.source_id.as_str())
                        .fetch_optional(&mut **transaction)
                        .await
                        .map_err(unavailable)?
                        .ok_or_else(|| {
                            CognitiveStoreError::Corrupt(
                                "canonical KG edge support has no persisted occurrence".to_string(),
                            )
                        })?;
                        (
                            row.try_get("memory_id").map_err(unavailable)?,
                            row.try_get("memory_revision").map_err(unavailable)?,
                        )
                    };
                    let key = MemoryKey {
                        memory_id,
                        revision: u64::try_from(revision).map_err(|_| {
                            CognitiveStoreError::Corrupt(
                                "negative KG edge-support memory revision".to_string(),
                            )
                        })?,
                    };
                    if seen.insert(key.clone()) {
                        result.push(key);
                    }
                    if result.len() >= MAX_RETRIEVAL_CHANNEL_CANDIDATES {
                        limit = RetrievalLimitObservation::LimitReached;
                        break 'seeds;
                    }
                }
            }
        }
        Ok(ChannelOutput {
            values: result,
            limit,
        })
    }

    #[cfg(test)]
    pub(crate) async fn graph_channel_for_test(
        &self,
        seeds: &[(
            CognitiveScope,
            ProjectionGeneration,
            String,
            MemoryRevisionId,
        )],
        now: i64,
    ) -> Result<Vec<MemoryRevisionId>, CognitiveStoreError> {
        let seeds = seeds
            .iter()
            .map(
                |(scope, generation, canonical_entity_id, memory)| -> Result<_, CognitiveStoreError> {
                    Ok(EntitySeed {
                        projection_scope: scope.projection_key(),
                        generation: to_i64(generation.get(), "projection generation")?,
                        generation_sha256: None,
                        canonical_entity_id: canonical_entity_id.clone(),
                        memory: MemoryKey {
                            memory_id: memory.memory_id.as_str().to_string(),
                            revision: memory.revision,
                        },
                    })
                },
            )
            .collect::<Result<Vec<_>, _>>()?;
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let keys = self
            .graph_channel_tx(
                &mut transaction,
                &seeds,
                &mut RetrievalGenerations::new(),
                now,
            )
            .await?;
        transaction.commit().await.map_err(unavailable)?;
        keys.values
            .into_iter()
            .map(|key| {
                Ok(MemoryRevisionId {
                    memory_id: StableMemoryId::parse(key.memory_id)
                        .map_err(CognitiveStoreError::Corrupt)?,
                    revision: key.revision,
                })
            })
            .collect()
    }

    async fn recency_channel_scoped_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        workspace: Option<&str>,
        now: i64,
        exact_scope: Option<&CognitiveScope>,
    ) -> Result<ChannelOutput<MemoryKey>, CognitiveStoreError> {
        let exact_scope_kind = exact_scope.map(|scope| scope.database_parts().0);
        let exact_workspace = exact_scope.and_then(|scope| scope.database_parts().1);
        let rows = sqlx::query(
            "SELECT r.memory_id, r.revision FROM memory_heads h
             JOIN memory_revisions r ON r.memory_id = h.memory_id AND r.revision = h.revision
             WHERE r.owner_agent_id = ?
               AND (
                    (? IS NULL AND (
                        r.scope_kind = 'agent_private' OR
                        (r.scope_kind = 'workspace_private' AND r.workspace_sha256 = ?)
                    ))
                    OR
                    (? IS NOT NULL AND r.scope_kind = ? AND r.workspace_sha256 IS ?)
               )
               AND r.verification = 'verified' AND r.lifecycle = 'active'
               AND r.valid_from_unix_seconds <= ?
               AND (r.valid_to_unix_seconds IS NULL OR ? < r.valid_to_unix_seconds)
             ORDER BY r.recorded_at_unix_seconds DESC, r.memory_id, r.revision LIMIT ?",
        )
        .bind(self.owner_agent_id.as_str())
        .bind(exact_scope_kind)
        .bind(workspace)
        .bind(exact_scope_kind)
        .bind(exact_scope_kind)
        .bind(exact_workspace)
        .bind(now)
        .bind(now)
        .bind(channel_limit())
        .fetch_all(&mut **transaction)
        .await
        .map_err(unavailable)?;
        let limit =
            RetrievalLimitObservation::for_rows(rows.len(), MAX_RETRIEVAL_CHANNEL_CANDIDATES);
        Ok(ChannelOutput {
            values: decode_memory_keys(rows)?,
            limit,
        })
    }
}

fn bounded_fts_query(query: &str) -> Option<String> {
    let mut terms = BTreeSet::new();
    for word in query.unicode_words().take(MAX_FTS_TERMS) {
        terms.insert(format!("\"{}\"", word.replace('"', "\"\"")));
    }
    (!terms.is_empty()).then(|| terms.into_iter().collect::<Vec<_>>().join(" OR "))
}

#[cfg(any(test, not(feature = "hia-native")))]
fn add_rrf_channel(
    ranked: &mut BTreeMap<MemoryKey, AggregatedRank>,
    channel: &[MemoryKey],
    source: RetrievalChannel,
) {
    let mut seen = BTreeSet::new();
    for (index, memory) in channel
        .iter()
        .filter(|memory| seen.insert((*memory).clone()))
        .take(MAX_RETRIEVAL_CHANNEL_CANDIDATES)
        .enumerate()
    {
        let rank = u64::try_from(index + 1).unwrap_or(u64::MAX);
        let aggregate = ranked.entry(memory.clone()).or_default();
        aggregate.score += RRF_SCALE / (RRF_K + rank);
        aggregate.channels.insert(source);
        aggregate
            .ranks
            .insert(source, u32::try_from(rank).unwrap_or(u32::MAX));
    }
}

fn decode_memory_keys(
    rows: Vec<sqlx::sqlite::SqliteRow>,
) -> Result<Vec<MemoryKey>, CognitiveStoreError> {
    rows.iter()
        .map(|row| decode_memory_key(row, "memory_id", "revision"))
        .collect()
}

fn decode_memory_key(
    row: &sqlx::sqlite::SqliteRow,
    memory_column: &str,
    revision_column: &str,
) -> Result<MemoryKey, CognitiveStoreError> {
    let revision: i64 = row.try_get(revision_column).map_err(unavailable)?;
    Ok(MemoryKey {
        memory_id: row.try_get(memory_column).map_err(unavailable)?,
        revision: u64::try_from(revision)
            .map_err(|_| CognitiveStoreError::Corrupt("negative memory revision".to_string()))?,
    })
}

fn binding_from_explanation(explanation: &MemoryExplanation) -> MemoryRevalidationBinding {
    MemoryRevalidationBinding {
        memory: explanation.memory.id.clone(),
        scope: explanation.memory.scope.clone(),
        content_sha256: explanation.memory.content_sha256.clone(),
        verification: explanation.memory.verification,
        lifecycle: explanation.memory.lifecycle.clone(),
        valid_from_unix_seconds: explanation.memory.valid_from_unix_seconds,
        valid_to_unix_seconds: explanation.memory.valid_to_unix_seconds,
        citations: explanation
            .citations
            .iter()
            .map(|source| SourceRevalidationBinding {
                id: source.id.clone(),
                scope: source.scope.clone(),
                content_sha256: source.content_sha256.clone(),
            })
            .collect(),
        kg_projection_generation: explanation.kg_projection_generation,
        kg_projection_generation_sha256: explanation.kg_projection_generation_sha256.clone(),
    }
}

fn eligible(memory: &MemoryRevisionRecord, now: i64) -> bool {
    memory.verification == MemoryVerification::Verified
        && memory.lifecycle == MemoryLifecycleState::Active
        && memory.valid_from_unix_seconds <= now
        && memory.valid_to_unix_seconds.is_none_or(|until| now < until)
}

fn channel_limit() -> i64 {
    i64::try_from(MAX_RETRIEVAL_CHANNEL_CANDIDATES).unwrap_or(i64::MAX)
}

fn to_i64(value: u64, label: &str) -> Result<i64, CognitiveStoreError> {
    i64::try_from(value).map_err(|_| CognitiveStoreError::Invalid(format!("{label} exceeds i64")))
}

#[cfg(test)]
#[path = "cognitive_revalidation_owner_tests.rs"]
mod revalidation_owner_tests;
