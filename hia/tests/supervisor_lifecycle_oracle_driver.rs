//! Execute frozen production methods with recording, successful effect owners.
#![allow(dead_code)]
use std::cell::RefCell;
use std::io::Read;
use std::io::Write;
use std::io::{self};
use std::marker::PhantomData;
use std::path::Path;
use std::time::Duration;
use std::time::Instant;

type AgentId = u64;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum AgentLifecycle {
    Starting,
    Running,
    Draining,
    Stopped,
    Failed,
}
#[derive(Clone, Copy, Debug)]
struct LifecycleRecord {
    lifecycle: AgentLifecycle,
    generation: u64,
}
#[derive(Clone, Copy, Debug)]
struct ProcessExit(u64);
#[derive(Clone, Debug)]
enum ProcessState {
    Running { healthy: bool, drained: bool },
    ExitedPendingLogs(ProcessExit),
    Exited(ProcessExit),
}
#[derive(Clone, Debug)]
struct ProcessLog;
struct ProcessObservation {
    state: ProcessState,
    logs: Vec<ProcessLog>,
}
#[derive(Debug)]
struct ProcessDriverError;
#[derive(Debug)]
enum SupervisorError {
    Invalid(String),
}
#[derive(Clone, Debug)]
enum Effect {
    Action(u64),
    Transition(AgentLifecycle),
}
thread_local! { static EFFECTS: RefCell<Vec<Effect>> = const { RefCell::new(Vec::new()) }; }
fn effect(value: Effect) {
    EFFECTS.with(|items| items.borrow_mut().push(value));
}
trait ManagedProcess {
    fn kill(&mut self) -> Result<(), ProcessDriverError>;
    fn request_stop(&mut self) -> Result<(), ProcessDriverError>;
    fn poll(&mut self, batch: usize) -> Result<ProcessObservation, ProcessDriverError>;
}
trait ProcessDriver {
    type Process: ManagedProcess;
}
struct Process {
    observation: ProcessState,
}
impl ManagedProcess for Process {
    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        effect(Effect::Action(8));
        Ok(())
    }
    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        effect(Effect::Action(7));
        Ok(())
    }
    fn poll(&mut self, _batch: usize) -> Result<ProcessObservation, ProcessDriverError> {
        Ok(ProcessObservation {
            state: self.observation.clone(),
            logs: Vec::new(),
        })
    }
}
struct Driver;
impl ProcessDriver for Driver {
    type Process = Process;
}
mod runtime {
    use super::*;
    #[derive(Clone, Copy, Debug)]
    pub(super) enum RuntimePhase {
        AwaitingHealth { deadline: Instant },
        Running,
        Draining { deadline: Instant },
        Stopping { deadline: Instant },
        Killing,
    }
    #[derive(Clone, Copy, Debug)]
    pub(super) enum ReleaseChangePhase {
        WaitingForTargetExit,
        TargetStarting,
        AutomaticRollbackStarting,
    }
    pub(super) struct ReleaseChange {
        pub phase: ReleaseChangePhase,
    }
}
use runtime::RuntimePhase;
struct AgentRuntime<P> {
    process: P,
    identity: String,
    spawn_generation: u64,
    release_id: String,
    generation: u64,
    phase: RuntimePhase,
    healthy: bool,
    fenced: bool,
}
#[derive(Clone, Debug)]
enum SupervisorEventKind {
    Lifecycle(AgentLifecycle),
    Healthy,
    StopRequested,
    KillRequested,
    GenerationFenced { runtime: u64, registry: u64 },
    Exited(ProcessExit),
}
struct AgentSlot<P> {
    runtime: Option<AgentRuntime<P>>,
    observed_exit: Option<ProcessExit>,
    exit_lease_removal: Option<ProcessLeaseRemoval>,
    observed_exit_restart_fault: Option<SupervisorError>,
    release_change: Option<runtime::ReleaseChange>,
    restart_pending: bool,
    restart_not_before: Option<Instant>,
    events: Vec<SupervisorEventKind>,
}
impl<P> AgentSlot<P> {
    fn event(&mut self, _generation: u64, kind: SupervisorEventKind) {
        self.events.push(kind);
    }
}
const PROCESS_LEASE_SCHEMA_VERSION: u32 = 1;
struct ProcessLease {
    schema_version: u32,
    agent_id: AgentId,
    spawn_generation: u64,
    release_id: String,
    identity: String,
}
struct ProcessLeaseRemoval;
impl ProcessLeaseRemoval {
    fn new(_root: &Path, _lease: &ProcessLease) -> Self {
        Self
    }
    fn finish(&mut self, _root: &Path, _lease: &ProcessLease) -> Result<(), SupervisorError> {
        Ok(())
    }
}
struct Layout;
impl Layout {
    fn run_root(&self) -> &Path {
        Path::new("recording-owner")
    }
}
struct AgentRecord {
    lifecycle: LifecycleRecord,
    layout: Layout,
}
struct Registry {
    lifecycle: LifecycleRecord,
}
impl Registry {
    fn compare_and_transition(
        &self,
        _id: &AgentId,
        _generation: u64,
        target: AgentLifecycle,
    ) -> Result<LifecycleRecord, SupervisorError> {
        effect(Effect::Transition(target));
        // The recording owner supplies a successful generation receipt; it does
        // not implement or qualify the registry's persistent CAS operation.
        Ok(LifecycleRecord {
            lifecycle: target,
            generation: 7,
        })
    }
}
mod restart_budget {
    use super::*;
    pub(super) fn complete_restart(_root: &Path) -> Result<(), String> {
        effect(Effect::Action(10));
        Ok(())
    }
}
struct Config {
    driver_poll_batch: usize,
    stop_grace: Duration,
}
struct Supervisor<D: ProcessDriver> {
    registry: Registry,
    config: Config,
    marker: PhantomData<D>,
}
enum RuntimeTickOutcome {
    Keep,
    Exited {
        restart_fault: Option<SupervisorError>,
    },
}
fn driver_error(_id: &AgentId, _error: ProcessDriverError) -> SupervisorError {
    SupervisorError::Invalid("recording driver failure".into())
}
// ORIGINAL_DEADLINE
impl<D: ProcessDriver> Supervisor<D> {
    fn record(&self, _id: &AgentId) -> Result<AgentRecord, SupervisorError> {
        Ok(AgentRecord {
            lifecycle: self.registry.lifecycle,
            layout: Layout,
        })
    }
    fn kill_matrix_now(
        &self,
        _id: &AgentId,
        _slot: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        effect(Effect::Action(2));
        Ok(())
    }
    fn push_logs(&self, _slot: &mut AgentSlot<D::Process>, _logs: Vec<ProcessLog>) {}
    fn queue_automatic_restart_before_exit(
        &self,
        _id: &AgentId,
        _slot: &mut AgentSlot<D::Process>,
        _now: Instant,
    ) -> Option<SupervisorError> {
        effect(Effect::Action(4));
        None
    }
    fn release_became_healthy(
        &self,
        _id: &AgentId,
        _slot: &mut AgentSlot<D::Process>,
        _generation: u64,
    ) -> Result<(), SupervisorError> {
        effect(Effect::Action(9));
        Ok(())
    }
    // ORIGINAL_TICK_RUNTIME
    // ORIGINAL_FINALIZE_EXIT
}
fn lifecycle(value: u64) -> AgentLifecycle {
    match value {
        0 => AgentLifecycle::Starting,
        1 => AgentLifecycle::Running,
        2 => AgentLifecycle::Draining,
        3 => AgentLifecycle::Stopped,
        4 => AgentLifecycle::Failed,
        _ => panic!("invalid lifecycle"),
    }
}
fn phase(value: u64, due: bool, now: Instant) -> RuntimePhase {
    let limit = if due {
        now
    } else {
        now.checked_add(Duration::from_nanos(1)).unwrap()
    };
    match value {
        0 => RuntimePhase::AwaitingHealth { deadline: limit },
        1 => RuntimePhase::Running,
        2 => RuntimePhase::Draining { deadline: limit },
        3 => RuntimePhase::Stopping { deadline: limit },
        4 => RuntimePhase::Killing,
        _ => panic!("invalid phase"),
    }
}
fn make_runtime(words: &[u64; 20], now: Instant) -> AgentRuntime<Process> {
    let observation = match words[3] {
        0 => ProcessState::Running {
            healthy: words[8] == 1,
            drained: words[9] == 1,
        },
        1 => ProcessState::ExitedPendingLogs(ProcessExit(42)),
        2 => ProcessState::Exited(ProcessExit(42)),
        _ => panic!("invalid observation"),
    };
    AgentRuntime {
        process: Process { observation },
        identity: "owner".into(),
        spawn_generation: 1,
        release_id: "release".into(),
        generation: words[4],
        phase: phase(words[2], words[10] == 1, now),
        healthy: true,
        fenced: words[6] == 1,
    }
}
fn answer(words: &[u64; 20]) -> [u64; 8] {
    let operation = words[1];
    // An operation receives only the owner observations available at its exact
    // continuation boundary. Other bounded request fields are transport padding.
    let fields: &[usize] = match operation {
        1 => &[7],
        2 => &[4, 5, 6],
        3 => &[2, 3, 6, 8, 9, 10, 11, 12, 13],
        4 => &[2, 4, 5, 6, 16],
        5 => &[11, 12, 13, 14, 15],
        _ => panic!("invalid operation"),
    };
    let mut projected = [0; 20];
    for &index in fields {
        projected[index] = words[index];
    }
    let now = Instant::now();
    let mut runtime = make_runtime(&projected, now);
    let mut slot = AgentSlot {
        runtime: if projected[14] == 1 {
            Some(make_runtime(&projected, now))
        } else {
            None
        },
        observed_exit: if projected[7] == 1 {
            Some(ProcessExit(42))
        } else {
            None
        },
        exit_lease_removal: None,
        observed_exit_restart_fault: None,
        release_change: match projected[11] {
            0 => None,
            1 => Some(runtime::ReleaseChange {
                phase: runtime::ReleaseChangePhase::WaitingForTargetExit,
            }),
            2 => Some(runtime::ReleaseChange {
                phase: runtime::ReleaseChangePhase::TargetStarting,
            }),
            3 => Some(runtime::ReleaseChange {
                phase: runtime::ReleaseChangePhase::AutomaticRollbackStarting,
            }),
            _ => panic!("invalid release phase"),
        },
        restart_pending: projected[12] == 1,
        restart_not_before: if projected[13] == 1 {
            Some(if projected[15] == 1 {
                now
            } else {
                now.checked_add(Duration::from_nanos(1)).unwrap()
            })
        } else {
            None
        },
        events: Vec::new(),
    };
    let mut supervisor = Supervisor::<Driver> {
        registry: Registry {
            lifecycle: LifecycleRecord {
                lifecycle: lifecycle(projected[16]),
                generation: projected[5],
            },
        },
        config: Config {
            driver_poll_batch: 1,
            stop_grace: Duration::from_nanos(1),
        },
        marker: PhantomData,
    };
    EFFECTS.with(|items| items.borrow_mut().clear());
    let mut header = [1, operation, 0, 0, 0, 0, 0, 0];
    match operation {
        1 => {
            header[2] = match supervisor
                .tick_runtime(&1, &mut slot, &mut runtime, now)
                .unwrap()
            {
                RuntimeTickOutcome::Keep => 0,
                RuntimeTickOutcome::Exited { .. } => 1,
            };
        }
        2 => {
            supervisor
                .tick_runtime(&1, &mut slot, &mut runtime, now)
                .unwrap();
            header[2] = EFFECTS.with(|items| {
                u64::from(
                    items
                        .borrow()
                        .iter()
                        .any(|item| matches!(item, Effect::Action(2))),
                ) * 2
            });
        }
        3 => {
            let outcome = supervisor
                .tick_runtime(&1, &mut slot, &mut runtime, now)
                .unwrap();
            header[2] = EFFECTS.with(|items| {
                let items = items.borrow();
                match outcome {
                    RuntimeTickOutcome::Exited { .. } => {
                        if items.iter().any(|item| matches!(item, Effect::Action(4))) {
                            4
                        } else {
                            3
                        }
                    }
                    RuntimeTickOutcome::Keep => items.first().map_or(0, |item| match item {
                        Effect::Transition(AgentLifecycle::Running) => 5,
                        Effect::Transition(AgentLifecycle::Failed) => 6,
                        Effect::Action(action) => *action,
                        Effect::Transition(other) => panic!("unexpected effect: {other:?}"),
                    }),
                }
            });
            header[3] = u64::from(runtime.healthy);
        }
        4 => {
            supervisor
                .finalize_exit(&1, &mut slot, &runtime, ProcessExit(42))
                .unwrap();
            header[4] = EFFECTS.with(|items| {
                items
                    .borrow()
                    .iter()
                    .find_map(|item| match item {
                        Effect::Transition(AgentLifecycle::Stopped) => Some(1),
                        Effect::Transition(AgentLifecycle::Failed) => Some(2),
                        Effect::Transition(other) => panic!("unexpected exit target: {other:?}"),
                        Effect::Action(_) => None,
                    })
                    .unwrap_or(0)
            });
            header[5] = u64::from(
                slot.events
                    .iter()
                    .any(|event| matches!(event, SupervisorEventKind::GenerationFenced { .. })),
            );
        }
        5 => {
            let ready = {
                // ORIGINAL_RESTART_READY
            };
            header[2] = u64::from(ready) * 11;
        }
        _ => unreachable!(),
    }
    header
}
fn main() {
    assert_eq!(usize::BITS, 64);
    let mut input = Vec::new();
    io::stdin().lock().read_to_end(&mut input).unwrap();
    assert_eq!(input.len() % 160, 0);
    let mut output = io::BufWriter::new(io::stdout().lock());
    for frame in input.chunks_exact(160) {
        let mut words = [0; 20];
        for (word, bytes) in words.iter_mut().zip(frame.chunks_exact(8)) {
            *word = u64::from_le_bytes(bytes.try_into().unwrap());
        }
        assert_eq!(words[0], 1);
        assert!((1..=5).contains(&words[1]));
        for (index, maximum) in [
            (2, 4),
            (3, 2),
            (6, 1),
            (7, 1),
            (8, 1),
            (9, 1),
            (10, 1),
            (11, 3),
            (12, 1),
            (13, 1),
            (14, 1),
            (15, 1),
            (16, 4),
            (17, 0),
            (18, 0),
            (19, 0),
        ] {
            assert!(words[index] <= maximum);
        }
        for value in answer(&words) {
            output.write_all(&value.to_le_bytes()).unwrap();
        }
        output.write_all(frame).unwrap();
    }
}
