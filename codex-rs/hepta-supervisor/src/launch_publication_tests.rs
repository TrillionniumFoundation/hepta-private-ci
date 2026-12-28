//! Real lease-publication cuts with a retained fake process owner; not crash tests.

use std::io::ErrorKind;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Instant;

use anyhow::Result;
use pretty_assertions::assert_eq;

use super::TestFleet;
use super::command;
use super::config;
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
use crate::SupervisorError;
use crate::lease::PROCESS_LEASE_SCHEMA_VERSION;
use crate::lease::ProcessLease;
use crate::lease::ProcessLeaseRemoval;
use crate::lease::read_lease;
use crate::lease::remove_lease;
use crate::lease::write_lease;
use crate::runtime::AgentSlot;

#[derive(Debug, Default, Eq, PartialEq)]
struct Calls {
    spawns: usize,
    polls: usize,
    kills: usize,
    drops: usize,
    exited: bool,
}

struct PublicationProcess(Arc<Mutex<Calls>>);

impl ManagedProcess for PublicationProcess {
    fn poll(&mut self, _max_logs: usize) -> Result<ProcessObservation, ProcessDriverError> {
        let mut calls = self.0.lock().expect("process calls");
        calls.polls += 1;
        Ok(ProcessObservation {
            state: if calls.exited {
                ProcessState::Exited(ProcessExit {
                    success: false,
                    code: Some(17),
                })
            } else {
                ProcessState::Running {
                    healthy: false,
                    drained: false,
                }
            },
            logs: Vec::new(),
        })
    }

    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected drain"))
    }

    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected stop"))
    }

    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        let mut calls = self.0.lock().expect("process calls");
        calls.kills += 1;
        if calls.kills == 1 {
            return Err(ProcessDriverError::new("first termination failed"));
        }
        Ok(())
    }
}

impl Drop for PublicationProcess {
    fn drop(&mut self) {
        self.0.lock().expect("process calls").drops += 1;
    }
}

struct PublicationDriver(Arc<Mutex<Calls>>);

impl ProcessDriver for PublicationDriver {
    type Process = PublicationProcess;

    fn spawn(
        &mut self,
        _spec: &SpawnSpec,
    ) -> Result<SpawnedProcess<Self::Process>, ProcessDriverError> {
        self.0.lock().expect("process calls").spawns += 1;
        Ok(SpawnedProcess {
            identity: ProcessIdentity::new(/*system_id*/ 42, "publication-owner")
                .expect("fixed valid process identity"),
            process: PublicationProcess(Arc::clone(&self.0)),
        })
    }

    fn adopt(&mut self, _spec: &AdoptSpec) -> Result<Adoption<Self::Process>, ProcessDriverError> {
        Err(ProcessDriverError::new("unexpected adoption"))
    }
}

