use super::*;
use pretty_assertions::assert_eq;
use std::cell::Cell;

const FILE: &str = "eligibility";
const Q24: i64 = 1 << 24;

#[path = "cell_journal_plasticity_tests.rs"]
mod plasticity;

struct FeatureEncoder(Cell<usize>);

impl<K: CellKernelV1> CellInputEncoderV1<K> for FeatureEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_, K>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        Ok(CellEncodedInputV1 {
            encoder_digest: request.encoder_digest,
            feature_vector_q24: vec![Q24, Q24 / 2],
            consumed_bytes: request.observation.len(),
            truncated_bytes: 0,
        })
    }
}

fn commit_typed<K: CellKernelV1>(
    journal: &mut CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    definition: &CellDefinitionV1<K>,
    encoder: &FeatureEncoder,
    model: &mut RecordedControl,
    input: CellStepInputV1,
) -> CellDecisionReceiptV1 {
    let now = input.monotonic_micros;
    let prepared = checked(prepare_cell_step(definition, journal, encoder, input, now));
    let inferred = checked(infer_cell(prepared, journal, model, now + 1));
    let proposal = checked(decide_cell(inferred, now + 2));
    checked(commit_cell_step(journal, proposal, now + 3))
}

fn capture_typed<K: CellKernelV1>(
    journal: &CellOwnerJournalV1<FileAnchorWitnessStore, K>,
    receipt: &CellDecisionReceiptV1,
) -> (
    CellHistoricalCheckpointQueryV1,
    CellHistoricalCheckpointV1<K>,
) {
    let source = checked(journal.witnessed_checkpoint(
        &receipt.scope,
        &receipt.operation_id,
        receipt.semantic_request_digest,
    ));
    (
        CellHistoricalCheckpointQueryV1 {
            commit_frame_anchor: source.shared_frame_anchor,
            scope: receipt.scope.clone(),
            operation_id: receipt.operation_id.clone(),
            semantic_request_digest: receipt.semantic_request_digest,
        },
        CellHistoricalCheckpointV1 {
            commit_frame_anchor: source.shared_frame_anchor,
            partition_snapshot: source.partition_snapshot,
            receipt: source.receipt,
        },
    )
}

fn table<K: CellKernelV1>(definition: CellDefinitionV1<K>) -> Vec<CellJournalPartitionV1<K>> {
    vec![CellJournalPartitionV1 {
        scope: scope("run1"),
        definition,
        source_frontier: d("frontier"),
        writer_epoch: 1,
    }]
}

