use super::*;
use crate::CellTemporalCohortMemberQueryV1;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

struct Predicted {
    values: Vec<i64>,
    calls: usize,
}

impl NeuronInferenceControlPort for Predicted {
    fn execute_feature(
        &mut self,
        request: &NeuronFeatureRequestV1,
    ) -> Result<NeuronFeatureReceiptV1, NeuronModelError> {
        self.calls += 1;
        build_neuron_feature_receipt_v1(
            request,
            NeuronModelRuntimeTupleV1 {
                model_id: request.model_id.clone(),
                model_manifest_digest: d("manifest"),
                weights_digest: request.weights_digest,
                tokenizer_digest: d("tokenizer"),
                preprocessor_digest: d("preprocessor"),
                quantization_digest: d("quantization"),
                runtime_digest: d("runtime"),
                device_digest: d("device"),
            },
            NeuronFeatureObservationV1 {
                encoder_digest: request.encoder_digest,
                head_digest: request.head_digest,
                drive_q24: request.feature_vector_q24.clone(),
                prediction_q24: self.values.clone(),
                queue_age_micros: 0,
                latency_micros: 0,
                observed_memory_bytes: 4096,
                transient_allocation_bytes: 4096,
                status: NeuronFeatureTerminalStatusV1::Succeeded,
            },
        )
        .map_err(|_| NeuronModelError::Rejected)
    }
}

struct Cohort {
    source: Source,
    files: Fixture,
    targets: Vec<TraceSpec>,
    identity: Digest32,
    run: TraceRun,
}

impl Cohort {
    fn new(children: Vec<CellTemporalSplitChildV1>) -> Self {
        let source = Source::new();
        let targets = children.iter().map(|child| child.partition.clone()).collect();
        let genesis = checked(source.prepare(children));
        let identity = genesis.identity();
        let files = Fixture::new();
        let run = checked(TraceRun::open_with_split_genesis(
            files.file("children"),
            files.witness(),
            genesis,
            /*max_records*/ 64,
        ));
        Self { source, files, targets, identity, run }
    }

    fn bytes(&self) -> (Vec<u8>, Vec<u8>) {
        (
            checked(fs::read(self.files.0.join("children"))),
            checked(fs::read(self.files.0.join("witness"))),
        )
    }

}

fn query(receipt: &CellDecisionReceiptV1) -> CellTemporalCohortMemberQueryV1 {
    CellTemporalCohortMemberQueryV1 {
        scope: receipt.scope.clone(),
        operation_id: receipt.operation_id.clone(),
        semantic_request_digest: receipt.semantic_request_digest,
    }
}

fn tick<W: AnchorWitnessStore>(
    run: &mut CellPopulationRunV1<W, TemporalTraceConfigV2>,
    spec: &TraceSpec,
    operation: &str,
    time: u64,
    drive: &[i8],
    prediction: &[i64],
) -> CellDecisionReceiptV1 {
    let mut input = raw_input(spec, operation, time, drive);
    input.source_frontier = checked(run.snapshot(&spec.scope)).source_frontier;
    input.candidates = spec.definition.candidates.iter().map(|candidate| CellCandidateMaskV1 {
        candidate_id: candidate.candidate_id.clone(),
        allowed: true,
    }).collect();
    let mut model = Predicted { values: prediction.to_vec(), calls: 0 };
    let receipt = checked(run.step(&RawEncoder::default(), &mut model, input, || time));
    assert_eq!(model.calls, 1);
    receipt
}

