//! Long-lived Agentd owner for governed plasticity proposal admission.
//!
//! Parameter and topology requests enter separate bounded queues and are drained
//! with alternating priority. Synchronous filesystem/cryptographic work executes
//! on Tokio's blocking pool behind one exclusive owner core. Callers retain an
//! one deadline and cancellation token across enqueue and completion. Legacy
//! evidence timestamps remain distinct from the monotonic default call budget. The owner grants no selection,
//! model installation, topology application, promotion or release authority.

use std::error::Error as StdError;
use std::fmt;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_intelligence::AnchoredPlasticityWriterV1;
use codex_hepta_intelligence::ParameterPlasticityProductReceiptV1;
use codex_hepta_intelligence::ParameterPlasticityProductRequestV1;
use codex_hepta_intelligence::TopologyPlasticityProductReceiptV1;
use codex_hepta_intelligence::TopologyPlasticityProductRequestV1;
use codex_hepta_learning_artifacts::ArtifactRegistry;
use codex_hepta_learning_ledger::DurableLedger;
use codex_hepta_learning_ledger::LearningEvidenceVerifierV1;
use tokio::sync::mpsc;
use tokio::sync::oneshot;
use tokio_util::sync::CancellationToken;

use crate::AgentdError;
use crate::AgentdPlasticityAnchorStoreV1;
use crate::AgentdPlasticityHostErrorV1;
use crate::AgentdState;
use crate::AgentdTopologyAnchorStoreV1;
use crate::AgentdTopologyHostErrorV1;
use crate::AgentdTopologyWriterV1;
use crate::PlasticityOwnerEvidencePolicyV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::SelfIterationParameterReceiptV1;
use crate::SelfIterationParameterSubmissionV1;
use crate::SelfIterationPlasticityErrorV1;
use crate::SelfIterationTerminalJournalErrorV1;
use crate::SelfIterationTerminalJournalV1;
use crate::SelfIterationTopologyReceiptV1;
use crate::SelfIterationTopologySubmissionV1;
use crate::authenticate_self_iteration_parameter_v1;
use crate::finalize_self_iteration_parameter_receipt_v1;
use crate::finalize_self_iteration_topology_receipt_v1;
use crate::propose_agentd_plasticity_v1;
use crate::propose_agentd_topology_plasticity_v1;
use crate::validate_self_iteration_topology_bindings_v1;

const MAX_PLASTICITY_RUNTIME_QUEUE: usize = 64;
const DEFAULT_PLASTICITY_DEADLINE_SECONDS: u64 = 30;
const MAX_PLASTICITY_DEADLINE_SECONDS: u64 = 300;
const MAX_PLASTICITY_ESTIMATED_BYTES: usize = 4 * 1024 * 1024;
const MAX_PLASTICITY_ESTIMATED_WORK: usize = 16_384;
#[cfg(unix)]
const MAX_SELF_ITERATION_TERMINAL_RECORDS: usize = 16_384;

#[derive(Debug)]
pub enum PlasticityRuntimeCallErrorV1 {
    Unavailable,
    UnsupportedDurablePlatform,
    Closed,
    Cancelled,
    InvalidDeadline,
    DeadlineExceeded,
    BudgetExceeded,
    Clock,
    Parameter(AgentdPlasticityHostErrorV1),
    Topology(AgentdTopologyHostErrorV1),
    SelfIteration(SelfIterationPlasticityErrorV1),
    TerminalJournal(SelfIterationTerminalJournalErrorV1),
}
impl fmt::Display for PlasticityRuntimeCallErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl StdError for PlasticityRuntimeCallErrorV1 {}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct PlasticityRuntimeMetricsSnapshotV1 {
    pub dequeued_commands: u64,
    pub cancelled_before_execution: u64,
    pub unavailable_rejections: u64,
    pub deadline_rejections: u64,
    pub budget_rejections: u64,
    pub queue_wait_micros: u64,
    pub execution_micros: u64,
    pub terminal_commit_micros: u64,
}

