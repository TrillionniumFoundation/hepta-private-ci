//! Process-generation publication leases and single-writer consumer ACKs.
//! A committed exposure is historical evidence. Fresh final use still requires
//! owner, lease and serving-state validation after any durable writer wait.

use std::collections::BTreeMap;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
#[cfg(test)]
use std::sync::OnceLock;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_cognitive_store::DurableCognitiveStore as CognitiveStore;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::RetrievalAssignmentFact;
use codex_hepta_types::Digest32;

use crate::COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1;
use crate::CognitiveContextAcknowledgmentV1;
use crate::CognitiveContextItem;
use crate::CognitiveContextPlan;
use crate::CognitiveContextRevalidation;
use crate::CognitiveContextSnapshot;
use crate::CognitiveRetrievalLearningSink;
use crate::CurrentMemoryRetrievalContext;
use crate::PinnedCognitiveRanker;
use crate::cognitive_retrieval_learning::RetainedRetrievalAssignmentReceiptV1;

use super::CognitiveContextError;
use super::clock::ContextPlanClock;
use super::conflict;
use super::identity::ContextPublicationIds;
use super::prepare_revalidation_with_retrieval_context;
use super::push_bytes;

pub(super) const CONTEXT_PLAN_LEASE_CAPACITY: usize = 1024;
pub(super) const CONTEXT_PLAN_LEASE_DURATION: Duration = Duration::from_secs(1);
const PLAN_LEASE_KEY_DOMAIN: &[u8] = b"hepta.agentd.context-plan-lease-key.v2\0";

#[derive(Clone, Debug)]
pub(super) struct ContextPlanLeaseV1 {
    pub(super) publication_id: Digest32,
    pub(super) wire_receipt_digest: String,
    pub(super) authenticated_receipt_digest: Digest32,
    pub(super) request_binding_digest: Digest32,
    pub(super) retrieval_context_digest: Option<Digest32>,
    pub(super) owner_engram_binding: Option<super::source::OwnerEngramBinding>,
    pub(super) ranker_policy_digest: Option<Digest32>,
    pub(super) expires_at: Instant,
}

#[derive(Clone, Debug)]
pub(super) enum LearningAcknowledgmentState {
    Pending,
    Committed(Arc<RetainedRetrievalAssignmentReceiptV1>),
    Rejected,
}

pub(super) struct ContextLearningPublication {
    pub(super) sink: Arc<CognitiveRetrievalLearningSink>,
    pub(super) assignment: RetrievalAssignmentFact,
    pub(super) acknowledgment: Mutex<LearningAcknowledgmentState>,
}

impl ContextLearningPublication {
    fn acknowledge(
        &self,
        expires_at: Instant,
        clock: &ContextPlanClock,
    ) -> Result<Arc<RetainedRetrievalAssignmentReceiptV1>, ()> {
        let mut state = self.acknowledgment.lock().map_err(|_| ())?;
        match &*state {
            LearningAcknowledgmentState::Committed(receipt) => return Ok(Arc::clone(receipt)),
            LearningAcknowledgmentState::Rejected => return Err(()),
            LearningAcknowledgmentState::Pending => {}
        }
        if clock.now() >= expires_at {
            return Err(());
        }
        match self
            .sink
            .append_prepared_assignment(self.assignment.clone())
        {
            Ok(receipt) => {
                let receipt = Arc::new(receipt);
                *state = LearningAcknowledgmentState::Committed(Arc::clone(&receipt));
                Ok(receipt)
            }
            Err(_) => {
                *state = LearningAcknowledgmentState::Rejected;
                Err(())
            }
        }
    }
}

pub(super) struct ContextPublication {
    pub(super) published: AtomicBool,
    pub(super) learning: Option<ContextLearningPublication>,
}

impl fmt::Debug for ContextPublication {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ContextPublication")
            .field("published", &self.published.load(Ordering::Acquire))
            .field("learning_configured", &self.learning.is_some())
            .finish()
    }
}

#[derive(Debug)]
pub(super) struct RegisteredContextPlanLease {
    pub(super) lease: ContextPlanLeaseV1,
    pub(super) publication: Arc<ContextPublication>,
}

pub(super) struct ContextPlanLeaseRegistration<'host> {
    pub(super) context_plans: &'host ContextPlanningHostV1,
    pub(super) key: String,
    pub(super) publication: Arc<ContextPublication>,
    pub(super) committed: bool,
}

