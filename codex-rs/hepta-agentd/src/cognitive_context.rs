//! Final-use integrity wrapper for the canonical Agentd cognitive-context path.
//!
//! `cognitive_context_core.rs` prepares the established store and ranking read.
//! This layer authenticates the control plan and binds the exact response to a
//! bounded process-generation lease. The existing publication route records
//! its assignment only after the consumer echoes the exact response. Explicit
//! typed V2 separately retains operation-append facts before lease return;
//! neither constructing a read nor an append proves physical model exposure.

#[cfg(test)]
use std::collections::BTreeMap;
use std::sync::Arc;
use std::sync::Mutex;
#[cfg(test)]
use std::time::Duration;
#[cfg(test)]
use std::time::Instant;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_cognitive_store::DurableCognitiveStoreError as CognitiveStoreError;
use codex_hepta_contracts::AgentId;
use codex_hepta_control_plane::AuthenticatedContextRecordV1;
use codex_hepta_control_plane::AuthenticatedObservedContextV1;
use codex_hepta_control_plane::plan_authenticated_observed_context;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CognitiveContextItem;
use crate::CognitiveContextPlan;
use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;
use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::PinnedCognitiveRanker;
use crate::cognitive_retrieval_learning::RetrievalPreparationRequestV1;
use crate::config::CognitiveRetrievalApplication;
use crate::retrieval_executor::RetrievalBlockingKind;
use crate::retrieval_executor::RetrievalRequestWork;
use crate::retrieval_executor::RetrievalWorkClass;

#[path = "cognitive_context_clock.rs"]
mod clock;

#[path = "cognitive_context_candidates.rs"]
mod candidates;
#[path = "cognitive_context_core.rs"]
mod core;
#[path = "cognitive_context_recording.rs"]
mod recording;
#[path = "cognitive_context_typed.rs"]
mod typed;
pub(crate) use candidates::CandidateReadBoundary;
pub(crate) use candidates::CandidateReadError;
pub(crate) use candidates::read_objective_candidates;
#[cfg(test)]
pub(crate) use recording::CognitiveContextLearningCompletionV2;
use recording::ContextLearningRecordV1;
#[cfg(test)]
pub(crate) use typed::read_with_learning_receipt;
pub(crate) use typed::read_with_learning_receipt_and_execution;
#[cfg(feature = "hia-native")]
#[path = "cognitive_context_lease_native.rs"]
mod lease_native;
#[path = "cognitive_context_source.rs"]
mod source;

pub(crate) use core::CognitiveContextError;

#[path = "cognitive_context_publication.rs"]
mod publication;

#[path = "cognitive_context_identity.rs"]
mod identity;

#[cfg(any(test, feature = "hia-native"))]
use publication::CONTEXT_PLAN_LEASE_CAPACITY;
use publication::CONTEXT_PLAN_LEASE_DURATION;
use publication::ContextLearningPublication;
use publication::ContextPlanLeaseV1;
pub(crate) use publication::ContextPlanningHostV1;

#[cfg(all(test, feature = "hia-native"))]
impl ContextPlanningHostV1 {
    pub(crate) fn test_registered_lease_count(&self) -> Result<usize, CognitiveContextError> {
        self.leases
            .lock()
            .map(|leases| leases.len())
            .map_err(|_| conflict("context plan lease registry lock poisoned"))
    }
}

#[cfg(test)]
use publication::ContextPublication;
use publication::LearningAcknowledgmentState;
pub(crate) use publication::PreparedCognitiveContextAcknowledgment;
pub(crate) use publication::PreparedCognitiveContextPublication;
#[cfg(test)]
use publication::plan_lease_key;
use publication::register_plan_lease;
use publication::require_current_registration;
#[cfg(test)]
pub(crate) use publication::test_context_plans;
use publication::validate_plan_lease;

const REQUEST_BINDING_DOMAIN: &[u8] = b"hepta.agentd.context-request-binding.v3\0";

