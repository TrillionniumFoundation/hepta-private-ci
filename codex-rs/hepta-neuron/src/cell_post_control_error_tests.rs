use super::*;
use crate::cell_inference::infer_cell_with_clock;
use codex_hepta_infer_core::NeuronFeatureReceiptV1;
use codex_hepta_infer_core::NeuronFeatureRequestV1;
use codex_hepta_infer_core::neuron_feature_request_digest_v1;
use pretty_assertions::assert_eq;

struct QueueFaultOwner {
    inner: CellOwnerJournalV1<FileAnchorWitnessStore>,
    reject_write: bool,
    fail_pending: bool,
}

impl CellStateOwnerV1 for QueueFaultOwner {
    fn admit_inference(&mut self, admission: CellInferenceAdmissionV1) -> Result<(), CellExecutionError> {
        self.inner.admit_inference(admission)
    }

    fn pending_inference(&self, scope: &CellScopeV1) -> Result<Option<CellInferenceAdmissionV1>, CellExecutionError> {
        if self.fail_pending {
            Err(CellExecutionError::OwnerUnavailable)
        } else {
            self.inner.pending_inference(scope)
        }
    }

    fn record_host_queue_age(
        &mut self, scope: &CellScopeV1, operation: &StableId, digest: Digest32, age: u64,
    ) -> Result<(), CellExecutionError> {
        if self.reject_write {
            return Err(CellExecutionError::OwnerUnavailable);
        }
        self.inner.record_host_queue_age(scope, operation, digest, age)?;
        self.fail_pending = true;
        Ok(())
    }

    fn lookup(&self, scope: &CellScopeV1, operation: &StableId, digest: Digest32) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.inner.lookup(scope, operation, digest)
    }

    fn snapshot(&self, scope: &CellScopeV1) -> Result<CellOwnerSnapshotV1, CellExecutionError> {
        self.inner.snapshot(scope)
    }

    fn commit(&mut self, proposal: CellStateProposalV1, now: u64) -> Result<CellDecisionReceiptV1, CellExecutionError> {
        self.inner.commit(proposal, now)
    }

    fn reconcile(&self, scope: &CellScopeV1, operation: &StableId, digest: Digest32) -> Result<Option<CellDecisionReceiptV1>, CellExecutionError> {
        self.inner.reconcile(scope, operation, digest)
    }
}

#[test]
fn post_control_owner_failures_preserve_both_results_without_resolving_missing_cost() {
    for reject_write in [true, false] {
        for native_error in [None, Some(NeuronModelError::Indeterminate)] {
            let fixture = Fixture::new();
            let mut owner = QueueFaultOwner { inner: fixture.open(), reject_write, fail_pending: false };
            let request = input("run1");
            let prepared = checked(prepare_cell_step(&definition(), &owner, &Encoder, request.clone(), 10));
            let duplicate = checked(prepare_cell_step(&definition(), &owner, &Encoder, request.clone(), 10));
            let original = prepared.model_request.clone();
            let mut control = RecordedControl::new();
            control.failure = native_error;
            let mut samples = [11, 18].into_iter();
            let result = infer_cell_with_clock(prepared, &mut owner, &mut control, || {
                checked(samples.next().ok_or("unexpected clock sample"))
            });
            let retained = match result {
                Err(CellExecutionError::OwnerAfterControl {
                    owner_error, scope: actual_scope, operation_id, model_request, returned,
                    control_batch_size, admitted_at_micros, dispatch_at_micros,
                    observed_host_queue_age_micros,
                }) => {
                    assert_eq!(*owner_error, CellExecutionError::OwnerUnavailable);
                    assert_eq!(*actual_scope, request.scope);
                    assert_eq!(operation_id, request.operation_id);
                    assert_eq!(*model_request, original);
                    assert_eq!(control_batch_size, None);
                    assert_eq!((admitted_at_micros, dispatch_at_micros, observed_host_queue_age_micros), (11, 18, 7));
                    let expected = match native_error {
                        Some(error) => Err(error),
                        None => Ok(vec![checked(control.receipt.clone().ok_or("actual returned receipt"))]),
                    };
                    assert_eq!(returned.as_ref(), &expected);
                    returned
                }
                other => panic!("control and owner results must both survive: {other:?}"),
            };
            let pending = checked(checked(owner.inner.pending_inference(&request.scope)).ok_or("original admission"));
            assert_eq!(pending.model_request, original);
            assert_eq!(pending.host_queue_age_micros, if reject_write { None } else { Some(7) });
            assert!(infer_cell_with_clock(duplicate, &mut owner, &mut control, || 19).is_err());
            assert_eq!((control.executions, control.reads), (1, 0));
            drop(owner);

            let mut journal = fixture.open();
            let before = journal_bytes(&mut journal);
            let recovered = recover_cell_inference(&definition(), &journal, &Encoder, request.clone(), &mut control, 20);
            if reject_write {
                assert!(matches!(recovered, Err(CellExecutionError::UnmeasuredQueueCost)));
                assert_eq!(control.reads, 0);
                assert_eq!(journal_bytes(&mut journal), before);
                assert!(matches!(
                    enter_cell_step(&definition(), &journal, &Encoder, request, 21),
                    Err(CellExecutionError::InferencePending)
                ));
            } else {
                let proposal = checked(decide_cell(checked(recovered), 21));
                let receipt = checked(commit_cell_step(&mut journal, proposal, 22));
                assert_eq!((receipt.cost.queue_age_micros, receipt.cost.model_latency_micros), (10, 20));
                assert_eq!(control.reads, 1);
                assert_eq!(checked(journal.pending_inference(&receipt.scope)), None);
            }
            assert_eq!(control.executions, 1);
            assert_eq!(retained.as_ref().as_ref().err().copied(), native_error);
        }
    }
}

