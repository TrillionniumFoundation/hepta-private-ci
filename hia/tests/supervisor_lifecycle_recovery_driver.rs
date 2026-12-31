#![allow(dead_code)]
// Exact production runtime, transition, tick, native continuation, control gate
// and with_slot are compiled below. External storage/driver collaborators and
// native reply frames are fault-injection fixtures, not an HIA implementation.
// Assemble with test_supervisor_lifecycle_recovery.py; production files and
// with_slot are copied verbatim from the current checkout into a fresh directory.
extern crate self as codex_hepta_contracts;
extern crate self as codex_hepta_fleet;
extern crate self as codex_utils_hia_native;
use std::cell::RefCell;
use std::collections::HashMap;
use std::collections::VecDeque;
use std::path::Path;
use std::path::PathBuf;
use std::rc::Rc;
use std::time::Duration;
use std::time::Instant;
pub type AgentId = u64;
pub type Sha256Digest = [u8; 32];
pub type ReleaseId = u64;
pub type ProcessIdentity = u64;
pub type ProcessDriverError = std::io::Error;
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum AgentLifecycle {
    Starting,
    Running,
    Draining,
    Stopped,
    Failed,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ProcessExit {
    pub code: Option<i32>,
}
#[derive(Clone, Debug)]
pub struct ProcessLog {
    pub bytes: Vec<u8>,
}
pub enum ProcessState {
    Running { healthy: bool, drained: bool },
    ExitedPendingLogs(ProcessExit),
    Exited(ProcessExit),
}
pub struct ProcessObservation {
    pub state: ProcessState,
    pub logs: Vec<ProcessLog>,
}
#[derive(Clone)]
pub struct AgentCommand;
#[derive(Clone)]
pub struct AgentRelease;
impl AgentRelease {
    fn unversioned(_: AgentCommand) -> Result<Self, SupervisorError> {
        Ok(Self)
    }
}
#[derive(Debug)]
pub enum SupervisorError {
    Invalid(String),
    UnknownAgent(AgentId),
    NoPreviousCommand(AgentId),
    RestartBudgetExhausted(AgentId),
    Driver { agent_id: AgentId, message: String },
}
pub struct SupervisorConfig {
    event_capacity: usize,
    log_capacity: usize,
    driver_poll_batch: usize,
    max_log_bytes: usize,
    restart_max_attempts: u32,
    restart_window: Duration,
    restart_backoff_base: Duration,
    stop_grace: Duration,
}
impl Default for SupervisorConfig {
    fn default() -> Self {
        Self {
            event_capacity: 128,
            log_capacity: 128,
            driver_poll_batch: 8,
            max_log_bytes: 1024,
            restart_max_attempts: 3,
            restart_window: Duration::from_secs(60),
            restart_backoff_base: Duration::from_secs(10),
            stop_grace: Duration::from_secs(2),
        }
    }
}
#[derive(Debug)]
pub enum SupervisorEventKind {
    GenerationFenced { runtime: u64, registry: u64 },
    Lifecycle(AgentLifecycle),
    Healthy,
    StopRequested,
    KillRequested,
    RestartQueued,
    AutomaticRestartQueued { attempt: u32 },
    AutomaticRestartBudgetExhausted { attempts: u32 },
    Exited(ProcessExit),
}
pub struct SupervisorEvent {
    pub generation: u64,
    pub kind: SupervisorEventKind,
}
mod release_transaction {
    pub struct DurableReleaseTransaction;
}
mod signed_intent {
    pub struct SignedSupervisorIntent;
}
#[derive(Default, Debug)]
struct Counts {
    scripted_abi_calls: usize,
    injected_abi_refusals: usize,
    malformed_replies: usize,
    polls: usize,
    signals: usize,
    drops: usize,
    claims: usize,
    lease_finishes: usize,
    lifecycle_writes: usize,
    matrix_ticks: usize,
    release_continuations: usize,
    starts: usize,
}
thread_local! { static COUNTS:RefCell<Rc<RefCell<Counts>>>=RefCell::new(Rc::new(RefCell::new(Counts::default()))); static SCRIPT:RefCell<VecDeque<Step>>=RefCell::new(VecDeque::new()); static OBSERVATION:RefCell<Option<Vec<u8>>>=RefCell::new(None); static EXHAUSTED:RefCell<bool>=RefCell::new(true); }
fn count(f: impl FnOnce(&mut Counts)) {
    COUNTS.with(|v| f(&mut v.borrow().borrow_mut()));
}
#[derive(Clone, Copy)]
struct Step {
    stage: u64,
    action: u64,
    target: u64,
    fenced: u64,
    fault: u8,
}
fn step(stage: u64, action: u64) -> Step {
    Step {
        stage,
        action,
        target: 0,
        fenced: 0,
        fault: 0,
    }
}
fn refuse(stage: u64, kind: u8) -> Step {
    Step {
        fault: kind,
        ..step(stage, 0)
    }
}
fn finalize(fenced: bool) -> Step {
    Step {
        target: if fenced { 0 } else { 2 },
        fenced: u64::from(fenced),
        ..step(4, 0)
    }
}
// Every response is an explicit test-script frame. Unknown calls fail instead
// of computing a substitute lifecycle reducer.
pub fn supervisor_lifecycle(
    source: &[u8],
    output: &mut [u8],
    _: &mut [u8],
) -> Result<u32, std::io::Error> {
    count(|c| c.scripted_abi_calls += 1);
    let scripted = SCRIPT
        .with(|s| s.borrow_mut().pop_front())
        .expect("unplanned native ABI invocation");
    let stage = u64::from_le_bytes(source[8..16].try_into().unwrap());
    assert_eq!(stage, scripted.stage, "native stage order changed");
    if stage == 3 {
        OBSERVATION.with(|v| {
            let mut v = v.borrow_mut();
            if let Some(original) = &*v {
                assert_eq!(
                    original, source,
                    "retry must preserve exact terminal request"
                );
            } else {
                *v = Some(source.to_vec());
            }
        });
    }
    if scripted.fault == 1 {
        count(|c| c.injected_abi_refusals += 1);
        return Err(std::io::Error::other("injected native ABI refusal"));
    }
    if scripted.fault == 2 {
        count(|c| c.malformed_replies += 1);
        return Ok(0);
    }
    output.fill(0);
    for (i, v) in [
        1,
        stage,
        scripted.action,
        0,
        scripted.target,
        scripted.fenced,
        0,
        0,
    ]
    .into_iter()
    .enumerate()
    {
        output[i * 8..i * 8 + 8].copy_from_slice(&v.to_le_bytes());
    }
    output[64..].copy_from_slice(source);
    Ok(224)
}
mod lease {
    use super::*;
    pub const PROCESS_LEASE_SCHEMA_VERSION: u32 = 1;
    #[derive(Clone)]
    pub struct ProcessLease {
        pub schema_version: u32,
        pub agent_id: AgentId,
        pub spawn_generation: u64,
        pub release_id: ReleaseId,
        pub identity: ProcessIdentity,
    }
    pub struct ProcessLeaseRemoval {
        root: PathBuf,
        identity: ProcessIdentity,
    }
    // This main-Agent regression does not execute the Matrix cleanup owner.
    pub struct MatrixProcessLeaseRemoval;
    impl ProcessLeaseRemoval {
        pub fn new(root: &Path, lease: &ProcessLease) -> Self {
            Self {
                root: root.to_path_buf(),
                identity: lease.identity,
            }
        }
        pub fn finish(&mut self, root: &Path, lease: &ProcessLease) -> Result<(), SupervisorError> {
            assert_eq!(self.root, root);
            assert_eq!(self.identity, lease.identity);
            count(|c| c.lease_finishes += 1);
            Ok(())
        }
    }
}
mod restart_budget {
    use super::*;
    pub enum RestartBudgetError {
        Exhausted,
        Unavailable,
    }
    impl std::fmt::Display for RestartBudgetError {
        fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            write!(f, "exhausted")
        }
    }
    pub struct Claim {
        pub attempt: u32,
        pub backoff: Duration,
    }
    pub fn claim_restart(
        _: &Path,
        _: u32,
        _: Duration,
        backoff: Duration,
    ) -> Result<Claim, RestartBudgetError> {
        count(|c| c.claims += 1);
        if EXHAUSTED.with(|v| *v.borrow()) {
            Err(RestartBudgetError::Exhausted)
        } else {
            Ok(Claim {
                attempt: 1,
                backoff,
            })
        }
    }
    pub fn complete_restart(_: &Path) -> Result<(), RestartBudgetError> {
        Ok(())
    }
}
#[path = "control_admission.rs"]
mod control_admission;
#[path = "lifecycle_transition.rs"]
mod lifecycle_transition;
#[path = "runtime.rs"]
mod runtime;
#[path = "tick.rs"]
mod tick;
#[path = "tick_native.rs"]
mod tick_native;
use runtime::AgentRuntime;
use runtime::AgentSlot;
use runtime::RuntimePhase;
/// Counting single-consumption terminal driver used only by this regression.
pub trait ManagedProcess {
    fn poll(&mut self, max: usize) -> Result<ProcessObservation, ProcessDriverError>;
    fn kill(&mut self) -> Result<(), ProcessDriverError>;
    fn request_stop(&mut self) -> Result<(), ProcessDriverError>;
}
/// Supplies the regression driver without allocating operating-system resources.
pub trait ProcessDriver {
    type Process: ManagedProcess;
}
struct Driver;
impl ProcessDriver for Driver {
    type Process = Process;
}
struct Process {
    counts: Rc<RefCell<Counts>>,
}
impl Drop for Process {
    fn drop(&mut self) {
        self.counts.borrow_mut().drops += 1;
    }
}
impl ManagedProcess for Process {
    fn poll(&mut self, _: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut c = self.counts.borrow_mut();
        c.polls += 1;
        if c.polls > 1 {
            return Err(std::io::Error::other(
                "terminal driver must never be polled twice",
            ));
        }
        Ok(ProcessObservation {
            state: ProcessState::Exited(ProcessExit { code: Some(23) }),
            logs: vec![ProcessLog {
                bytes: b"terminal-log".to_vec(),
            }],
        })
    }
    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        self.counts.borrow_mut().signals += 1;
        Err(std::io::Error::other(
            "terminal driver must never be signalled",
        ))
    }
    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        self.counts.borrow_mut().signals += 1;
        Err(std::io::Error::other(
            "terminal driver must never be signalled",
        ))
    }
}
#[derive(Clone)]
struct LifecycleState {
    generation: u64,
    lifecycle: AgentLifecycle,
}
#[derive(Clone)]
struct Layout;
impl Layout {
    fn run_root(&self) -> &Path {
        Path::new("/test-owned-run-root")
    }
}
#[derive(Clone)]
struct Record {
    lifecycle: LifecycleState,
    layout: Layout,
}
struct Registry {
    record: Record,
}
impl Registry {
    fn compare_and_transition(
        &mut self,
        _: &AgentId,
        expected: u64,
        lifecycle: AgentLifecycle,
    ) -> Result<LifecycleState, SupervisorError> {
        assert_eq!(expected, self.record.lifecycle.generation);
        count(|c| c.lifecycle_writes += 1);
        self.record.lifecycle = LifecycleState {
            generation: expected + 1,
            lifecycle,
        };
        Ok(self.record.lifecycle.clone())
    }
}
pub struct Supervisor<D: ProcessDriver> {
    slots: HashMap<AgentId, AgentSlot<D::Process>>,
    config: SupervisorConfig,
    registry: Registry,
}
impl<D: ProcessDriver> Supervisor<D> {
    // CURRENT_WITH_SLOT

