//! Long-lived Agentd owner for governed plasticity proposal admission.
//!
//! Parameter and topology submissions use separate bounded queues, a shared byte
//! and work-unit budget, fair dequeue, caller cancellation checks and absolute
//! queue-admission deadlines. Synchronous filesystem and cryptographic work runs
//! on the blocking pool while the sole mutable owner remains generation fenced.
//! No handle contains a writer, trust root or authority to select/apply a proposal.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use tokio::sync::OwnedSemaphorePermit;
use tokio::sync::Semaphore;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio::time::Instant;
use tokio::time::timeout_at;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdPlasticityAnchorStoreV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdPlasticityOwnersV1;
use crate::AgentdState;
use crate::AgentdTopologyAnchorStoreV1;
use crate::AgentdTopologyHostErrorV1;
use crate::AgentdTopologyWriterV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::plasticity_host::propose_agentd_plasticity_with_clock_v1;
use crate::topology_plasticity_host::propose_agentd_topology_plasticity_with_clock_v1;

const MAX_PLASTICITY_RUNTIME_QUEUE: usize = 64;
const MAX_PLASTICITY_RUNTIME_BYTES: usize = 256 * 1024 * 1024;
const MAX_PLASTICITY_RUNTIME_WORK_UNITS: usize = 1_048_576;
const DEFAULT_INFLIGHT_BYTES: usize = 32 * 1024 * 1024;
const DEFAULT_INFLIGHT_WORK_UNITS: usize = 65_536;
const DEFAULT_QUEUE_DEADLINE_SECONDS: u64 = 30;

#[derive(Debug)]
pub enum PlasticityRuntimeCallErrorV1 {
    Unavailable,
    Closed,
    DeadlineExceeded,
    RequestTooLarge,
    WorkBudgetExceeded,
    OwnerPoisoned,
    Lifecycle(AgentdError),
    Parameter(AgentdPlasticityHostErrorV1),
    Topology(AgentdTopologyHostErrorV1),
    SelfIteration(SelfIterationRuntimeErrorV1),
}
impl fmt::Display for PlasticityRuntimeCallErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for PlasticityRuntimeCallErrorV1 {}

#[path = "plasticity_runtime_limits.rs"]
mod limits;
pub use limits::PlasticityRuntimeLimitsV1;
use limits::PlasticityRuntimeMetricsInnerV1;
pub use limits::PlasticityRuntimeMetricsV1;

#[path = "plasticity_runtime_owner.rs"]
mod owner;

#[path = "plasticity_runtime_admission.rs"]
mod admission;
use admission::FinalPlasticityAdmissionV1;

#[path = "plasticity_runtime_iteration.rs"]
mod iteration;
use iteration::RuntimeOperationV1;
use iteration::RuntimeRecheckV1;
pub use iteration::SelfIterationRuntimeErrorV1;

struct RuntimeBudgetPermitsV1 {
    _bytes: OwnedSemaphorePermit,
    _work: OwnedSemaphorePermit,
}

#[derive(Clone)]
enum RuntimeServiceClockV1 {
    Native,
    #[cfg(test)]
    Fixture(Arc<dyn Fn() -> Result<u64, AgentdError> + Send + Sync>),
}

impl RuntimeServiceClockV1 {
    fn now(&self) -> Result<u64, AgentdError> {
        match self {
            Self::Native => crate::authbus_ingress::now_ms().map(|now| now / 1_000),
            #[cfg(test)]
            Self::Fixture(clock) => clock(),
        }
    }

    fn observe(&self, last_observed: &Mutex<Option<u64>>) -> Result<u64, AgentdError> {
        let now = self.now()?;
        let mut observed = last_observed.lock().map_err(|_| {
            AgentdError::Protocol("plasticity service clock owner is poisoned".to_string())
        })?;
        if observed.is_some_and(|previous| now < previous) {
            return Err(AgentdError::Invalid(
                "plasticity host clock regressed".to_string(),
            ));
        }
        // Every successful observation advances the owner-lifetime floor, even
        // when the request is later rejected or a later clock read fails.
        *observed = Some(now);
        Ok(now)
    }

