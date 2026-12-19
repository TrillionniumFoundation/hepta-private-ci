use std::process::Stdio;

use anyhow::Context;
use serde_json::Value;

use super::*;

const TEST_WAIT: Duration = Duration::from_secs(1);

fn child_command(script: &str) -> Command {
    let mut command = Command::new("/bin/sh");
    command
        .arg("-c")
        .arg(script)
        .env_clear()
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::null());
    command
}

fn retained_state(registry: &Registry) -> anyhow::Result<State> {
    let slots = registry
        .slots
        .lock()
        .map_err(|_| anyhow::anyhow!("registry is poisoned"))?;
    let states = slots.iter().flatten().collect::<Vec<_>>();
    assert_eq!(states.len(), 1);
    Ok(Arc::clone(states[0]))
}

fn poll_until_empty(registry: &Registry) -> anyhow::Result<()> {
    let started = Instant::now();
    loop {
        let mut slots = registry
            .slots
            .lock()
            .map_err(|_| anyhow::anyhow!("registry is poisoned"))?;
        Registry::poll(&mut slots, Instant::now());
        if slots.iter().all(Option::is_none) {
            return Ok(());
        }
        drop(slots);
        assert!(started.elapsed() < TEST_WAIT, "same child did not settle");
        thread::sleep(Duration::from_millis(1));
    }
}

// The isolated test registry has no production reaper. This guard reaps its
// harmless shell only after the assertions. A real unexpected wait failure is
// still retained instead of dropping its Child or sending another signal.
struct TestRegistry(Arc<Registry>);

impl TestRegistry {
    fn new() -> Self {
        Self(Arc::new(Registry::new(1)))
    }
}

impl Drop for TestRegistry {
    fn drop(&mut self) {
        let mut slots = match self.0.slots.lock() {
            Ok(slots) => slots,
            Err(poison) => poison.into_inner(),
        };
        for slot in slots.iter_mut() {
            let Some(state) = slot.take() else {
                continue;
            };
            let retained = Arc::clone(&state);
            let mut state = match state.lock() {
                Ok(state) => state,
                Err(poison) => poison.into_inner(),
            };
            let injected_failure =
                state.wait_failure.as_deref() == Some("injected wait observation failure");
            if state.wait_failure.is_some() && !injected_failure {
                let _ = Box::leak(Box::new(retained));
                continue;
            }
            if let Some(mut child) = state.child.take() {
                if state.exit_observed {
                    drop(child);
                } else {
                    let _ = child.kill();
                    if child.wait().is_err() {
                        // No PID reopen or cleanup-completion claim on error.
                        let _ = Box::leak(Box::new(child));
                    }
                }
            }
            if let Some(reader) = state.reader.take() {
                if reader.is_finished() {
                    let _ = reader.join();
                } else {
                    let _ = Box::leak(Box::new(reader));
                }
            }
        }
    }
}

#[test]
fn dropping_a_transport_releases_a_full_frame_queue_before_reader_settlement() {
    let registry = TestRegistry::new();
    // Three real pipe frames; the reader is observed at its second send while
    // the first frame still occupies sync_channel(1). No browser effect runs.
    let mut command = child_command(
        "printf '\\000\\000\\000\\002{}\\000\\000\\000\\002{}\\000\\000\\000\\002{}'; while IFS= read -r line; do :; done",
    );
    let (before_send, probes) = mpsc::channel();
    let transport = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup {
            before_send: Some(before_send),
            fail_spawn: false,
        },
    )
    .expect("transport");
    let state = retained_state(&registry.0).expect("retained state");
    probes.recv_timeout(TEST_WAIT).expect("first send");
    probes.recv_timeout(TEST_WAIT).expect("second send");
    assert!(
        !state
            .lock()
            .expect("state")
            .reader
            .as_ref()
            .expect("reader")
            .is_finished()
    );
    let (finished, returned) = mpsc::channel();
    let dropper = thread::spawn(move || {
        drop(transport);
        finished.send(()).expect("drop observation");
    });
    returned
        .recv_timeout(TEST_WAIT)
        .expect("Drop must not join a blocked sender");
    dropper.join().expect("dropper");
    poll_until_empty(&registry.0).expect("same child settles");
    let state = state.lock().expect("state");
    assert!(state.exit_observed);
    assert!(state.reader.is_none());
    assert!(!state.cleanup_deadline_elapsed);
    assert!(state.wait_failure.is_none());
}

