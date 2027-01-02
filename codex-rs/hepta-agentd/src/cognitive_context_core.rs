//! Connect the canonical SQLite owner to the newer bounded cognitive read port.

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
use codex_hepta_memory::RetrievalRequest;
use codex_hepta_memory::RevalidationStatus;
use codex_hepta_memory::execute_owner_observation;
use codex_hepta_memory_retrieval::RetrievalAssignmentObservationV1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

use crate::CognitiveContextItem;
use crate::CognitiveContextPlan;
use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;
use crate::MemoryRetrievalEngramSource;
use crate::config::CognitiveRetrievalApplication;
use crate::retrieval_executor::RetrievalBlockingKind;
use crate::retrieval_executor::RetrievalExecutor;
use crate::retrieval_executor::RetrievalRequestWork;
use crate::retrieval_executor::RetrievalWorkClass;
#[cfg(test)]
use codex_hepta_memory::RetrievalExecutionContextV1;

use super::source;

#[path = "cognitive_context_core_request.rs"]
mod request;
pub(super) use request::ReadRequest;
pub(super) use request::RevalidationRequest;

const MAX_CONTEXT_JSON_BYTES: usize = crate::MAX_COGNITIVE_CONTEXT_BYTES;
const CONTEXT_READ_BINDING_DOMAIN: &[u8] = b"hepta.agentd.cognitive-context-read.v1";

#[cfg(feature = "hia-native")]
#[path = "cognitive_context_delivery_native.rs"]
mod delivery_native;

/// Only storage failures may invalidate the canonical SQLite owner. A revoked
/// or unavailable optional ranker closes the ranked read, not other store ports.
#[derive(Debug)]
pub(crate) enum CognitiveContextError {
    Store(CognitiveStoreError),
    RankerUnavailable,
    ReadUnavailable(String),
    RetrievalContextUnavailable,
    ProductionAuthority(codex_hepta_memory::ProductionWriterError),
    RetrievalLearningUnavailable,
}

impl From<CognitiveStoreError> for CognitiveContextError {
    fn from(error: CognitiveStoreError) -> Self {
        Self::Store(error)
    }
}

pub(super) struct ContextReadExecution<'a> {
    pub(super) neural: &'a crate::NeuralCognitiveExecutionV1,
    pub(super) executor: &'a RetrievalExecutor,
    pub(super) request: &'a RetrievalRequestWork,
}

impl ContextReadExecution<'_> {
    pub(super) fn checkpoint(&self) -> Result<(), CognitiveContextError> {
        self.neural
            .check()
            .map_err(CognitiveContextError::ReadUnavailable)?;
        self.request
            .checkpoint()
            .map_err(CognitiveContextError::ReadUnavailable)
    }
}
pub(super) struct ContextRevalidationRequest<'a> {
    pub(super) store: &'a CognitiveStore,
    pub(super) owner: &'a AgentId,
    pub(super) snapshot_digest: &'a str,
    pub(super) read_digest: &'a str,
    pub(super) omitted_records: u64,
    pub(super) items: &'a [CognitiveContextItem],
    pub(super) plan: Option<&'a CognitiveContextPlan>,
    pub(super) ranker: Option<&'a std::sync::Arc<crate::PinnedCognitiveRanker>>,
    pub(super) body_generation: u64,
    pub(super) current_retrieval:
        Option<&'a std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
}

/// Pure preparation retained until the outer owner and generation fences admit
/// publication. No learning-ledger append occurs while constructing a read.
pub(super) struct PreparedContextRead {
    pub(super) response: CognitiveContextSnapshot,
    pub(super) cut: DurableCognitiveSnapshot,
    pub(super) retrieval_context_digest: Option<Digest32>,
    pub(super) owner_engram_binding: Option<source::OwnerEngramBinding>,
    pub(super) learning: Option<PreparedRetrievalAssignment>,
}

