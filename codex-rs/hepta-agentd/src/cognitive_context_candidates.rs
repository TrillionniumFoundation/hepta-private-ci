//! Forward candidate reads from the real SQLite owner, before ContextCompiler.
//! No external CURRENT vector, ContextPlan, lease, ACK or learning publication
//! is constructed here. A later final context still uses its original gates.

use std::collections::BTreeMap;
use std::future::Future;
use std::sync::Arc;

#[path = "cognitive_candidate_delivery.rs"]
mod delivery;

#[cfg(feature = "hia-native")]
#[path = "cognitive_candidate_order_native.rs"]
mod order_native;

use codex_hepta_cognitive_read::MAX_ENCODED_READ_RESULT_BYTES_V2;
use codex_hepta_cognitive_read::ReadFieldV1;
use codex_hepta_cognitive_read::ReadIdsRequestV1;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::CognitiveStoreError;
use codex_hepta_memory::RetrievalLimitObservation;
use codex_hepta_memory::RetrievalRequest;
use codex_hepta_memory::RevalidationStatus;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::CognitiveContextItem;
use crate::ObjectiveMemoryCandidateStageV1;
use crate::ObjectiveMemoryCandidateV1;
use crate::ObjectiveMemoryCandidatesV1;
use crate::ObjectiveMemoryFrontiersV1;
use crate::ObjectiveMemoryInputIdentityV1;
use crate::PinnedCognitiveRanker;
use crate::retrieval_executor::RetrievalBlockingKind;

use super::CognitiveContextError;
use super::core::map_read_ids_error;
use super::core::now_seconds;
use super::current_ranker_policy_digest;

pub(crate) enum CandidateReadError {
    Cognitive(CognitiveContextError),
    Owner(crate::AgentdError),
}

impl From<CognitiveContextError> for CandidateReadError {
    fn from(error: CognitiveContextError) -> Self {
        Self::Cognitive(error)
    }
}

impl From<CognitiveStoreError> for CandidateReadError {
    fn from(error: CognitiveStoreError) -> Self {
        Self::Cognitive(error.into())
    }
}

#[derive(Clone, Copy, Eq, PartialEq)]
pub(crate) enum CandidateReadBoundary {
    InitialPolicy,
    Snapshot,
    Observation,
    Ranking,
    Materialization,
    FinalSnapshot,
    FinalPolicy,
    Delivery,
}