impl ContextPlanLeaseRegistration<'_> {
    pub(super) fn publish(mut self) {
        self.publication.published.store(true, Ordering::Release);
        self.committed = true;
    }
}

impl Drop for ContextPlanLeaseRegistration<'_> {
    fn drop(&mut self) {
        if !self.committed {
            remove_own_lease(self.context_plans, &self.key, &self.publication);
        }
    }
}

/// The serving dispatcher still has lifecycle/readiness fences to complete.
/// Dropping this preparation removes only this registration and never appends
/// a learning fact. Publication itself has no I/O or additional failure point.
pub(crate) struct PreparedCognitiveContextPublication<'host> {
    pub(super) response: CognitiveContextSnapshot,
    pub(super) registration: ContextPlanLeaseRegistration<'host>,
}

impl PreparedCognitiveContextPublication<'_> {
    pub(crate) fn publish(self) -> CognitiveContextSnapshot {
        self.registration.publish();
        self.response
    }
}

#[derive(Debug)]
pub(super) struct ValidatedContextPlanLease {
    pub(super) owner_engram_binding: Option<super::source::OwnerEngramBinding>,
    pub(super) key: String,
    pub(super) publication: Arc<ContextPublication>,
    pub(super) expires_at: Instant,
}

/// This request has echoed the exact issued response and passed owner checks.
/// The serving dispatcher must also pass its original post-I/O generation and
/// readiness fences before asking the existing learning owner to acknowledge.
pub(crate) struct PreparedCognitiveContextAcknowledgment<'host> {
    pub(super) response: CognitiveContextRevalidation,
    pub(super) registration: ValidatedContextPlanLease,
    pub(super) context_plans: &'host ContextPlanningHostV1,
    pub(super) store: CognitiveStore,
    pub(super) owner: AgentId,
    pub(super) body_generation: u64,
    pub(super) echoed: CognitiveContextSnapshot,
    pub(super) ranker: Option<Arc<PinnedCognitiveRanker>>,
    pub(super) current_retrieval: Option<Arc<dyn CurrentMemoryRetrievalContext>>,
}

impl PreparedCognitiveContextAcknowledgment<'_> {
    pub(crate) async fn acknowledge(
        self,
    ) -> Result<CognitiveContextRevalidation, CognitiveContextError> {
        self.acknowledge_with_selector()
            .await
            .map(|acknowledgment| acknowledgment.revalidation)
    }

    pub(crate) async fn acknowledge_with_selector(
        self,
    ) -> Result<CognitiveContextAcknowledgmentV1, CognitiveContextError> {
        require_current_registration(self.context_plans, &self.registration)?;
        if self.registration.publication.learning.is_some() {
            let publication = Arc::clone(&self.registration.publication);
            let expires_at = self.registration.expires_at;
            let clock = self.context_plans.clock.clone();
            let result = tokio::task::spawn_blocking(move || {
                // Do not begin an append for a request that expired in the
                // blocking queue. This remains an observation, not an atomic
                // lock over the independent SQLite and Ledger owners.
                if clock.now() >= expires_at {
                    return Err(());
                }
                publication
                    .learning
                    .as_ref()
                    .ok_or(())?
                    .acknowledge(expires_at, &clock)
            })
            .await;
            let retained = match result {
                Ok(Ok(retained)) => retained,
                _ => {
                    remove_own_lease(
                        self.context_plans,
                        &self.registration.key,
                        &self.registration.publication,
                    );
                    return Err(CognitiveContextError::RetrievalLearningUnavailable);
                }
            };
            // The consumer already possessed and echoed the original response.
            // Once the owner append begins, cancelling this ACK future does
            // not undo that exposure or launch another writer. The blocking
            // owner keeps the one result in the shared publication; inference
            // journal evidence is still required for actual model use.
            // Durable I/O may outlive this serving lease or an independent
            // owner cut. A truthful historical exposure is retained even when
            // fresh final use must now be refused; never append a second fact.
            let current = prepare_revalidation_with_retrieval_context(
                self.context_plans,
                &self.store,
                &self.owner,
                &self.echoed.snapshot_digest,
                &self.echoed.read_digest,
                self.echoed.omitted_records,
                &self.echoed.items,
                self.echoed.plan.as_ref(),
                self.ranker.as_ref(),
                self.body_generation,
                self.current_retrieval.as_ref(),
            )
            .await?;
            require_current_registration(self.context_plans, &self.registration)?;
            let selector = retained
                .selector(&self.owner, self.body_generation)
                .map_err(|_| CognitiveContextError::RetrievalLearningUnavailable)?;
            return Ok(CognitiveContextAcknowledgmentV1 {
                schema_version: COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1,
                revalidation: current.response,
                retrieval_assignment: Some(selector),
            });
        }
        Ok(CognitiveContextAcknowledgmentV1 {
            schema_version: COGNITIVE_RETRIEVAL_OWNER_SELECTOR_SCHEMA_V1,
            revalidation: self.response,
            retrieval_assignment: None,
        })
    }
}