    fn admission_time(
        &self,
        last_observed: &Mutex<Option<u64>>,
        admitted_at: u64,
        deadline_unix_seconds: u64,
        deadline: Instant,
    ) -> Result<u64, PlasticityRuntimeCallErrorV1> {
        let now = self
            .observe(last_observed)
            .map_err(PlasticityRuntimeCallErrorV1::Lifecycle)?;
        if now < admitted_at {
            return Err(PlasticityRuntimeCallErrorV1::Lifecycle(
                AgentdError::Invalid("plasticity service clock precedes request admission".into()),
            ));
        }
        if now >= deadline_unix_seconds || Instant::now() >= deadline {
            return Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded);
        }
        Ok(now)
    }
}

#[derive(Clone)]
struct RuntimeExecutionLifetimeV1 {
    cancellation: CancellationToken,
    // Chosen by the owner, never supplied through a proposal handle.
    service_clock: RuntimeServiceClockV1,
    // The production run entry requires this lease. Only isolated internal
    // fixtures omit it; no public proposal handle can select or replace it.
    _process_writer_lock: Option<Arc<std::fs::File>>,
}

struct ParameterCommandV1<R: RuntimeOperationV1 = ParameterPlasticityProductRequestV1> {
    request: Box<R>,
    now: u64,
    deadline_unix_seconds: u64,
    deadline: Instant,
    enqueued_at: Instant,
    _permits: RuntimeBudgetPermitsV1,
    response: oneshot::Sender<Result<R::Receipt, PlasticityRuntimeCallErrorV1>>,
}

struct TopologyCommandV1<R: RuntimeOperationV1 = TopologyPlasticityProductRequestV1> {
    request: Box<R>,
    now: u64,
    deadline_unix_seconds: u64,
    deadline: Instant,
    enqueued_at: Instant,
    _permits: RuntimeBudgetPermitsV1,
    response: oneshot::Sender<Result<R::Receipt, PlasticityRuntimeCallErrorV1>>,
}

enum PlasticityRuntimeCommandV1 {
    Parameter(ParameterCommandV1),
    Topology(TopologyCommandV1),
    SelfIterationParameter(ParameterCommandV1<crate::SelfIterationParameterSubmissionV1>),
    SelfIterationTopology(TopologyCommandV1<crate::SelfIterationTopologySubmissionV1>),
}

enum ParameterQueueCommandV1 {
    Product(ParameterCommandV1),
    SelfIteration(ParameterCommandV1<crate::SelfIterationParameterSubmissionV1>),
}

impl From<ParameterCommandV1> for ParameterQueueCommandV1 {
    fn from(command: ParameterCommandV1) -> Self {
        Self::Product(command)
    }
}

impl ParameterQueueCommandV1 {
    fn into_runtime_command(self) -> PlasticityRuntimeCommandV1 {
        match self {
            Self::Product(command) => PlasticityRuntimeCommandV1::Parameter(command),
            Self::SelfIteration(command) => {
                PlasticityRuntimeCommandV1::SelfIterationParameter(command)
            }
        }
    }
}

enum TopologyQueueCommandV1 {
    Product(TopologyCommandV1),
    SelfIteration(TopologyCommandV1<crate::SelfIterationTopologySubmissionV1>),
}

impl From<TopologyCommandV1> for TopologyQueueCommandV1 {
    fn from(command: TopologyCommandV1) -> Self {
        Self::Product(command)
    }
}

impl TopologyQueueCommandV1 {
    fn into_runtime_command(self) -> PlasticityRuntimeCommandV1 {
        match self {
            Self::Product(command) => PlasticityRuntimeCommandV1::Topology(command),
            Self::SelfIteration(command) => {
                PlasticityRuntimeCommandV1::SelfIterationTopology(command)
            }
        }
    }
}