#[test]
fn failed_publication_retains_exact_owner_through_signal_and_cleanup_retries() -> Result<()> {
    let cuts = [
        "process_lease.file_write",
        "process_lease.file_sync",
        "process_lease.hard_link",
        #[cfg(unix)]
        "process_lease.directory_sync",
    ];
    for cut in cuts {
        let fleet = TestFleet::new()?;
        let calls = Arc::new(Mutex::new(Calls::default()));
        let now = Instant::now();
        let config = config();
        let (mut supervisor, recovered) = Supervisor::recover(
            fleet.registry.clone(),
            PublicationDriver(Arc::clone(&calls)),
            config.clone(),
            now,
        )?;
        assert!(recovered.faults.is_empty());
        let mut slot = AgentSlot::new(&config);
        let command = command()?;
        let start =
            crate::durability::with_qualification_fault(cut, ErrorKind::StorageFull, || {
                supervisor.start_slot(&fleet.first, &mut slot, command.clone(), now)
            });
        assert!(start.is_err(), "publication cut {cut}");
        assert!(slot.runtime.is_some());
        assert!(!slot.runtime.as_ref().expect("retained owner").healthy);
        assert!(slot.runtime.as_ref().expect("retained owner").fenced);
        assert_eq!(
            *calls.lock().expect("process calls"),
            Calls {
                spawns: 1,
                kills: 1,
                ..Calls::default()
            }
        );
        assert!(matches!(
            supervisor.start_slot(&fleet.first, &mut slot, command, now),
            Err(SupervisorError::AlreadyActive(ref active)) if active == &fleet.first
        ));
        let records = fleet.registry.load()?;
        let run_root = records.agents[&fleet.first].layout.run_root();
        let budget = crate::restart_journal::read_main_restart_budget(run_root)?;
        supervisor.tick_slot(
            &fleet.first,
            &mut slot,
            now,
            #[cfg(unix)]
            &crate::process_launch_settlement::TickLaunchFleet::new(),
        )?;
        assert!(slot.runtime.is_some());
        assert_eq!(calls.lock().expect("process calls").kills, 2);
        assert_eq!(calls.lock().expect("process calls").drops, 0);
        calls.lock().expect("process calls").exited = true;

        #[cfg(unix)]
        {
            let cleanup = crate::durability::with_qualification_fault(
                "process_lease.directory_sync",
                ErrorKind::StorageFull,
                || {
                    supervisor.tick_slot(
                        &fleet.first,
                        &mut slot,
                        now,
                        #[cfg(unix)]
                        &crate::process_launch_settlement::TickLaunchFleet::new(),
                    )
                },
            );
            assert!(cleanup.is_err());
            assert!(slot.runtime.is_some());
            assert!(
                slot.runtime
                    .as_ref()
                    .expect("retained exit owner")
                    .pending_exit
                    .is_some()
            );
            assert!(read_lease(run_root)?.is_none());
        }
        supervisor.tick_slot(
            &fleet.first,
            &mut slot,
            now,
            #[cfg(unix)]
            &crate::process_launch_settlement::TickLaunchFleet::new(),
        )?;
        assert!(slot.runtime.is_none());
        #[cfg(not(unix))]
        assert!(slot.observed_exit.is_none());
        #[cfg(unix)]
        assert!(
            slot.runtime
                .as_ref()
                .is_none_or(|owner| owner.pending_exit.is_none())
        );
        assert!(slot.exit_lease_removal.is_none());
        assert!(read_lease(run_root)?.is_none());
        assert_eq!(
            fleet.registry.load()?.agents[&fleet.first]
                .lifecycle
                .lifecycle,
            codex_hepta_fleet::AgentLifecycle::Failed
        );
        assert_eq!(
            crate::restart_journal::read_main_restart_budget(run_root)?,
            budget
        );
        supervisor.tick_slot(
            &fleet.first,
            &mut slot,
            now,
            #[cfg(unix)]
            &crate::process_launch_settlement::TickLaunchFleet::new(),
        )?;
        assert_eq!(
            *calls.lock().expect("process calls"),
            Calls {
                spawns: 1,
                polls: 2,
                kills: 2,
                drops: 1,
                exited: true,
            }
        );
    }
    Ok(())
}

#[test]
fn failed_publication_removal_rejects_foreign_and_reappearing_leases() -> Result<()> {
    let fleet = TestFleet::new()?;
    let records = fleet.registry.load()?;
    let run_root = records.agents[&fleet.first].layout.run_root();
    let lease = ProcessLease {
        schema_version: PROCESS_LEASE_SCHEMA_VERSION,
        agent_id: fleet.first.clone(),
        spawn_generation: 1,
        release_id: codex_hepta_fleet::ReleaseId::parse("unversioned")?,
        identity: ProcessIdentity::new(/*system_id*/ 42, "publication-owner")?,
    };
    let foreign = ProcessLease {
        identity: ProcessIdentity::new(/*system_id*/ 43, "foreign-owner")?,
        ..lease.clone()
    };
    let mut removal = ProcessLeaseRemoval::for_failed_publication(run_root, &lease);
    assert!(removal.is_unpublished_launch());
    write_lease(run_root, &foreign)?;
    assert!(removal.finish(run_root, &lease).is_err());
    assert_eq!(read_lease(run_root)?, Some(foreign.clone()));
    remove_lease(run_root, &foreign)?;
    removal.finish(run_root, &lease)?;
    write_lease(run_root, &lease)?;
    assert!(removal.finish(run_root, &lease).is_err());
    assert_eq!(read_lease(run_root)?, Some(lease));
    Ok(())
}