#[test]
fn cohort_moments_keep_original_prediction_remainders_and_cold_pairs() {
    let mut c = Cohort::new(children());
    let a = tick(&mut c.run, &c.targets[0], "a", /*time*/ 13, &[0, 0], &[-1, 0]);
    let b = tick(&mut c.run, &c.targets[1], "b", /*time*/ 13, &[0, 0], &[-3, 0]);
    let queries = vec![query(&a), query(&b)];
    let before = c.bytes();
    let result = checked(c.run.witnessed_current_temporal_cohort_moments(c.identity, &queries));
    assert_eq!(
        (result.dimension_count(), result.positive_count(), result.absolute_error_sum_q24(),
         result.mean_absolute_error_q24(), result.active_fraction_ppm()),
        (4, 0, 4, 1, 0),
    );
    // The original child errors round to 0 and 1. Averaging those would lose
    // the remainder; the current-cut result uses original nonzero predictions.
    let expected: Vec<_> = [&a, &b].into_iter().map(|receipt| checked(c.run.witnessed_checkpoint(
        &receipt.scope, &receipt.operation_id, receipt.semantic_request_digest,
    ))).collect();
    assert_eq!(result.members(), expected.as_slice());
    assert_eq!(
        (result.journal_header_digest(), result.genesis_digest(), result.shared_frame_anchor()),
        (expected[0].journal_header_digest, c.identity, expected[0].shared_frame_anchor),
    );
    assert_eq!(
        checked(c.run.witnessed_current_temporal_cohort_moments(
            c.identity, &[query(&b), query(&a)],
        )),
        result,
    );
    assert_eq!(c.bytes(), before);
    drop(c.run);
    c.run = checked(TraceRun::reopen_with_split_genesis(
        c.files.file("children"), c.files.witness(), c.source.spec.clone(),
        c.targets.clone(), c.identity, /*max_records*/ 64,
    ));
    assert_eq!(
        checked(c.run.witnessed_current_temporal_cohort_moments(c.identity, &queries)),
        result,
    );
    assert_eq!(c.bytes(), before);
}

#[test]
fn cohort_moments_reject_incomplete_duplicate_or_foreign_lookup_keys() {
    let mut c = Cohort::new(children());
    let a = tick(&mut c.run, &c.targets[0], "a", /*time*/ 13, &[0, 0], &[0, 0]);
    let b = tick(&mut c.run, &c.targets[1], "b", /*time*/ 13, &[0, 0], &[0, 0]);
    let queries = vec![query(&a), query(&b)];
    let mut unknown = query(&b);
    unknown.scope.principal_digest = d("other principal");
    let mut wrong_request = query(&b);
    wrong_request.semantic_request_digest = a.semantic_request_digest;
    let mut missing_operation = query(&b);
    missing_operation.operation_id = id("never committed");
    let before = c.bytes();
    for keys in [
        vec![], vec![query(&a)], vec![query(&a), query(&a)],
        vec![query(&a), query(&b), query(&b)],
        vec![query(&a), unknown], vec![query(&a), wrong_request],
        vec![query(&a), missing_operation],
    ] {
        assert!(c.run.witnessed_current_temporal_cohort_moments(c.identity, &keys).is_err());
    }
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(d("other genesis"), &queries),
        Err(CellExecutionError::IncompatibleBundle),
    );
    assert_eq!(
        c.source.journal.witnessed_current_temporal_cohort_moments(c.identity, &queries),
        Err(CellExecutionError::OperationConflict),
    );
    assert_eq!(c.bytes(), before);
}