pub(super) struct PreparedRetrievalAssignment {
    pub(super) observation: RetrievalAssignmentObservationV1,
    pub(super) delivered_candidates: Vec<RetrievalCandidateIdentityV1>,
    pub(super) context_exposed: bool,
    pub(super) downstream_policy_digest: Option<Digest32>,
    pub(super) delivery_propensity: ProbabilityQ32,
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
    prepare_read(
        store,
        ReadRequest {
            owner,
            body_generation,
            query,
            limit,
            ranker,
            current_retrieval: None,
            learning_sink: None,
            request_id: None,
        },
    )
    .await
    .map(|prepared| prepared.response)
}

#[cfg(test)]
pub(crate) async fn read_with_retrieval_context(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
    current_retrieval: Option<&std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    prepare_read(
        store,
        ReadRequest {
            owner,
            body_generation,
            query,
            limit,
            ranker,
            current_retrieval,
            learning_sink: None,
            request_id: None,
        },
    )
    .await
    .map(|prepared| prepared.response)
}

pub(super) async fn prepare_read(
    store: &CognitiveStore,
    request: ReadRequest<'_>,
) -> Result<PreparedContextRead, CognitiveContextError> {
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let executor = RetrievalExecutor::new();
    let work = executor.begin_with_execution(RetrievalWorkClass::Delivery, &neural);
    let scheduling = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &work,
    };
    let application = if request.current_retrieval.is_some() {
        CognitiveRetrievalApplication::Apply
    } else {
        CognitiveRetrievalApplication::Compatibility
    };
    prepare_read_with_execution(store, request, application, &scheduling).await
}

