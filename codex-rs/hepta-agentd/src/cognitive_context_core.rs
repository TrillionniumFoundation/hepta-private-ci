//! Connect the canonical SQLite owner to the newer bounded cognitive read port.

use crate::config::CognitiveRetrievalApplication;
use std::collections::BTreeMap;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_cognitive_read::MAX_ENCODED_READ_RESULT_BYTES_V2;
use codex_hepta_cognitive_read::ReadFieldV1;
use codex_hepta_cognitive_read::ReadIdsError;
use codex_hepta_cognitive_read::ReadIdsRequestV1;
use codex_hepta_cognitive_read::ReadIdsResultV1;
use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_cognitive_store::DurableCognitiveStoreError as CognitiveStoreError;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_control_plane::ObservedContextV1;
use codex_hepta_control_plane::plan_observed_context;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::CognitiveScope;
use codex_hepta_memory::DurableCognitiveSnapshot;
use codex_hepta_memory::RetrievalCandidateIdentityV1;
use codex_hepta_memory::RetrievalExecutionContextV1;
use codex_hepta_memory::RetrievalRequest;
use codex_hepta_memory::RevalidationStatus;
use codex_hepta_memory::execute_owner_memory_cell_observation;
use codex_hepta_memory::execute_owner_observation;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::CognitiveContextItem;
use crate::CognitiveContextPlan;
use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;

const MAX_CONTEXT_JSON_BYTES: usize = crate::MAX_COGNITIVE_CONTEXT_BYTES;
const CONTEXT_READ_BINDING_DOMAIN: &[u8] = b"hepta.agentd.cognitive-context-read.v1";

/// Only storage failures may invalidate the canonical SQLite owner. A revoked
/// or unavailable optional ranker closes the ranked read, not other store ports.
#[derive(Debug)]
pub(crate) enum CognitiveContextError {
    Store(CognitiveStoreError),
    RankerUnavailable,
    ReadUnavailable(String),
    RetrievalContextUnavailable,
    RetrievalLearningUnavailable,
    MemoryCellPersistenceUnavailable,
}

impl From<CognitiveStoreError> for CognitiveContextError {
    fn from(error: CognitiveStoreError) -> Self {
        Self::Store(error)
    }
}

/// `body_generation` is the process launch identity, not the separately fenced
/// fleet lifecycle epoch (Starting -> Running advances that epoch).
#[cfg(test)]
pub(crate) async fn read(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    let execution = crate::NeuralCognitiveExecutionV1::bounded_read();
    read_with_retrieval_context_and_learning(
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        RetrievalContextInputs {
            execution: &execution,
            retrieval_application: CognitiveRetrievalApplication::Compatibility,
            current_retrieval: None,
            learning_sink: None,
            memory_cell_persistence: None,
            request_id: None,
        },
    )
    .await
    .map(|(response, _cut)| response)
}

pub(super) struct RetrievalContextInputs<'a> {
    pub(super) execution: &'a crate::NeuralCognitiveExecutionV1,
    pub(super) retrieval_application: CognitiveRetrievalApplication,
    pub(super) current_retrieval:
        Option<&'a std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    pub(super) learning_sink: Option<&'a std::sync::Arc<crate::CognitiveRetrievalLearningSink>>,
    pub(super) memory_cell_persistence:
        Option<&'a std::sync::Arc<crate::AgentdMemoryCellPersistenceHostV1>>,
    pub(super) request_id: Option<u64>,
}

pub(super) struct RevalidationInput<'a> {
    pub(super) snapshot_digest: &'a str,
    pub(super) read_digest: &'a str,
    pub(super) omitted_records: u64,
    pub(super) items: &'a [CognitiveContextItem],
    pub(super) plan: Option<&'a CognitiveContextPlan>,
}

