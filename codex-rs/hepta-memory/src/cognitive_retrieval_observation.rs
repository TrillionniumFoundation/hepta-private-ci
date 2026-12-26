//! Owner-native observations of one bounded retrieval generator, not a registered
//! wire/ModulePort contract or proof of external completeness, freshness or delivery.
//! No authority or caller-supplied completeness assertion is accepted.

use super::*;

/// Whether the executed channel queries and generator exhausted their input.
#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
pub enum RetrievalLimitObservation {
    /// No local query/output limit was reached; graph coverage is relative to
    /// the supplied bounded entity seeds, not all entities in the store.
    Exhausted,
    /// A query/output limit was reached. Uninspected rows may exist; neither
    /// their existence nor an exact omitted-row count is asserted.
    LimitReached,
}

impl RetrievalLimitObservation {
    pub(super) fn for_rows(rows: usize, limit: usize) -> Self {
        if rows >= limit {
            Self::LimitReached
        } else {
            Self::Exhausted
        }
    }
}

pub(super) struct ChannelOutput<T> {
    pub(super) values: Vec<T>,
    pub(super) limit: RetrievalLimitObservation,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct RetrievalChannelObservation {
    pub channel: RetrievalChannel,
    /// Distinct memory revisions actually contributed to RRF by this channel.
    pub candidate_count: usize,
    pub limit: RetrievalLimitObservation,
}

/// Digest-only source and scoring facts; raw memory/citation content is absent.
#[derive(Clone, Debug, Eq, PartialEq, Serialize)]
pub struct ObservedRetrievalCandidate {
    pub revalidation: MemoryRevalidationBinding,
    pub reciprocal_rank_score: u64,
    pub channels: Vec<RetrievalChannel>,
    pub channel_ranks: Vec<RetrievalChannelRank>,
}

/// Created only by the owner read API from one SQLite read transaction.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct RetrievalObservation {
    batch: RetrievalBatch,
    candidates: Vec<ObservedRetrievalCandidate>,
    channels: Vec<RetrievalChannelObservation>,
    observation_sha256: Sha256Digest,
}

impl RetrievalObservation {
    pub fn batch(&self) -> &RetrievalBatch {
        &self.batch
    }
    /// Every eligible, revalidated output of the bounded generator, ordered by
    /// memory identity, including those omitted from the legacy top-four batch.
    pub fn candidates(&self) -> &[ObservedRetrievalCandidate] {
        &self.candidates
    }
    pub fn channels(&self) -> &[RetrievalChannelObservation] {
        &self.channels
    }
    /// Exact final top-four omission count, not omissions before channel limits.
    pub fn omitted_count(&self) -> usize {
        self.candidates.len() - self.batch.candidates.len()
    }
    pub fn observation_sha256(&self) -> &Sha256Digest {
        &self.observation_sha256
    }

    /// The actual bounded RRF generator's policy, not an embedding/model pin or
    /// an authenticated HNMF retrieval context. Existing generation is unchanged.
    pub fn generator_profile_sha256(&self) -> Result<Sha256Digest, CognitiveStoreError> {
        let bytes = serde_json::to_vec(&(
            "hepta.memory.sqlite-rrf-generator.v1",
            RRF_K,
            RRF_SCALE,
            MAX_FTS_TERMS,
            MAX_RETRIEVAL_OWNER_CHANNELS,
            MAX_RETRIEVAL_CHANNEL_CANDIDATES,
            MAX_RETRIEVAL_RESULTS,
            "rrf-desc-memory-id-asc-revision-asc",
        ))
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
        Ok(Sha256Digest::for_bytes(&bytes))
    }
}

pub(super) struct GeneratedRetrieval {
    pub(super) ranked: Vec<(MemoryKey, AggregatedRank)>,
    pub(super) channels: Vec<RetrievalChannelObservation>,
}

impl GeneratedRetrieval {
    pub(super) fn exhausted(&self) -> bool {
        self.channels
            .iter()
            .all(|channel| channel.limit == RetrievalLimitObservation::Exhausted)
    }
}