pub(super) async fn prepare_read_with_execution(
    store: &CognitiveStore,
    request: ReadRequest<'_>,
    retrieval_application: CognitiveRetrievalApplication,
    scheduling: &ContextReadExecution<'_>,
) -> Result<PreparedContextRead, CognitiveContextError> {
    let ReadRequest {
        owner,
        body_generation,
        query,
        limit,
        ranker,
        current_retrieval,
        learning_sink,
        request_id,
    } = request;
    scheduling.checkpoint()?;
    let execution = scheduling.neural;
    let executor = scheduling.executor;
    let request_work = scheduling.request;
    // Publication and final-use acknowledgment own the request identity and write.
    let learning_requested = learning_sink.is_some();
    if learning_requested && request_id.is_none() {
        return Err(CognitiveContextError::RetrievalLearningUnavailable);
    }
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
        Some(current) => Some(
            source::load_with_execution(current, store, owner, body_generation, scheduling).await?,
        ),
        None => None,
    };
    if learning_requested && retrieval_context.is_none() {
        return Err(CognitiveContextError::RetrievalLearningUnavailable);
    }
    let mut pending_assignment = None;

    let owner_cut = source::read_owner_cut_with_execution(
        store,
        owner,
        retrieval_context
            .as_ref()
            .map_or(MemoryRetrievalEngramSource::Provider, |loaded| {
                loaded.source
            }),
        now,
        scheduling,
    )
    .await?;
    let retrieval_context = retrieval_context
        .map(|loaded| owner_cut.bind(loaded, now))
        .transpose()?;
    let retrieval_binding = retrieval_context
        .as_ref()
        .map(|bound| bound.binding)
        .unwrap_or_default();
    let expected_retrieval_context_digest = retrieval_binding.digest;
    let cut = owner_cut.into_cut();
    let observation = executor
        .run_async(request_work, {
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
        let lease_expires_unix_ms = context
            .lease_expires_unix_ms
            .map_or(lease_expires_unix_ms, |lease| {
                lease.min(lease_expires_unix_ms)
            });
        // ObserveOnly retains its current strict error policy. Its observation
        // computation has independent capacity and a parent-bounded budget;
        // the serving read's provider/SQL/final-use checks keep one delivery
        // deadline and never silently fall back after an observation failure.
        let shadow_work = executor.begin_shadow(request_work);
        let recall_work = if matches!(
            retrieval_application,
            CognitiveRetrievalApplication::ObserveOnly
        ) {
            &shadow_work
        } else {
            request_work
        };
        let recall_observation = observation.clone();
        let recall_cut = cut.clone();
        let context = context.context.clone();
        let query_digest = Digest32::of_bytes(query.as_bytes());
        let execution = executor
            .run(recall_work, RetrievalBlockingKind::Core, move |_| {
                Ok(execute_owner_observation(
                    &recall_observation,
                    &recall_cut,
                    &context,
                    query_digest,
                    acquired_at_unix_ms,
                    lease_expires_unix_ms,
                ))
            })
            .await
            .map_err(CognitiveContextError::ReadUnavailable)??;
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
    // truncation. With a current HNMF context, the set has already passed
    // generation-bound recall. The optional learned ranker may only permute
    // that admitted set; it cannot add records.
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
        let (ranked_items, rank_observation) = executor
            .run(request_work, RetrievalBlockingKind::Ranker, move |_| {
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
    let revalidation_now = now_seconds()?;
    let statuses = executor
        .run_async(request_work, {
            let store = store.clone();
            let access = access.clone();
            async move {
                store
                    .revalidate_memory_candidates(&access, &ordered_bindings, revalidation_now)
                    .await
            }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;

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
        #[cfg(feature = "hia-native")]
        {
            use delivery_native::DeliveryDecision;
            match delivery_native::decide(
                encoded_bytes,
                response.items.len(),
                limit,
                MAX_CONTEXT_JSON_BYTES,
            )? {
                DeliveryDecision::DropOversized => {
                    response.items.pop();
                    continue;
                }
                DeliveryDecision::Keep => {}
                DeliveryDecision::KeepAndFinish => break,
            }
        }
        #[cfg(not(feature = "hia-native"))]
        {
            if encoded_bytes > MAX_CONTEXT_JSON_BYTES - 1024 {
                response.items.pop();
                continue;
            }
            if response.items.len() == usize::from(limit) {
                break;
            }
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
        executor
            .run(request_work, RetrievalBlockingKind::Ranker, move |_| {
                ranker.revalidate()
            })
            .await
            .map_err(|_| CognitiveContextError::RankerUnavailable)?;
    }
    if current_retrieval.is_some() {
        source::current_binding_with_execution(
            current_retrieval,
            store,
            owner,
            body_generation,
            scheduling,
        )
        .await?
        .revalidate(retrieval_binding)?;
    }
    // Recheck after the awaited providers before returning pure preparation.
    // The outer wrapper still has currentness and publication checks to perform.
    revalidate_owner_cut_with_execution(store, owner, &cut, scheduling).await?;
    let learning = if learning_requested {
        let assignment =
            pending_assignment.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?;
        let delivered_candidates = if retrieval_application.applies_selection() {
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
            delivered_candidates
        } else {
            Vec::new()
        };
        let context_exposed = !delivered_candidates.is_empty();
        Some(PreparedRetrievalAssignment {
            observation: assignment,
            delivered_candidates,
            context_exposed,
            downstream_policy_digest: retrieval_application
                .applies_selection()
                .then_some(downstream_policy_digest)
                .flatten(),
            delivery_propensity: if retrieval_application.applies_selection() {
                delivery_propensity
            } else {
                ProbabilityQ32::ONE
            },
        })
    } else {
        None
    };
    scheduling.checkpoint()?;
    Ok(PreparedContextRead {
        response,
        cut,
        retrieval_context_digest: expected_retrieval_context_digest,
        owner_engram_binding: retrieval_binding.owner_engram,
        learning,
    })
}

#[cfg(test)]
pub(crate) async fn revalidate_with_retrieval_context(
    store: &CognitiveStore,
    request: RevalidationRequest<'_>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    revalidate_with_retrieval_context_and_owner_binding(store, request, None).await
}

pub(super) async fn revalidate_with_retrieval_context_and_owner_binding(
    store: &CognitiveStore,
    request: RevalidationRequest<'_>,
    expected_owner_engram: Option<source::OwnerEngramBinding>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let executor = RetrievalExecutor::new();
    let work = executor.begin_with_execution(RetrievalWorkClass::Delivery, &neural);
    let scheduling = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &work,
    };
    revalidate_with_retrieval_context_and_owner_binding_and_execution(
        store,
        request,
        expected_owner_engram,
        &scheduling,
    )
    .await
}

pub(super) async fn revalidate_with_retrieval_context_and_owner_binding_and_execution(
    store: &CognitiveStore,
    request: RevalidationRequest<'_>,
    expected_owner_engram: Option<source::OwnerEngramBinding>,
    scheduling: &ContextReadExecution<'_>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    let RevalidationRequest {
        owner,
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
        ranker,
        body_generation,
        current_retrieval,
    } = request;
    scheduling.checkpoint()?;
    let executor = scheduling.executor;
    let request_work = scheduling.request;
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
    let now = now_seconds()?;
    let owner_cut = source::read_owner_cut_with_execution(
        store,
        owner,
        current_retrieval.map_or(MemoryRetrievalEngramSource::Provider, |current| {
            current.engram_source()
        }),
        now,
        scheduling,
    )
    .await?;
    let cut = owner_cut.cut();
    if cut.snapshot().snapshot_digest != expected_snapshot {
        return Err(CognitiveStoreError::Conflict(
            "cognitive context snapshot is stale".to_string(),
        )
        .into());
    }

    let read = read_selected_items(cut, items)?;
    let retrieval_binding = match current_retrieval {
        Some(current) => {
            owner_cut
                .bind(
                    source::load_with_execution(current, store, owner, body_generation, scheduling)
                        .await?,
                    now,
                )?
                .binding
        }
        None => source::RetrievalBinding::default(),
    };
    source::revalidate_owner_binding(expected_owner_engram, retrieval_binding.owner_engram)?;
    let retrieval_context_digest = retrieval_binding.digest;
    let cut = owner_cut.into_cut();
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
        executor
            .run(request_work, RetrievalBlockingKind::Ranker, move |_| {
                ranker.revalidate()
            })
            .await
            .map_err(|_| CognitiveContextError::RankerUnavailable)?;
    }

    revalidate_owner_cut_with_execution(store, owner, &cut, scheduling).await?;
    scheduling.checkpoint()?;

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
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let executor = RetrievalExecutor::new();
    let work = executor.begin_with_execution(RetrievalWorkClass::Delivery, &neural);
    let scheduling = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &work,
    };
    revalidate_owner_cut_with_execution(store, owner, cut, &scheduling).await
}

pub(super) async fn revalidate_owner_cut_with_execution(
    store: &CognitiveStore,
    owner: &AgentId,
    cut: &DurableCognitiveSnapshot,
    scheduling: &ContextReadExecution<'_>,
) -> Result<(), CognitiveContextError> {
    scheduling.checkpoint()?;
    let access = CognitiveAccess::agent_private(owner.clone());
    let final_now = now_seconds()?;
    scheduling
        .executor
        .run_async(scheduling.request, {
            let store = store.clone();
            let cut = cut.clone();
            async move {
                store
                    .revalidate_lane_c_snapshot(
                        &access,
                        &CognitiveScope::AgentPrivate,
                        &cut,
                        final_now,
                    )
                    .await
            }
        })
        .await
        .map_err(CognitiveContextError::ReadUnavailable)??;
    scheduling.checkpoint()?;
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

pub(super) fn map_read_ids_error(error: ReadIdsError) -> CognitiveContextError {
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

pub(super) fn now_seconds() -> Result<i64, CognitiveStoreError> {
    let seconds = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?
        .as_secs();
    i64::try_from(seconds).map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))
}

#[cfg(test)]
#[path = "cognitive_context_tests.rs"]
mod tests;

#[cfg(test)]
#[path = "cognitive_context_owner_engram_tests.rs"]
mod owner_engram_tests;

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(super) async fn read_with_application_and_learning(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&std::sync::Arc<crate::CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    scheduling: &ContextReadExecution<'_>,
) -> Result<(CognitiveContextSnapshot, DurableCognitiveSnapshot), CognitiveContextError> {
    let prepared = prepare_read_with_execution(
        store,
        ReadRequest {
            owner,
            body_generation,
            query,
            limit,
            ranker,
            current_retrieval,
            learning_sink,
            request_id,
        },
        retrieval_application,
        scheduling,
    )
    .await?;
    if let (Some(sink), Some(learning)) = (learning_sink, prepared.learning) {
        let request_id = request_id.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?;
        let prepared_context_digest = if learning.context_exposed {
            Some(Digest32::of_bytes(
                &serde_json::to_vec(&prepared.response)
                    .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
            ))
        } else {
            None
        };
        let sink = std::sync::Arc::clone(sink);
        let owner = owner.clone();
        scheduling
            .executor
            .run(
                scheduling.request,
                RetrievalBlockingKind::Ledger,
                move |_| {
                    sink.append_preparation(
                        crate::cognitive_retrieval_learning::RetrievalPreparationRequestV1 {
                            owner: &owner,
                            body_generation,
                            request_id,
                            observation: &learning.observation,
                            prepared_candidates: &learning.delivered_candidates,
                            prepared_context_digest,
                            downstream_policy_digest: learning.downstream_policy_digest,
                            delivery_propensity: learning.delivery_propensity,
                        },
                    )
                },
            )
            .await
            .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?;
    }
    scheduling.checkpoint()?;
    Ok((prepared.response, prepared.cut))
}

pub(super) async fn revalidate_with_execution(
    input: ContextRevalidationRequest<'_>,
    scheduling: &ContextReadExecution<'_>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    let ContextRevalidationRequest {
        store,
        owner,
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
        ranker,
        body_generation,
        current_retrieval,
    } = input;
    revalidate_with_retrieval_context_and_owner_binding_and_execution(
        store,
        RevalidationRequest {
            owner,
            snapshot_digest,
            read_digest,
            omitted_records,
            items,
            plan,
            ranker,
            body_generation,
            current_retrieval,
        },
        None,
        scheduling,
    )
    .await
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(super) async fn read_with_retrieval_context_and_learning(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
    current_retrieval: Option<&std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&std::sync::Arc<crate::CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<(CognitiveContextSnapshot, DurableCognitiveSnapshot), CognitiveContextError> {
    let executor = RetrievalExecutor::new();
    let request = executor.begin_with_execution(RetrievalWorkClass::Delivery, execution);
    let work = ContextReadExecution {
        neural: execution,
        executor: &executor,
        request: &request,
    };
    read_with_application_and_learning(
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        if current_retrieval.is_some() {
            CognitiveRetrievalApplication::Apply
        } else {
            CognitiveRetrievalApplication::Compatibility
        },
        current_retrieval,
        learning_sink,
        request_id,
        &work,
    )
    .await
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(crate) async fn revalidate(
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&std::sync::Arc<crate::PinnedCognitiveRanker>>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    let executor = RetrievalExecutor::new();
    let request = executor.begin(RetrievalWorkClass::Delivery);
    let neural = crate::NeuralCognitiveExecutionV1::bounded_read();
    let work = ContextReadExecution {
        neural: &neural,
        executor: &executor,
        request: &request,
    };
    revalidate_with_execution(
        ContextRevalidationRequest {
            store,
            owner,
            snapshot_digest,
            read_digest,
            omitted_records,
            items,
            plan,
            ranker,
            body_generation: 1,
            current_retrieval: None,
        },
        &work,
    )
    .await
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(super) async fn load_retrieval_context(
    current: &std::sync::Arc<dyn crate::CurrentMemoryRetrievalContext>,
    owner: &AgentId,
    body_generation: u64,
    executor: &RetrievalExecutor,
    request_work: &RetrievalRequestWork,
) -> Result<RetrievalExecutionContextV1, CognitiveContextError> {
    let current = std::sync::Arc::clone(current);
    let owner = owner.clone();
    let deadline = request_work.deadline();
    // This compatibility read still commits to the existing context payload.
    // Publication binding/lease metadata are not treated as delivery admission.
    let (context, _publication_binding, _lease_expiry) = executor
        .run(request_work, RetrievalBlockingKind::Core, move |_| {
            current.acquire_context_before(&owner, body_generation, deadline)
        })
        .await
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    context
        .validate()
        .map_err(|_| CognitiveContextError::RetrievalContextUnavailable)?;
    Ok(context)
}
