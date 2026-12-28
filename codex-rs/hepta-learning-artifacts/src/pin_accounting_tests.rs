use super::*;
use crate::test_support::FixtureValue;
use pretty_assertions::assert_eq;
use std::sync::Barrier;

fn id(value: &str) -> StableId {
    match StableId::new(value.to_owned()) {
        Ok(value) => value,
        Err(error) => panic!("invalid test id: {error}"),
    }
}

#[test]
fn pins_and_pending_erasure_are_released_by_drop() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let mut guard = match accounting.pin(id("artifact"), /*bytes*/ 128) {
        Ok(guard) => guard,
        Err(error) => panic!("pin failed: {error}"),
    };
    assert_eq!(
        accounting.metrics().map(|metrics| metrics.pinned_bytes),
        Ok(128)
    );
    if let Err(error) = guard.mark_pending_erasure() {
        panic!("mark pending erasure failed: {error}");
    }
    assert_eq!(
        accounting
            .metrics()
            .map(|metrics| metrics.pending_erasure_bytes),
        Ok(128)
    );
    drop(guard);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}

#[test]
fn pin_capacity_rejection_preserves_all_existing_counts() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let artifact = id("capacity");
    let guard = accounting
        .pin(artifact.clone(), u64::MAX)
        .fixture("pin declared byte count");
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("mark the existing entry");
    let before = accounting.status(&artifact);
    let metrics_before = accounting.metrics();
    assert_eq!(
        accounting.pin(artifact.clone(), /*bytes*/ 1).err(),
        Some(ArtifactPinAccountingError::Capacity)
    );
    assert_eq!(accounting.status(&artifact), before);
    assert_eq!(accounting.metrics(), metrics_before);
    drop(guard);
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1::default())
    );
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}

#[test]
fn artifact_wide_mark_releases_unmarked_guards() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let artifact = id("whole");
    let first = accounting
        .pin(artifact.clone(), /*bytes*/ 32)
        .fixture("pin first guard");
    let second = accounting
        .pin(artifact.clone(), /*bytes*/ 64)
        .fixture("pin second guard");
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("mark both guards");
    drop(first);
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1 {
            active_pins: 1,
            pinned_bytes: 64,
            pending_erasure_bytes: 64,
        })
    );
    drop(second);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
    assert!(
        accounting
            .entries
            .lock()
            .fixture("inspect released entry")
            .is_empty()
    );
}

#[test]
fn individual_and_artifact_marks_do_not_double_count() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let artifact = id("mixed");
    let mut first = accounting
        .pin(artifact.clone(), /*bytes*/ 32)
        .fixture("pin first guard");
    let mut second = accounting
        .pin(artifact.clone(), /*bytes*/ 64)
        .fixture("pin second guard");
    first.mark_pending_erasure().fixture("mark first guard");
    first
        .mark_pending_erasure()
        .fixture("repeat individual mark");
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1 {
            active_pins: 2,
            pinned_bytes: 96,
            pending_erasure_bytes: 32,
        })
    );
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("mark entry");
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("repeat entry mark");
    first
        .mark_pending_erasure()
        .fixture("repeat prior guard mark");
    second
        .mark_pending_erasure()
        .fixture("mark guard after whole entry");
    second
        .mark_pending_erasure()
        .fixture("repeat later guard mark");
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1 {
            active_pins: 2,
            pinned_bytes: 96,
            pending_erasure_bytes: 96,
        })
    );
    drop(first);
    drop(second);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}

#[test]
fn later_pins_inherit_mark_only_until_entry_is_fully_released() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let artifact = id("late");
    let first = accounting
        .pin(artifact.clone(), /*bytes*/ 10)
        .fixture("first pin");
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("mark live entry");
    let second = accounting
        .pin(artifact.clone(), /*bytes*/ 20)
        .fixture("second pin");
    drop(first);
    let third = accounting
        .pin(artifact.clone(), /*bytes*/ 5)
        .fixture("third pin");
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1 {
            active_pins: 2,
            pinned_bytes: 25,
            pending_erasure_bytes: 25,
        })
    );
    drop(second);
    drop(third);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
    assert!(
        accounting
            .entries
            .lock()
            .fixture("entry was removed")
            .is_empty()
    );
    accounting
        .mark_artifact_pending_erasure(&artifact)
        .fixture("absent mark is not retained");
    let fresh = accounting
        .pin(artifact.clone(), /*bytes*/ 7)
        .fixture("fresh entry");
    assert_eq!(
        accounting.status(&artifact),
        Ok(ArtifactPinStatusV1 {
            active_pins: 1,
            pinned_bytes: 7,
            pending_erasure_bytes: 0,
        })
    );
    drop(fresh);
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
}

#[test]
fn concurrent_marking_and_drop_release_every_count() {
    let accounting = Arc::new(ArtifactPinAccountingV1::new());
    let artifact = id("concurrent");
    let mut first = accounting
        .pin(artifact.clone(), /*bytes*/ 32)
        .fixture("first pin");
    let second = accounting
        .pin(artifact.clone(), /*bytes*/ 64)
        .fixture("second pin");
    let start = Arc::new(Barrier::new(/*n*/ 3));
    let marked = Arc::new(Barrier::new(/*n*/ 3));
    let release = Arc::new(Barrier::new(/*n*/ 3));
    let individual = {
        let start = Arc::clone(&start);
        let marked = Arc::clone(&marked);
        let release = Arc::clone(&release);
        std::thread::spawn(move || {
            start.wait();
            let result = first.mark_pending_erasure();
            marked.wait();
            release.wait();
            drop(first);
            result
        })
    };
    let whole = {
        let accounting = Arc::clone(&accounting);
        let start = Arc::clone(&start);
        let marked = Arc::clone(&marked);
        let release = Arc::clone(&release);
        let artifact = artifact.clone();
        std::thread::spawn(move || {
            start.wait();
            let result = accounting.mark_artifact_pending_erasure(&artifact);
            marked.wait();
            release.wait();
            drop(second);
            result
        })
    };
    start.wait();
    marked.wait();
    let while_marked = accounting.status(&artifact);
    release.wait();
    let individual_result = individual.join();
    let whole_result = whole.join();
    // Release and join both workers before an assertion can unwind this test.
    assert_eq!(individual_result.fixture("individual worker"), Ok(()));
    assert_eq!(whole_result.fixture("whole-entry worker"), Ok(()));
    assert_eq!(
        while_marked,
        Ok(ArtifactPinStatusV1 {
            active_pins: 2,
            pinned_bytes: 96,
            pending_erasure_bytes: 96,
        })
    );
    assert_eq!(accounting.metrics(), Ok(ArtifactPinMetricsV1::default()));
    assert!(
        accounting
            .entries
            .lock()
            .fixture("all entries released")
            .is_empty()
    );
}