#[derive(Default)]
struct PlasticityRuntimeMetricsV1 {
    dequeued_commands: AtomicU64,
    cancelled_before_execution: AtomicU64,
    unavailable_rejections: AtomicU64,
    deadline_rejections: AtomicU64,
    budget_rejections: AtomicU64,
    queue_wait_micros: AtomicU64,
    execution_micros: AtomicU64,
    terminal_commit_micros: AtomicU64,
}
impl PlasticityRuntimeMetricsV1 {
    fn snapshot(&self) -> PlasticityRuntimeMetricsSnapshotV1 {
        PlasticityRuntimeMetricsSnapshotV1 {
            dequeued_commands: self.dequeued_commands.load(Ordering::Relaxed),
            cancelled_before_execution: self.cancelled_before_execution.load(Ordering::Relaxed),
            unavailable_rejections: self.unavailable_rejections.load(Ordering::Relaxed),
            deadline_rejections: self.deadline_rejections.load(Ordering::Relaxed),
            budget_rejections: self.budget_rejections.load(Ordering::Relaxed),
            queue_wait_micros: self.queue_wait_micros.load(Ordering::Relaxed),
            execution_micros: self.execution_micros.load(Ordering::Relaxed),
            terminal_commit_micros: self.terminal_commit_micros.load(Ordering::Relaxed),
        }
    }
}

use control::RuntimeRequestControlV1;
use control::estimate_parameter_request;
use control::estimate_topology_request;
use control::send_and_receive;
#[cfg(test)]
use control::validate_budget;
#[cfg(test)]
use control::validate_deadline;

#[path = "plasticity_runtime_control.rs"]
mod control;
#[path = "plasticity_runtime_handle.rs"]
mod handle;
#[path = "plasticity_runtime_owner.rs"]
mod owner;

enum ParameterRuntimeCommandV1 {
    Product {
        request: Box<ParameterPlasticityProductRequestV1>,
        now: u64,
        control: RuntimeRequestControlV1,
        response: oneshot::Sender<
            Result<ParameterPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1>,
        >,
    },
    SelfIteration {
        submission: Box<SelfIterationParameterSubmissionV1>,
        now: u64,
        control: RuntimeRequestControlV1,
        response:
            oneshot::Sender<Result<SelfIterationParameterReceiptV1, PlasticityRuntimeCallErrorV1>>,
    },
}

enum TopologyRuntimeCommandV1 {
    Product {
        request: Box<TopologyPlasticityProductRequestV1>,
        now: u64,
        control: RuntimeRequestControlV1,
        response: oneshot::Sender<
            Result<TopologyPlasticityProductReceiptV1, PlasticityRuntimeCallErrorV1>,
        >,
    },
    SelfIteration {
        submission: Box<SelfIterationTopologySubmissionV1>,
        now: u64,
        control: RuntimeRequestControlV1,
        response:
            oneshot::Sender<Result<SelfIterationTopologyReceiptV1, PlasticityRuntimeCallErrorV1>>,
    },
}

enum RuntimeCommandV1 {
    Parameter(ParameterRuntimeCommandV1),
    Topology(TopologyRuntimeCommandV1),
}

#[derive(Clone)]
pub struct PlasticityRuntimeHandleV1 {
    parameter_sender: mpsc::Sender<ParameterRuntimeCommandV1>,
    topology_sender: mpsc::Sender<TopologyRuntimeCommandV1>,
    metrics: Arc<PlasticityRuntimeMetricsV1>,
}

pub struct PlasticityRuntimeBootstrapV1 {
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
        validate_plasticity_runtime_capacity(capacity)?;
        Ok(Self {
            capacity,
            artifacts,
            ledger,
            owner_evidence_resolver,
            owner_evidence_policy,
            verifier,
            parameter_writer,
            parameter_anchor_store,
            topology_writer,
            topology_anchor_store,
        })
    }

    fn into_channel_with_terminal_journal(
        self,
        terminal_journal: Option<SelfIterationTerminalJournalV1>,
    ) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
        plasticity_runtime_channel_internal_v1(
            self.capacity,
            self.artifacts,
            self.ledger,
            self.owner_evidence_resolver,
            self.owner_evidence_policy,
            self.verifier,
            self.parameter_writer,
            self.parameter_anchor_store,
            self.topology_writer,
            self.topology_anchor_store,
            terminal_journal,
        )
    }
}