/// Owned by the serving Agentd instance. Nothing in this registry survives a
/// process restart or grants a capability to perform effects.
#[derive(Debug)]
pub(crate) struct ContextPlanningHostV1 {
    pub(super) leases: Mutex<BTreeMap<String, RegisteredContextPlanLease>>,
    pub(super) started: Instant,
    pub(super) clock: ContextPlanClock,
    pub(super) publication_ids: ContextPublicationIds,
}

impl Default for ContextPlanningHostV1 {
    fn default() -> Self {
        Self {
            leases: Mutex::default(),
            started: Instant::now(),
            clock: ContextPlanClock::default(),
            publication_ids: ContextPublicationIds::default(),
        }
    }
}

#[cfg(test)]
impl ContextPlanningHostV1 {
    pub(crate) fn advance_manual_clock_for_test(&self, duration: Duration) {
        self.clock.advance(duration);
    }

    pub(crate) fn with_manual_clock_for_test() -> Self {
        let started = Instant::now();
        Self {
            started,
            clock: ContextPlanClock::frozen(started),
            ..Self::default()
        }
    }
}

#[cfg(test)]
pub(crate) fn test_context_plans() -> &'static ContextPlanningHostV1 {
    static TEST_PLANS: OnceLock<ContextPlanningHostV1> = OnceLock::new();
    TEST_PLANS.get_or_init(ContextPlanningHostV1::default)
}

fn publication_lease_key(
    owner: &AgentId,
    body_generation: u64,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: &CognitiveContextPlan,
) -> String {
    let mut bytes = PLAN_LEASE_KEY_DOMAIN.to_vec();
    push_bytes(&mut bytes, owner.as_str().as_bytes());
    bytes.extend_from_slice(&body_generation.to_be_bytes());
    push_bytes(&mut bytes, snapshot_digest.as_bytes());
    push_bytes(&mut bytes, read_digest.as_bytes());
    bytes.extend_from_slice(&omitted_records.to_be_bytes());
    push_bytes(&mut bytes, plan.evaluated_context_digest.as_bytes());
    push_bytes(&mut bytes, plan.plan_receipt_digest.as_bytes());
    bytes.push(u8::from(plan.read_allowed));
    bytes.extend_from_slice(&(items.len() as u64).to_be_bytes());
    for item in items {
        push_bytes(&mut bytes, item.memory_id.as_bytes());
        bytes.extend_from_slice(&item.revision.to_be_bytes());
        push_bytes(&mut bytes, item.content_sha256.as_bytes());
    }
    Digest32::of_bytes(&bytes).to_string()
}

pub(super) fn plan_lease_key(
    owner: &AgentId,
    body_generation: u64,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: &CognitiveContextPlan,
) -> String {
    let mut bytes = b"hepta.agentd.context-plan-lease-key.v1\0".to_vec();
    push_bytes(&mut bytes, owner.as_str().as_bytes());
    bytes.extend_from_slice(&body_generation.to_be_bytes());
    push_bytes(&mut bytes, snapshot_digest.as_bytes());
    push_bytes(&mut bytes, read_digest.as_bytes());
    bytes.extend_from_slice(&omitted_records.to_be_bytes());
    push_bytes(&mut bytes, plan.evaluated_context_digest.as_bytes());
    bytes.push(u8::from(plan.read_allowed));
    bytes.extend_from_slice(&(items.len() as u64).to_be_bytes());
    for item in items {
        push_bytes(&mut bytes, item.memory_id.as_bytes());
        bytes.extend_from_slice(&item.revision.to_be_bytes());
        push_bytes(&mut bytes, item.content_sha256.as_bytes());
    }
    Digest32::of_bytes(&bytes).to_string()
}