#[test]
fn reader_setup_failure_retains_the_created_child_until_real_exit() {
    let registry = TestRegistry::new();
    let mut command = child_command("while IFS= read -r line; do :; done");
    let error = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup {
            before_send: None,
            fail_spawn: true,
        },
    )
    .expect_err("injected setup failure");
    assert!(error.to_string().contains("reader spawn failure"));
    let state = retained_state(&registry.0).expect("retained state");
    {
        let state = state.lock().expect("state");
        assert!(state.child.is_some());
        assert!(state.reader.is_none());
        assert!(!state.preparing);
        assert!(state.shutdown_started.is_some());
        assert!(!state.exit_observed);
        assert_eq!(state.wait_calls, 0);
    }
    poll_until_empty(&registry.0).expect("same child settles");
    assert!(state.lock().expect("state").exit_observed);
}

#[test]
fn a_failed_wait_retains_the_same_child_without_polling_or_signalling_again() {
    let registry = TestRegistry::new();
    let mut command = child_command("while IFS= read -r line; do :; done");
    let transport = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect("transport");
    let state = retained_state(&registry.0).expect("retained state");
    let pid = state
        .lock()
        .expect("state")
        .child
        .as_ref()
        .expect("child")
        .id();
    state.lock().expect("state").inject_wait_error = true;
    drop(transport);
    let later = Instant::now() + TEST_WAIT + TEST_WAIT;
    {
        let mut slots = registry.0.slots.lock().expect("registry");
        Registry::poll(&mut slots, later);
        Registry::poll(&mut slots, later + TEST_WAIT);
        assert!(slots[0].is_some());
    }
    let state = state.lock().expect("state");
    assert_eq!(state.child.as_ref().expect("same child").id(), pid);
    assert!(!state.exit_observed);
    assert!(state.wait_failure.is_some());
    assert_eq!(state.wait_calls, 1);
    // TestRegistry alone cleans up this injected case. The production reaper
    // never treats the injected error as evidence that the OS reported exit.
}

#[test]
fn cleanup_deadline_keeps_the_same_custodian_until_its_real_exit() {
    let registry = TestRegistry::new();
    let release = tempfile::tempdir().expect("private child release");
    let release_path = release.path().join("release");
    // This harmless child outlives input EOF, like a service retaining an
    // unsettled worker. Only this private file lets it exit by itself.
    let mut command = child_command("while [ ! -f \"$RELEASE_FILE\" ]; do :; done");
    command.env("RELEASE_FILE", &release_path);
    let transport = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect("transport");
    let state = retained_state(&registry.0).expect("retained state");
    drop(transport);
    {
        let mut slots = registry.0.slots.lock().expect("registry");
        Registry::poll(&mut slots, Instant::now() + TEST_WAIT + TEST_WAIT);
        assert!(slots[0].is_some());
        let mut state = state.lock().expect("state");
        assert!(state.cleanup_deadline_elapsed);
        assert!(!state.exit_observed);
        assert!(
            state
                .child
                .as_mut()
                .expect("same child")
                .try_wait()
                .expect("actual wait")
                .is_none()
        );
    }
    std::fs::write(release_path, b"release").expect("release original child");
    poll_until_empty(&registry.0).expect("same child settles");
    let state = state.lock().expect("state");
    assert!(state.exit_observed);
    assert!(state.cleanup_deadline_elapsed);
}

#[test]
fn a_poisoned_owner_stays_reserved_without_signalling_or_releasing_its_child() {
    let registry = TestRegistry::new();
    let mut command = child_command("while IFS= read -r line; do :; done");
    let transport = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect("transport");
    let state = retained_state(&registry.0).expect("retained state");
    let poison = Arc::clone(&state);
    assert!(
        thread::spawn(move || {
            let _state = poison.lock().expect("state");
            panic!("injected owner poison while its Child is retained");
        })
        .join()
        .is_err()
    );
    drop(transport);
    let mut slots = registry.0.slots.lock().expect("registry");
    Registry::poll(&mut slots, Instant::now() + TEST_WAIT + TEST_WAIT);
    assert!(slots[0].is_some());
    match state.lock() {
        Ok(_) => panic!("fixture must remain poisoned"),
        Err(poison) => {
            let state = poison.into_inner();
            assert!(state.child.is_some());
            assert!(!state.exit_observed);
            assert_eq!(state.wait_calls, 0);
            assert!(!state.cleanup_deadline_elapsed);
        }
    };
}

