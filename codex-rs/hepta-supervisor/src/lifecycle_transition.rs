//! Typed transport for the HIA main-Agent lifecycle decision sequence.
use crate::SupervisorError;
use crate::runtime::ReleaseChange;
use crate::runtime::ReleaseChangePhase;
use crate::runtime::RuntimePhase;
use codex_hepta_fleet::AgentLifecycle;

const REQUEST_BYTES: usize = 160;
const REPLY_BYTES: usize = 224;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Stage {
    #[default]
    Entry = 1,
    Generation = 2,
    Observation = 3,
    Finalize = 4,
    PendingRestart = 5,
}
#[derive(Clone, Copy, Debug, Default)]
#[repr(u64)]
pub(crate) enum Phase {
    #[default]
    AwaitingHealth,
    Running,
    Draining,
    Stopping,
    Killing,
}
impl From<&RuntimePhase> for Phase {
    fn from(value: &RuntimePhase) -> Self {
        match value {
            RuntimePhase::AwaitingHealth { .. } => Self::AwaitingHealth,
            RuntimePhase::Running => Self::Running,
            RuntimePhase::Draining { .. } => Self::Draining,
            RuntimePhase::Stopping { .. } => Self::Stopping,
            RuntimePhase::Killing => Self::Killing,
        }
    }
}
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
#[repr(u64)]
pub(crate) enum Observation {
    #[default]
    Running,
    PendingLogs,
    Exited,
}
#[derive(Clone, Copy, Debug, Default)]
#[repr(u64)]
pub(crate) enum ReleasePhase {
    #[default]
    Absent,
    WaitingForTargetExit,
    TargetStarting,
    AutomaticRollbackStarting,
}
impl From<Option<&ReleaseChange>> for ReleasePhase {
    fn from(value: Option<&ReleaseChange>) -> Self {
        match value.map(|change| change.phase) {
            None => Self::Absent,
            Some(ReleaseChangePhase::WaitingForTargetExit) => Self::WaitingForTargetExit,
            Some(ReleaseChangePhase::TargetStarting) => Self::TargetStarting,
            Some(ReleaseChangePhase::AutomaticRollbackStarting) => Self::AutomaticRollbackStarting,
        }
    }
}
#[derive(Clone, Copy, Debug, Default)]
#[repr(u64)]
pub(crate) enum Lifecycle {
    #[default]
    Starting,
    Running,
    Draining,
    Stopped,
    Failed,
}
impl From<AgentLifecycle> for Lifecycle {
    fn from(value: AgentLifecycle) -> Self {
        match value {
            AgentLifecycle::Starting => Self::Starting,
            AgentLifecycle::Running => Self::Running,
            AgentLifecycle::Draining => Self::Draining,
            AgentLifecycle::Stopped => Self::Stopped,
            AgentLifecycle::Failed => Self::Failed,
        }
    }
}
#[derive(Clone, Copy, Debug, Default)]
pub(crate) struct Request {
    pub stage: Stage,
    pub phase: Phase,
    pub observation: Observation,
    pub runtime_generation: u64,
    pub registry_generation: u64,
    pub fenced: bool,
    pub observed_exit: bool,
    pub healthy: bool,
    pub drained: bool,
    pub phase_deadline_reached: bool,
    pub release_phase: ReleasePhase,
    pub restart_pending: bool,
    pub restart_not_before_present: bool,
    pub runtime_present: bool,
    pub restart_deadline_reached: bool,
    pub registry_lifecycle: Lifecycle,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) enum Action {
    Continue,
    FinalizeObservedExit,
    FenceGeneration,
    FinalizePolledExit,
    QueueRestartAndFinalizeExit,
    BecameHealthy,
    HealthTimeout,
    StopAfterDrain,
    KillOverdue,
    ReleaseHealthy,
    RestartHealthy,
    StartPendingRestart,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(crate) struct Plan {
    pub action: Action,
    pub healthy: bool,
    pub exit_lifecycle: Option<AgentLifecycle>,
    pub emit_generation_fenced: bool,
}
fn encode(request: &Request) -> [u8; REQUEST_BYTES] {
    let words = [
        1,
        request.stage as u64,
        request.phase as u64,
        request.observation as u64,
        request.runtime_generation,
        request.registry_generation,
        u64::from(request.fenced),
        u64::from(request.observed_exit),
        u64::from(request.healthy),
        u64::from(request.drained),
        u64::from(request.phase_deadline_reached),
        request.release_phase as u64,
        u64::from(request.restart_pending),
        u64::from(request.restart_not_before_present),
        u64::from(request.runtime_present),
        u64::from(request.restart_deadline_reached),
        request.registry_lifecycle as u64,
        0,
        0,
        0,
    ];
    let mut source = [0; REQUEST_BYTES];
    for (bytes, word) in source.chunks_exact_mut(8).zip(words) {
        bytes.copy_from_slice(&word.to_le_bytes());
    }
    source
}
// Boundary failures must return through tick_slot so it can retain the exact
// runtime owner and with_slot can restore the slot before recording the fault.
#[cfg(feature = "hia-native")]
pub(crate) fn transition(request: Request) -> Result<Plan, SupervisorError> {
    let source = encode(&request);
    let mut output = [0xa5; REPLY_BYTES];
    let written = codex_utils_hia_native::supervisor_lifecycle(&source, &mut output, &mut [])
        .map_err(|error| {
            SupervisorError::Invalid(format!("HIA supervisor lifecycle ABI failed: {error}"))
        })?;
    decode(&request, &source, written, &output)
}
fn decode(
    request: &Request,
    source: &[u8],
    written: u32,
    reply: &[u8],
) -> Result<Plan, SupervisorError> {
    if !(source.len() == REQUEST_BYTES
        && reply.len() == REPLY_BYTES
        && written as usize == REPLY_BYTES
        && reply[64..] == *source)
    {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle reply framing differs".to_owned(),
        ));
    }
    let word = |index: usize| {
        let mut bytes = [0; 8];
        bytes.copy_from_slice(&reply[index * 8..index * 8 + 8]);
        u64::from_le_bytes(bytes)
    };
    if !(word(0) == 1
        && word(1) == request.stage as u64
        && word(3) <= 1
        && word(4) <= 2
        && word(5) <= 1
        && word(6) == 0
        && word(7) == 0)
    {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle reply identity or scalar domain differs".to_owned(),
        ));
    }
    let action = match word(2) {
        0 => Action::Continue,
        1 => Action::FinalizeObservedExit,
        2 => Action::FenceGeneration,
        3 => Action::FinalizePolledExit,
        4 => Action::QueueRestartAndFinalizeExit,
        5 => Action::BecameHealthy,
        6 => Action::HealthTimeout,
        7 => Action::StopAfterDrain,
        8 => Action::KillOverdue,
        9 => Action::ReleaseHealthy,
        10 => Action::RestartHealthy,
        11 => Action::StartPendingRestart,
        value => {
            return Err(SupervisorError::Invalid(format!(
                "HIA supervisor lifecycle returned an unknown action: {value}"
            )));
        }
    };
    let admitted = match request.stage {
        Stage::Entry => matches!(action, Action::Continue | Action::FinalizeObservedExit),
        Stage::Generation => matches!(action, Action::Continue | Action::FenceGeneration),
        Stage::Observation => matches!(
            action,
            Action::Continue
                | Action::FinalizePolledExit
                | Action::QueueRestartAndFinalizeExit
                | Action::BecameHealthy
                | Action::HealthTimeout
                | Action::StopAfterDrain
                | Action::KillOverdue
                | Action::ReleaseHealthy
                | Action::RestartHealthy
        ),
        Stage::Finalize => action == Action::Continue,
        Stage::PendingRestart => matches!(action, Action::Continue | Action::StartPendingRestart),
    };
    if !admitted {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle action belongs to a different stage".to_owned(),
        ));
    }
    if request.stage != Stage::Observation && word(3) != 0 {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle changed health outside observation".to_owned(),
        ));
    }
    if request.stage != Stage::Finalize && (word(4) != 0 || word(5) != 0) {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle changed exit fields outside finalization".to_owned(),
        ));
    }
    if (request.fenced || request.observation != Observation::Running) && word(3) != 0 {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle admitted readiness without a live unfenced observation"
                .to_owned(),
        ));
    }
    let exit_lifecycle = match word(4) {
        0 => None,
        1 => Some(AgentLifecycle::Stopped),
        2 => Some(AgentLifecycle::Failed),
        _ => unreachable!("exit lifecycle domain checked above"),
    };
    admit(
        request,
        Plan {
            action,
            healthy: word(3) == 1,
            exit_lifecycle,
            emit_generation_fenced: word(5) == 1,
        },
    )
}