pub(super) async fn read_with_retrieval_context_and_learning(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
    retrieval: RetrievalContextInputs<'_>,
) -> Result<(CognitiveContextSnapshot, DurableCognitiveSnapshot), CognitiveContextError> {
    let RetrievalContextInputs {
        execution,
        retrieval_application,
        current_retrieval,
        learning_sink,
        memory_cell_persistence,
        request_id,
    } = retrieval;
    if query.is_empty() || query.len() > 2048 || !(1..=4).contains(&limit) {
        return Err(CognitiveStoreError::Invalid(
            "context requires a 1..2048 byte query and a 1..4 result limit".to_string(),
        )
        .into());
    }
    match (retrieval_application, current_retrieval) {
        (CognitiveRetrievalApplication::Compatibility, None)
        | (
            CognitiveRetrievalApplication::ObserveOnly | CognitiveRetrievalApplication::Apply,
            Some(_),
        ) => {}
        (CognitiveRetrievalApplication::Compatibility, Some(_))
        | (
            CognitiveRetrievalApplication::ObserveOnly | CognitiveRetrievalApplication::Apply,
            None,
        ) => return Err(CognitiveContextError::RetrievalContextUnavailable),
    }
    let now = now_seconds()?;
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let retrieval_context = match current_retrieval {
        Some(current) => Some(load_retrieval_context(current, owner, body_generation).await?),
        None => None,
    };
    let expected_retrieval_context_digest = retrieval_context
        .as_ref()
        .map(RetrievalExecutionContextV1::binding_digest);
    if learning_sink.is_some() && retrieval_context.is_none() {
        return Err(CognitiveContextError::RetrievalLearningUnavailable);
    }
    if memory_cell_persistence.is_some() && retrieval_context.is_none() {
        return Err(CognitiveContextError::MemoryCellPersistenceUnavailable);
    }
    let mut pending_assignment = None;
    let mut pending_checkpoint = None;

    let cut = store.lane_c_snapshot(&access, &scope, now).await?;
    let observation = store
        .observe_memory_retrieval(&access, &RetrievalRequest::new(query, now))
        .await?;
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
    let admission_read = cut
        .read_ids(ReadIdsRequestV1 {
            snapshot_digest: cut.snapshot().snapshot_digest,
            record_ids,
            fields: vec![ReadFieldV1::ContentDigest],
            maximum_encoded_bytes: MAX_ENCODED_READ_RESULT_BYTES_V2,
        })
        .map_err(map_read_ids_error)?;
    let mut observed = observation.candidates().to_vec();

    if let Some(context) = &retrieval_context {
        let acquired_at_unix_ms = u64::try_from(now)
            .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?
            .checked_mul(1000)
            .ok_or_else(|| {
                CognitiveStoreError::Unavailable(
                    "retrieval context acquisition time overflow".to_string(),
                )
            })?;
        let lease_expires_unix_ms = acquired_at_unix_ms.checked_add(5_000).ok_or_else(|| {
            CognitiveStoreError::Unavailable("retrieval context lease overflow".to_string())
        })?;
        let execution = if let Some(host) = memory_cell_persistence {
            let session = host
                .prepare(&cut, context, now)
                .await
                .map_err(|_| CognitiveContextError::MemoryCellPersistenceUnavailable)?;
            let executed = execute_owner_memory_cell_observation(
                &observation,
                &cut,
                &session.prepared,
                Digest32::of_bytes(query.as_bytes()),
                acquired_at_unix_ms,
                lease_expires_unix_ms,
            )
            .map_err(|_| CognitiveContextError::MemoryCellPersistenceUnavailable)?;
            let execution = executed.execution().clone();
            pending_checkpoint = Some((session, executed));
            execution
        } else {
            execute_owner_observation(
                &observation,
                &cut,
                context,
                Digest32::of_bytes(query.as_bytes()),
                acquired_at_unix_ms,
                lease_expires_unix_ms,
            )?
        };
        pending_assignment = Some(execution.assignment);
        if retrieval_application.applies_selection() {
            let selection_order = execution
                .recall
                .packet
                .selections
                .iter()
                .enumerate()
                .map(|(index, selection)| {
                    (
                        (
                            selection.record_id.as_str().to_string(),
                            selection.record_revision.get(),
                        ),
                        index,
                    )
                })
                .collect::<BTreeMap<_, _>>();
            observed.retain(|candidate| {
                selection_order.contains_key(&(
                    candidate.revalidation.memory.memory_id.as_str().to_string(),
                    candidate.revalidation.memory.revision,
                ))
            });
            observed.sort_by_key(|candidate| {
                selection_order
                    .get(&(
                        candidate.revalidation.memory.memory_id.as_str().to_string(),
                        candidate.revalidation.memory.revision,
                    ))
                    .copied()
                    .unwrap_or(usize::MAX)
            });
        }
    }
    if !retrieval_application.applies_selection() {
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
    }

    let mut response = CognitiveContextSnapshot {
        snapshot_digest: admission_read.snapshot_digest().to_string(),
        read_digest: admission_read.receipt_digest().to_string(),
        omitted_records: 0,
        items: Vec::new(),
        plan: None,
    };
    // Admit the entire bounded owner observation before any final result
    // truncation. Apply narrows this set by generation-bound recall; ObserveOnly
    // keeps compatibility candidates. The optional learned ranker may only
    // permute that admitted set; it cannot add records.
    let mut admitted_items = Vec::new();
    let mut bindings = BTreeMap::new();
    for candidate in observed {
        let binding = candidate.revalidation;
        let accepted = admission_read.records().iter().any(|record| {
            record.is_live()
                && record.record_id.as_str() == binding.memory.memory_id.as_str()
                && record.revision.get() == binding.memory.revision
                && record
                    .content_digest
                    .is_some_and(|digest| digest.to_string() == binding.content_sha256.as_str())
                && binding.scope == scope
        });
        if !accepted {
            continue;
        }
        let key = (
            binding.memory.memory_id.as_str().to_string(),
            binding.memory.revision,
        );
        bindings.insert(key.clone(), binding.clone());
        admitted_items.push(CognitiveContextItem {
            memory_id: key.0,
            revision: key.1,
            // Ranking binds exact ID/revision/content hash and does not inspect
            // raw text. Content is materialized only after final ordering.
            content: String::new(),
            content_sha256: binding.content_sha256.as_str().to_string(),
        });
    }

    let mut downstream_policy_digest = None;
    let mut delivery_propensity = ProbabilityQ32::ONE;
    if let Some(ranker) = ranker {
        let ranker = std::sync::Arc::clone(ranker);
        let rank_owner = owner.clone();
        let rank_query = query.to_string();
        let rank_execution = execution.clone();
        let (ranked_items, rank_observation) = tokio::task::spawn_blocking(move || {
            rank_execution.check()?;
            let observation = ranker.rank_with_execution(
                &rank_owner,
                body_generation,
                &rank_query,
                &mut admitted_items,
                &rank_execution,
            )?;
            Ok::<_, String>((admitted_items, observation))
        })
        .await
        .map_err(|_| CognitiveContextError::RankerUnavailable)?
        .map_err(|_| CognitiveContextError::RankerUnavailable)?;
        admitted_items = ranked_items;
        if rank_observation.applied {
            downstream_policy_digest = Some(rank_observation.policy_digest);
            delivery_propensity = rank_observation.propensity;
        }
    }

    let ordered_bindings = admitted_items
        .iter()
        .map(|item| {
            bindings
                .get(&(item.memory_id.clone(), item.revision))
                .cloned()
                .ok_or_else(|| {
                    CognitiveStoreError::Corrupt(
                        "ranked cognitive item lost its owner revalidation binding".to_string(),
                    )
                })
        })
        .collect::<Result<Vec<_>, _>>()?;
    let statuses = store
        .revalidate_memory_candidates(&access, &ordered_bindings, now_seconds()?)
        .await?;

    // Materialize raw text only after final ordering and revalidation. The
    // complete JSON budget is still enforced before response publication.
    for (mut item, status) in admitted_items.into_iter().zip(statuses) {
        let RevalidationStatus::Current(explanation) = status else {
            continue;
        };
        let memory = explanation.memory;
        let accepted = admission_read.records().iter().any(|record| {
            record.is_live()
                && record.record_id.as_str() == memory.id.memory_id.as_str()
                && record.revision.get() == memory.id.revision
                && record
                    .content_digest
                    .is_some_and(|digest| digest.to_string() == memory.content_sha256.as_str())
                && memory.scope == scope
        });
        if !accepted
            || item.memory_id != memory.id.memory_id.as_str()
            || item.revision != memory.id.revision
            || item.content_sha256 != memory.content_sha256.as_str()
        {
            continue;
        }
        item.content = memory.content;
        response.items.push(item);
        let encoded_bytes = serde_json::to_vec(&response)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?
            .len();
        if encoded_bytes > MAX_CONTEXT_JSON_BYTES - 1024 {
            response.items.pop();
            continue;
        }
        if response.items.len() == usize::from(limit) {
            break;
        }
    }

    let selected_read = read_selected_items(&cut, &response.items)?;
    let selected_read_binding =
        bind_selected_read(&cut, &selected_read, expected_retrieval_context_digest);
    response.snapshot_digest = selected_read.snapshot_digest().to_string();
    response.read_digest = selected_read_binding.to_string();
    let encoded_context = serde_json::to_vec(&response)
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
    let now_micros = u64::try_from(
        SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?
            .as_micros(),
    )
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?;
    let plan = plan_observed_context(ObservedContextV1 {
        owner_id: StableId::new(owner.as_str())
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        body_generation: Generation::new(body_generation)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        source_snapshot_digest: selected_read.snapshot_digest(),
        read_digest: selected_read_binding,
        verified_item_count: response.items.len() as u32,
        encoded_context: &encoded_context,
        maximum_context_bytes: MAX_CONTEXT_JSON_BYTES as u32,
        observed_at_micros: now_micros,
        expires_at_micros: now_micros.checked_add(1_000_000).ok_or_else(|| {
            CognitiveStoreError::Invalid("context plan expiry overflow".to_string())
        })?,
    })
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?;
    if !plan.read_allowed {
        response.items.clear();
    }
    response.plan = Some(CognitiveContextPlan {
        evaluated_context_digest: plan.context_digest.to_string(),
        plan_receipt_digest: plan.evaluation.plan.receipt_digest().to_string(),
        read_allowed: plan.read_allowed,
    });
    if serde_json::to_vec(&response)
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?
        .len()
        > MAX_CONTEXT_JSON_BYTES
    {
        return Err(CognitiveStoreError::Invalid(
            "planned context exceeds response budget".to_string(),
        )
        .into());
    }

    if let Some(ranker) = ranker {
        let ranker = std::sync::Arc::clone(ranker);
        tokio::task::spawn_blocking(move || ranker.revalidate())
            .await
            .map_err(|_| CognitiveContextError::RankerUnavailable)?
            .map_err(|_| CognitiveContextError::RankerUnavailable)?;
    }
    if let (Some(current), Some(expected)) = (current_retrieval, expected_retrieval_context_digest)
    {
        let actual = load_retrieval_context(current, owner, body_generation)
            .await?
            .binding_digest();
        if actual != expected {
            return Err(CognitiveContextError::RetrievalContextUnavailable);
        }
    }
    // Recheck after the awaited providers, before recording a learning delivery.
    revalidate_owner_cut(store, owner, &cut).await?;
    if let (Some(host), Some((session, executed))) = (memory_cell_persistence, pending_checkpoint) {
        host.persist(session, executed, now_seconds()?)
            .await
            .map_err(|_| CognitiveContextError::MemoryCellPersistenceUnavailable)?;
    }
    if let Some(sink) = learning_sink {
        let assignment =
            pending_assignment.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?;
        let request_id = request_id.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?;
        let (
            delivered_candidates,
            context_exposed,
            published_context_digest,
            effective_downstream_policy_digest,
            effective_delivery_propensity,
        ) = if retrieval_application.applies_selection() {
            let selected = assignment
                .selected_candidates
                .iter()
                .map(|candidate| {
                    (
                        (
                            candidate.record_id.as_str().to_string(),
                            candidate.record_revision.get(),
                        ),
                        candidate.clone(),
                    )
                })
                .collect::<BTreeMap<_, _>>();
            let delivered_candidates = response
                .items
                .iter()
                .map(|item| {
                    selected
                        .get(&(item.memory_id.clone(), item.revision))
                        .cloned()
                        .ok_or(CognitiveContextError::RetrievalLearningUnavailable)
                })
                .collect::<Result<Vec<RetrievalCandidateIdentityV1>, _>>()?;
            let context_exposed = !delivered_candidates.is_empty();
            let published_context_digest = if context_exposed {
                Some(Digest32::of_bytes(&serde_json::to_vec(&response).map_err(
                    |error| CognitiveStoreError::Invalid(error.to_string()),
                )?))
            } else {
                None
            };
            (
                delivered_candidates,
                context_exposed,
                published_context_digest,
                downstream_policy_digest,
                delivery_propensity,
            )
        } else {
            (Vec::new(), false, None, None, ProbabilityQ32::ONE)
        };
        let sink = std::sync::Arc::clone(sink);
        let owner = owner.clone();
        tokio::task::spawn_blocking(move || {
            sink.append_with_delivery_policy(
                &owner,
                body_generation,
                request_id,
                &assignment,
                &delivered_candidates,
                context_exposed,
                published_context_digest,
                effective_downstream_policy_digest,
                effective_delivery_propensity,
            )
        })
        .await
        .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?
        .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?;
    }
    if memory_cell_persistence.is_some() {
        if let (Some(current), Some(expected)) =
            (current_retrieval, expected_retrieval_context_digest)
            && load_retrieval_context(current, owner, body_generation)
                .await?
                .binding_digest()
                != expected
        {
            return Err(CognitiveContextError::RetrievalContextUnavailable);
        }
        revalidate_owner_cut(store, owner, &cut).await?;
    }
    Ok((response, cut))
}