#[cfg(feature = "hia-native")]
struct NativePublicationCleanup {
    after_expiry: BTreeMap<String, ContextPlanLeaseV1>,
    before_insert: BTreeMap<String, ContextPlanLeaseV1>,
}

#[cfg(feature = "hia-native")]
fn native_publication_cleanup(
    leases: &BTreeMap<String, RegisteredContextPlanLease>,
    origin: Instant,
    now: Instant,
    preserve_replay: bool,
) -> Result<NativePublicationCleanup, CognitiveContextError> {
    let source: BTreeMap<String, ContextPlanLeaseV1> = leases
        .iter()
        .map(|(key, value)| (key.clone(), value.lease.clone()))
        .collect();
    let mut before_insert = source.clone();
    super::lease_native::cleanup(&mut before_insert, origin, now)?;
    let after_expiry = if preserve_replay && source.len() == CONTEXT_PLAN_LEASE_CAPACITY {
        let mut first: BTreeMap<_, _> = source
            .iter()
            .take(CONTEXT_PLAN_LEASE_CAPACITY / 2)
            .map(|(key, value)| (key.clone(), value.clone()))
            .collect();
        let mut second: BTreeMap<_, _> = source
            .into_iter()
            .skip(CONTEXT_PLAN_LEASE_CAPACITY / 2)
            .collect();
        super::lease_native::cleanup(&mut first, origin, now)?;
        super::lease_native::cleanup(&mut second, origin, now)?;
        first.extend(second);
        first
    } else {
        before_insert.clone()
    };
    Ok(NativePublicationCleanup {
        after_expiry,
        before_insert,
    })
}

pub(super) fn register_plan_lease<'host>(
    context_plans: &'host ContextPlanningHostV1,
    owner: &AgentId,
    body_generation: u64,
    response: &CognitiveContextSnapshot,
    lease: ContextPlanLeaseV1,
    learning: Option<ContextLearningPublication>,
) -> Result<ContextPlanLeaseRegistration<'host>, CognitiveContextError> {
    if lease.publication_id.is_zero()
        || lease.authenticated_receipt_digest.is_zero()
        || lease.request_binding_digest.is_zero()
    {
        return Err(conflict(
            "authenticated context plan lease contains an empty digest",
        ));
    }
    let plan = response.plan.as_ref().ok_or_else(|| {
        conflict("canonical cognitive context response is missing its control plan")
    })?;
    if learning.is_some()
        && (lease.wire_receipt_digest != plan.plan_receipt_digest
            || lease.authenticated_receipt_digest.to_string() != plan.plan_receipt_digest)
    {
        return Err(conflict(
            "published context receipt is not the authenticated plan",
        ));
    }
    let key_for = if learning.is_some() {
        publication_lease_key
    } else {
        plan_lease_key
    };
    let key = key_for(
        owner,
        body_generation,
        &response.snapshot_digest,
        &response.read_digest,
        response.omitted_records,
        &response.items,
        plan,
    );
    let now = context_plans.clock.now();
    let mut leases = context_plans
        .leases
        .lock()
        .map_err(|_| conflict("context plan lease registry lock poisoned"))?;
    #[cfg(feature = "hia-native")]
    let cleanup =
        native_publication_cleanup(&leases, context_plans.started, now, learning.is_some())?;
    #[cfg(feature = "hia-native")]
    leases.retain(|key, _| cleanup.after_expiry.contains_key(key));
    #[cfg(not(feature = "hia-native"))]
    leases.retain(|_, value| value.lease.expires_at > now);
    if let Some(next) = &learning
        && leases.values().any(|registered| {
            registered
                .publication
                .learning
                .as_ref()
                .is_some_and(|previous| {
                    previous.assignment.record_id == next.assignment.record_id
                        && previous.assignment != next.assignment
                })
        })
    {
        return Err(conflict(
            "original context request is already bound to another response",
        ));
    }
    if learning.is_some()
        && let Some(existing) = leases.get(&key)
    {
        let same_learning = match (&existing.publication.learning, &learning) {
            (None, None) => true,
            (Some(previous), Some(next)) => {
                Arc::ptr_eq(&previous.sink, &next.sink) && previous.assignment == next.assignment
            }
            _ => false,
        };
        if existing.lease.publication_id != lease.publication_id
            || existing.lease.request_binding_digest != lease.request_binding_digest
            || !same_learning
            || !existing.publication.published.load(Ordering::Acquire)
        {
            return Err(conflict(
                "context receipt is already bound to another or unpublished read",
            ));
        }
        // An exact already-published replay shares its acknowledgment result.
        // A failed repeat must not revoke the earlier admitted publication.
        return Ok(ContextPlanLeaseRegistration {
            context_plans,
            key,
            publication: Arc::clone(&existing.publication),
            committed: true,
        });
    }
    #[cfg(feature = "hia-native")]
    leases.retain(|key, _| cleanup.before_insert.contains_key(key));
    #[cfg(not(feature = "hia-native"))]
    if leases.len() >= CONTEXT_PLAN_LEASE_CAPACITY
        && let Some(oldest) = leases
            .iter()
            .min_by_key(|(_, value)| value.lease.expires_at)
            .map(|(key, _)| key.clone())
    {
        leases.remove(&oldest);
    }
    let publication = Arc::new(ContextPublication {
        published: AtomicBool::new(false),
        learning,
    });
    leases.insert(
        key.clone(),
        RegisteredContextPlanLease {
            lease,
            publication: Arc::clone(&publication),
        },
    );
    Ok(ContextPlanLeaseRegistration {
        context_plans,
        key,
        publication,
        committed: false,
    })
}

