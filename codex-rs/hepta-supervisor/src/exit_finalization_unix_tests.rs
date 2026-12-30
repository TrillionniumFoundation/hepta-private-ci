//! Unix counterpart of the original four observed-exit cleanup cuts.
//!
//! The process is scripted; lease, lifecycle and exit-witness files are real.
//! These are constructed cleanup cuts, not OS-exit or power-loss qualification.

use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use pretty_assertions::assert_eq;

use crate::AdoptSpec;
use crate::Adoption;
use crate::ManagedProcess;
use crate::ProcessDriver;
use crate::ProcessDriverError;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::SpawnSpec;
use crate::SpawnedProcess;
use crate::Supervisor;
use crate::SupervisorConfig;
use crate::SupervisorError;
use crate::SupervisorEventKind;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::read_lease;
use crate::lease::remove_lease;
use crate::lease::write_lease;
use crate::runtime::AgentRuntime;
use crate::runtime::AgentSlot;
use crate::runtime::RuntimePhase;

#[derive(Default)]
struct Calls {
    polls: usize,
    signals: usize,
    drops: usize,
    poll_fails: bool,
}

struct Process(Arc<Mutex<Calls>>);

impl ManagedProcess for Process {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut calls = self
            .0
            .lock()
            .map_err(|_| ProcessDriverError::new("calls mutex poisoned"))?;
        calls.polls += 1;
        if calls.poll_fails {
            return Err(ProcessDriverError::new(
                "terminal process must not be polled again",
            ));
        }
        Ok(ProcessObservation {
            state: ProcessState::Exited(ProcessExit {
                success: false,
                code: Some(17),
            }),
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        self.kill()
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        self.kill()
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        self.0
            .lock()
            .map_err(|_| ProcessDriverError::new("calls mutex poisoned"))?
            .signals += 1;
        Err(ProcessDriverError::new(
            "terminal process must not be signalled again",
        ))
    }
}

impl Drop for Process {
    fn drop(&mut self) {
        self.0
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .drops += 1;
    }
}

struct Driver;

impl ProcessDriver for Driver {
    type Process = Process;

    fn spawn(&mut self, _spec: &SpawnSpec) -> Result<SpawnedProcess<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected replacement spawn"))
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected adoption"))
    }
}