/// Bounded product handle. The handle contains no writer, store or trust root.
#[derive(Clone)]
pub struct PlasticityRuntimeHandleV1 {
    parameter_sender: mpsc::Sender<ParameterQueueCommandV1>,
    topology_sender: mpsc::Sender<TopologyQueueCommandV1>,
    byte_budget: Arc<Semaphore>,
    work_budget: Arc<Semaphore>,
    limits: PlasticityRuntimeLimitsV1,
    metrics: Arc<PlasticityRuntimeMetricsInnerV1>,
}

impl PlasticityRuntimeHandleV1 {
    /// Both governed proposal queues must retain their current receiver.
    /// This is an owner-liveness observation, not an admission or effect receipt.
    #[must_use]
    pub fn is_open(&self) -> bool {
        !self.parameter_sender.is_closed() && !self.topology_sender.is_closed()
    }

    pub async fn propose_parameter(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = now
            .checked_add(self.limits.default_queue_deadline_seconds)
            .ok_or(PlasticityRuntimeCallErrorV1::DeadlineExceeded)?;
        self.propose_parameter_until(request, now, deadline).await
    }

    pub async fn propose_parameter_until(
        &self,
        request: ParameterPlasticityProductRequestV1,
        now: u64,
        deadline_unix_seconds: u64,
    ) -> Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = deadline_instant(now, deadline_unix_seconds)?;
        let (bytes, work) = estimate_parameter_request(&request)?;
        let permits = self.acquire_budgets(bytes, work, deadline).await?;
        let (response, receive) = oneshot::channel();
        let command = ParameterCommandV1 {
            request: Box::new(request),
            now,
            deadline_unix_seconds,
            deadline,
            enqueued_at: Instant::now(),
            _permits: permits,
            response,
        };
        timeout_at(deadline, self.parameter_sender.send(command.into()))
            .await
            .map_err(|_| {
                self.metrics
                    .deadline_rejected
                    .fetch_add(1, Ordering::Relaxed);
                PlasticityRuntimeCallErrorV1::DeadlineExceeded
            })?
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
        self.metrics
            .parameter_enqueued
            .fetch_add(1, Ordering::Relaxed);
        receive
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?
    }

    pub async fn propose_topology(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = now
            .checked_add(self.limits.default_queue_deadline_seconds)
            .ok_or(PlasticityRuntimeCallErrorV1::DeadlineExceeded)?;
        self.propose_topology_until(request, now, deadline).await
    }

    pub async fn propose_topology_until(
        &self,
        request: TopologyPlasticityProductRequestV1,
        now: u64,
        deadline_unix_seconds: u64,
    ) -> Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1> {
        let deadline = deadline_instant(now, deadline_unix_seconds)?;
        let (bytes, work) = estimate_topology_request(&request)?;
        let permits = self.acquire_budgets(bytes, work, deadline).await?;
        let (response, receive) = oneshot::channel();
        let command = TopologyCommandV1 {
            request: Box::new(request),
            now,
            deadline_unix_seconds,
            deadline,
            enqueued_at: Instant::now(),
            _permits: permits,
            response,
        };
        timeout_at(deadline, self.topology_sender.send(command.into()))
            .await
            .map_err(|_| {
                self.metrics
                    .deadline_rejected
                    .fetch_add(1, Ordering::Relaxed);
                PlasticityRuntimeCallErrorV1::DeadlineExceeded
            })?
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
        self.metrics
            .topology_enqueued
            .fetch_add(1, Ordering::Relaxed);
        receive
            .await
            .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?
    }

    #[must_use]
    pub fn metrics(&self) -> PlasticityRuntimeMetricsV1 {
        self.metrics.snapshot()
    }

    async fn acquire_budgets(
        &self,
        bytes: usize,
        work: usize,
        deadline: Instant,
    ) -> Result<RuntimeBudgetPermitsV1, PlasticityRuntimeCallErrorV1> {
        if bytes > self.limits.maximum_inflight_accounted_bytes {
            self.metrics
                .byte_budget_rejected
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::RequestTooLarge);
        }
        if work > self.limits.maximum_inflight_work_units {
            self.metrics
                .work_budget_rejected
                .fetch_add(1, Ordering::Relaxed);
            return Err(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded);
        }
        let byte_count = u32::try_from(bytes.max(1))
            .map_err(|_| PlasticityRuntimeCallErrorV1::RequestTooLarge)?;
        let work_count = u32::try_from(work.max(1))
            .map_err(|_| PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
        let byte_permit = timeout_at(
            deadline,
            Arc::clone(&self.byte_budget).acquire_many_owned(byte_count),
        )
        .await
        .map_err(|_| {
            self.metrics
                .deadline_rejected
                .fetch_add(1, Ordering::Relaxed);
            PlasticityRuntimeCallErrorV1::DeadlineExceeded
        })?
        .map_err(|_| PlasticityRuntimeCallErrorV1::Closed)?;
        let work_permit = match timeout_at(
            deadline,
            Arc::clone(&self.work_budget).acquire_many_owned(work_count),
        )
        .await
        {
            Ok(Ok(permit)) => permit,
            Ok(Err(_)) => return Err(PlasticityRuntimeCallErrorV1::Closed),
            Err(_) => {
                self.metrics
                    .deadline_rejected
                    .fetch_add(1, Ordering::Relaxed);
                return Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded);
            }
        };
        Ok(RuntimeBudgetPermitsV1 {
            _bytes: byte_permit,
            _work: work_permit,
        })
    }
}