struct FailFourthWitness {
    inner: FileAnchorWitnessStore,
    calls: usize,
}

impl AnchorWitnessStore for FailFourthWitness {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        self.inner.current()
    }

    fn compare_and_swap(&mut self, expected: Option<JournalAnchor>, next: JournalAnchor) -> Result<(), WitnessStoreError> {
        self.calls += 1;
        if self.calls == 4 {
            return Err(WitnessStoreError::Unavailable);
        }
        self.inner.compare_and_swap(expected, next)
    }
}

struct TwoRequestControl {
    receipts: Vec<NeuronFeatureReceiptV1>,
    calls: usize,
    reads: usize,
}

impl CellMicrobatchInferenceControlPortV1 for TwoRequestControl {
    fn execute_feature_batch(&mut self, requests: &[NeuronFeatureRequestV1]) -> Result<Vec<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.calls += 1;
        self.receipts = requests.iter().map(|request| feature_receipt(request, 20)).collect();
        Ok(self.receipts.clone())
    }
}

impl CellInferenceReadbackPortV1 for TwoRequestControl {
    fn read_feature(&mut self, request: &NeuronFeatureRequestV1) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.reads += 1;
        let digest = checked(neuron_feature_request_digest_v1(request));
        Ok(self.receipts.iter().find(|receipt| receipt.request_digest == digest).cloned())
    }
}

#[test]
fn later_batch_owner_failure_keeps_the_complete_original_return_without_redispatch() {
    let fixture = Fixture::new();
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file("journal"),
        FailFourthWitness { inner: fixture.witness(), calls: 0 },
        specs(),
        64,
    ));
    let mut queue = checked(CellBatchQueueV1::new(2, 2));
    let mut originals = Vec::new();
    for run in ["run1", "run2"] {
        let prepared = checked(prepare_cell_step(&definition(), &journal, &Encoder, input(run), 10));
        originals.push(prepared.model_request.clone());
        checked(queue.enqueue(prepared, 10));
    }
    let mut control = TwoRequestControl { receipts: Vec::new(), calls: 0, reads: 0 };
    let mut samples = [11, 18].into_iter();
    let mut results = queue.dispatch_next(&mut journal, &mut control, || {
        checked(samples.next().ok_or("unexpected clock sample"))
    });
    assert_eq!(results.len(), 2);
    let first = results.remove(0);
    assert_eq!(first.scope, scope("run1"));
    assert!(first.result.is_ok());
    let retained = match results.remove(0).result {
        Err(CellExecutionError::OwnerAfterControl {
            owner_error, scope: actual_scope, model_request, returned,
            control_batch_size, admitted_at_micros, dispatch_at_micros,
            observed_host_queue_age_micros, ..
        }) => {
            assert_eq!(*owner_error, CellExecutionError::CommitUncertain);
            assert_eq!(*actual_scope, scope("run2"));
            assert_eq!(*model_request, originals[1]);
            assert_eq!(control_batch_size, Some(2));
            assert_eq!((admitted_at_micros, dispatch_at_micros, observed_host_queue_age_micros), (11, 18, 8));
            assert_eq!(returned.as_ref(), &Ok(control.receipts.clone()));
            returned
        }
        other => panic!("later owner error must retain the whole original batch: {other:?}"),
    };
    assert_eq!(journal.witness.calls, 4);
    assert_eq!((control.calls, control.reads), (1, 0));
    assert_eq!(journal.pending_inference(&scope("run1")), Err(CellExecutionError::CommitUncertain));
    drop(journal);

    let mut journal = fixture.open();
    for (index, run) in ["run1", "run2"].into_iter().enumerate() {
        let request = input(run);
        let pending = checked(checked(journal.pending_inference(&request.scope)).ok_or("original pending"));
        assert_eq!(pending.model_request, originals[index]);
        assert_eq!(pending.host_queue_age_micros, Some(8));
        assert!(matches!(
            enter_cell_step(&definition(), &journal, &Encoder, request.clone(), 19),
            Err(CellExecutionError::InferencePending)
        ));
        let recovered = checked(recover_cell_inference(&definition(), &journal, &Encoder, request, &mut control, 20));
        let receipt = checked(commit_cell_step(&mut journal, checked(decide_cell(recovered, 21)), 22));
        assert_eq!((receipt.cost.queue_age_micros, receipt.cost.model_latency_micros), (11, 20));
    }
    assert_eq!((control.calls, control.reads), (1, 2));
    assert_eq!(retained.as_ref(), &Ok(control.receipts.clone()));
}
