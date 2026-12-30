use std::sync::atomic::AtomicBool;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricSinkErrorV1;
use codex_hepta_types::PhaseMetricSinkV1;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Debug)]
struct TestSink {
    available: AtomicBool,
    attempts: AtomicUsize,
    fail_on: usize,
}

impl TestSink {
    fn new(available: bool, fail_on: usize) -> Self {
        Self {
            available: AtomicBool::new(available),
            attempts: AtomicUsize::new(/*v*/ 0),
            fail_on,
        }
    }
}

impl PhaseMetricSinkV1 for TestSink {
    fn record(&self, _sample: PhaseMetricEventV1) -> Result<(), PhaseMetricSinkErrorV1> {
        if !self.healthy() {
            return Err(PhaseMetricSinkErrorV1::Unavailable);
        }
        let attempt = self.attempts.fetch_add(/*val*/ 1, Ordering::SeqCst) + 1;
        if attempt == self.fail_on {
            self.available.store(/*val*/ false, Ordering::SeqCst);
            return Err(PhaseMetricSinkErrorV1::Backpressure);
        }
        Ok(())
    }

    fn healthy(&self) -> bool {
        self.available.load(Ordering::SeqCst)
    }

    fn flush(&self) -> Result<(), PhaseMetricSinkErrorV1> {
        if self.healthy() {
            Ok(())
        } else {
            Err(PhaseMetricSinkErrorV1::Unavailable)
        }
    }
}

#[test]
fn unhealthy_metric_sink_blocks_new_intent_but_not_original_owner_reconciliation() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut port = FixturePort::new(state.clone());
    port.drop_ack = true;
    let mut owner =
        CellSplitExecutionOwnerV1::open(root.path(), plan(), trust(), port).expect("open");
    let sink = TestSink::new(/*available*/ false, /*fail_on*/ usize::MAX);
    let mut admission_reads = 0_usize;
    let blocked = owner.advance_with_admission_and_metrics(&sink, || {
        admission_reads += 1;
        Ok(())
    });
    assert!(matches!(
        blocked,
        Err(CellSplitExecutionErrorV1::External(_))
    ));
    assert_eq!(admission_reads, 0);
    assert_eq!(state.borrow().executions, 0);
    assert!(!root.path().join("cell-split-00-prepared.json").exists());

    sink.available.store(/*val*/ true, Ordering::SeqCst);
    let lost_ack = owner.advance_with_admission_and_metrics(&sink, || {
        admission_reads += 1;
        Ok(())
    });
    assert!(matches!(
        lost_ack,
        Err(CellSplitExecutionErrorV1::External(_))
    ));
    assert_eq!(admission_reads, 1);
    assert_eq!(state.borrow().executions, 1);
    assert_eq!(owner.completed_steps(), 0);
    assert!(root.path().join("cell-split-00-prepared.json").is_file());

    sink.available.store(/*val*/ false, Ordering::SeqCst);
    let recovered = owner
        .advance_with_admission_and_metrics(&sink, || {
            admission_reads += 1;
            Err("pending recovery must not re-admit or dispatch".to_string())
        })
        .expect("original effect can be reconciled without a healthy metric writer")
        .expect("original receipt");
    assert_eq!(recovered.intent.step.index(), 0);
    assert_eq!(admission_reads, 1);
    assert_eq!(state.borrow().executions, 1);
    assert_eq!(owner.completed_steps(), 1);
    assert!(root.path().join("cell-split-00-committed.json").is_file());

    assert!(
        owner
            .advance_with_admission_and_metrics(&sink, || Ok(()))
            .is_err()
    );
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
    assert_eq!(state.borrow().executions, 1);
}

#[test]
fn metric_admission_failure_cannot_prepare_and_does_not_replace_authority_rejection() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("open");
    let failing = TestSink::new(/*available*/ true, /*fail_on*/ 1);
    let result = owner.advance_with_admission_and_metrics(&failing, || Ok(()));
    assert!(matches!(
        result,
        Err(CellSplitExecutionErrorV1::External(message))
            if message.contains("rejected admission observation")
    ));
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
    assert_eq!(state.borrow().executions, 0);
    assert_eq!(owner.completed_steps(), 0);

    let failing = TestSink::new(/*available*/ true, /*fail_on*/ 1);
    let denied = owner.advance_with_admission_and_metrics(&failing, || {
        Err("current independent Selector revoked".to_string())
    });
    assert!(matches!(
        denied,
        Err(CellSplitExecutionErrorV1::External(message))
            if message == "current independent Selector revoked"
    ));
    assert!(!root.path().join("cell-split-00-prepared.json").exists());
    assert_eq!(state.borrow().executions, 0);
    assert_eq!(owner.completed_steps(), 0);
}

#[test]
fn observation_failure_after_settlement_keeps_the_original_successful_receipt() {
    let root = private_tempdir();
    let state = Rc::new(RefCell::new(Observed::default()));
    let mut owner = CellSplitExecutionOwnerV1::open(
        root.path(),
        plan(),
        trust(),
        FixturePort::new(state.clone()),
    )
    .expect("open");
    let sink = TestSink::new(/*available*/ true, /*fail_on*/ 2);
    let receipt = owner
        .advance_with_admission_and_metrics(&sink, || Ok(()))
        .expect("post-settlement observation failure cannot turn success into a retry")
        .expect("committed receipt");
    assert_eq!(receipt.intent.step.index(), 0);
    assert_eq!(owner.completed_steps(), 1);
    assert_eq!(state.borrow().executions, 1);
    assert_eq!(sink.attempts.load(Ordering::SeqCst), 2);
    assert!(!sink.healthy());
    assert!(root.path().join("cell-split-00-committed.json").is_file());
    assert!(
        owner
            .advance_with_admission_and_metrics(&sink, || Ok(()))
            .is_err()
    );
    assert_eq!(state.borrow().executions, 1);
    assert!(!root.path().join("cell-split-01-prepared.json").exists());
}