#[cfg(test)]
pub(super) async fn revalidate(
    store: &CognitiveStore,
    owner: &AgentId,
    input: RevalidationInput<'_>,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    revalidate_with_retrieval_context(
        store, owner, input, ranker, /*body_generation*/ 1, /*current_retrieval*/ None,
    )
    .await
}

pub(super) async fn revalidate_with_retrieval_context(
    store: &CognitiveStore,
    owner: &AgentId,
    input: RevalidationInput<'_>,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    let RevalidationInput {
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
    } = input;
    if items.len() > 4 {
        return Err(CognitiveStoreError::Invalid(
            "context revalidation accepts at most four items".to_string(),
        )
        .into());
    }
    let expected_snapshot: Digest32 = snapshot_digest.parse().map_err(|error| {
        CognitiveStoreError::Invalid(format!("invalid snapshot digest: {error}"))
    })?;
    let expected_read: Digest32 = read_digest
        .parse()
        .map_err(|error| CognitiveStoreError::Invalid(format!("invalid read digest: {error}")))?;
    let plan = plan.ok_or_else(|| {
        CognitiveStoreError::Invalid("cognitive context final use requires a plan".to_string())
    })?;
    if plan.read_allowed == items.is_empty() {
        return Err(CognitiveStoreError::Conflict(
            "cognitive context plan/item disposition mismatch".to_string(),
        )
        .into());
    }
    if plan.read_allowed {
        let pre_plan = CognitiveContextSnapshot {
            snapshot_digest: snapshot_digest.to_string(),
            read_digest: read_digest.to_string(),
            omitted_records,
            items: items.to_vec(),
            plan: None,
        };
        let encoded = serde_json::to_vec(&pre_plan)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
        if Digest32::of_bytes(&encoded).to_string() != plan.evaluated_context_digest {
            return Err(CognitiveStoreError::Conflict(
                "cognitive context ordered payload changed before final use".to_string(),
            )
            .into());
        }
    }
    let access = CognitiveAccess::agent_private(owner.clone());
    let scope = CognitiveScope::AgentPrivate;
    let cut = store
        .lane_c_snapshot(&access, &scope, now_seconds()?)
        .await?;
    if cut.snapshot().snapshot_digest != expected_snapshot {
        return Err(CognitiveStoreError::Conflict(
            "cognitive context snapshot is stale".to_string(),
        )
        .into());
    }

    let read = read_selected_items(&cut, items)?;
    let retrieval_context_digest = match current_retrieval {
        Some(current) => Some(
            load_retrieval_context(current, owner, body_generation)
                .await?
                .binding_digest(),
        ),
        None => None,
    };
    let current_read_binding = bind_selected_read(&cut, &read, retrieval_context_digest);
    if current_read_binding != expected_read {
        return Err(CognitiveStoreError::Conflict(
            "cognitive context owner cut or read receipt is stale".to_string(),
        )
        .into());
    }
    if !read.missing_ids().is_empty() || read.records().len() != items.len() {
        return Err(CognitiveStoreError::Conflict(
            "cognitive context item set is stale".to_string(),
        )
        .into());
    }
    let records = read
        .records()
        .iter()
        .map(|record| (record.record_id.as_str(), record))
        .collect::<BTreeMap<_, _>>();
    for item in items {
        let content_digest = Sha256Digest::for_bytes(item.content.as_bytes());
        if content_digest.as_str() != item.content_sha256.as_str() {
            return Err(CognitiveStoreError::Invalid(
                "cognitive context content hash mismatch".to_string(),
            )
            .into());
        }
        let expected_content: Digest32 = item.content_sha256.parse().map_err(|error| {
            CognitiveStoreError::Invalid(format!("invalid cognitive content digest: {error}"))
        })?;
        let current = records.get(item.memory_id.as_str()).ok_or_else(|| {
            CognitiveStoreError::Conflict("cognitive context item disappeared".to_string())
        })?;
        if !current.is_live()
            || current.revision.get() != item.revision
            || current.content_digest != Some(expected_content)
        {
            return Err(CognitiveStoreError::Conflict(
                "cognitive context item changed before final use".to_string(),
            )
            .into());
        }
    }

    // Ranking is part of the selected context semantics. A registry/model
    // revocation after response publication must close final use even when the
    // underlying memory rows remain unchanged.
    if let Some(ranker) = ranker {
        let ranker = std::sync::Arc::clone(ranker);
        tokio::task::spawn_blocking(move || ranker.revalidate())
            .await
            .map_err(|_| CognitiveContextError::RankerUnavailable)?
            .map_err(|_| CognitiveContextError::RankerUnavailable)?;
    }

    revalidate_owner_cut(store, owner, &cut).await?;

    Ok(CognitiveContextRevalidation {
        snapshot_digest: expected_snapshot.to_string(),
        read_digest: current_read_binding.to_string(),
        verified_item_count: u16::try_from(items.len()).map_err(|error| {
            CognitiveStoreError::Invalid(format!("invalid context item count: {error}"))
        })?,
    })
}