fn remove_own_lease(
    context_plans: &ContextPlanningHostV1,
    key: &str,
    publication: &Arc<ContextPublication>,
) {
    // Recovery only removes our entry; the Mutex remains poisoned, so normal
    // authority validation still fails closed after an unrelated panic.
    let mut leases = context_plans
        .leases
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    if leases
        .get(key)
        .is_some_and(|registered| Arc::ptr_eq(&registered.publication, publication))
    {
        leases.remove(key);
    }
}

pub(super) fn require_current_registration(
    context_plans: &ContextPlanningHostV1,
    registration: &ValidatedContextPlanLease,
) -> Result<(), CognitiveContextError> {
    let leases = context_plans
        .leases
        .lock()
        .map_err(|_| conflict("context plan lease registry lock poisoned"))?;
    let current = leases
        .get(&registration.key)
        .ok_or_else(|| conflict("context plan is unknown to this Agent generation"))?;
    if !Arc::ptr_eq(&current.publication, &registration.publication)
        || !current.publication.published.load(Ordering::Acquire)
        || current.lease.expires_at <= context_plans.clock.now()
    {
        return Err(conflict(
            "context plan publication changed or expired before acknowledgment",
        ));
    }
    Ok(())
}

#[allow(clippy::too_many_arguments)]
pub(super) fn validate_plan_lease(
    context_plans: &ContextPlanningHostV1,
    owner: &AgentId,
    body_generation: u64,
    snapshot_digest: &str,
    read_digest: &str,
    omitted_records: u64,
    items: &[CognitiveContextItem],
    plan: &CognitiveContextPlan,
    retrieval_context_digest: Option<Digest32>,
    ranker_policy_digest: Option<Digest32>,
) -> Result<ValidatedContextPlanLease, CognitiveContextError> {
    let publication_key = publication_lease_key(
        owner,
        body_generation,
        snapshot_digest,
        read_digest,
        omitted_records,
        items,
        plan,
    );
    let now = context_plans.clock.now();
    let leases = context_plans
        .leases
        .lock()
        .map_err(|_| conflict("context plan lease registry lock poisoned"))?;
    let key = if leases.contains_key(&publication_key) {
        publication_key
    } else {
        let legacy_key = plan_lease_key(
            owner,
            body_generation,
            snapshot_digest,
            read_digest,
            omitted_records,
            items,
            plan,
        );
        if leases
            .get(&legacy_key)
            .is_some_and(|registered| registered.publication.learning.is_none())
        {
            legacy_key
        } else {
            publication_key
        }
    };
    let registered = leases
        .get(&key)
        .ok_or_else(|| conflict("context plan is unknown to this Agent generation"))?;
    if !registered.publication.published.load(Ordering::Acquire) {
        return Err(conflict(
            "context plan has not been published by this Agent generation",
        ));
    }
    let lease = &registered.lease;
    #[cfg(feature = "hia-native")]
    {
        let projection = leases
            .iter()
            .map(|(key, value)| (key.clone(), value.lease.clone()))
            .collect();
        super::lease_native::validate(
            &projection,
            context_plans.started,
            now,
            &key,
            plan,
            retrieval_context_digest,
            ranker_policy_digest,
        )?;
        if lease.publication_id.is_zero() {
            return Err(conflict(
                "context plan lease lost its authenticated binding",
            ));
        }
    }
    #[cfg(not(feature = "hia-native"))]
    {
        if lease.expires_at <= now {
            return Err(conflict("context plan monotonic lease expired"));
        }
        if lease.wire_receipt_digest != plan.plan_receipt_digest {
            return Err(conflict("context plan receipt changed before final use"));
        }
        if lease.retrieval_context_digest != retrieval_context_digest {
            return Err(conflict(
                "context retrieval profile changed before final use",
            ));
        }
        if lease.ranker_policy_digest != ranker_policy_digest {
            return Err(conflict("context ranker policy changed before final use"));
        }
        if lease.publication_id.is_zero()
            || lease.authenticated_receipt_digest.is_zero()
            || lease.request_binding_digest.is_zero()
        {
            return Err(conflict(
                "context plan lease lost its authenticated binding",
            ));
        }
    }
    Ok(ValidatedContextPlanLease {
        owner_engram_binding: lease.owner_engram_binding,
        key,
        publication: Arc::clone(&registered.publication),
        expires_at: lease.expires_at,
    })
}

