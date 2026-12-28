//! Native slot/poll regressions use actual OS children and controlled health
//! state. The paired-process product test separately proves real UDS adoption.

use std::io;
use std::io::Write;
use std::path::PathBuf;
use std::process::ChildStdin;
use std::process::Command;
use std::process::Stdio;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use pretty_assertions::assert_eq;

use super::super::AgentHealthProbeIdentity;
use super::super::HealthProbe;
use super::super::MatrixHealthProbeIdentity;
use super::super::UnixManagedProcess;
use super::super::UnixProcessHandle;
use super::super::process_ref::ProcessRef;
use super::HealthProbeIdentity;
use super::OwnedChild;
use super::Phase;
use super::Pool;
use crate::ManagedProcess;
use crate::ProcessExit;
use crate::ProcessState;

fn identity(pid: u32) -> HealthProbeIdentity {
    HealthProbeIdentity::Agentd(AgentHealthProbeIdentity {
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent id"),
        spawn_generation: 1,
        process_id: pid,
        workspace: PathBuf::from("/tmp/owned-child-fixture"),
        home_root: PathBuf::from("/tmp/owned-child-home"),
        run_root: PathBuf::from("/tmp/owned-child-run"),
        control_socket: PathBuf::from("/tmp/owned-child-control"),
    })
}

fn managed(child: OwnedChild) -> UnixManagedProcess {
    let (sender, logs) = std::sync::mpsc::sync_channel(/*bound*/ 1);
    drop(sender);
    UnixManagedProcess {
        handle: UnixProcessHandle::OwnedChild(child),
        reaped_exit: None,
        logs,
        health_probe: HealthProbe {
            ready: Arc::new(AtomicBool::new(/*v*/ true)),
            shutdown: Arc::new(AtomicBool::new(/*v*/ false)),
        },
        agent_control: None,
        drain_requested: false,
        next_drain_request_id: 1,
    }
}

struct Fixture {
    pool: Arc<Pool>,
    key: HealthProbeIdentity,
    process: Option<UnixManagedProcess>,
    stdin: Option<ChildStdin>,
    reference: ProcessRef,
}

impl Fixture {
    fn spawn(pool: Arc<Pool>, code: i32) -> Self {
        let mut command = Command::new("/bin/sh");
        command
            .args(["-c", "read marker; exit \"$1\"", "owned-child-fixture"])
            .arg(code.to_string())
            .stdin(Stdio::piped())
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        let mut child = pool
            .reserve(identity(/*pid*/ 0))
            .expect("reserve before spawn")
            .spawn(&mut command)
            .expect("spawn actual Child");
        let key = identity(child.id());
        let reference = ProcessRef::open(child.id())
            .expect("stable ref")
            .expect("live child");
        let stdin = child
            .with_child(|child| Ok(child.stdin.take()))
            .expect("stdin");
        Self {
            pool,
            key,
            process: Some(managed(child)),
            stdin,
            reference,
        }
    }

    fn park(&mut self) {
        drop(self.process.take());
    }

    fn recover(&mut self) {
        let child = self
            .pool
            .prepare(&self.key)
            .expect("prepare")
            .expect("retained")
            .claim()
            .expect("claim");
        self.process = Some(managed(child));
    }

    fn release(&mut self) {
        self.stdin
            .take()
            .expect("release once")
            .write_all(b"exit\n")
            .expect("release child");
    }