impl CognitiveStore {
    /// Observe all bounded generator outputs before final top-four truncation.
    /// This optional slow read validates up to 7 * 32 candidate explanations in
    /// one snapshot. It never expands per-channel limits or changes legacy top-four ranking.
    pub async fn observe_memory_retrieval(
        &self,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
    ) -> Result<RetrievalObservation, CognitiveStoreError> {
        let fts_query = self.validate_retrieval_request(access, request)?;
        let mut transaction = self.pool.begin().await.map_err(unavailable)?;
        let generated = self
            .generate_retrieval_tx(&mut transaction, access, request, &fts_query)
            .await?;
        let mut candidates = self
            .resolve_retrieval_tx(
                &mut transaction,
                access,
                request,
                generated.ranked,
                MAX_RETRIEVAL_OWNER_CHANNELS * MAX_RETRIEVAL_CHANNEL_CANDIDATES,
            )
            .await?;
        let mut observed = candidates
            .iter()
            .map(|candidate| ObservedRetrievalCandidate {
                revalidation: candidate.revalidation.clone(),
                reciprocal_rank_score: candidate.reciprocal_rank_score,
                channels: candidate.channels.clone(),
                channel_ranks: candidate.channel_ranks.clone(),
            })
            .collect::<Vec<_>>();
        observed.sort_by(|left, right| {
            left.revalidation
                .memory
                .memory_id
                .cmp(&right.revalidation.memory.memory_id)
                .then_with(|| {
                    left.revalidation
                        .memory
                        .revision
                        .cmp(&right.revalidation.memory.revision)
                })
        });
        candidates.truncate(MAX_RETRIEVAL_RESULTS);
        let batch = RetrievalBatch {
            query_sha256: Sha256Digest::for_bytes(request.query.as_bytes()),
            candidates,
        };
        let bytes = serde_json::to_vec(&(
            "hepta:cognitive:retrieval-observation:v1",
            &self.owner_agent_id,
            access.workspace_sha256(),
            &batch.query_sha256,
            request.now_unix_seconds,
            MAX_FTS_TERMS,
            MAX_RETRIEVAL_CHANNEL_CANDIDATES,
            MAX_RETRIEVAL_RESULTS,
            &generated.channels,
            &observed,
            observed.len() - batch.candidates.len(),
        ))
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
        let observation = RetrievalObservation {
            batch,
            candidates: observed,
            channels: generated.channels,
            observation_sha256: Sha256Digest::for_bytes(&bytes),
        };
        transaction.commit().await.map_err(unavailable)?;
        Ok(observation)
    }

    pub(super) fn validate_retrieval_request(
        &self,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
    ) -> Result<String, CognitiveStoreError> {
        self.authorize(access, &CognitiveScope::AgentPrivate)?;
        if request.query.trim().is_empty() || request.query.len() > MAX_RETRIEVAL_QUERY_BYTES {
            return Err(CognitiveStoreError::Invalid(format!(
                "retrieval query must contain 1..={MAX_RETRIEVAL_QUERY_BYTES} bytes"
            )));
        }
        bounded_fts_query(&request.query).ok_or_else(|| {
            CognitiveStoreError::Invalid("retrieval query contains no searchable terms".to_string())
        })
    }