fn exercise<K: CellKernelV1>(definition: CellDefinitionV1<K>) {
    let fixture = Fixture::new();
    let specs = table(definition.clone());
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file(FILE),
        fixture.witness(),
        specs.clone(),
        /*max_records*/ 64,
    ));
    let encoder = FeatureEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedControl::new();
    let first = commit_typed(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        input("run1"),
    );
    let (first_query, first_source) = capture_typed(&journal, &first);
    let mut next = input("run1");
    next.operation_id = id("next-action");
    next.monotonic_micros = 20;
    let second = commit_typed(&mut journal, &definition, &encoder, &mut model, next);
    let (second_query, second_source) = capture_typed(&journal, &second);
    let sources = [second_source, first_source];
    let expected: Vec<_> = sources
        .iter()
        .map(|source| {
            let checkpoint = checked(
                checked(
                    source
                        .partition_snapshot
                        .checkpoint
                        .clone()
                        .ok_or("checkpoint"),
                )
                .into_sparse_checkpoint(),
            );
            EligibilityTraceSampleV1::from_checkpoint(&checkpoint)
        })
        .collect();
    assert_ne!(expected[0].eligibility_q24(), expected[1].eligibility_q24());

    let mut pending = input("run1");
    pending.operation_id = id("pending-after-actions");
    pending.monotonic_micros = 30;
    let prepared = checked(prepare_cell_step(
        &definition,
        &journal,
        &encoder,
        pending,
        30,
    ));
    drop(checked(infer_cell(prepared, &mut journal, &mut model, 31)));
    assert_eq!(
        journal.witnessed_checkpoint(
            &first.scope,
            &first.operation_id,
            first.semantic_request_digest
        ),
        Err(CellExecutionError::InferencePending)
    );
    checked(journal.file.seek(SeekFrom::Start(7)));
    let before = (
        checked(fs::read(fixture.0.join(FILE))),
        checked(fs::read(fixture.0.join("witness"))),
        checked(journal.snapshot(&scope("run1"))),
        checked(journal.pending_inference(&scope("run1"))),
        checked(journal.file.stream_position()),
    );
    let queries = [second_query, first_query];
    let observed = checked(journal.witnessed_sparse_eligibility_history(&queries));
    assert_eq!(
        observed.journal_header_digest(),
        Digest32::of_bytes(&journal.header)
    );
    assert_eq!(Some(observed.observed_current_head()), journal.head);
    assert_eq!(observed.entries().len(), 2);
    for (index, entry) in observed.entries().iter().enumerate() {
        assert_eq!(entry.source(), &sources[index]);
        assert_eq!(entry.eligibility(), &expected[index]);
        assert_eq!(
            entry.eligibility().checkpoint_digest(),
            entry.source().receipt.checkpoint_after
        );
        assert_ne!(
            entry.source().commit_frame_anchor.checkpoint_digest,
            entry.eligibility().checkpoint_digest()
        );
        assert_eq!(entry.checkpoint_monotonic_micros(), [20, 10][index]);
    }
    assert_eq!(
        (
            checked(fs::read(fixture.0.join(FILE))),
            checked(fs::read(fixture.0.join("witness"))),
            checked(journal.snapshot(&scope("run1"))),
            checked(journal.pending_inference(&scope("run1"))),
            checked(journal.file.stream_position()),
        ),
        before
    );
    drop(journal);
    let mut reopened = checked(CellOwnerJournalV1::open(
        fixture.file(FILE),
        fixture.witness(),
        specs,
        /*max_records*/ 64,
    ));
    assert_eq!(
        checked(reopened.witnessed_sparse_eligibility_history(&queries)),
        observed
    );
    assert_eq!((encoder.0.get(), model.executions, model.reads), (3, 3, 0));
}

#[test]
fn sparse_eligibility_keeps_the_action_state_after_new_work_and_cold_reopen() {
    exercise(definition());
}

#[test]
fn role_bound_sparse_eligibility_keeps_the_original_definition() {
    let base = definition();
    let (role, metrics) =
        super::super::roles::describe(&base, codex_hepta_types::CellRoleV1::Plasticity);
    exercise(checked(base.bind_role(
        CellFamilyV1::Learning,
        &scope("run1"),
        role,
        metrics,
    )));
}

#[test]
fn mixed_sparse_eligibility_unwraps_only_the_original_sparse_state() {
    exercise(definition().into_mixed());
}

fn with_native<K: CellKernelV1>(native: K, config_digest: Digest32) -> CellDefinitionV1<K> {
    let base = definition();
    let mut runtime = base.runtime;
    runtime.native_config_digest = config_digest;
    // Fixture calibration only; this is source-conversion rejection coverage.
    runtime.calibration.minimum_confidence_ppm = 0;
    runtime.calibration.maximum_ood_ppm = 1_000_000;
    runtime.calibration.minimum_active_ppm = 0;
    runtime.calibration.maximum_active_ppm = 1_000_000;
    CellDefinitionV1 {
        cell_id: base.cell_id,
        bundle_digest: base.bundle_digest,
        state_schema_digest: base.state_schema_digest,
        runtime,
        native,
        candidates: base.candidates,
        max_input_bytes: base.max_input_bytes,
        max_queue_age_micros: base.max_queue_age_micros,
        max_resident_bytes: base.max_resident_bytes,
    }
}