    fn wait_exit(&mut self) -> ProcessExit {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
        loop {
            let process = self.process.as_mut().expect("current owner");
            if let ProcessState::Exited(exit) | ProcessState::ExitedPendingLogs(exit) = process
                .poll(/*max_logs*/ 4)
                .expect("poll owned child")
                .state
            {
                return exit;
            }
            assert!(Instant::now() < deadline, "owned child did not exit");
            std::thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
    }

    fn wait_kernel_exit(&self) {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
        while !self.reference.exited().expect("stable exit observation") {
            assert!(Instant::now() < deadline, "child did not exit");
            std::thread::sleep(Duration::from_millis(/*millis*/ 1));
        }
    }

    fn assert_reaped(&self) {
        let mut status = 0;
        // SAFETY: isolated test-owned completed child; observation cannot signal
        // or block. This also cleans a regression's still-waitable zombie.
        let result =
            unsafe { libc::waitpid(self.key.process_id() as i32, &mut status, libc::WNOHANG) };
        assert_eq!(
            (result, io::Error::last_os_error().raw_os_error()),
            (-1, Some(libc::ECHILD))
        );
    }
}

impl Drop for Fixture {
    fn drop(&mut self) {
        self.park();
        // Test-only cleanup keeps the actual exclusive Child owner even after a
        // deliberately poisoned slot. No PID-derived kill authority is created.
        for mutex in &self.pool.slots {
            let mut entry = mutex
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            if let Some(child) = entry.child.as_mut() {
                if !matches!(child.try_wait(), Ok(Some(_))) {
                    let _ = child.kill();
                }
                let deadline = Instant::now() + Duration::from_secs(/*secs*/ 3);
                while matches!(child.try_wait(), Ok(None)) && Instant::now() < deadline {
                    std::thread::sleep(Duration::from_millis(/*millis*/ 1));
                }
            }
        }
    }
}

#[test]
fn owned_child_handoff_preserves_exact_exit_and_reaps_after_repeated_recovery() {
    for code in [0, 37] {
        let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), code);
        for _ in 0..3 {
            let stale = match &fixture.process.as_ref().expect("current owner").handle {
                UnixProcessHandle::OwnedChild(child) => child.ticket.successor(),
                UnixProcessHandle::Child(_) | UnixProcessHandle::Adopted(_) => {
                    panic!("owned fixture")
                }
            };
            fixture.park();
            fixture.recover();
            stale.release(Phase::Owned);
        }
        fixture.release();
        let expected = ProcessExit {
            success: code == 0,
            code: Some(code),
        };
        assert_eq!(fixture.wait_exit(), expected);
        assert_eq!(fixture.wait_exit(), expected);
        let mut later_identity = fixture.key.clone();
        if let HealthProbeIdentity::Agentd(key) = &mut later_identity {
            key.spawn_generation += 1;
        }
        assert!(
            fixture
                .pool
                .prepare(&later_identity)
                .expect("reaped PID is no longer owned")
                .is_none()
        );
        fixture.assert_reaped();
        fixture.park();
        drop(
            fixture
                .pool
                .reserve(identity(/*pid*/ 0))
                .expect("reaped owner releases capacity"),
        );
    }
}

#[test]
fn owned_child_handoff_signal_retains_original_child_wait_ownership() {
    let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 0);
    fixture.park();
    fixture.recover();
    fixture
        .process
        .as_mut()
        .expect("owner")
        .kill()
        .expect("kill actual owned Child");
    assert_eq!(
        fixture.wait_exit(),
        ProcessExit {
            success: false,
            code: None
        }
    );
    fixture.assert_reaped();
}

#[test]
fn owned_child_handoff_control_observes_already_exited_child_before_any_signal() {
    for use_managed_signal in [false, true] {
        let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 37);
        fixture.release();
        fixture.wait_kernel_exit();
        let process = fixture.process.as_mut().expect("owner");
        if use_managed_signal {
            process.kill().expect("observe exact Child before signal");
        } else {
            match &mut process.handle {
                UnixProcessHandle::OwnedChild(child) => {
                    child.kill().expect("owned spawn-error cleanup")
                }
                UnixProcessHandle::Child(_) | UnixProcessHandle::Adopted(_) => {
                    panic!("owned fixture")
                }
            }
        }
        let mut later_identity = fixture.key.clone();
        if let HealthProbeIdentity::Agentd(key) = &mut later_identity {
            key.spawn_generation += 1;
        }
        assert!(
            fixture
                .pool
                .prepare(&later_identity)
                .expect("no stale PID authority")
                .is_none()
        );
        assert_eq!(
            fixture.wait_exit(),
            ProcessExit {
                success: false,
                code: Some(37)
            }
        );
        fixture.assert_reaped();
    }
}

#[test]
fn owned_child_handoff_wrong_identity_pending_failure_and_double_claim_do_not_consume() {
    let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 0);
    assert!(
        fixture.pool.prepare(&fixture.key).is_err(),
        "live owner is exclusive"
    );
    fixture.park();
    let mut wrong = fixture.key.clone();
    if let HealthProbeIdentity::Agentd(key) = &mut wrong {
        key.spawn_generation += 1;
    }
    assert_eq!(
        fixture
            .pool
            .prepare(&wrong)
            .err()
            .expect("wrong identity")
            .kind(),
        io::ErrorKind::PermissionDenied
    );
    let foreign = HealthProbeIdentity::Matrixd(MatrixHealthProbeIdentity {
        agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12").expect("agent"),
        agent_generation: 1,
        binding_revision: 1,
        binding_digest: Sha256Digest::for_bytes(b"binding"),
        release_id: "matrix".to_string(),
        process_incarnation: "incarnation".to_string(),
        plane_epoch: 1,
        process_id: fixture.key.process_id(),
        control_socket: PathBuf::from("/tmp/matrix"),
    });
    assert!(
        fixture.pool.prepare(&foreign).is_err(),
        "Agent Child cannot become a Matrix owner"
    );
    let pending = fixture
        .pool
        .prepare(&fixture.key)
        .expect("prepare")
        .expect("retained");
    assert!(
        fixture.pool.prepare(&fixture.key).is_err(),
        "pending claim is exclusive"
    );
    drop(pending); // e.g. an exact UDS proof or health-thread preparation failed.
    fixture.recover();
    fixture.release();
    assert_eq!(
        fixture.wait_exit(),
        ProcessExit {
            success: true,
            code: Some(0)
        }
    );
    fixture.assert_reaped();
}