    fn record(&self, _: &AgentId) -> Result<Record, SupervisorError> {
        Ok(self.registry.record.clone())
    }
    fn continue_release_change_after_exit(
        &mut self,
        _: &AgentId,
        _: &mut AgentSlot<D::Process>,
        _: Instant,
    ) -> Result<bool, SupervisorError> {
        count(|c| c.release_continuations += 1);
        Ok(false)
    }
    fn start_release_slot(
        &mut self,
        _: &AgentId,
        _: &mut AgentSlot<D::Process>,
        _: AgentRelease,
        _: Instant,
    ) -> Result<(), SupervisorError> {
        count(|c| c.starts += 1);
        Err(SupervisorError::Invalid("unexpected restart".into()))
    }
    fn tick_matrix_companion(
        &mut self,
        _: &AgentId,
        _: &mut AgentSlot<D::Process>,
        _: Instant,
    ) -> Result<(), SupervisorError> {
        count(|c| c.matrix_ticks += 1);
        Ok(())
    }
    fn kill_matrix_now(
        &mut self,
        _: &AgentId,
        _: &mut AgentSlot<D::Process>,
    ) -> Result<(), SupervisorError> {
        panic!("terminal retry must not fence matrix")
    }
    fn release_became_healthy(
        &mut self,
        _: &AgentId,
        _: &mut AgentSlot<D::Process>,
        _: u64,
    ) -> Result<(), SupervisorError> {
        panic!("terminal retry must not become healthy")
    }
}
fn invoke(supervisor: &mut Supervisor<Driver>, now: Instant) -> Result<(), SupervisorError> {
    supervisor.with_slot(&7, |s, slot| s.tick_slot(&7, slot, now))
}
struct Case {
    name: &'static str,
    fault: u8,
    repeated: bool,
    finalize_fault: bool,
    generation_change: bool,
    exhausted: bool,
}
impl Case {
    fn native_refusal(name: &'static str) -> Self {
        Self {
            name,
            fault: 1,
            repeated: false,
            finalize_fault: false,
            generation_change: false,
            exhausted: true,
        }
    }
}
fn run_case(case: Case) {
    let Case {
        name,
        fault,
        repeated,
        finalize_fault,
        generation_change,
        exhausted,
    } = case;
    let counts = Rc::new(RefCell::new(Counts::default()));
    COUNTS.with(|v| *v.borrow_mut() = Rc::clone(&counts));
    OBSERVATION.with(|v| *v.borrow_mut() = None);
    EXHAUSTED.with(|v| *v.borrow_mut() = exhausted);
    let mut script = vec![step(1, 0), step(2, 0), refuse(3, fault)];
    if repeated {
        script.push(refuse(3, fault));
    }
    script.push(step(3, 4));
    if finalize_fault {
        script.extend([refuse(4, 1), step(1, 1)]);
    }
    script.extend([finalize(generation_change), step(5, 0), step(5, 0)]);
    let planned_calls = script.len();
    SCRIPT.with(|v| *v.borrow_mut() = script.into());
    let config = SupervisorConfig::default();
    let mut slot = AgentSlot::new(&config);
    slot.runtime = Some(AgentRuntime {
        process: Process {
            counts: Rc::clone(&counts),
        },
        identity: 91,
        spawn_generation: 4,
        release_id: 8,
        generation: 4,
        phase: RuntimePhase::Running,
        healthy: true,
        fenced: false,
    });
    let mut supervisor = Supervisor::<Driver> {
        slots: HashMap::from([(7, slot)]),
        config,
        registry: Registry {
            record: Record {
                lifecycle: LifecycleState {
                    generation: 4,
                    lifecycle: AgentLifecycle::Running,
                },
                layout: Layout,
            },
        },
    };
    let original = Instant::now();
    let retry = original + Duration::from_secs(5);
    assert!(matches!(
        invoke(&mut supervisor, original),
        Err(SupervisorError::Invalid(_))
    ));
    {
        let slot = &supervisor.slots[&7];
        assert!(slot.runtime.is_some(), "runtime ownership lost");
        assert_eq!(
            slot.observed_exit,
            Some(ProcessExit { code: Some(23) }),
            "terminal driver observation lost"
        );
        assert!(
            slot.pending_exit_admission.is_some(),
            "exact native observation request lost"
        );
        assert!(!slot.runtime.as_ref().unwrap().healthy);
        assert_eq!(slot.logs.items.len(), 1);
        assert!(control_admission::ensure_main_exit_unobserved(&7, slot).is_err());
    }
    {
        let c = counts.borrow();
        assert_eq!(c.polls, 1);
        assert_eq!(c.signals, 0);
        assert_eq!(c.drops, 0);
        assert_eq!(c.claims, 0);
        assert_eq!(c.lease_finishes, 0);
    }
    if repeated {
        assert!(matches!(
            invoke(&mut supervisor, original + Duration::from_secs(1)),
            Err(SupervisorError::Invalid(_))
        ));
        assert_eq!(counts.borrow().polls, 1);
        assert!(supervisor.slots[&7].pending_exit_admission.is_some());
    }
    if generation_change {
        supervisor.registry.record.lifecycle.generation = 17;
    }
    if finalize_fault {
        assert!(matches!(
            invoke(&mut supervisor, retry),
            Err(SupervisorError::Invalid(_))
        ));
        let slot = &supervisor.slots[&7];
        assert!(slot.runtime.is_some());
        assert!(slot.observed_exit.is_some());
        assert!(slot.pending_exit_admission.is_none());
        assert!(slot.observed_exit_restart_fault.is_some());
        assert_eq!(counts.borrow().claims, 1);
        assert_eq!(counts.borrow().drops, 0);
    }
    let result = invoke(&mut supervisor, retry);
    if exhausted {
        assert!(matches!(
            result,
            Err(SupervisorError::RestartBudgetExhausted(7))
        ));
    } else {
        assert!(result.is_ok(), "{result:?}");
    }
    {
        let slot = &supervisor.slots[&7];
        assert!(slot.runtime.is_none());
        assert!(slot.observed_exit.is_none());
        assert!(slot.pending_exit_admission.is_none());
        assert!(slot.observed_exit_restart_fault.is_none());
        assert_eq!(slot.logs.items.len(), 1);
        assert!(control_admission::ensure_main_exit_unobserved(&7, slot).is_ok());
        assert_eq!(
            slot.events
                .items
                .iter()
                .filter(|e| matches!(e.kind, SupervisorEventKind::Exited(_)))
                .count(),
            1
        );
        if !exhausted {
            assert!(slot.restart_pending);
            assert_eq!(
                slot.restart_not_before,
                Some(retry + Duration::from_secs(10)),
                "restart deadline used stale observation clock"
            );
        }
    }
    {
        let c = counts.borrow();
        assert_eq!(c.polls, 1);
        assert_eq!(c.signals, 0);
        assert_eq!(c.drops, 1);
        assert_eq!(c.claims, 1);
        assert_eq!(c.lifecycle_writes, usize::from(!generation_change));
        assert_eq!(c.lease_finishes, if finalize_fault { 2 } else { 1 });
        assert_eq!(c.starts, 0);
    }
    assert!(invoke(&mut supervisor, retry + Duration::from_secs(1)).is_ok());
    SCRIPT.with(|v| assert!(v.borrow().is_empty(), "missing native call"));
    assert_eq!(counts.borrow().claims, 1);
    assert_eq!(counts.borrow().drops, 1);
    let c = counts.borrow();
    assert_eq!(c.scripted_abi_calls, planned_calls);
    let slot = &supervisor.slots[&7];
    let terminal_logs = slot.logs.items.len();
    let terminal_events = slot
        .events
        .items
        .iter()
        .filter(|e| matches!(e.kind, SupervisorEventKind::Exited(_)))
        .count();
    println!(
        concat!(
            "{{\"name\":{name:?},\"passed\":true,",
            "\"scripted_abi_calls\":{},\"injected_abi_refusals\":{},\"malformed_replies\":{},",
            "\"polls\":{},\"signals\":{},\"owner_drops\":{},\"restart_claims\":{},",
            "\"lease_finishes\":{},\"lifecycle_writes\":{},\"terminal_logs\":{terminal_logs},",
            "\"terminal_events\":{terminal_events},\"matrix_ticks\":{},",
            "\"release_continuations\":{},\"starts\":{}}}"
        ),
        c.scripted_abi_calls,
        c.injected_abi_refusals,
        c.malformed_replies,
        c.polls,
        c.signals,
        c.drops,
        c.claims,
        c.lease_finishes,
        c.lifecycle_writes,
        c.matrix_ticks,
        c.release_continuations,
        c.starts,
        name = name,
        terminal_logs = terminal_logs,
        terminal_events = terminal_events
    );
}
fn main() {
    run_case(Case::native_refusal("terminal-native-refusal"));
    run_case(Case {
        fault: 2,
        ..Case::native_refusal("terminal-malformed-reply")
    });
    run_case(Case {
        repeated: true,
        ..Case::native_refusal("repeated-native-refusal")
    });
    run_case(Case {
        finalize_fault: true,
        ..Case::native_refusal("terminal-and-finalize-refusal")
    });
    run_case(Case {
        generation_change: true,
        ..Case::native_refusal("generation-changed-while-pending")
    });
    run_case(Case {
        exhausted: false,
        ..Case::native_refusal("restart-deadline-uses-current-tick")
    });
}