#[test]
fn cohort_moments_require_current_decisions_and_preserve_independent_reset_epochs() {
    let mut c = Cohort::new(children());
    let keys: Vec<_> = c.targets.iter().map(|spec| CellTemporalCohortMemberQueryV1 {
        scope: spec.scope.clone(), operation_id: id("seed is not a decision"),
        semantic_request_digest: d("absent decision"),
    }).collect();
    let seeded = c.bytes();
    assert!(c.run.witnessed_current_temporal_cohort_moments(c.identity, &keys).is_err());
    assert_eq!(c.bytes(), seeded);
    checked(c.run.reset_at_frontier(&c.targets[0].scope, d("frontier"), /*writer_epoch*/ 2));
    let old = tick(&mut c.run, &c.targets[0], "old-a", /*time*/ 13, &[0, 0], &[0, 0]);
    let b = tick(&mut c.run, &c.targets[1], "b", /*time*/ 13, &[0, 0], &[0, 0]);
    let a = tick(&mut c.run, &c.targets[0], "new-a", /*time*/ 14, &[0, 0], &[0, 0]);
    let before = c.bytes();
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(c.identity, &[query(&old), query(&b)]),
        Err(CellExecutionError::CommitConflict),
    );
    assert_eq!(c.bytes(), before);
    let old_state = checked(c.run.snapshot(&a.scope)).checkpoint.expect("committed state");
    assert_eq!(old_state.trace_q61(), &[0, 0]);
    checked(c.run.reset_at_frontier(&a.scope, d("frontier"), /*writer_epoch*/ 3));
    let reset_bytes = c.bytes();
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(c.identity, &[query(&a), query(&b)]),
        Err(CellExecutionError::CommitConflict),
    );
    assert_eq!(c.bytes(), reset_bytes);
    let fresh = tick(&mut c.run, &c.targets[0], "reset-a", /*time*/ 20, &[0, 0], &[0, 0]);
    let fresh_state = checked(c.run.snapshot(&fresh.scope)).checkpoint.expect("fresh state");
    assert_eq!(fresh_state.trace_q61(), old_state.trace_q61());
    assert_ne!(fresh.checkpoint_after, a.checkpoint_after);
    let result = checked(c.run.witnessed_current_temporal_cohort_moments(
        c.identity, &[query(&fresh), query(&b)],
    ));
    assert_eq!(
        result.members().iter().map(|member| (
            member.partition_snapshot.writer_epoch,
            member.partition_snapshot.source_frontier,
            member.partition_snapshot.checkpoint.as_ref().map(CellCheckpointV1::sequence),
        )).collect::<Vec<_>>(),
        vec![(3, d("frontier"), Some(1)), (1, d("frontier"), Some(4))],
    );
    assert_eq!((result.positive_count(), result.active_fraction_ppm()), (0, 0));
    let current = c.bytes();
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(c.identity, &[query(&a), query(&b)]),
        Err(CellExecutionError::CommitConflict),
    );
    assert_eq!(c.bytes(), current);
}

#[test]
fn cohort_moments_refuse_a_pending_child_even_when_its_old_receipt_exists() {
    let mut c = Cohort::new(children());
    let a = tick(&mut c.run, &c.targets[0], "a", /*time*/ 13, &[0, 0], &[0, 0]);
    let b = tick(&mut c.run, &c.targets[1], "b", /*time*/ 13, &[0, 0], &[0, 0]);
    let input = raw_input(&c.targets[0], "pending-a", /*time*/ 14, &[0, 0]);
    let CellDeferredPreparationV1::Ready(prepared) = checked(c.run.prepare_deferred_step(
        &RawEncoder::default(), input, /*now_micros*/ 14,
    )) else { panic!("fresh pending preparation"); };
    checked(c.run.admit_deferred_step(*prepared, /*now_micros*/ 14));
    let queries = vec![query(&a), query(&b)];
    let pending = c.bytes();
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(c.identity, &queries),
        Err(CellExecutionError::InferencePending),
    );
    drop(c.run);
    c.run = checked(TraceRun::reopen_with_split_genesis(
        c.files.file("children"), c.files.witness(), c.source.spec.clone(),
        c.targets.clone(), c.identity, /*max_records*/ 64,
    ));
    assert_eq!(
        c.run.witnessed_current_temporal_cohort_moments(c.identity, &queries),
        Err(CellExecutionError::InferencePending),
    );
    assert_eq!(c.bytes(), pending);
}