struct PlasticityRuntimeCoreV1 {
    artifacts: ArtifactRegistry,
    ledger: DurableLedger,
    owner_evidence_resolver: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    owner_evidence_policy: PlasticityOwnerEvidencePolicyV1,
    verifier: LearningEvidenceVerifierV1,
    parameter_writer: AnchoredPlasticityWriterV1,
    parameter_anchor_store: AgentdPlasticityAnchorStoreV1,
    topology_writer: AgentdTopologyWriterV1,
    topology_anchor_store: AgentdTopologyAnchorStoreV1,
    terminal_journal: Option<SelfIterationTerminalJournalV1>,
}

pub struct PlasticityRuntimeOwnerV1 {
    parameter_receiver: mpsc::Receiver<ParameterRuntimeCommandV1>,
    topology_receiver: mpsc::Receiver<TopologyRuntimeCommandV1>,
    metrics: Arc<PlasticityRuntimeMetricsV1>,
    core: Arc<Mutex<PlasticityRuntimeCoreV1>>,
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
    plasticity_runtime_channel_internal_v1(
        capacity,
        artifacts,
        ledger,
        owner_evidence_resolver,
        owner_evidence_policy,
        verifier,
        parameter_writer,
        parameter_anchor_store,
        topology_writer,
        topology_anchor_store,
        /*terminal_journal*/ None,
    )
}

#[allow(clippy::too_many_arguments)]
fn plasticity_runtime_channel_internal_v1(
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
    terminal_journal: Option<SelfIterationTerminalJournalV1>,
) -> Result<(PlasticityRuntimeHandleV1, PlasticityRuntimeOwnerV1), AgentdError> {
    validate_plasticity_runtime_capacity(capacity)?;
    let (parameter_sender, parameter_receiver) = mpsc::channel(capacity);
    let (topology_sender, topology_receiver) = mpsc::channel(capacity);
    let metrics = Arc::new(PlasticityRuntimeMetricsV1::default());
    let core = Arc::new(Mutex::new(PlasticityRuntimeCoreV1 {
        artifacts,
        ledger,
        owner_evidence_resolver,
        owner_evidence_policy,
        verifier,
        parameter_writer,
        parameter_anchor_store,
        topology_writer,
        topology_anchor_store,
        terminal_journal,
    }));
    Ok((
        PlasticityRuntimeHandleV1 {
            parameter_sender,
            topology_sender,
            metrics: Arc::clone(&metrics),
        },
        PlasticityRuntimeOwnerV1 {
            parameter_receiver,
            topology_receiver,
            metrics,
            core,
        },
    ))
}

fn validate_plasticity_runtime_capacity(capacity: usize) -> Result<(), AgentdError> {
    if !(1..=MAX_PLASTICITY_RUNTIME_QUEUE).contains(&capacity) {
        return Err(AgentdError::Invalid(format!(
            "plasticity runtime queue capacity must be within 1..={MAX_PLASTICITY_RUNTIME_QUEUE}"
        )));
    }
    Ok(())
}

pub(crate) fn compose_plasticity_runtime_v1(
    state: &Arc<AgentdState>,
    bootstrap: Option<PlasticityRuntimeBootstrapV1>,
) -> Result<Option<PlasticityRuntimeOwnerV1>, AgentdError> {
    match bootstrap {
        Some(bootstrap) => {
            #[cfg(unix)]
            let terminal_journal = Some(
                SelfIterationTerminalJournalV1::open_for_agent(
                    state.identity(),
                    MAX_SELF_ITERATION_TERMINAL_RECORDS,
                )
                .map_err(|error| {
                    AgentdError::Invalid(format!(
                        "self-iteration terminal journal failed to open: {error}"
                    ))
                })?,
            );
            #[cfg(not(unix))]
            let terminal_journal = None;
            let (handle, owner) = bootstrap.into_channel_with_terminal_journal(terminal_journal)?;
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
            Some(owner) => owner.run(state, cancellation).await,
            None => {
                cancellation.cancelled().await;
                Ok(())
            }
        }
    })
}

fn duration_micros(duration: Duration) -> u64 {
    u64::try_from(duration.as_micros()).unwrap_or(u64::MAX)
}

#[cfg(test)]
#[path = "plasticity_runtime_lifetime_tests.rs"]
mod lifetime_tests;

#[cfg(test)]
#[path = "plasticity_runtime_tests.rs"]
mod tests;