pub(super) async fn revalidate_owner_cut(
    store: &CognitiveStore,
    owner: &AgentId,
    cut: &DurableCognitiveSnapshot,
) -> Result<(), CognitiveContextError> {
    let access = CognitiveAccess::agent_private(owner.clone());
    store
        .revalidate_lane_c_snapshot(&access, &CognitiveScope::AgentPrivate, cut, now_seconds()?)
        .await?;
    Ok(())
}

/// Bind the selected exact-ID receipt to the complete durable owner cut.
///
/// The public Agentd response keeps its existing read_digest field, but that
/// field now invalidates on source/tombstone/KG frontier drift even when the
/// selected memory heads themselves remain byte-identical.
fn bind_selected_read(
    cut: &DurableCognitiveSnapshot,
    read: &ReadIdsResultV1,
    retrieval_context: Option<Digest32>,
) -> Digest32 {
    let mut bytes = CONTEXT_READ_BINDING_DOMAIN.to_vec();
    bytes.extend_from_slice(cut.cut_digest().as_array());
    bytes.extend_from_slice(read.receipt_digest().as_array());
    if let Some(context) = retrieval_context {
        bytes.extend_from_slice(context.as_array());
    }
    Digest32::of_bytes(&bytes)
}

fn read_selected_items(
    cut: &DurableCognitiveSnapshot,
    items: &[CognitiveContextItem],
) -> Result<ReadIdsResultV1, CognitiveContextError> {
    let record_ids = items
        .iter()
        .map(|item| {
            StableId::new(item.memory_id.as_str())
                .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))
        })
        .collect::<Result<Vec<_>, _>>()?;
    cut.read_ids(ReadIdsRequestV1 {
        snapshot_digest: cut.snapshot().snapshot_digest,
        record_ids,
        fields: vec![ReadFieldV1::ContentDigest],
        maximum_encoded_bytes: MAX_CONTEXT_JSON_BYTES,
    })
    .map_err(map_read_ids_error)
}

