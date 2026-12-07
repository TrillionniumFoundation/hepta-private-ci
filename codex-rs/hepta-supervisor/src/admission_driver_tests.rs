use super::*;
use crate::ManagedProcess;
use crate::ProcessExit;
use crate::ProcessIdentity;
use crate::ProcessObservation;
use crate::ProcessState;
use crate::fleet_process_test_fixtures as fixtures;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

struct Admission {
    allow: bool,
    held: Arc<AtomicBool>,
    calls: AtomicU64,
}
impl Admission {
    fn dispatch<T>(
        &self,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.calls.fetch_add(1, Ordering::SeqCst);
        if !self.allow {
            return Err(ProcessDriverError::new("denied before physical effect"));
        }
        self.held.store(true, Ordering::SeqCst);
        struct Reset<'a>(&'a AtomicBool);
        impl Drop for Reset<'_> {
            fn drop(&mut self) {
                self.0.store(false, Ordering::SeqCst);
            }
        }
        let _reset = Reset(&self.held);
        effect()
    }
}
impl ProcessAdmission for Admission {
    fn dispatch_spawn<T>(
        &self,
        _: &SpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(effect)
    }
    fn dispatch_adopt<T>(
        &self,
        _: &AdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(effect)
    }
    fn dispatch_matrix_spawn<T>(
        &self,
        _: &MatrixSpawnSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(effect)
    }
    fn dispatch_matrix_adopt<T>(
        &self,
        _: &MatrixAdoptSpec,
        effect: impl FnOnce() -> Result<T, ProcessDriverError>,
    ) -> Result<T, ProcessDriverError> {
        self.dispatch(effect)
    }
}

struct TestProcess;
impl ManagedProcess for TestProcess {
    fn poll(&mut self, _: usize) -> Result<ProcessObservation, ProcessDriverError> {
        Ok(ProcessObservation {
            state: ProcessState::ExitedPendingLogs(ProcessExit {
                success: true,
                code: Some(0),
            }),
            logs: Vec::new(),
        })
    }
    fn request_drain(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }
    fn request_stop(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }
    fn kill(&mut self) -> Result<(), ProcessDriverError> {
        Ok(())
    }
}
struct CountingDriver {
    held: Arc<AtomicBool>,
    effects: Vec<&'static str>,
    fail: bool,
}
impl CountingDriver {
    fn enter(&mut self, kind: &'static str) -> Result<(), ProcessDriverError> {
        assert!(
            self.held.load(Ordering::SeqCst),
            "actual inner driver must run inside the held admission callback"
        );
        self.effects.push(kind);
        if self.fail {
            return Err(ProcessDriverError::new("exact inner-driver failure"));
        }
        Ok(())
    }
    fn process(&self) -> SpawnedProcess<TestProcess> {
        SpawnedProcess {
            identity: ProcessIdentity::new(123, "driver-owned-process").expect("identity"),
            process: TestProcess,
        }
    }
}
impl ProcessDriver for CountingDriver {
    type Process = TestProcess;
    fn spawn(&mut self, _: &SpawnSpec) -> Result<SpawnedProcess<TestProcess>, ProcessDriverError> {
        self.enter("agent-spawn")?;
        Ok(self.process())
    }
    fn adopt(&mut self, _: &AdoptSpec) -> Result<Adoption<TestProcess>, ProcessDriverError> {
        self.enter("agent-adopt")?;
        Ok(Adoption::Adopted(TestProcess))
    }
    fn spawn_matrixd(
        &mut self,
        _: &MatrixSpawnSpec,
    ) -> Result<SpawnedProcess<TestProcess>, ProcessDriverError> {
        self.enter("matrix-spawn")?;
        Ok(self.process())
    }
    fn adopt_matrixd(
        &mut self,
        _: &MatrixAdoptSpec,
    ) -> Result<Adoption<TestProcess>, ProcessDriverError> {
        self.enter("matrix-adopt")?;
        Ok(Adoption::Adopted(TestProcess))
    }
}
fn driver(
    allow: bool,
    fail: bool,
) -> (
    AdmissionProcessDriver<CountingDriver, Admission>,
    Arc<Admission>,
) {
    let held = Arc::new(AtomicBool::new(false));
    let admission = Arc::new(Admission {
        allow,
        held: Arc::clone(&held),
        calls: AtomicU64::new(0),
    });
    (
        AdmissionProcessDriver::new(
            CountingDriver {
                held,
                effects: Vec::new(),
                fail,
            },
            Arc::clone(&admission),
        ),
        admission,
    )
}

#[test]
fn rejection_prevents_all_four_agent_and_matrix_effects() {
    let (mut driver, admission) = driver(false, false);
    assert!(driver.spawn(&fixtures::spawn()).is_err());
    assert!(driver.adopt(&fixtures::adopt()).is_err());
    assert!(driver.spawn_matrixd(&fixtures::matrix_spawn()).is_err());
    assert!(driver.adopt_matrixd(&fixtures::matrix_adopt()).is_err());
    assert!(driver.inner().effects.is_empty());
    assert_eq!(admission.calls.load(Ordering::SeqCst), 4);
}

#[test]
fn all_physical_calls_retain_the_fence_and_transfer_the_original_handle() {
    let (mut driver, admission) = driver(true, false);
    let mut process = driver.spawn(&fixtures::spawn()).expect("spawned handle");
    assert_eq!(process.identity.system_id(), 123);
    assert!(matches!(
        process
            .process
            .poll(1)
            .expect("original process lifecycle")
            .state,
        ProcessState::ExitedPendingLogs(_)
    ));
    assert!(matches!(
        driver.adopt(&fixtures::adopt()),
        Ok(Adoption::Adopted(_))
    ));
    assert!(driver.spawn_matrixd(&fixtures::matrix_spawn()).is_ok());
    assert!(matches!(
        driver.adopt_matrixd(&fixtures::matrix_adopt()),
        Ok(Adoption::Adopted(_))
    ));
    assert_eq!(
        driver.inner().effects,
        ["agent-spawn", "agent-adopt", "matrix-spawn", "matrix-adopt"]
    );
    assert_eq!(admission.calls.load(Ordering::SeqCst), 4);
    assert!(!admission.held.load(Ordering::SeqCst));
}

#[test]
fn inner_driver_error_is_returned_once_without_an_implicit_retry() {
    let (mut driver, admission) = driver(true, true);
    assert!(
        matches!(driver.spawn(&fixtures::spawn()), Err(error) if error == ProcessDriverError::new("exact inner-driver failure"))
    );
    assert_eq!(driver.inner().effects, ["agent-spawn"]);
    assert_eq!(admission.calls.load(Ordering::SeqCst), 1);
    assert!(!admission.held.load(Ordering::SeqCst));
}