    pub(super) async fn generate_retrieval_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
        fts_query: &str,
    ) -> Result<GeneratedRetrieval, CognitiveStoreError> {
        self.generate_retrieval_scoped_tx(
            transaction,
            access,
            request,
            fts_query,
            /*exact_scope*/ None,
        )
        .await
    }

    pub(super) async fn generate_retrieval_for_scope_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        scope: &CognitiveScope,
        request: &RetrievalRequest,
        fts_query: &str,
    ) -> Result<GeneratedRetrieval, CognitiveStoreError> {
        self.generate_retrieval_scoped_tx(transaction, access, request, fts_query, Some(scope))
            .await
    }

    async fn generate_retrieval_scoped_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
        fts_query: &str,
        exact_scope: Option<&CognitiveScope>,
    ) -> Result<GeneratedRetrieval, CognitiveStoreError> {
        let now = request.now_unix_seconds;
        let memory = self
            .memory_fts_channel_scoped_tx(transaction, access, fts_query, now, exact_scope)
            .await?;
        let seeds = self
            .entity_fts_channel_scoped_tx(transaction, access, fts_query, now, exact_scope)
            .await?;
        let entity = seeds
            .values
            .iter()
            .map(|seed| seed.memory.clone())
            .collect::<Vec<_>>();
        let mut generations = RetrievalGenerations::new();
        let graph = self
            .graph_channel_tx(transaction, &seeds.values, &mut generations, now)
            .await?;
        let causal = self
            .typed_relation_channel_tx(
                transaction,
                &seeds.values,
                &mut generations,
                now,
                KgRelationSemanticV1::Causes,
            )
            .await?;
        let procedural = self
            .typed_relation_channel_tx(
                transaction,
                &seeds.values,
                &mut generations,
                now,
                KgRelationSemanticV1::ProcedureStep,
            )
            .await?;
        let contradiction = self
            .typed_relation_channel_tx(
                transaction,
                &seeds.values,
                &mut generations,
                now,
                KgRelationSemanticV1::Contradicts,
            )
            .await?;
        let recency = self
            .recency_channel_scoped_tx(
                transaction,
                access.workspace_sha256().map(Sha256Digest::as_str),
                now,
                exact_scope,
            )
            .await?;
        let channel_inputs = [
            (
                RetrievalChannel::MemoryFts,
                memory.values.as_slice(),
                memory.limit,
            ),
            (RetrievalChannel::EntityFts, entity.as_slice(), seeds.limit),
            (
                RetrievalChannel::GraphOneHop,
                graph.values.as_slice(),
                graph.limit,
            ),
            (
                RetrievalChannel::Recency,
                recency.values.as_slice(),
                recency.limit,
            ),
            (
                RetrievalChannel::Causal,
                causal.values.as_slice(),
                causal.limit,
            ),
            (
                RetrievalChannel::Procedural,
                procedural.values.as_slice(),
                procedural.limit,
            ),
            (
                RetrievalChannel::ContradictionSupport,
                contradiction.values.as_slice(),
                contradiction.limit,
            ),
        ];
        let channels = channel_inputs
            .iter()
            .map(|(channel, keys, limit)| RetrievalChannelObservation {
                channel: *channel,
                candidate_count: keys.iter().collect::<BTreeSet<_>>().len(),
                limit: *limit,
            })
            .collect();
        #[cfg(feature = "hia-native")]
        let ranked = rank_native::rank(&channel_inputs)?;
        #[cfg(not(feature = "hia-native"))]
        let ranked = {
            let mut ranked = BTreeMap::new();
            for (channel, keys, _) in channel_inputs {
                add_rrf_channel(&mut ranked, keys, channel);
            }
            let mut ranked = ranked.into_iter().collect::<Vec<_>>();
            ranked.sort_by(|left, right| {
                right
                    .1
                    .score
                    .cmp(&left.1.score)
                    .then_with(|| left.0.cmp(&right.0))
            });
            ranked
        };
        Ok(GeneratedRetrieval { ranked, channels })
    }

    pub(super) async fn resolve_retrieval_tx(
        &self,
        transaction: &mut Transaction<'_, Sqlite>,
        access: &CognitiveAccess,
        request: &RetrievalRequest,
        ranked: Vec<(MemoryKey, AggregatedRank)>,
        maximum_results: usize,
    ) -> Result<Vec<RetrievalCandidate>, CognitiveStoreError> {
        let mut candidates = Vec::with_capacity(maximum_results);
        for (key, rank) in ranked {
            if candidates.len() == maximum_results {
                break;
            }
            let memory_id =
                StableMemoryId::parse(key.memory_id).map_err(CognitiveStoreError::Corrupt)?;
            let explanation = self
                .explain_memory_head_tx(transaction, access, &memory_id)
                .await?;
            if explanation.memory.id.revision != key.revision
                || !eligible(&explanation.memory, request.now_unix_seconds)
            {
                continue;
            }
            let channel_ranks = rank
                .ranks
                .into_iter()
                .map(|(channel, rank)| RetrievalChannelRank { channel, rank })
                .collect();
            candidates.push(RetrievalCandidate {
                memory: explanation.memory.clone(),
                reciprocal_rank_score: rank.score,
                channels: rank.channels.into_iter().collect(),
                channel_ranks,
                revalidation: binding_from_explanation(&explanation),
            });
        }
        Ok(candidates)
    }
}

#[cfg(test)]
#[path = "cognitive_retrieval_observation_tests.rs"]
mod tests;
