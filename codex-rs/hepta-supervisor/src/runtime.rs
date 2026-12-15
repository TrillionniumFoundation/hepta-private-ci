use std::collections::VecDeque;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::ReleaseId;

use crate::AgentCommand;
use crate::AgentRelease;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessLog;
use crate::SupervisorConfig;
use crate::SupervisorError;
use crate::SupervisorEvent;
use crate::SupervisorEventKind;
use crate::control::pending::PendingControl;
use crate::lease::MatrixProcessLeaseRemoval;
use crate::lease::ProcessLeaseRemoval;
use crate::release_transaction::DurableReleaseTransaction;
use crate::signed_intent::SignedSupervisorIntent;

pub(crate) const MAX_FAULT_BYTES: usize = 512;

#[derive(Clone, Copy, Debug)]
pub(crate) enum RuntimePhase {
    AwaitingHealth { deadline: Instant },
    Running,
    Draining { deadline: Instant },
    Stopping { deadline: Instant },
    Killing,
}

pub(crate) struct AgentRuntime<P> {
    pub process: P,
    pub identity: ProcessIdentity,
    pub spawn_generation: u64,
    pub release_id: ReleaseId,
    pub generation: u64,
    pub phase: RuntimePhase,
    pub healthy: bool,
    pub fenced: bool,
}

#[derive(Clone, Copy, Debug)]
pub(crate) enum MatrixRuntimePhase {
    AwaitingHealth { deadline: Instant },
    Running,
    Unhealthy { deadline: Instant },
    Stopping { deadline: Instant },
    Killing,
}