#[test]
fn full_or_poisoned_registry_refuses_creation_without_releasing_its_child() {
    let registry = TestRegistry::new();
    let mut command = child_command("while IFS= read -r line; do :; done");
    let transport = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect("transport");
    let state = retained_state(&registry.0).expect("retained state");
    let pid = state
        .lock()
        .expect("state")
        .child
        .as_ref()
        .expect("child")
        .id();
    let missing = tempfile::tempdir().expect("private missing executable fixture");
    let mut never_spawn = Command::new(missing.path().join("missing-browser-test-command"));
    let error = spawn_in_registry(
        &mut never_spawn,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect_err("full registry must reject before command.spawn");
    assert!(error.to_string().contains("capacity exhausted"));
    let poison = Arc::clone(&registry.0);
    assert!(
        thread::spawn(move || {
            let _slots = poison.slots.lock().expect("registry");
            panic!("injected registry poison while its Child is retained");
        })
        .join()
        .is_err()
    );
    let error = spawn_in_registry(
        &mut never_spawn,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect_err("poisoned registry must reject before command.spawn");
    assert!(error.to_string().contains("registry is poisoned"));
    drop(transport);
    assert_eq!(
        state
            .lock()
            .expect("state")
            .child
            .as_ref()
            .expect("child")
            .id(),
        pid
    );
    assert!(!state.lock().expect("state").exit_observed);
    match registry.0.slots.lock() {
        Ok(_) => panic!("fixture must remain poisoned"),
        Err(poison) => assert!(poison.into_inner()[0].is_some()),
    };
}

#[test]
fn failure_before_child_creation_returns_the_reserved_slot() {
    let registry = TestRegistry::new();
    let missing = tempfile::tempdir().expect("private missing executable fixture");
    let mut command = Command::new(missing.path().join("missing-browser-test-command"));
    let error = spawn_in_registry(
        &mut command,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .expect_err("command creation must fail");
    assert!(
        error
            .to_string()
            .contains("failed to spawn Browser service")
    );
    let state = retained_state(&registry.0).expect("retained state");
    assert!(state.lock().expect("state").child.is_none());
    poll_until_empty(&registry.0).expect("same child settles");
    assert!(!state.lock().expect("state").exit_observed);
}

enum OwnedBodyFixture {
    Value,
    Error,
    Panic,
}

fn observe_exit_boundary(
    fixture: OwnedBodyFixture,
) -> anyhow::Result<(thread::Result<Result<Value, BrowserServoError>>, State)> {
    let registry = TestRegistry::new();
    let release = tempfile::tempdir().context("private child release")?;
    let release_path = release.path().join("release");
    let child_release_path = release_path.clone();
    let owner_registry = Arc::clone(&registry.0);
    let (reported, observation) = mpsc::channel();
    let (returned, exit_observation) = mpsc::channel();
    let caller = thread::spawn(move || -> anyhow::Result<()> {
        let mut command = child_command("while [ ! -f \"$RELEASE_FILE\" ]; do :; done");
        command.env("RELEASE_FILE", child_release_path);
        let transport = spawn_in_registry(
            &mut command,
            TEST_WAIT,
            Arc::clone(&owner_registry),
            ReaderSetup::default(),
        )
        .context("real retained child")?;
        let state = Arc::clone(&transport.owner.state);
        let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(move || {
            let _transport = transport;
            match fixture {
                OwnedBodyFixture::Value => Ok(serde_json::json!({"fixture": "owned"})),
                OwnedBodyFixture::Error => Err(BrowserServoError::Protocol(
                    "controlled original call error".into(),
                )),
                OwnedBodyFixture::Panic => panic!("controlled original call panic"),
            }
        }));
        // Like the actual CLI, publish the original result before waiting for
        // resource custody. Neither a callback result nor this observation is
        // treated as a process-exit witness by the production registry.
        reported
            .send((result, state))
            .map_err(|_| anyhow::anyhow!("original call observation channel is closed"))?;
        owner_registry.finish_process_shutdown();
        returned
            .send(())
            .context("process-exit boundary observation")?;
        Ok(())
    });
    let (result, state) = observation
        .recv_timeout(TEST_WAIT)
        .context("business result must not wait for child cleanup")?;
    assert!(matches!(
        exit_observation.try_recv(),
        Err(mpsc::TryRecvError::Empty)
    ));
    {
        let retained = retained_state(&registry.0)?;
        assert!(Arc::ptr_eq(&retained, &state));
        let mut state = state
            .lock()
            .map_err(|_| anyhow::anyhow!("same child owner is poisoned"))?;
        assert!(!state.exit_observed);
        assert!(state.shutdown_started.is_some());
        assert!(
            state
                .child
                .as_mut()
                .context("same child")?
                .try_wait()
                .context("actual wait")?
                .is_none()
        );
    }
    let fence_wait = Instant::now();
    while !registry.0.admission_closed.load(Ordering::Acquire) {
        assert!(
            fence_wait.elapsed() < TEST_WAIT,
            "exit fence was not entered"
        );
        thread::yield_now();
    }
    let mut cannot_spawn = Command::new(release.path().join("missing-browser-test-command"));
    let error = spawn_in_registry(
        &mut cannot_spawn,
        TEST_WAIT,
        Arc::clone(&registry.0),
        ReaderSetup::default(),
    )
    .err()
    .context("exit fence must reject before trying to create another child")?;
    assert!(error.to_string().contains("closed for process shutdown"));
    assert!(Arc::ptr_eq(&retained_state(&registry.0)?, &state));
    std::fs::write(release_path, b"release").context("natural original child exit")?;
    poll_until_empty(&registry.0)?;
    exit_observation
        .recv_timeout(TEST_WAIT)
        .context("real exit must release the process boundary")?;
    caller
        .join()
        .map_err(|_| anyhow::anyhow!("process boundary caller panicked"))??;
    let settled = state
        .lock()
        .map_err(|_| anyhow::anyhow!("settled state is poisoned"))?;
    assert!(settled.exit_observed);
    assert!(settled.reader.is_none());
    assert!(settled.wait_failure.is_none());
    drop(settled);
    Ok((result, state))
}

#[test]
fn one_shot_value_is_observed_before_the_original_child_settles() {
    let (result, _state) =
        observe_exit_boundary(OwnedBodyFixture::Value).expect("exit boundary observation");
    assert_eq!(
        result.expect("no unwind").expect("original value"),
        serde_json::json!({"fixture": "owned"})
    );
}

#[test]
fn one_shot_call_error_is_preserved_before_independent_exit_wait() {
    let (result, _state) =
        observe_exit_boundary(OwnedBodyFixture::Error).expect("exit boundary observation");
    let error = result.expect("no unwind").expect_err("original error");
    assert!(error.to_string().contains("controlled original call error"));
}

#[test]
fn one_shot_call_unwind_preserves_custody_until_actual_settlement() {
    let (result, _state) =
        observe_exit_boundary(OwnedBodyFixture::Panic).expect("exit boundary observation");
    assert!(result.is_err());
}

#[test]
fn empty_exit_boundary_does_not_wait_for_a_child_that_was_never_created() {
    let registry = TestRegistry::new();
    registry.0.finish_process_shutdown();
    assert!(registry.0.admission_closed.load(Ordering::Acquire));
    assert!(
        registry
            .0
            .slots
            .lock()
            .expect("registry")
            .iter()
            .all(Option::is_none)
    );
    let error = registry
        .0
        .reserve(TEST_WAIT)
        .expect_err("exit fence remains closed");
    assert!(error.to_string().contains("closed for process shutdown"));
}

#[test]
fn all_64_service_reservations_are_preserved_when_new_admission_is_refused() {
    assert_eq!(MAX_RETAINED_SERVICES, 64);
    let registry = Arc::new(Registry::new(MAX_RETAINED_SERVICES));
    let owners = (0..MAX_RETAINED_SERVICES)
        .map(|_| {
            registry
                .reserve(TEST_WAIT)
                .expect("one bounded reservation")
        })
        .collect::<Vec<_>>();
    let states = owners
        .iter()
        .map(|owner| Arc::clone(&owner.state))
        .collect::<Vec<_>>();
    let error = registry
        .reserve(TEST_WAIT)
        .expect_err("no silent eviction at the exact limit");
    assert!(error.to_string().contains("capacity exhausted"));
    {
        let slots = registry.slots.lock().expect("registry");
        assert_eq!(slots.iter().flatten().count(), 64);
        for (slot, state) in slots.iter().zip(&states) {
            assert!(Arc::ptr_eq(
                slot.as_ref().expect("original reservation"),
                state
            ));
            assert!(state.lock().expect("state").child.is_none());
        }
    }
    drop(owners);
    poll_until_empty(&registry).expect("same child settles");
    assert!(
        states
            .iter()
            .all(|state| !state.lock().expect("state").exit_observed)
    );
}

#[test]
fn missing_pipe_setup_keeps_the_created_child_and_closes_remaining_pipe_ends() {
    for missing_stdin in [true, false] {
        let registry = TestRegistry::new();
        let mut command = child_command("while IFS= read -r line; do :; done");
        if missing_stdin {
            command.stdin(Stdio::null());
        } else {
            command.stdout(Stdio::null());
        }
        let error = spawn_in_registry(
            &mut command,
            TEST_WAIT,
            Arc::clone(&registry.0),
            ReaderSetup::default(),
        )
        .expect_err("real process was created without one requested pipe");
        assert!(error.to_string().contains(if missing_stdin {
            "child stdin was not piped"
        } else {
            "child stdout was not piped"
        }));
        let state = retained_state(&registry.0).expect("retained state");
        {
            let state = state.lock().expect("same child");
            let child = state.child.as_ref().expect("actual child remains owned");
            assert!(child.stdin.is_none());
            assert!(child.stdout.is_none());
            assert!(state.reader.is_none());
            assert!(!state.preparing);
            assert!(!state.exit_observed);
        }
        poll_until_empty(&registry.0).expect("same child settles");
        assert!(state.lock().expect("same child").exit_observed);
    }
}

#[path = "browser_servo_pipe_write_tests.rs"]
mod pipe_writes;