fn map_read_ids_error(error: ReadIdsError) -> CognitiveContextError {
    let message = error.to_string();
    match error {
        ReadIdsError::Read(error) => {
            CognitiveContextError::Store(CognitiveStoreError::Corrupt(error.to_string()))
        }
        ReadIdsError::InvalidCanonicalEncoding => CognitiveContextError::Store(
            CognitiveStoreError::Corrupt("invalid canonical exact-id cognitive read".to_string()),
        ),
        ReadIdsError::TooManyRecordIds { .. }
        | ReadIdsError::DuplicateRecordId
        | ReadIdsError::DuplicateField
        | ReadIdsError::InvalidMaximumEncodedBytes { .. } => {
            CognitiveContextError::Store(CognitiveStoreError::Invalid(message))
        }
        ReadIdsError::EncodedResultTooLarge { .. } => {
            CognitiveContextError::ReadUnavailable(message)
        }
    }
}

async fn load_retrieval_context(
    current: &std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>,
    owner: &AgentId,
    body_generation: u64,
) -> Result<RetrievalExecutionContextV1, CognitiveContextError> {
    let current = std::sync::Arc::clone(current);
    let owner = owner.clone();
    let context = tokio::task::spawn_blocking(move || current.current(&owner, body_generation))
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    context
        .validate()
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    Ok(context)
}

fn now_seconds() -> Result<i64, CognitiveStoreError> {
    let seconds = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?
        .as_secs();
    i64::try_from(seconds).map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))
}

#[cfg(test)]
#[path = "cognitive_context_tests.rs"]
mod tests;