/// Immutable construction envelope consumed exactly once by Agentd runtime.
pub struct PlasticityRuntimeBootstrapV1 {
    limits: PlasticityRuntimeLimitsV1,
    artifacts: ArtifactRegistry,
    ledger: DurableLedger,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    verifier: LearningEvidenceVerifierV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
    iteration_journal: Option<crate::DurableIterationTerminalJournalV1>,
}

impl PlasticityRuntimeBootstrapV1 {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        capacity: usize,
        artifacts: ArtifactRegistry,
        ledger: DurableLedger,
        owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
        owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
        verifier: LearningEvidenceVerifierV1,
        parameter_writer: AnchoredPlasticityWriterV1,
        parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
        topology_writer: AgentdTopologyWriterV1,
        topology_anchor_store: AgentdTopologyAnchorStoreV1,
    ) -> Result<Self, AgentdError> {
        let limits = PlasticityRuntimeLimitsV1 {
            queue_capacity_per_kind: capacity,
            ..PlasticityRuntimeLimitsV1::default()
        }
        .validate()?;
        Ok(Self {
            limits,
            artifacts,
            ledger,
            owner_evidence_resolver,
            owner_evidence_policy,
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
            iteration_journal: None,
        })
    }

    /// Opt in with an already opened and locked terminal journal. The embedding
    /// supplies the exact persisted context; this does not create a file, infer a
    /// fence from a spawn generation, migrate a format, or recover an ACK.
    pub fn with_iteration_journal(
        mut self,
        journal: crate::DurableIterationTerminalJournalV1,
        expected_scope: codex_hepta_types::Digest32,
        expected_writer_fence: u64,
    ) -> Result<Self, AgentdError> {
        if journal.scope_digest() != expected_scope
            || journal.writer_fence() != expected_writer_fence
        {
            return Err(AgentdError::Invalid(
                "plasticity terminal journal context mismatch".into(),
            ));
        }
        self.iteration_journal = Some(journal);
        Ok(self)
    }

    pub fn with_runtime_limits(
        mut self,
        limits: PlasticityRuntimeLimitsV1,
    ) -> Result<Self, AgentdError> {
        self.limits = limits.validate()?;
        Ok(self)
    }

    pub(crate) fn into_channel(
        self,
    ) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
        plasticity_runtime_channel_with_limits_v1(
            self.limits,
            PlasticityRuntimeStoresV1 {
                artifacts: self.artifacts,
                ledger: self.ledger,
                owner_evidence_resolver: self.owner_evidence_resolver,
                owner_evidence_policy: self.owner_evidence_policy,
                verifier: self.verifier,
                parameter_writer: self.parameter_writer,
                parameter_anchor_store: self.parameter_anchor_store,
                topology_writer: self.topology_writer,
                topology_anchor_store: self.topology_anchor_store,
                iteration_journal: self.iteration_journal,
            },
        )
    }
}