#[cfg(test)]
#[path = "cognitive_context_selector_tests.rs"]
mod selector_tests;

#[cfg(all(test, feature = "hia-native"))]
mod native_cleanup_tests {
    use super::super::lease_tests::lease;
    use super::*;

    fn full_table(origin: Instant) -> BTreeMap<String, RegisteredContextPlanLease> {
        (0..CONTEXT_PLAN_LEASE_CAPACITY)
            .map(|index| {
                (
                    format!("{index:064x}"),
                    RegisteredContextPlanLease {
                        lease: lease(origin + Duration::from_secs(3600)),
                        publication: Arc::new(ContextPublication {
                            published: AtomicBool::new(true),
                            learning: None,
                        }),
                    },
                )
            })
            .collect()
    }

    #[test]
    fn full_native_cleanup_separates_replay_expiry_from_new_insert_eviction() {
        let origin = Instant::now();
        let leases = full_table(origin);
        let oldest = leases.keys().next().unwrap().clone();
        let plan = native_publication_cleanup(&leases, origin, origin, true).unwrap();
        assert_eq!(plan.after_expiry.len(), CONTEXT_PLAN_LEASE_CAPACITY);
        assert_eq!(plan.before_insert.len(), CONTEXT_PLAN_LEASE_CAPACITY - 1);
        assert!(plan.after_expiry.contains_key(&oldest));
        assert!(!plan.before_insert.contains_key(&oldest));
        assert_eq!(leases.len(), CONTEXT_PLAN_LEASE_CAPACITY);
        assert!(
            leases
                .values()
                .all(|value| value.publication.published.load(Ordering::Acquire))
        );
        let compatibility = native_publication_cleanup(&leases, origin, origin, false).unwrap();
        assert_eq!(
            compatibility.after_expiry.keys().collect::<Vec<_>>(),
            plan.before_insert.keys().collect::<Vec<_>>()
        );
    }

    #[test]
    fn native_expired_rows_open_capacity_without_eviction_or_owner_mutation() {
        let origin = Instant::now();
        let mut leases = full_table(origin);
        let expired = leases.keys().next().unwrap().clone();
        leases.get_mut(&expired).unwrap().lease.expires_at = origin;
        let plan = native_publication_cleanup(&leases, origin, origin, true).unwrap();
        assert_eq!(plan.after_expiry.len(), CONTEXT_PLAN_LEASE_CAPACITY - 1);
        assert!(!plan.after_expiry.contains_key(&expired));
        assert_eq!(
            plan.after_expiry.keys().collect::<Vec<_>>(),
            plan.before_insert.keys().collect::<Vec<_>>()
        );
        assert_eq!(leases.len(), CONTEXT_PLAN_LEASE_CAPACITY);
        assert_eq!(leases[&expired].lease.expires_at, origin);
    }
}