#[test]
fn cohort_moments_weight_unequal_children_and_count_original_activations() {
    let mut one = spec("one", /*width*/ 1, /*generation*/ 2);
    one.definition.candidates.retain(|candidate| candidate.kind == CellCandidateKindV1::Abstain);
    one.definition.candidates[0].activation_index = 0;
    let mut c = Cohort::new(vec![
        CellTemporalSplitChildV1 { partition: one, indices: vec![2] },
        CellTemporalSplitChildV1 {
            partition: spec("three", /*width*/ 3, /*generation*/ 2), indices: vec![0, 3, 1],
        },
    ]);
    for (index, spec) in c.targets.iter().enumerate() {
        checked(c.run.reset_at_frontier(&spec.scope, d("fresh independent state"), index as u64 + 2));
    }
    let a = tick(&mut c.run, &c.targets[0], "one", /*time*/ 20, &[8], &[0]);
    let b = tick(&mut c.run, &c.targets[1], "three", /*time*/ 21, &[0, 0, 0], &[0, 0, 0]);
    let before = c.bytes();
    let result = checked(c.run.witnessed_current_temporal_cohort_moments(
        c.identity, &[query(&a), query(&b)],
    ));
    assert_eq!(
        (result.dimension_count(), result.positive_count(), result.absolute_error_sum_q24(),
         result.mean_absolute_error_q24(), result.active_fraction_ppm()),
        (4, 1, 8, 2, 250_000),
    );
    assert_eq!(c.bytes(), before);
}

struct ReadFence {
    inner: FileAnchorWitnessStore,
    reads: Arc<AtomicUsize>,
    fail_on: Arc<AtomicUsize>,
}

impl AnchorWitnessStore for ReadFence {
    fn current(&self) -> Result<Option<JournalAnchor>, WitnessStoreError> {
        let read = self.reads.fetch_add(1, Ordering::SeqCst) + 1;
        if read == self.fail_on.load(Ordering::SeqCst) {
            return Ok(None);
        }
        self.inner.current()
    }

    fn compare_and_swap(
        &mut self,
        expected: Option<JournalAnchor>,
        next: JournalAnchor,
    ) -> Result<(), WitnessStoreError> {
        self.inner.compare_and_swap(expected, next)
    }
}

#[test]
fn cohort_moments_recheck_the_witness_after_all_members_without_writing() {
    let mut c = Cohort::new(children());
    let a = tick(&mut c.run, &c.targets[0], "a", /*time*/ 13, &[0, 0], &[0, 0]);
    let b = tick(&mut c.run, &c.targets[1], "b", /*time*/ 13, &[0, 0], &[0, 0]);
    let queries = vec![query(&a), query(&b)];
    let original = checked(c.run.witnessed_current_temporal_cohort_moments(c.identity, &queries));
    let before = c.bytes();
    drop(c.run);
    let reads = Arc::new(AtomicUsize::new(0));
    let fail_on = Arc::new(AtomicUsize::new(0));
    let witness = ReadFence {
        inner: c.files.witness(), reads: Arc::clone(&reads), fail_on: Arc::clone(&fail_on),
    };
    let run = checked(CellPopulationRunV1::reopen_with_split_genesis(
        c.files.file("children"), witness, c.source.spec.clone(),
        c.targets.clone(), c.identity, /*max_records*/ 64,
    ));
    // Genesis and both per-member observations succeed; only the terminal
    // witness check sees a different head. No cached member result may escape.
    fail_on.store(reads.load(Ordering::SeqCst) + queries.len() + 2, Ordering::SeqCst);
    assert_eq!(
        run.witnessed_current_temporal_cohort_moments(c.identity, &queries),
        Err(CellExecutionError::CommitUncertain),
    );
    fail_on.store(0, Ordering::SeqCst);
    assert_eq!(
        checked(run.witnessed_current_temporal_cohort_moments(c.identity, &queries)),
        original,
    );
    assert_eq!(
        (checked(fs::read(c.files.0.join("children"))), checked(fs::read(c.files.0.join("witness")))),
        before,
    );
}