fn rejects_state_as_eligibility<K: CellKernelV1>(definition: CellDefinitionV1<K>) {
    let fixture = Fixture::new();
    let mut journal = checked(CellOwnerJournalV1::open(
        fixture.file(FILE),
        fixture.witness(),
        table(definition.clone()),
        /*max_records*/ 64,
    ));
    let encoder = FeatureEncoder(Cell::new(/*value*/ 0));
    let mut model = RecordedControl::new();
    let receipt = commit_typed(
        &mut journal,
        &definition,
        &encoder,
        &mut model,
        input("run1"),
    );
    let (query, source) = capture_typed(&journal, &receipt);
    let bytes = checked(fs::read(fixture.0.join(FILE)));
    let witness = checked(fs::read(fixture.0.join("witness")));
    assert_eq!(
        journal.witnessed_sparse_eligibility_history(&[query]),
        Err(CellExecutionError::IncompatibleBundle)
    );
    assert!(journal.healthy);
    assert_eq!(
        checked(journal.snapshot(&receipt.scope)),
        source.partition_snapshot
    );
    assert_eq!(checked(fs::read(fixture.0.join(FILE))), bytes);
    assert_eq!(checked(fs::read(fixture.0.join("witness"))), witness);
    assert_eq!((encoder.0.get(), model.executions, model.reads), (1, 1, 0));
}

#[test]
fn temporal_role_and_mixed_traces_are_never_relabelled_as_sparse_eligibility() {
    let sparse = definition().native;
    let v1 = TemporalTraceConfigV1 {
        model_digest: sparse.model_digest,
        normalization_digest: sparse.normalization_digest,
        generation: sparse.generation,
        width: sparse.width,
        time_constant_micros: 10,
    };
    let v2 = TemporalTraceConfigV2 {
        model_digest: sparse.model_digest,
        normalization_digest: sparse.normalization_digest,
        generation: sparse.generation,
        width: sparse.width,
        time_constant_micros: 10,
    };
    rejects_state_as_eligibility(with_native(v1.clone(), checked(v1.digest())));
    let definition = with_native(v2.clone(), checked(v2.digest()));
    rejects_state_as_eligibility(definition.clone());
    rejects_state_as_eligibility(definition.clone().into_mixed());
    let (role, metrics) =
        super::super::roles::describe(&definition, codex_hepta_types::CellRoleV1::Predictor);
    rejects_state_as_eligibility(checked(definition.bind_role(
        CellFamilyV1::Prediction,
        &scope("run1"),
        role,
        metrics,
    )));
}

#[test]
fn numerical_checkpoint_digest_cannot_replace_the_original_cell_frame_anchor() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let receipt = commit(&mut journal, input("run1"));
    let (query, _) = capture(&journal, &receipt);
    let mut wrong = query.clone();
    assert_ne!(
        wrong.commit_frame_anchor.checkpoint_digest,
        receipt.checkpoint_after
    );
    wrong.commit_frame_anchor.checkpoint_digest = receipt.checkpoint_after;
    let before = (
        journal_bytes(&mut journal),
        checked(journal.witness.current()),
    );
    assert_eq!(
        journal.witnessed_sparse_eligibility_history(&[wrong]),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(journal.healthy);
    checked(journal.witnessed_sparse_eligibility_history(&[query]));
    assert_eq!(
        (
            journal_bytes(&mut journal),
            checked(journal.witness.current())
        ),
        before
    );
}

#[test]
fn witness_drift_refuses_eligibility_without_repair_or_freshness_substitution() {
    let fixture = Fixture::new();
    let mut journal = fixture.open();
    let receipt = commit(&mut journal, input("run1"));
    let (query, _) = capture(&journal, &receipt);
    let current = checked(journal.witness.current());
    let advanced = JournalAnchor {
        sequence: query.commit_frame_anchor.sequence + 1,
        checkpoint_digest: d("external-current-head"),
    };
    checked(journal.witness.compare_and_swap(current, advanced));
    let bytes = journal_bytes(&mut journal);
    assert_eq!(
        journal.witnessed_sparse_eligibility_history(&[query]),
        Err(CellExecutionError::CommitUncertain)
    );
    assert!(!journal.healthy);
    assert_eq!(journal_bytes(&mut journal), bytes);
    assert_eq!(checked(journal.witness.current()), Some(advanced));
}