// Validate the returned plan before its caller performs any effect. These
// predicates reject an inconsistent plan; no alternate action is constructed.
fn admit(request: &Request, plan: Plan) -> Result<Plan, SupervisorError> {
    if plan.healthy
        != (request.stage == Stage::Observation
            && request.observation == Observation::Running
            && !request.fenced
            && request.healthy)
    {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle readiness differs from the exact observation".to_owned(),
        ));
    }
    let allowed = match plan.action {
        Action::Continue => match request.stage {
            Stage::Entry => !request.observed_exit,
            Stage::Generation => {
                request.fenced || request.registry_generation == request.runtime_generation
            }
            Stage::Observation => match request.observation {
                Observation::PendingLogs => true,
                Observation::Exited => false,
                Observation::Running if request.fenced => {
                    !matches!(request.phase, Phase::Stopping) || !request.phase_deadline_reached
                }
                Observation::Running => match request.phase {
                    Phase::AwaitingHealth => !request.healthy && !request.phase_deadline_reached,
                    Phase::Running => {
                        !request.healthy
                            || (!matches!(
                                request.release_phase,
                                ReleasePhase::TargetStarting
                                    | ReleasePhase::AutomaticRollbackStarting
                            ) && !request.restart_not_before_present)
                    }
                    Phase::Draining => !request.drained && !request.phase_deadline_reached,
                    Phase::Stopping => !request.phase_deadline_reached,
                    Phase::Killing => true,
                },
            },
            Stage::Finalize => true,
            Stage::PendingRestart => {
                !request.restart_pending
                    || request.runtime_present
                    || !matches!(request.release_phase, ReleasePhase::Absent)
                    || (request.restart_not_before_present && !request.restart_deadline_reached)
            }
        },
        Action::FinalizeObservedExit => request.observed_exit,
        Action::FenceGeneration => {
            !request.fenced && request.registry_generation != request.runtime_generation
        }
        Action::FinalizePolledExit => {
            request.observation == Observation::Exited
                && (request.fenced
                    || !matches!(request.phase, Phase::Running)
                    || !matches!(request.release_phase, ReleasePhase::Absent)
                    || request.restart_pending)
        }
        Action::QueueRestartAndFinalizeExit => {
            request.observation == Observation::Exited
                && !request.fenced
                && matches!(request.phase, Phase::Running)
                && matches!(request.release_phase, ReleasePhase::Absent)
                && !request.restart_pending
        }
        Action::BecameHealthy => {
            request.observation == Observation::Running
                && !request.fenced
                && matches!(request.phase, Phase::AwaitingHealth)
                && request.healthy
        }
        Action::HealthTimeout => {
            request.observation == Observation::Running
                && !request.fenced
                && matches!(request.phase, Phase::AwaitingHealth)
                && !request.healthy
                && request.phase_deadline_reached
        }
        Action::StopAfterDrain => {
            request.observation == Observation::Running
                && !request.fenced
                && matches!(request.phase, Phase::Draining)
                && (request.drained || request.phase_deadline_reached)
        }
        Action::KillOverdue => {
            request.observation == Observation::Running
                && matches!(request.phase, Phase::Stopping)
                && request.phase_deadline_reached
        }
        Action::ReleaseHealthy => {
            request.observation == Observation::Running
                && !request.fenced
                && matches!(request.phase, Phase::Running)
                && request.healthy
                && matches!(
                    request.release_phase,
                    ReleasePhase::TargetStarting | ReleasePhase::AutomaticRollbackStarting
                )
        }
        Action::RestartHealthy => {
            request.observation == Observation::Running
                && !request.fenced
                && matches!(request.phase, Phase::Running)
                && request.healthy
                && request.restart_not_before_present
                && !matches!(
                    request.release_phase,
                    ReleasePhase::TargetStarting | ReleasePhase::AutomaticRollbackStarting
                )
        }
        Action::StartPendingRestart => {
            request.restart_pending
                && !request.runtime_present
                && matches!(request.release_phase, ReleasePhase::Absent)
                && (!request.restart_not_before_present || request.restart_deadline_reached)
        }
    };
    if !allowed {
        return Err(SupervisorError::Invalid(
            "HIA supervisor lifecycle action lacks its current-state precondition".to_owned(),
        ));
    }
    if request.stage == Stage::Finalize {
        let target_allowed = match plan.exit_lifecycle {
            None => {
                request.fenced
                    || request.registry_generation != request.runtime_generation
                    || matches!(request.registry_lifecycle, Lifecycle::Stopped)
            }
            Some(AgentLifecycle::Stopped) => {
                !request.fenced
                    && request.registry_generation == request.runtime_generation
                    && (matches!(
                        request.registry_lifecycle,
                        Lifecycle::Draining | Lifecycle::Failed
                    ) || (matches!(request.registry_lifecycle, Lifecycle::Starting)
                        && !matches!(request.phase, Phase::AwaitingHealth)))
            }
            Some(AgentLifecycle::Failed) => {
                !request.fenced
                    && request.registry_generation == request.runtime_generation
                    && (matches!(request.registry_lifecycle, Lifecycle::Running)
                        || (matches!(request.registry_lifecycle, Lifecycle::Starting)
                            && matches!(request.phase, Phase::AwaitingHealth)))
            }
            _ => false,
        };
        if !target_allowed {
            return Err(SupervisorError::Invalid(
                "HIA supervisor lifecycle exit target violates the current fence or lifecycle"
                    .to_owned(),
            ));
        }
        if plan.emit_generation_fenced
            != (!request.fenced && request.registry_generation != request.runtime_generation)
        {
            return Err(SupervisorError::Invalid(
                "HIA supervisor lifecycle fence event differs from the exact generations"
                    .to_owned(),
            ));
        }
    }
    Ok(plan)
}
#[cfg(test)]
#[path = "lifecycle_transition_tests.rs"]
mod tests;