/// The private callback reads this daemon's actual Objective and authority
/// owners after every awaited operation. It is not a caller-supplied provider.
#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_objective_candidates<F, G>(
    context_plans: &super::ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &codex_hepta_contracts::AgentId,
    body_generation: u64,
    input: ObjectiveMemoryInputIdentityV1,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    authority_digest: Option<Digest32>,
    execution: &crate::NeuralCognitiveExecutionV1,
    revalidate: F,
) -> Result<delivery::PlannedObjectiveCandidates, CandidateReadError>
where
    F: Fn(CandidateReadBoundary) -> G,
    G: Future<Output = Result<(), CandidateReadError>>,
{
    let request_work = context_plans.begin_execution(execution);
    let work = super::core::ContextReadExecution {
        neural: execution,
        executor: context_plans.executor(),
        request: &request_work,
    };
    work.checkpoint()?;
    let now = now_seconds()?;
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let policy = current_ranker_policy_digest(ranker, owner, body_generation, &work).await?;
    revalidate(CandidateReadBoundary::InitialPolicy).await?;
    let cut = work
        .executor
        .run_async(work.request, {
            let store = store.clone();
            let access = access.clone();
            let scope = scope.clone();
            async move { store.lane_c_snapshot(&access, &scope, now).await }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;
    revalidate(CandidateReadBoundary::Snapshot).await?;
    let observation = work
        .executor
        .run_async(work.request, {
            let store = store.clone();
            let access = access.clone();
            let query = query.to_string();
            async move {
                store
                    .observe_memory_retrieval(&access, &RetrievalRequest::new(&query, now))
                    .await
            }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;
    revalidate(CandidateReadBoundary::Observation).await?;
    let observed_count = u16::try_from(observation.candidates().len())
        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?;
    let mut record_ids = observation
        .candidates()
        .iter()
        .map(|candidate| {
            StableId::new(candidate.revalidation.memory.memory_id.as_str())
                .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))
        })
        .collect::<Result<Vec<_>, _>>()?;
    record_ids.sort();
    record_ids.dedup();
    let read = cut
        .read_ids(ReadIdsRequestV1 {
            snapshot_digest: cut.snapshot().snapshot_digest,
            record_ids,
            fields: vec![ReadFieldV1::ContentDigest],
            maximum_encoded_bytes: MAX_ENCODED_READ_RESULT_BYTES_V2,
        })
        .map_err(map_read_ids_error)?;
    #[cfg(not(feature = "hia-native"))]
    let mut observed = observation.candidates().to_vec();
    #[cfg(not(feature = "hia-native"))]
    observed.sort_by(|left, right| {
        right
            .reciprocal_rank_score
            .cmp(&left.reciprocal_rank_score)
            .then_with(|| {
                left.revalidation
                    .memory
                    .memory_id
                    .cmp(&right.revalidation.memory.memory_id)
            })
            .then_with(|| {
                left.revalidation
                    .memory
                    .revision
                    .cmp(&right.revalidation.memory.revision)
            })
    });
    #[cfg(feature = "hia-native")]
    let observed = order_native::order(observation.candidates().to_vec()).map_err(|error| {
        CognitiveStoreError::Corrupt(format!("native objective candidate ordering: {error}"))
    })?;
    let mut bindings = BTreeMap::new();
    let mut items = Vec::new();
    for candidate in observed {
        let binding = candidate.revalidation;
        if !read.records().iter().any(|record| {
            record.is_live()
                && record.record_id.as_str() == binding.memory.memory_id.as_str()
                && record.revision.get() == binding.memory.revision
                && record
                    .content_digest
                    .is_some_and(|digest| digest.to_string() == binding.content_sha256.as_str())
                && binding.scope == scope
        }) {
            continue;
        }
        let key = (
            binding.memory.memory_id.as_str().to_string(),
            binding.memory.revision,
        );
        items.push(CognitiveContextItem {
            memory_id: key.0.clone(),
            revision: key.1,
            content: String::new(),
            content_sha256: binding.content_sha256.as_str().to_string(),
        });
        bindings.insert(key, binding);
    }
    let mut rank_applied = false;
    if let Some(ranker) = ranker {
        let ranker = Arc::clone(ranker);
        let rank_owner = owner.clone();
        let rank_query = query.to_string();
        let rank_execution = execution.clone();
        let (ranked, ranking) = work
            .executor
            .run(work.request, RetrievalBlockingKind::Ranker, move |_| {
                rank_execution.check()?;
                let ranking = ranker.rank_with_execution(
                    &rank_owner,
                    body_generation,
                    &rank_query,
                    &mut items,
                    &rank_execution,
                )?;
                Ok::<_, String>((items, ranking))
            })
            .await
            .map_err(|_| CognitiveContextError::RankerUnavailable)?;
        if Some(ranking.policy_digest) != policy {
            return Err(CognitiveContextError::RankerUnavailable.into());
        }
        rank_applied = ranking.applied;
        items = ranked;
        revalidate(CandidateReadBoundary::Ranking).await?;
    }
    let ordered = items
        .iter()
        .map(|item| {
            bindings
                .get(&(item.memory_id.clone(), item.revision))
                .cloned()
                .ok_or_else(|| {
                    CognitiveStoreError::Corrupt("candidate lost its owner binding".to_string())
                })
        })
        .collect::<Result<Vec<_>, _>>()?;
    let revalidation_now = now_seconds()?;
    let statuses = work
        .executor
        .run_async(work.request, {
            let store = store.clone();
            let access = access.clone();
            async move {
                store
                    .revalidate_memory_candidates(&access, &ordered, revalidation_now)
                    .await
            }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;
    revalidate(CandidateReadBoundary::Materialization).await?;
    if statuses.len() != items.len() {
        return Err(CognitiveStoreError::Corrupt(
            "candidate revalidation count changed".to_string(),
        )
        .into());
    }
    let frontier = cut.frontiers();
    let mut response = ObjectiveMemoryCandidatesV1 {
        stage: ObjectiveMemoryCandidateStageV1::Candidates,
        input,
        request_digest: String::new(),
        query_sha256: Digest32::of_bytes(query.as_bytes()).to_string(),
        requested_limit: limit,
        maximum_response_bytes: u32::try_from(crate::MAX_COGNITIVE_CONTEXT_BYTES)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        observed_at_unix_seconds: now,
        memory_cut_digest: cut.cut_digest().to_string(),
        memory_snapshot_digest: read.snapshot_digest().to_string(),
        memory_read_receipt_digest: read.receipt_digest().to_string(),
        frontiers: ObjectiveMemoryFrontiersV1 {
            memory: frontier.memory,
            source: frontier.source,
            tombstone: frontier.tombstone,
            knowledge_facts: frontier.knowledge_facts,
            knowledge_graph_generation: frontier.knowledge_graph.get(),
        },
        generator_observation_digest: observation.observation_sha256().as_str().to_string(),
        generator_profile_digest: observation.generator_profile_sha256()?.as_str().to_string(),
        generator_limit_reached: observation
            .channels()
            .iter()
            .any(|channel| channel.limit == RetrievalLimitObservation::LimitReached),
        selected_rank_policy_digest: policy.map(|digest| digest.to_string()),
        selected_rank_policy_applied: rank_applied,
        live_authority_binding_digest: authority_digest.map(|digest| digest.to_string()),
        observed_candidates: observed_count,
        omitted_observed_candidates: observed_count,
        candidates: Vec::new(),
        candidate_receipt_digest: String::new(),
    };
    response.request_digest = response.recompute_request_digest().map_err(json_error)?;
    response.candidate_receipt_digest =
        response.recompute_candidate_receipt().map_err(json_error)?;
    for (item, status) in items.into_iter().zip(statuses) {
        let RevalidationStatus::Current(explanation) = status else {
            continue;
        };
        let memory = explanation.memory;
        if memory.scope != scope
            || item.memory_id != memory.id.memory_id.as_str()
            || item.revision != memory.id.revision
            || item.content_sha256 != memory.content_sha256.as_str()
            || codex_hepta_contracts::Sha256Digest::for_bytes(memory.content.as_bytes())
                != memory.content_sha256
        {
            continue;
        }
        response.candidates.push(ObjectiveMemoryCandidateV1 {
            memory_id: item.memory_id,
            revision: item.revision,
            content: memory.content,
            content_sha256: item.content_sha256,
        });
        if serde_json::to_vec(&response).map_err(json_error)?.len()
            > crate::MAX_COGNITIVE_CONTEXT_BYTES
        {
            response.candidates.pop();
        }
        if response.candidates.len() == usize::from(limit) {
            break;
        }
    }
    response.omitted_observed_candidates = observed_count
        .checked_sub(
            u16::try_from(response.candidates.len())
                .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))?,
        )
        .ok_or_else(|| {
            CognitiveStoreError::Corrupt("candidate output exceeds its observation".to_string())
        })?;
    let selected = cut
        .read_ids(ReadIdsRequestV1 {
            snapshot_digest: cut.snapshot().snapshot_digest,
            record_ids: response
                .candidates
                .iter()
                .map(|item| {
                    StableId::new(&item.memory_id)
                        .map_err(|error| CognitiveStoreError::Corrupt(error.to_string()))
                })
                .collect::<Result<Vec<_>, _>>()?,
            fields: vec![ReadFieldV1::ContentDigest],
            maximum_encoded_bytes: crate::MAX_COGNITIVE_CONTEXT_BYTES,
        })
        .map_err(map_read_ids_error)?;
    let selected_snapshot_digest = selected.snapshot_digest();
    let selected_read_digest = selected.receipt_digest();
    response.memory_read_receipt_digest = selected_read_digest.to_string();
    response.candidate_receipt_digest =
        response.recompute_candidate_receipt().map_err(json_error)?;
    if serde_json::to_vec(&response).map_err(json_error)?.len() > crate::MAX_COGNITIVE_CONTEXT_BYTES
    {
        return Err(CognitiveContextError::ReadUnavailable(
            "candidate metadata exceeds wire bound".to_string(),
        )
        .into());
    }
    let revalidation_now = now_seconds()?;
    work.executor
        .run_async(work.request, {
            let store = store.clone();
            let access = access.clone();
            let scope = scope.clone();
            let cut = cut.clone();
            async move {
                store
                    .revalidate_lane_c_snapshot(&access, &scope, &cut, revalidation_now)
                    .await
            }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;
    revalidate(CandidateReadBoundary::FinalSnapshot).await?;
    if current_ranker_policy_digest(ranker, owner, body_generation, &work).await? != policy {
        return Err(CognitiveContextError::RankerUnavailable.into());
    }
    revalidate(CandidateReadBoundary::FinalPolicy).await?;
    work.checkpoint()?;
    delivery::plan_verified_delivery(
        response,
        owner,
        body_generation,
        selected_snapshot_digest,
        selected_read_digest,
    )
    .map_err(CandidateReadError::Cognitive)
}

fn json_error(error: serde_json::Error) -> CognitiveStoreError {
    CognitiveStoreError::Invalid(error.to_string())
}