#[test]
fn owned_child_handoff_capacity_refuses_spawn_and_reclaims_only_reaped_parked_child() {
    let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 37);
    fixture.park();
    let temp = tempfile::tempdir().expect("marker directory");
    let marker = temp.path().join("must-not-spawn");
    let mut command = Command::new("/usr/bin/touch");
    command.arg(&marker);
    assert_eq!(
        fixture
            .pool
            .reserve(identity(/*pid*/ 0))
            .and_then(|slot| slot.spawn(&mut command))
            .err()
            .expect("capacity")
            .kind(),
        io::ErrorKind::WouldBlock
    );
    assert!(
        !marker.exists(),
        "capacity refusal precedes process side effect"
    );
    fixture.release();
    fixture.wait_kernel_exit();
    let reservation = fixture
        .pool
        .reserve(identity(/*pid*/ 0))
        .expect("reclaim exited child");
    fixture.assert_reaped();
    drop(reservation);
}

#[test]
fn owned_child_handoff_verification_pin_prevents_cleanup_from_losing_status() {
    let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 37);
    fixture.park();
    let pending = fixture
        .pool
        .prepare(&fixture.key)
        .expect("prepare")
        .expect("retained");
    fixture.release();
    fixture.wait_kernel_exit();
    assert!(
        fixture.pool.reserve(identity(/*pid*/ 0)).is_err(),
        "pinned Child cannot be reaped by cleanup"
    );
    fixture.process = Some(managed(pending.claim().expect("claim exact exited Child")));
    assert_eq!(
        fixture.wait_exit(),
        ProcessExit {
            success: false,
            code: Some(37)
        }
    );
    fixture.assert_reaped();
}

#[test]
fn owned_child_handoff_poison_parks_without_losing_child_and_rejects_new_authority() {
    let mut fixture = Fixture::spawn(Pool::new(/*capacity*/ 1), /*code*/ 0);
    let pool = Arc::clone(&fixture.pool);
    let _ = std::panic::catch_unwind(|| {
        let _held = pool.slots[0].lock().expect("unpoisoned");
        panic!("injected ownership-slot poison");
    });
    fixture.park();
    assert!(fixture.pool.prepare(&fixture.key).is_err());
    let entry = fixture.pool.slots[0]
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    assert!(
        entry.phase == Phase::Parked && entry.child.is_some(),
        "Drop retains actual Child"
    );
}

#[test]
fn owned_child_handoff_spawn_failure_overflow_and_pid_only_do_not_create_ownership() {
    let pool = Pool::new(/*capacity*/ 1);
    let temp = tempfile::tempdir().expect("absent executable parent");
    let mut command = Command::new(temp.path().join("absent"));
    assert!(
        pool.reserve(identity(/*pid*/ 0))
            .expect("reserve")
            .spawn(&mut command)
            .is_err()
    );
    drop(
        pool.reserve(identity(/*pid*/ 0))
            .expect("failed spawn releases slot"),
    );
    assert!(
        pool.prepare(&identity(std::process::id()))
            .expect("PID-only lookup")
            .is_none()
    );
    pool.slots[0].lock().expect("slot").epoch = u64::MAX;
    assert!(
        pool.reserve(identity(/*pid*/ 0)).is_err(),
        "epoch must not wrap"
    );
}

#[test]
fn owned_child_handoff_busy_slot_does_not_block_reservation_or_allow_pid_fallback() {
    let pool = Pool::new(/*capacity*/ 2);
    let held = pool.slots[0].lock().expect("hold one unrelated slot");
    let worker_pool = Arc::clone(&pool);
    let (sender, receiver) = std::sync::mpsc::channel();
    let worker = std::thread::spawn(move || {
        let reservation = worker_pool
            .reserve(identity(/*pid*/ 0))
            .expect("other free slot");
        let absent = worker_pool.prepare(&identity(std::process::id()));
        sender
            .send((
                reservation.ticket.index,
                absent.err().map(|error| error.kind()),
            ))
            .expect("result");
    });
    // The timeout only bounds cleanup of a broken blocking implementation.
    // The held guard is not released until after receiving the operation result.
    let observed = receiver.recv_timeout(Duration::from_secs(/*secs*/ 2));
    drop(held);
    worker.join().expect("worker");
    assert_eq!(
        observed.expect("independent slot must progress"),
        (1, Some(io::ErrorKind::WouldBlock))
    );
}