pub(crate) struct MatrixRuntime<P> {
    pub process: P,
    pub identity: ProcessIdentity,
    pub attached_agent_generation: u64,
    pub release_id: ReleaseId,
    pub binding_revision: u64,
    pub binding_digest: Sha256Digest,
    pub process_incarnation: String,
    pub plane_epoch: u64,
    pub phase: MatrixRuntimePhase,
    pub pending_stop_deadline: Option<Instant>,
    pub healthy: bool,
    pub fenced: bool,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum DeferredAgentActionKind {
    Drain,
    Stop,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct DeferredAgentAction {
    pub kind: DeferredAgentActionKind,
    pub spawn_generation: u64,
    /// Main control budget captured before waiting for companion cleanup.
    pub deadline: Instant,
}

pub(crate) struct MatrixCompanionSlot<P> {
    pub runtime: Option<MatrixRuntime<P>>,
    /// Exact terminal result retained while bounded logs are still draining.
    pub exit_pending_logs: Option<ProcessExit>,
    pub observed_exit: Option<ProcessExit>,
    pub exit_lease_removal: Option<MatrixProcessLeaseRemoval>,
    pub configured: bool,
    pub degraded: bool,
    pub restart_attempt: u32,
    pub restart_window_started_at: Option<Instant>,
    pub restart_window_started_unix_millis: Option<u64>,
    pub retry_at: Option<Instant>,
    pub restart_after_exit: bool,
    pub restart_exhausted: bool,
    pub last_error: Option<String>,
}

impl<P> MatrixCompanionSlot<P> {
    fn new() -> Self {
        Self {
            runtime: None,
            exit_pending_logs: None,
            observed_exit: None,
            exit_lease_removal: None,
            configured: false,
            degraded: false,
            restart_attempt: 0,
            restart_window_started_at: None,
            restart_window_started_unix_millis: None,
            retry_at: None,
            restart_after_exit: false,
            restart_exhausted: false,
            last_error: None,
        }
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum ReleaseChangePhase {
    WaitingForTargetExit,
    TargetStarting,
    AutomaticRollbackStarting,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum DeferredReleaseContinuation {
    AfterExit,
    RecoveredRollback,
    /// An attempted start failed; only its RecoveryRequired write may retry.
    RecoveredRollbackFailed {
        message: String,
    },
}

pub(crate) struct ReleaseChange {
    pub origin: AgentRelease,
    pub target: AgentRelease,
    pub prior_previous: Option<AgentRelease>,
    pub phase: ReleaseChangePhase,
    pub explicit_rollback: bool,
    /// Armed by an exact exit or a durable recovery decision for this change.
    pub deferred_continuation: Option<DeferredReleaseContinuation>,
}

pub(crate) struct BoundedQueue<T> {
    capacity: usize,
    pub items: VecDeque<T>,
}

impl<T> BoundedQueue<T> {
    fn new(capacity: usize) -> Self {
        Self {
            capacity,
            items: VecDeque::with_capacity(capacity),
        }
    }

    pub fn push(&mut self, item: T) {
        if self.items.len() == self.capacity {
            self.items.pop_front();
        }
        self.items.push_back(item);
    }
}

pub(crate) struct AgentSlot<P> {
    /// Durable recovery denied this instance; exact owners remain until cleanup.
    pub recovery_blocker: Option<String>,
    pub runtime: Option<AgentRuntime<P>>,
    pub pending_control: Option<PendingControl>,
    /// Terminal identity is known, but bounded log draining still owns the handle.
    pub exit_pending_logs: Option<ProcessExit>,
    /// Exact terminal observation retained until lease and lifecycle cleanup finish.
    pub observed_exit: Option<ProcessExit>,
    pub exit_lease_removal: Option<ProcessLeaseRemoval>,
    /// Preserve an automatic-restart fault across a fallible cleanup retry.
    pub observed_exit_restart_fault: Option<SupervisorError>,
    pub matrix: MatrixCompanionSlot<P>,
    pub deferred_agent_action: Option<DeferredAgentAction>,
    pub last_command: Option<AgentCommand>,
    pub restart_pending: bool,
    pub restart_not_before: Option<Instant>,
    pub restart_attempt: u32,
    pub restart_window_started_at: Option<Instant>,
    pub restart_window_started_unix_millis: Option<u64>,
    pub restart_retry_at: Option<Instant>,
    pub restart_automatic: bool,
    pub restart_after_exit: bool,
    pub restart_exhausted: bool,
    pub active_release: Option<AgentRelease>,
    pub previous_release: Option<AgentRelease>,
    pub release_change: Option<ReleaseChange>,
    pub release_state_generation: u64,
    pub control_revision: u64,
    pub events: BoundedQueue<SupervisorEvent>,
    pub logs: BoundedQueue<ProcessLog>,
    /// Durable witness for the one release transition currently being
    /// processed, for both local and externally-authorized callers.
    pub release_transaction: Option<DurableReleaseTransaction>,
    /// Durable witness for the one externally-authorized release mutation
    /// currently being processed, if any.
    pub signed_intent: Option<SignedSupervisorIntent>,
}

impl<P> AgentSlot<P> {
    pub fn new(config: &SupervisorConfig) -> Self {
        Self {
            recovery_blocker: None,
            runtime: None,
            pending_control: None,
            exit_pending_logs: None,
            observed_exit: None,
            exit_lease_removal: None,
            observed_exit_restart_fault: None,
            matrix: MatrixCompanionSlot::new(),
            deferred_agent_action: None,
            last_command: None,
            restart_pending: false,
            restart_not_before: None,
            restart_attempt: 0,
            restart_window_started_at: None,
            restart_window_started_unix_millis: None,
            restart_retry_at: None,
            restart_automatic: false,
            restart_after_exit: false,
            restart_exhausted: false,
            active_release: None,
            previous_release: None,
            release_change: None,
            release_state_generation: 0,
            control_revision: 0,
            events: BoundedQueue::new(config.event_capacity),
            logs: BoundedQueue::new(config.log_capacity),
            release_transaction: None,
            signed_intent: None,
        }
    }

    pub fn event(&mut self, generation: u64, kind: SupervisorEventKind) {
        self.events.push(SupervisorEvent { generation, kind });
    }
}

pub(crate) fn is_live_lifecycle(lifecycle: AgentLifecycle) -> bool {
    matches!(
        lifecycle,
        AgentLifecycle::Starting | AgentLifecycle::Running | AgentLifecycle::Draining
    )
}

pub(crate) fn driver_error(agent_id: &AgentId, error: ProcessDriverError) -> SupervisorError {
    SupervisorError::Driver {
        agent_id: agent_id.clone(),
        message: bounded_message(error.to_string()),
    }
}

pub(crate) fn deadline(now: Instant, duration: Duration) -> Result<Instant, SupervisorError> {
    now.checked_add(duration)
        .ok_or_else(|| SupervisorError::Invalid("supervisor deadline overflow".to_string()))
}

pub(crate) fn bounded_message(mut message: String) -> String {
    if message.len() > MAX_FAULT_BYTES {
        let mut boundary = MAX_FAULT_BYTES;
        while !message.is_char_boundary(boundary) {
            boundary -= 1;
        }
        message.truncate(boundary);
    }
    message
}