struct PlasticityRuntimeStoresV1 {
    artifacts: ArtifactRegistry,
    ledger: DurableLedger,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    verifier: LearningEvidenceVerifierV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
    iteration_journal: Option<crate::DurableIterationTerminalJournalV1>,
}

/// Exact mutable owner retained for the lifetime of one Agentd generation.
pub struct PlasticityRuntimeOwnerV1 {
    parameter_receiver: mpsc::Receiver<ParameterQueueCommandV1>,
    topology_receiver: mpsc::Receiver<TopologyQueueCommandV1>,
    stores: Arc<Mutex<PlasticityRuntimeStoresV1>>,
    last_observed_unix_seconds: Arc<Mutex<Option<u64>>>,
    metrics: Arc<PlasticityRuntimeMetricsInnerV1>,
    prefer_parameter: bool,
}

#[allow(clippy::too_many_arguments)]
pub fn plasticity_runtime_channel_v1(
    capacity: usize,
    artifacts: ArtifactRegistry,
    ledger: DurableLedger,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    verifier: LearningEvidenceVerifierV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
    let limits = PlasticityRuntimeLimitsV1 {
        queue_capacity_per_kind: capacity,
        ..PlasticityRuntimeLimitsV1::default()
    }
    .validate()?;
    plasticity_runtime_channel_with_limits_v1(
        limits,
        PlasticityRuntimeStoresV1 {
            artifacts,
            ledger,
            owner_evidence_resolver,
            owner_evidence_policy,
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
            iteration_journal: None,
        },
    )
}

fn plasticity_runtime_channel_with_limits_v1(
    limits: PlasticityRuntimeLimitsV1,
    stores: PlasticityRuntimeStoresV1,
) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
    let limits = limits.validate()?;
    let (parameter_sender, parameter_receiver) = mpsc::channel(limits.queue_capacity_per_kind);
    let (topology_sender, topology_receiver) = mpsc::channel(limits.queue_capacity_per_kind);
    let byte_budget = Arc::new(Semaphore::new(limits.maximum_inflight_accounted_bytes));
    let work_budget = Arc::new(Semaphore::new(limits.maximum_inflight_work_units));
    let metrics = Arc::new(PlasticityRuntimeMetricsInnerV1::default());
    let stores = Arc::new(Mutex::new(stores));
    Ok((
        PlasticityRuntimeHandleV1 {
            parameter_sender,
            topology_sender,
            byte_budget,
            work_budget,
            limits,
            metrics: Arc::clone(&metrics),
        },
        PlasticityRuntimeOwnerV1 {
            parameter_receiver,
            topology_receiver,
            stores,
            last_observed_unix_seconds: Arc::new(Mutex::default()),
            metrics,
            prefer_parameter: true,
        },
    ))
}

pub(crate) fn compose_plasticity_runtime_v1(
    state: &Arc<AgentdState>,
    bootstrap: Option<PlasticityRuntimeBootstrapV1>,
) -> Result<Option<PlasticityRuntimeOwnerV1>, AgentdError> {
    match bootstrap {
        Some(bootstrap) => {
            let (handle, owner) = bootstrap.into_channel()?;
            state.attach_plasticity_runtime(handle)?;
            Ok(Some(owner))
        }
        None => Ok(None),
    }
}

