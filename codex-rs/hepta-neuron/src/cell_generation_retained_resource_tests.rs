//! The opaque host resource follows the existing actor's real worker join.

use std::fs::OpenOptions;
use std::sync::Arc;
use std::sync::atomic::Ordering;

use pretty_assertions::assert_eq;

use super::ControlError;
use super::ControlledCellGenerationPortV2;
use super::DurableInferenceControl;
use super::Fixture;
use super::FixtureWorker;
use super::WorkerMode;
use super::checked;
use super::wait_until;
use crate::CellGenerationControlPortV2;
use crate::CellGenerationErrorV2;

#[test]
fn retained_host_file_survives_port_timeout_until_the_actual_worker_join() {
    let fixture = Fixture::new();
    let path = fixture.directory.join("original-process-writer");
    let file = checked(
        OpenOptions::new()
            .read(true)
            .write(true)
            .create_new(true)
            .open(&path),
    );
    checked(file.try_lock());
    let file = Arc::new(file);
    let original = Arc::downgrade(&file);
    let worker = FixtureWorker::new(WorkerMode::Held);
    let mut port = checked(
        ControlledCellGenerationPortV2::spawn_with_retained_resource(
            checked(DurableInferenceControl::open(
                fixture.path(),
                /*capacity*/ 32,
            )),
            fixture.config.clone(),
            worker.clone(),
            Arc::new(|| 20),
            file,
        ),
    );
    assert_eq!(
        port.execute_generation(&fixture.config.manifest, &fixture.request),
        Err(CellGenerationErrorV2::Pending)
    );
    wait_until(|| worker.calls.load(Ordering::Acquire) == 1);
    // Existing bounded shutdown expires while this exact worker is still held.
    drop(port);
    let retained = original.upgrade().is_some();
    let probe = checked(OpenOptions::new().read(true).write(true).open(&path));
    let locked = matches!(probe.try_lock(), Err(std::fs::TryLockError::WouldBlock));
    let control_still_owned = matches!(
        DurableInferenceControl::open(fixture.path(), /*capacity*/ 32),
        Err(ControlError::WriterUnavailable)
    );
    worker.release.store(/*val*/ true, Ordering::Release);
    wait_until(|| original.upgrade().is_none());
    assert!(retained);
    assert!(locked);
    assert!(control_still_owned);
    checked(probe.try_lock());
    checked(probe.unlock());
    drop(checked(DurableInferenceControl::open(
        fixture.path(),
        /*capacity*/ 32,
    )));
}