#[cfg(test)]
pub(crate) async fn read(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    read_with_retrieval_context_and_learning(
        test_context_plans(),
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        None,
        None,
        None,
    )
    .await
}

#[cfg(test)]
pub(crate) async fn read_with_retrieval_context(
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    read_with_retrieval_context_and_learning(
        test_context_plans(),
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        current_retrieval,
        None,
        None,
    )
    .await
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_with_retrieval_context_and_learning(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    prepare_with_retrieval_context_and_learning(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        current_retrieval,
        learning_sink,
        request_id,
    )
    .await
    .map(PreparedCognitiveContextPublication::publish)
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_with_retrieval_context_and_learning<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    prepare_with_retrieval_context_and_learning_and_execution(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        current_retrieval,
        learning_sink,
        request_id,
        &crate::NeuralCognitiveExecutionV1::bounded_read(),
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_with_retrieval_context_and_learning_and_execution<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    prepare_with_retrieval_application_and_learning_and_execution(
        context_plans,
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
        execution,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_with_retrieval_application_and_learning_and_execution<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    let request_work = context_plans.begin_execution(execution);
    prepare_with_retrieval_application_and_learning_with_work(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        retrieval_application,
        current_retrieval,
        learning_sink,
        request_id,
        execution,
        request_work,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_with_retrieval_application_and_learning_with_work<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
    request_work: Arc<RetrievalRequestWork>,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    prepare_with_retrieval_application_and_learning_with_work_and_recording(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        retrieval_application,
        current_retrieval,
        learning_sink,
        request_id,
        execution,
        request_work,
        &mut ContextLearningRecordV1::Legacy,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
async fn prepare_with_recording<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
    request_work: Arc<RetrievalRequestWork>,
    recording: &mut ContextLearningRecordV1<'_>,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    prepare_with_retrieval_application_and_learning_with_work_and_recording(
        context_plans,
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
        execution,
        request_work,
        recording,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
async fn prepare_with_retrieval_application_and_learning_with_work_and_recording<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
    request_work: Arc<RetrievalRequestWork>,
    recording: &mut ContextLearningRecordV1<'_>,
) -> Result<PreparedCognitiveContextPublication<'host>, CognitiveContextError> {
    let work = core::ContextReadExecution {
        neural: execution,
        executor: &context_plans.executor,
        request: &request_work,
    };
    work.checkpoint()?;
    if learning_sink.is_some() && request_id.is_none() {
        return Err(CognitiveContextError::RetrievalLearningUnavailable);
    }
    let core::PreparedContextRead {
        mut response,
        cut,
        retrieval_context_digest: prepared_retrieval_digest,
        owner_engram_binding,
        learning,
    } = core::prepare_read_with_execution(
        store,
        core::ReadRequest {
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
        &work,
    )
    .await?;

    // Observe-only changes selection, never the original owner/source checks.
    let active_retrieval = current_retrieval;
    let current_retrieval_binding = source::current_binding_with_execution(
        active_retrieval,
        store,
        owner,
        body_generation,
        &work,
    )
    .await?;
    current_retrieval_binding.revalidate(source::RetrievalBinding {
        digest: prepared_retrieval_digest,
        owner_engram: owner_engram_binding,
    })?;
    let retrieval_context_digest = current_retrieval_binding.digest;
    let ranker_policy_digest =
        current_ranker_policy_digest(ranker, owner, body_generation, &work).await?;
    // Request numbers restart in every AgentdClient. Only the serving owner
    // allocates the distinct observation identity shared by this read and ACK.
    let publication_id = context_plans
        .publication_ids
        .issue(owner, body_generation, request_id)?;
    let request_binding_digest = request_binding_digest(
        owner,
        body_generation,
        query,
        limit,
        request_id,
        publication_id,
        &response.snapshot_digest,
        &response.read_digest,
        retrieval_context_digest,
        ranker_policy_digest,
    );

    let plan = response.plan.as_ref().ok_or_else(|| {
        conflict("canonical cognitive context response is missing its control plan")
    })?;
    let records = authenticated_records(&response.items)?;
    let mut pre_plan = response.clone();
    pre_plan.plan = None;
    let encoded_context = serde_json::to_vec(&pre_plan)
        .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?;
    let observed_at_micros = u64::try_from(
        context_plans
            .clock
            .now()
            .duration_since(context_plans.started)
            .as_micros(),
    )
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?;
    let expires_at_micros = observed_at_micros
        .checked_add(1_000_000)
        .ok_or_else(|| conflict("context plan monotonic expiry overflow"))?;
    let authenticated = plan_authenticated_observed_context(AuthenticatedObservedContextV1 {
        owner_id: StableId::new(owner.as_str())
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        body_generation: Generation::new(body_generation)
            .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
        source_snapshot_digest: response.snapshot_digest.parse().map_err(|error| {
            CognitiveStoreError::Invalid(format!("invalid context snapshot digest: {error}"))
        })?,
        read_digest: response.read_digest.parse().map_err(|error| {
            CognitiveStoreError::Invalid(format!("invalid context read digest: {error}"))
        })?,
        request_binding_digest,
        records: &records,
        encoded_context: &encoded_context,
        maximum_context_bytes: crate::MAX_COGNITIVE_CONTEXT_BYTES as u32,
        observed_at_micros,
        expires_at_micros,
    })
    .map_err(|error| CognitiveStoreError::Unavailable(error.to_string()))?;

    if authenticated.read_allowed != plan.read_allowed
        || authenticated.context_digest.to_string() != plan.evaluated_context_digest
    {
        return Err(conflict(
            "authenticated context plan disagrees with the published compatibility plan",
        ));
    }

    // The wrapper awaits live authorities after the core read. Retain and
    // recheck the original owner cut before registering a publication lease.
    core::revalidate_owner_cut_with_execution(store, owner, &cut, &work).await?;
    let authenticated_receipt_digest = authenticated.evaluation.plan.receipt_digest();
    // Publish the actual authenticated plan receipt. Its request binding now
    // includes the owner-issued publication identity and original wire ID.
    // The core compatibility plan above still proves the same read decision.
    response
        .plan
        .as_mut()
        .ok_or_else(|| conflict("context plan disappeared"))?
        .plan_receipt_digest = authenticated_receipt_digest.to_string();
    let published_context_digest = if !learning
        .as_ref()
        .is_some_and(|prepared| prepared.context_exposed)
    {
        None
    } else {
        Some(Digest32::of_bytes(&serde_json::to_vec(&response).map_err(
            |error| CognitiveStoreError::Invalid(error.to_string()),
        )?))
    };
    // The existing publication-selector route defers its Ledger fact until
    // the exact-response ACK. Typed V2 retains a distinct operation fact before
    // returning a lease; neither profile proves physical model exposure.
    let (learning, expires_at) = match recording {
        ContextLearningRecordV1::Legacy => {
            let learning = match (learning_sink, learning) {
                (Some(sink), Some(prepared)) => {
                    let request_id =
                        request_id.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?;
                    let assignment = CognitiveRetrievalLearningSink::prepare_assignment(
                        owner,
                        body_generation,
                        request_id,
                        publication_id,
                        &prepared.observation,
                        &prepared.delivered_candidates,
                        prepared.context_exposed,
                        published_context_digest,
                        prepared.downstream_policy_digest,
                        prepared.delivery_propensity,
                    )
                    .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?;
                    let preparation_sink = Arc::clone(sink);
                    let preparation_owner = owner.clone();
                    context_plans
                        .run_learning(work.request, execution, move || {
                            preparation_sink.append_preparation_for_publication(
                                RetrievalPreparationRequestV1 {
                                    owner: &preparation_owner,
                                    body_generation,
                                    request_id,
                                    observation: &prepared.observation,
                                    prepared_candidates: &prepared.delivered_candidates,
                                    prepared_context_digest: published_context_digest,
                                    downstream_policy_digest: prepared.downstream_policy_digest,
                                    delivery_propensity: prepared.delivery_propensity,
                                },
                                publication_id,
                            )
                        })
                        .await
                        .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?;
                    Some(ContextLearningPublication {
                        sink: Arc::clone(sink),
                        assignment,
                        acknowledgment: Mutex::new(LearningAcknowledgmentState::Pending),
                        dispatch_claimed: std::sync::atomic::AtomicBool::new(false),
                        completed: tokio::sync::Notify::new(),
                    })
                }
                (None, None) => None,
                _ => return Err(CognitiveContextError::RetrievalLearningUnavailable),
            };
            let expires_at = context_plans
                .clock
                .now()
                .checked_add(CONTEXT_PLAN_LEASE_DURATION)
                .ok_or_else(|| conflict("context plan lease expiry overflow"))?;
            (learning, expires_at)
        }
        ContextLearningRecordV1::Tracked { .. } => {
            let (sink, prepared) = match (learning_sink, learning) {
                (Some(sink), Some(prepared)) => (sink, prepared),
                _ => return Err(CognitiveContextError::RetrievalLearningUnavailable),
            };
            // Do not restart the authenticated window while awaiting the writer.
            let expires_at = context_plans
                .started
                .checked_add(std::time::Duration::from_micros(expires_at_micros))
                .ok_or_else(|| conflict("context plan lease expiry overflow"))?;
            if context_plans.clock.now() >= expires_at {
                return Err(conflict("typed context plan expired before its append"));
            }
            work.checkpoint()?;
            recording
                .append(
                    context_plans,
                    &request_work,
                    execution,
                    sink,
                    owner,
                    body_generation,
                    request_id.ok_or(CognitiveContextError::RetrievalLearningUnavailable)?,
                    prepared.observation,
                    prepared.delivered_candidates,
                    prepared.context_exposed,
                    published_context_digest,
                    prepared.downstream_policy_digest,
                    prepared.delivery_propensity,
                )
                .await?;
            // All failures after append retain the original typed progress.
            source::current_binding_with_execution(
                active_retrieval,
                store,
                owner,
                body_generation,
                &work,
            )
            .await?
            .revalidate(source::RetrievalBinding {
                digest: prepared_retrieval_digest,
                owner_engram: owner_engram_binding,
            })?;
            if current_ranker_policy_digest(ranker, owner, body_generation, &work).await?
                != ranker_policy_digest
            {
                return Err(CognitiveContextError::RankerUnavailable);
            }
            core::revalidate_owner_cut_with_execution(store, owner, &cut, &work).await?;
            if context_plans.clock.now() >= expires_at {
                return Err(conflict("typed context plan expired after its append"));
            }
            // No second publication-domain assignment can be issued on ACK.
            (None, expires_at)
        }
    };
    // Durable preparation can suspend. Reobserve the same original authorities
    // and owner cut before registering a response; never refresh request time.
    source::current_binding_with_execution(active_retrieval, store, owner, body_generation, &work)
        .await?
        .revalidate(source::RetrievalBinding {
            digest: retrieval_context_digest,
            owner_engram: owner_engram_binding,
        })?;
    if current_ranker_policy_digest(ranker, owner, body_generation, &work).await?
        != ranker_policy_digest
    {
        return Err(CognitiveContextError::RankerUnavailable);
    }
    core::revalidate_owner_cut_with_execution(store, owner, &cut, &work).await?;
    work.checkpoint()?;
    let registration = register_plan_lease(
        context_plans,
        owner,
        body_generation,
        &response,
        ContextPlanLeaseV1 {
            publication_id,
            wire_receipt_digest: authenticated_receipt_digest.to_string(),
            authenticated_receipt_digest,
            request_binding_digest,
            retrieval_context_digest,
            owner_engram_binding,
            ranker_policy_digest,
            expires_at,
        },
        learning,
    )?;
    let prepared = PreparedCognitiveContextPublication {
        response,
        registration,
        execution: execution.clone(),
        request_work: Arc::clone(&request_work),
    };
    prepared.require_current_execution()?;
    Ok(prepared)
}

#[cfg(test)]
pub(crate) async fn revalidate(
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    revalidate_with_retrieval_context(
        test_context_plans(),
        store,
        owner,
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
        ranker,
        1,
        None,
    )
    .await
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(crate) async fn revalidate_with_retrieval_context(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    prepare_revalidation_with_retrieval_context(
        context_plans,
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
    )
    .await?
    .acknowledge()
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_revalidation_with_retrieval_context<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
) -> Result<PreparedCognitiveContextAcknowledgment<'host>, CognitiveContextError> {
    prepare_revalidation_with_retrieval_context_and_execution(
        context_plans,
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
        &crate::NeuralCognitiveExecutionV1::bounded_read(),
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_revalidation_with_retrieval_context_and_execution<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<PreparedCognitiveContextAcknowledgment<'host>, CognitiveContextError> {
    let request_work = Arc::new(
        context_plans
            .executor
            .begin_with_execution(RetrievalWorkClass::Delivery, execution),
    );
    prepare_revalidation_with_work(
        context_plans,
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
        execution,
        request_work,
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn prepare_revalidation_with_work<'host>(
    context_plans: &'host ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    execution: &crate::NeuralCognitiveExecutionV1,
    request_work: Arc<RetrievalRequestWork>,
) -> Result<PreparedCognitiveContextAcknowledgment<'host>, CognitiveContextError> {
    let work = core::ContextReadExecution {
        neural: execution,
        executor: &context_plans.executor,
        request: &request_work,
    };
    work.checkpoint()?;
    let plan = plan.ok_or_else(|| conflict("cognitive context final use requires a plan"))?;
    let current_retrieval_binding = source::current_binding_with_execution(
        current_retrieval,
        store,
        owner,
        body_generation,
        &work,
    )
    .await?;
    let retrieval_context_digest = current_retrieval_binding.digest;
    let ranker_policy_digest =
        current_ranker_policy_digest(ranker, owner, body_generation, &work).await?;
    let registration = validate_plan_lease(
        context_plans,
        owner,
        body_generation,
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
        retrieval_context_digest,
        ranker_policy_digest,
    )?;
    source::revalidate_owner_binding(
        registration.owner_engram_binding,
        current_retrieval_binding.owner_engram,
    )?;
    let response = core::revalidate_with_retrieval_context_and_owner_binding_and_execution(
        store,
        core::RevalidationRequest {
            owner,
            snapshot_digest,
            read_digest,
            omitted_records,
            items,
            plan: Some(plan),
            ranker,
            body_generation,
            current_retrieval,
        },
        registration.owner_engram_binding,
        &work,
    )
    .await?;
    work.checkpoint()?;
    require_current_registration(context_plans, &registration)?;
    Ok(PreparedCognitiveContextAcknowledgment {
        response,
        registration,
        context_plans,
        store: store.clone(),
        owner: owner.clone(),
        body_generation,
        echoed: CognitiveContextSnapshot {
            snapshot_digest: snapshot_digest.to_string(),
            read_digest: read_digest.to_string(),
            omitted_records,
            items: items.to_vec(),
            plan: Some(plan.clone()),
        },
        ranker: ranker.cloned(),
        current_retrieval: current_retrieval.cloned(),
        execution: execution.clone(),
        request_work: Arc::clone(&request_work),
    })
}

fn authenticated_records(
    items: &[CognitiveContextItem],
) -> Result<Vec<AuthenticatedContextRecordV1>, CognitiveContextError> {
    items
        .iter()
        .map(|item| {
            Ok(AuthenticatedContextRecordV1 {
                record_id: StableId::new(item.memory_id.as_str())
                    .map_err(|error| CognitiveStoreError::Invalid(error.to_string()))?,
                revision: item.revision,
                content_digest: item.content_sha256.parse().map_err(|error| {
                    CognitiveStoreError::Invalid(format!(
                        "invalid cognitive content digest: {error}"
                    ))
                })?,
            })
        })
        .collect()
}

#[allow(clippy::too_many_arguments)]
fn request_binding_digest(
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    request_id: Option<u64>,
    publication_id: Digest32,
    snapshot_digest: &str,
    read_digest: &str,
    retrieval_context_digest: Option<Digest32>,
    ranker_policy_digest: Option<Digest32>,
) -> Digest32 {
    let mut bytes = REQUEST_BINDING_DOMAIN.to_vec();
    push_bytes(&mut bytes, owner.as_str().as_bytes());
    bytes.extend_from_slice(&body_generation.to_be_bytes());
    bytes.extend_from_slice(publication_id.as_array());
    push_bytes(&mut bytes, query.as_bytes());
    bytes.extend_from_slice(&limit.to_be_bytes());
    match request_id {
        Some(request_id) => {
            bytes.push(1);
            bytes.extend_from_slice(&request_id.to_be_bytes());
        }
        None => bytes.push(0),
    }
    push_bytes(&mut bytes, snapshot_digest.as_bytes());
    push_bytes(&mut bytes, read_digest.as_bytes());
    push_optional_digest(&mut bytes, retrieval_context_digest);
    push_optional_digest(&mut bytes, ranker_policy_digest);
    Digest32::of_bytes(&bytes)
}

async fn current_ranker_policy_digest(
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    owner: &AgentId,
    body_generation: u64,
    work: &core::ContextReadExecution<'_>,
) -> Result<Option<Digest32>, CognitiveContextError> {
    let Some(ranker) = ranker else {
        return Ok(None);
    };
    let ranker = Arc::clone(ranker);
    let owner = owner.clone();
    work.checkpoint()?;
    let digest = work
        .executor
        .run(work.request, RetrievalBlockingKind::Ranker, move |_| {
            ranker.current_policy_digest(&owner, body_generation)
        })
        .await
        .map_err(|_| CognitiveContextError::RankerUnavailable)?;
    work.checkpoint()?;
    Ok(Some(digest))
}

fn push_bytes(bytes: &mut Vec<u8>, value: &[u8]) {
    bytes.extend_from_slice(&u64::try_from(value.len()).unwrap_or(u64::MAX).to_be_bytes());
    bytes.extend_from_slice(value);
}

fn push_optional_digest(bytes: &mut Vec<u8>, value: Option<Digest32>) {
    match value {
        Some(value) => {
            bytes.push(1);
            bytes.extend_from_slice(value.as_array());
        }
        None => bytes.push(0),
    }
}

fn conflict(message: &str) -> CognitiveContextError {
    CognitiveStoreError::Conflict(message.to_string()).into()
}

#[cfg(test)]
mod integrity_tests {
    use super::*;

    fn owner() -> AgentId {
        AgentId::parse("00000000-0000-4000-8000-000000000199").unwrap()
    }

    fn plan(receipt: &str) -> CognitiveContextPlan {
        CognitiveContextPlan {
            evaluated_context_digest: Digest32::of_bytes(b"context").to_string(),
            plan_receipt_digest: receipt.to_string(),
            read_allowed: true,
        }
    }

    #[test]
    fn substituted_plan_receipt_is_rejected_by_generation_lease() {
        let owner = owner();
        let original = plan(&Digest32::of_bytes(b"receipt").to_string());
        let response = CognitiveContextSnapshot {
            snapshot_digest: Digest32::of_bytes(b"snapshot").to_string(),
            read_digest: Digest32::of_bytes(b"read").to_string(),
            omitted_records: 0,
            items: vec![],
            plan: Some(original.clone()),
        };
        let issuer = ContextPlanningHostV1::default();
        register_plan_lease(
            &issuer,
            &owner,
            1,
            &response,
            ContextPlanLeaseV1 {
                publication_id: Digest32::of_bytes(b"publication"),
                wire_receipt_digest: original.plan_receipt_digest.clone(),
                authenticated_receipt_digest: original.plan_receipt_digest.parse().unwrap(),
                request_binding_digest: Digest32::of_bytes(b"request"),
                retrieval_context_digest: None,
                owner_engram_binding: None,
                ranker_policy_digest: None,
                expires_at: Instant::now() + Duration::from_secs(1),
            },
            None,
        )
        .unwrap()
        .publish();
        assert!(
            validate_plan_lease(
                &issuer,
                &owner,
                1,
                &response.snapshot_digest,
                &response.read_digest,
                0,
                &[],
                &original,
                None,
                None,
            )
            .is_ok()
        );
        assert!(
            validate_plan_lease(
                &ContextPlanningHostV1::default(),
                &owner,
                1,
                &response.snapshot_digest,
                &response.read_digest,
                0,
                &[],
                &original,
                None,
                None,
            )
            .is_err()
        );
        let mut substituted = original;
        substituted.plan_receipt_digest = Digest32::of_bytes(b"substituted").to_string();
        assert!(
            validate_plan_lease(
                &issuer,
                &owner,
                1,
                &response.snapshot_digest,
                &response.read_digest,
                0,
                &[],
                &substituted,
                None,
                None,
            )
            .is_err()
        );
    }
}

#[cfg(test)]
#[path = "cognitive_context_lease_tests.rs"]
mod lease_tests;

#[cfg(all(test, unix))]
#[path = "cognitive_context_compact_tests.rs"]
mod compact_current_tests;

#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_with_retrieval_context_and_learning_and_execution(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    let prepared = prepare_with_retrieval_context_and_learning_and_execution(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        current_retrieval,
        learning_sink,
        request_id,
        execution,
    )
    .await?;
    prepared.require_current_execution()?;
    Ok(prepared.publish())
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_with_retrieval_application_and_learning_and_execution(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    let prepared = prepare_with_retrieval_application_and_learning_and_execution(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        retrieval_application,
        current_retrieval,
        learning_sink,
        request_id,
        execution,
    )
    .await?;
    prepared.require_current_execution()?;
    Ok(prepared.publish())
}

#[cfg(test)]
#[allow(clippy::too_many_arguments)]
pub(crate) async fn read_with_retrieval_application_and_learning(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    body_generation: u64,
    query: &str,
    limit: u16,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    retrieval_application: CognitiveRetrievalApplication,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    learning_sink: Option<&Arc<CognitiveRetrievalLearningSink>>,
    request_id: Option<u64>,
) -> Result<CognitiveContextSnapshot, CognitiveContextError> {
    read_with_retrieval_application_and_learning_and_execution(
        context_plans,
        store,
        owner,
        body_generation,
        query,
        limit,
        ranker,
        retrieval_application,
        current_retrieval,
        learning_sink,
        request_id,
        &crate::NeuralCognitiveExecutionV1::bounded_read(),
    )
    .await
}

#[allow(clippy::too_many_arguments)]
pub(crate) async fn revalidate_with_retrieval_context_and_execution(
    context_plans: &ContextPlanningHostV1,
    store: &CognitiveStore,
    owner: &AgentId,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: Option<&CognitiveContextPlan>,
    ranker: Option<&Arc<PinnedCognitiveRanker>>,
    body_generation: u64,
    current_retrieval: Option<&Arc<dyn CurrentMemoryRetrievalContext>>,
    execution: &crate::NeuralCognitiveExecutionV1,
) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
    prepare_revalidation_with_retrieval_context_and_execution(
        context_plans,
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
        execution,
    )
    .await?
    .acknowledge()
    .await
}