#[cfg(test)]
pub(crate) fn spawn_plasticity_runtime_v1(
    state: Arc<AgentdState>,
    owner: Option<PlasticityRuntimeOwnerV1>,
    cancellation: CancellationToken,
) -> tokio::task::JoinHandle<Result<(), AgentdError>> {
    tokio::spawn(async move {
        match owner {
            Some(mut owner) => {
                owner
                    .run_commands(
                        state,
                        RuntimeExecutionLifetimeV1 {
                            cancellation,
                            service_clock: RuntimeServiceClockV1::Fixture(Arc::new(|| Ok(50))),
                            _process_writer_lock: None,
                        },
                    )
                    .await
            }
            None => {
                cancellation.cancelled().await;
                Ok(())
            }
        }
    })
}

fn deadline_instant(
    now: u64,
    deadline_unix_seconds: u64,
) -> Result<Instant, PlasticityRuntimeCallErrorV1> {
    let seconds = deadline_unix_seconds
        .checked_sub(now)
        .filter(|seconds| *seconds > 0)
        .ok_or(PlasticityRuntimeCallErrorV1::DeadlineExceeded)?;
    Instant::now()
        .checked_add(Duration::from_secs(seconds))
        .ok_or(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
}

// Charges cover all current variable-length fields without cloning/encoding the
// request. StableId is bounded at 128 UTF-8 bytes. Fixed envelopes include their
// bounded IDs, digests and signatures; each collection is charged separately.
fn add_charge(
    total: usize,
    count: usize,
    bytes_per_item: usize,
) -> Result<usize, PlasticityRuntimeCallErrorV1> {
    count
        .checked_mul(bytes_per_item)
        .and_then(|value| total.checked_add(value))
        .ok_or(PlasticityRuntimeCallErrorV1::RequestTooLarge)
}

fn estimate_parameter_request(
    request: &ParameterPlasticityProductRequestV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let profile = &request.generator_profile;
    let mut bytes = 8_192;
    for (count, charge) in [
        (profile.signals.len(), 512),
        (profile.norm_layers.len(), 256),
        (profile.mutation_policy.rules.len(), 512),
        (profile.update_scales.len(), 16),
        (request.generated.norm_layers.len(), 256),
        (request.generated.candidates.len(), 256),
        (request.coverage.gaps.len(), 256),
        (request.evaluations.len(), 8_192),
    ] {
        bytes = add_charge(bytes, count, charge)?;
    }
    let mut deltas = 0_usize;
    for candidate in &request.generated.candidates {
        bytes = add_charge(
            bytes,
            candidate.parameter_deltas.len(),
            /*bytes_per_item*/ 512,
        )?;
        deltas = deltas
            .checked_add(candidate.parameter_deltas.len())
            .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
    }
    let mut evaluation_items = 0_usize;
    for evaluation in &request.evaluations {
        for (count, charge) in [
            (evaluation.bundle.retention_receipt_digests.len(), 32),
            (evaluation.bundle.snapshot_ids.len(), 256),
            (evaluation.bundle.future_window_ids.len(), 256),
            (evaluation.bundle.metrics.len(), 512),
            (evaluation.metric_roles.len(), 256),
            (evaluation.qualification.snapshot_ids.len(), 256),
            (
                evaluation
                    .qualification
                    .decision
                    .decision
                    .failed_metrics
                    .len(),
                256,
            ),
        ] {
            bytes = add_charge(bytes, count, charge)?;
            evaluation_items = evaluation_items
                .checked_add(count)
                .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
        }
    }
    let work = profile
        .signals
        .len()
        .checked_mul(profile.update_scales.len().max(1))
        .and_then(|value| value.checked_add(deltas))
        .and_then(|value| value.checked_add(evaluation_items))
        .and_then(|value| value.checked_add(profile.mutation_policy.rules.len()))
        .and_then(|value| value.checked_add(request.coverage.gaps.len()))
        .and_then(|value| {
            request
                .evaluations
                .len()
                .checked_mul(32)
                .and_then(|evaluations| value.checked_add(evaluations))
        })
        .and_then(|value| value.checked_add(1))
        .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
    Ok((bytes, work))
}

fn estimate_topology_request(
    request: &TopologyPlasticityProductRequestV1,
) -> Result<(usize, usize), PlasticityRuntimeCallErrorV1> {
    let bytes = add_charge(
        /*total*/ 8_192,
        request.changes.len(),
        /*bytes_per_item*/ 1_024,
    )?;
    let bytes = add_charge(bytes, request.handoffs.len(), /*bytes_per_item*/ 1_024)?;
    let work = request
        .changes
        .len()
        .checked_mul(32)
        .and_then(|value| {
            request
                .handoffs
                .len()
                .checked_mul(16)
                .and_then(|handoffs| value.checked_add(handoffs))
        })
        .and_then(|value| value.checked_add(1))
        .ok_or(PlasticityRuntimeCallErrorV1::WorkBudgetExceeded)?;
    Ok((bytes, work))
}

async fn run_reserved_blocking<R, F>(
    permits: RuntimeBudgetPermitsV1,
    lifetime: RuntimeExecutionLifetimeV1,
    operation: F,
) -> Result<R, tokio::task::JoinError>
where
    R: Send + 'static,
    F: FnOnce() -> R + Send + 'static,
{
    tokio::task::spawn_blocking(move || {
        // The reservation must survive a dropped async JoinHandle. An explicit
        // binding keeps both permits in this closure through the operation.
        let _permits = permits;
        let _lifetime = lifetime;
        operation()
    })
    .await
}

#[cfg(test)]
#[path = "plasticity_runtime_lifetime_tests.rs"]
mod lifetime_tests;

#[cfg(all(test, unix))]
pub(crate) use lifetime_tests::PlasticityOwnerFixture;

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn closed_plasticity_owner_channel_never_reports_ready() {
        // Either closed queue makes the one retained proposal owner unavailable.
        for close_parameter in [true, false] {
            let (parameter_sender, parameter_receiver) = mpsc::channel(/*buffer*/ 1);
            let (topology_sender, topology_receiver) = mpsc::channel(/*buffer*/ 1);
            let limits = PlasticityRuntimeLimitsV1::default();
            let handle = PlasticityRuntimeHandleV1 {
                parameter_sender,
                topology_sender,
                byte_budget: Arc::new(Semaphore::new(limits.maximum_inflight_accounted_bytes)),
                work_budget: Arc::new(Semaphore::new(limits.maximum_inflight_work_units)),
                limits,
                metrics: Arc::new(PlasticityRuntimeMetricsInnerV1::default()),
            };
            assert!(handle.is_open());
            if close_parameter {
                drop(parameter_receiver);
            } else {
                drop(topology_receiver);
            }
            assert!(!handle.is_open());
        }
    }

    #[test]
    fn runtime_limits_are_bounded() {
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: 1,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_ok()
        );
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: MAX_PLASTICITY_RUNTIME_QUEUE,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_ok()
        );
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: 0,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_err()
        );
        assert!(
            PlasticityRuntimeLimitsV1 {
                queue_capacity_per_kind: MAX_PLASTICITY_RUNTIME_QUEUE + 1,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_err()
        );
        assert!(
            PlasticityRuntimeLimitsV1 {
                maximum_inflight_accounted_bytes: MAX_PLASTICITY_RUNTIME_BYTES + 1,
                ..PlasticityRuntimeLimitsV1::default()
            }
            .validate()
            .is_err()
        );
    }

    #[test]
    fn logical_deadline_must_advance() {
        assert!(deadline_instant(/*now*/ 10, /*deadline_unix_seconds*/ 11).is_ok());
        assert!(matches!(
            deadline_instant(/*now*/ 10, /*deadline_unix_seconds*/ 10),
            Err(PlasticityRuntimeCallErrorV1::DeadlineExceeded)
        ));
    }
}

#[cfg(test)]
#[path = "plasticity_runtime_budget_tests.rs"]
mod budget_tests;