#[test]
fn exact_exit_survives_cleanup_failure_without_repolling_or_resignalling_on_unix() -> Result<()> {
    // These are constructed cleanup cuts over real durable files, not power loss.
    for cut in [
        CleanupCut::BeforeUnlink,
        CleanupCut::AfterUnlink,
        CleanupCut::GenerationChanged,
        CleanupCut::RestartBudgetExhausted,
    ] {
        let temp = tempfile::tempdir()?;
        let root = HeptaFleetRoot::parse(temp.path().join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let workspace = temp.path().join("workspace");
        std::fs::create_dir(&workspace)?;
        let agent = AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?;
        registry.register(AgentManifest::new(
            agent.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        let now = Instant::now();
        let mut config = SupervisorConfig::local_default();
        if matches!(cut, CleanupCut::RestartBudgetExhausted) {
            config.restart_max_attempts = 1;
        }
        let (mut supervisor, report) =
            Supervisor::recover(registry.clone(), Driver, config.clone(), now)?;
        assert!(report.faults.is_empty());
        let stopped = registry.load()?.agents[&agent].lifecycle.generation;
        let starting =
            registry.compare_and_transition(&agent, stopped, AgentLifecycle::Starting)?;
        let running = registry.compare_and_transition(
            &agent,
            starting.generation,
            AgentLifecycle::Running,
        )?;
        let active = if matches!(cut, CleanupCut::RestartBudgetExhausted) {
            running
        } else {
            registry.compare_and_transition(&agent, running.generation, AgentLifecycle::Draining)?
        };
        let lease = ProcessLease {
            schema_version: PROCESS_LEASE_SCHEMA_VERSION,
            agent_id: agent.clone(),
            spawn_generation: starting.generation,
            release_id: ReleaseId::parse("unversioned")?,
            identity: ProcessIdentity::new(/*system_id*/ 42, "exit-finalization-test")?,
        };
        let records = registry.load()?;
        let run_root = records.agents[&agent].layout.run_root();
        write_lease(run_root, &lease)?;
        if matches!(cut, CleanupCut::RestartBudgetExhausted) {
            crate::restart_budget::claim_restart(
                run_root,
                config.restart_max_attempts,
                config.restart_window,
                config.restart_backoff_base,
            )?;
            crate::restart_budget::complete_restart(run_root)?;
        }
        let calls = Arc::new(Mutex::new(Calls::default()));
        let mut slot = AgentSlot::new(&config);
        slot.runtime = Some(AgentRuntime {
            process: Process(Arc::clone(&calls)),
            identity: lease.identity.clone(),
            spawn_generation: lease.spawn_generation,
            release_id: lease.release_id.clone(),
            generation: active.generation,
            phase: if matches!(cut, CleanupCut::RestartBudgetExhausted) {
                RuntimePhase::Running
            } else {
                RuntimePhase::Draining {
                    deadline: now + Duration::from_secs(2),
                }
            },
            healthy: true,
            fenced: false,
            pending_exit: None,
            pending_launch_ack: false,
        });

        // First prove the exact exit, but force strict cleanup to reject an
        // unexplained absent lease. This must not be classified as success.
        remove_lease(run_root, &lease)?;
        assert!(matches!(
            tick_slot(&mut supervisor, &agent, &mut slot, now),
            Err(SupervisorError::CorruptLease(_))
        ));
        assert!(slot.runtime.is_some());
        assert!(
            slot.runtime
                .as_ref()
                .is_some_and(|runtime| runtime.pending_exit.is_some())
        );
        assert!(!slot.runtime.as_ref().expect("retained owner").healthy);
        assert_eq!(registry.load()?.agents[&agent].lifecycle, active);

        // New ordinary controls cannot mutate the terminal owner's lifecycle,
        // restart journal or process. Pending-exit admission precedes effects.
        let budget = crate::restart_journal::read_main_restart_budget(run_root)?;
        assert!(supervisor.drain_slot(&agent, &mut slot, now).is_err());
        assert!(supervisor.stop_slot(&agent, &mut slot, now).is_err());
        assert!(supervisor.restart_slot(&agent, &mut slot, now).is_err());
        assert!(supervisor.kill_slot(&agent, &mut slot).is_err());
        assert_eq!(registry.load()?.agents[&agent].lifecycle, active);
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(run_root)?,
            budget
        );
        assert_eq!(calls.lock().expect("calls").signals, 0);
        write_lease(run_root, &lease)?;
        match cut {
            CleanupCut::BeforeUnlink | CleanupCut::RestartBudgetExhausted => {}
            CleanupCut::AfterUnlink => {
                // Acknowledge this exact captured exit through the real Unix
                // protocol, then cut after lease unlink and before lifecycle CAS.
                let runtime = slot.runtime.as_ref().expect("retained runtime");
                let pending = runtime.pending_exit.as_ref().expect("retained exit");
                assert_eq!(pending.expected, active);
                let observation = crate::process_exit_witness::ExitWitness::observed(
                    lease.clone(),
                    runtime.generation,
                    pending.expected.clone(),
                    Some(AgentLifecycle::Stopped),
                    pending.already_fenced,
                    pending.exit,
                )?;
                let acknowledged = crate::process_exit_witness::observe(run_root, &observation)?;
                crate::process_exit_witness::remove_observed_lease(&acknowledged)?;
                assert!(read_lease(run_root)?.is_none());
            }
            CleanupCut::GenerationChanged => {
                // Only the exact expected successor is accepted; an arbitrary
                // later generation remains rejected by the production witness.
                registry.compare_and_transition(
                    &agent,
                    active.generation,
                    AgentLifecycle::Stopped,
                )?;
            }
        }
        calls.lock().expect("calls").poll_fails = true;
        let result = tick_slot(&mut supervisor, &agent, &mut slot, now);
        if matches!(cut, CleanupCut::RestartBudgetExhausted) {
            assert!(matches!(
                result,
                Err(SupervisorError::RestartBudgetExhausted(ref failed)) if failed == &agent
            ));
        } else {
            result?;
        }
        assert!(slot.runtime.is_none());
        // PendingExit and its restart fault belonged to the retired runtime.
        // The physical completed witness retains the same terminal identity.
        let witness = crate::process_exit_witness::read(run_root)?.expect("completed exit witness");
        assert!(witness.completed());
        assert_eq!(witness.lease, lease);
        assert_eq!(
            (witness.exit().success, witness.exit().code),
            (false, Some(17))
        );
        assert!(!slot.restart_pending);
        assert!(read_lease(run_root)?.is_none());
        assert_eq!(
            registry.load()?.agents[&agent].lifecycle.lifecycle,
            if matches!(cut, CleanupCut::RestartBudgetExhausted) {
                AgentLifecycle::Failed
            } else {
                AgentLifecycle::Stopped
            }
        );
        assert_eq!(
            slot.events
                .items
                .iter()
                .filter(|event| { matches!(event.kind, SupervisorEventKind::Exited(_)) })
                .count(),
            1
        );
        assert!(!slot.events.items.iter().any(|event| {
            matches!(
                event.kind,
                SupervisorEventKind::DrainRequested
                    | SupervisorEventKind::StopRequested
                    | SupervisorEventKind::KillRequested
            )
        }));
        // A delivered restart-budget fault is not silently lost at cleanup,
        // and it is not reported repeatedly after the owner retires.
        tick_slot(&mut supervisor, &agent, &mut slot, now)?;
        let calls = calls.lock().expect("calls");
        assert_eq!((calls.polls, calls.signals, calls.drops), (1, 0, 1));
    }
    Ok(())
}

fn tick_slot(
    supervisor: &mut Supervisor<Driver>,
    agent: &AgentId,
    slot: &mut AgentSlot<Process>,
    now: Instant,
) -> Result<(), SupervisorError> {
    let launch_fleet = crate::process_launch_settlement::TickLaunchFleet::new();
    supervisor.tick_slot(agent, slot, now, &launch_fleet)
}

#[derive(Clone, Copy)]
enum CleanupCut {
    BeforeUnlink,
    AfterUnlink,
    GenerationChanged,
    RestartBudgetExhausted,
}
