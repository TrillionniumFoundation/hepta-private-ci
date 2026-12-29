use super::*;
use crate::CellParentFenceReceiptV1;
use crate::CellTemporalSplitFenceRequestV1;
use crate::CellUpdateBudgetV1;
use crate::CellUpdateOutcomeV1;
use crate::CellUpdatePortV1;
use crate::CellUpdateRequestV1;
use crate::propose_cell_update;
use pretty_assertions::assert_eq;

#[derive(Debug, Eq, PartialEq)]
struct Image {
    snapshots: Vec<CellOwnerSnapshotV1<TemporalTraceConfigV2>>,
    pending: Vec<Option<CellInferenceAdmissionV1<TemporalTraceConfigV2>>>,
    fences: Vec<Option<CellParentFenceReceiptV1>>,
    head: Option<JournalAnchor>,
    length: u64,
    healthy: bool,
    journal_bytes: Vec<u8>,
    witness_bytes: Vec<u8>,
}

fn image(journal: &mut TraceJournal) -> Image {
    let scopes: Vec<_> = journal
        .specs
        .iter()
        .map(|spec| spec.scope.clone())
        .collect();
    Image {
        snapshots: scopes
            .iter()
            .map(|scope| checked(journal.snapshot(scope)))
            .collect(),
        pending: scopes
            .iter()
            .map(|scope| checked(journal.pending_inference(scope)))
            .collect(),
        fences: scopes
            .iter()
            .map(|scope| checked(journal.parent_fence_receipt(scope)))
            .collect(),
        head: journal.head,
        length: journal.length,
        healthy: journal.healthy,
        journal_bytes: checked(crate::journal_lock::snapshot_bytes(&mut journal.file)),
        witness_bytes: checked(journal.witness.snapshot_bytes()),
    }
}

pub(super) fn freeze_request(source: &Source) -> CellTemporalSplitFenceRequestV1 {
    CellTemporalSplitFenceRequestV1 {
        scope: source.spec.scope.clone(),
        source_operation_id: source.last.operation_id.clone(),
        source_request_digest: checked(canonical_cell_step_request_digest_v1(
            &source.spec.definition,
            &source.last,
        )),
        migration_operation_id: id("split-original"),
        children: children(),
        expected_genesis_digest: checked(source.prepare(children())).identity(),
    }
}

#[derive(Default)]
struct Learner(usize);

impl CellUpdatePortV1 for Learner {
    fn propose(
        &mut self,
        _: &CellUpdateRequestV1,
    ) -> Result<CellUpdateOutcomeV1, CellExecutionError> {
        self.0 += 1;
        Ok(CellUpdateOutcomeV1::NoUpdate)
    }
}

#[derive(Default)]
struct Readback(usize);

impl CellInferenceReadbackPortV1 for Readback {
    fn read_feature(
        &mut self,
        _: &NeuronFeatureRequestV1,
    ) -> Result<Option<NeuronFeatureReceiptV1>, NeuronModelError> {
        self.0 += 1;
        Ok(None)
    }
}

fn update_request(spec: &TraceSpec) -> CellUpdateRequestV1 {
    let parameter = id("head.weight");
    let mut mask = b"hepta.cell.trainable-mask.v1".to_vec();
    mask.extend_from_slice(&(parameter.as_str().len() as u32).to_be_bytes());
    mask.extend_from_slice(parameter.as_str().as_bytes());
    CellUpdateRequestV1 {
        proposal_id: id("fence-update"),
        scope: spec.scope.clone(),
        base_bundle_digest: spec.definition.bundle_digest,
        source_frontier: spec.source_frontier,
        dataset_digest: d("dataset"),
        dataset_bytes: 64,
        credit_profile_digest: d("credit"),
        trainable_mask_digest: Digest32::of_bytes(&mask),
        trainable_parameters: vec![parameter],
        from_generation: spec.definition.runtime.generation,
        candidate_generation: checked(Generation::new(
            spec.definition.runtime.generation.get() + 1,
        )),
        budget: CellUpdateBudgetV1 {
            maximum_dataset_bytes: 64,
            maximum_steps: 1,
            maximum_elapsed_micros: 100,
            maximum_working_bytes: 4096,
        },
    }
}

#[test]
fn witnessed_fence_blocks_new_work_and_old_tokens_before_contact_even_after_reopen() {
    let mut source = Source::new();
    let request = freeze_request(&source);
    let chosen = checked(source.prepare(children()));
    let snapshot = checked(source.journal.snapshot(&source.spec.scope));
    let source_receipt = checked(source.journal.lookup(
        &source.spec.scope,
        &request.source_operation_id,
        request.source_request_digest,
    ));
    let query = CellHistoricalCheckpointQueryV1 {
        commit_frame_anchor: checked(source.journal.head.ok_or("source commit")),
        scope: source.spec.scope.clone(),
        operation_id: request.source_operation_id.clone(),
        semantic_request_digest: request.source_request_digest,
    };
    let next = raw_input(
        &source.spec,
        "prepared-before-fence",
        /*time*/ 13,
        &[1; 4],
    );
    let tokens: Vec<_> = (0..2)
        .map(|_| {
            checked(prepare_cell_step(
                &source.spec.definition,
                &source.journal,
                &source.encoder,
                next.clone(),
                /*now_micros*/ 13,
            ))
        })
        .collect();
    let update = update_request(&source.spec);
    let mut learner = Learner::default();
    let mut readback = Readback::default();
    assert_eq!(
        checked(propose_cell_update(
            &source.spec.definition,
            &source.journal,
            &mut learner,
            &update,
        )),
        CellUpdateOutcomeV1::NoUpdate
    );
    let old_head = source.journal.head;
    let (genesis, receipt) = checked(source.journal.fence_split_genesis(request.clone()));
    assert_eq!(genesis, chosen);
    assert_eq!(
        receipt.source_observed_anchor,
        checked(old_head.ok_or("source head"))
    );
    assert_eq!(
        receipt.fence_frame_anchor.sequence,
        receipt.source_observed_anchor.sequence + 1
    );
    assert_eq!(
        checked(source.journal.snapshot(&source.spec.scope)),
        snapshot
    );

    for (iteration, token) in tokens.into_iter().enumerate() {
        if iteration == 1 {
            drop(source.journal);
            source.journal = checked(TraceJournal::open(
                source.fixture.file("source"),
                source.fixture.witness(),
                vec![source.spec.clone()],
                /*max_records*/ 64,
            ));
        }
        let before = image(&mut source.journal);
        let encoder_calls = source.encoder.0.borrow().len();
        let model_calls = source.model.0;
        assert_eq!(
            source.journal.require_writable(&source.spec.scope),
            Err(CellExecutionError::PartitionFenced)
        );
        assert!(matches!(
            prepare_cell_step(
                &source.spec.definition,
                &source.journal,
                &source.encoder,
                next.clone(),
                /*now_micros*/ 13,
            ),
            Err(CellExecutionError::PartitionFenced)
        ));
        let admission = checked(crate::cell_inference::admission_for_step(
            &token, /*now_micros*/ 13,
        ));
        assert_eq!(
            source.journal.admit_inference(admission),
            Err(CellExecutionError::PartitionFenced)
        );
        assert!(matches!(
            infer_cell(
                token,
                &mut source.journal,
                &mut source.model,
                /*now_micros*/ 13,
            ),
            Err(CellExecutionError::PartitionFenced)
        ));
        assert_eq!(
            source.journal.record_host_queue_age(
                &source.spec.scope,
                &next.operation_id,
                d("request"),
                /*host_queue_age_micros*/ 0,
            ),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            source.journal.reset_at_frontier(
                &source.spec.scope,
                d("new-frontier"),
                /*writer_epoch*/ 99,
            ),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            source.prepare(children()),
            Err(CellExecutionError::PartitionFenced)
        );
        assert_eq!(
            propose_cell_update(
                &source.spec.definition,
                &source.journal,
                &mut learner,
                &update,
            ),
            Err(CellExecutionError::PartitionFenced)
        );
        assert!(matches!(
            recover_cell_inference(
                &source.spec.definition,
                &source.journal,
                &source.encoder,
                next.clone(),
                &mut readback,
                /*now_micros*/ 13,
            ),
            Err(CellExecutionError::PartitionFenced)
        ));
        assert_eq!(learner.0, 1);
        assert_eq!(readback.0, 0);
        assert_eq!(source.model.0, model_calls);
        assert_eq!(source.encoder.0.borrow().len(), encoder_calls);
        assert_eq!(
            checked(source.journal.lookup(
                &source.spec.scope,
                &request.source_operation_id,
                request.source_request_digest,
            )),
            source_receipt
        );
        assert!(matches!(
            checked(enter_cell_step(
                &source.spec.definition,
                &source.journal,
                &source.encoder,
                source.last.clone(),
                /*now_micros*/ 13,
            )),
            CellStepEntryV1::Replayed(_)
        ));
        let history = checked(
            source
                .journal
                .witnessed_history(std::slice::from_ref(&query)),
        );
        assert_eq!(history.checkpoints[0].partition_snapshot, snapshot);
        let mut not_a_decision = query.clone();
        not_a_decision.commit_frame_anchor = receipt.fence_frame_anchor;
        assert!(source.journal.witnessed_history(&[not_a_decision]).is_err());
        assert_eq!(
            checked(source.journal.fence_split_genesis(request.clone())),
            (genesis.clone(), receipt.clone())
        );
        assert_eq!(image(&mut source.journal), before);
    }
}

#[test]
fn conflicting_freeze_selections_do_not_append_or_replace_a_fence() {
    let mut source = Source::new();
    let request = freeze_request(&source);
    let mut wrong_first = request.clone();
    wrong_first.expected_genesis_digest = d("different-first-selection");
    let before = image(&mut source.journal);
    assert_eq!(
        source.journal.fence_split_genesis(wrong_first),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(image(&mut source.journal), before);
    checked(source.journal.fence_split_genesis(request.clone()));
    let before = image(&mut source.journal);
    type Change = fn(&mut CellTemporalSplitFenceRequestV1);
    let changes: &[(&str, Change)] = &[
        ("migration operation", |r| {
            r.migration_operation_id = id("another-migration")
        }),
        ("source operation", |r| {
            r.source_operation_id = id("another-source")
        }),
        ("source request", |r| {
            r.source_request_digest = d("another-request")
        }),
        ("expected identity", |r| {
            r.expected_genesis_digest = d("another-genesis")
        }),
        ("child order", |r| r.children.swap(0, 1)),
        ("local coordinate order", |r| {
            r.children[0].indices.reverse()
        }),
        ("complete child definition", |r| {
            r.children[0].partition.definition.bundle_digest = d("another-child")
        }),
    ];
    for (name, change) in changes {
        let mut altered = request.clone();
        change(&mut altered);
        assert!(
            source.journal.fence_split_genesis(altered).is_err(),
            "{name}"
        );
        assert_eq!(image(&mut source.journal), before, "{name}");
    }
}

#[test]
fn pending_or_advanced_source_cannot_freeze_an_old_selection() {
    for queue_age in [None, Some(0)] {
        let mut source = Source::new();
        let request = freeze_request(&source);
        let next = raw_input(
            &source.spec,
            "pending-before-fence",
            /*time*/ 13,
            &[1; 4],
        );
        let token = checked(prepare_cell_step(
            &source.spec.definition,
            &source.journal,
            &source.encoder,
            next,
            /*now_micros*/ 13,
        ));
        let mut admission = checked(crate::cell_inference::admission_for_step(
            &token, /*now_micros*/ 13,
        ));
        admission.host_queue_age_micros = queue_age;
        checked(source.journal.admit_inference(admission));
        let before = image(&mut source.journal);
        assert_eq!(
            source.journal.fence_split_genesis(request),
            Err(CellExecutionError::InferencePending)
        );
        assert_eq!(image(&mut source.journal), before);
    }
    let mut source = Source::new();
    let old_request = freeze_request(&source);
    let old_genesis = checked(source.prepare(children()));
    let next = raw_input(
        &source.spec,
        "advanced-before-fence",
        /*time*/ 13,
        &[1; 4],
    );
    commit(
        &mut source.journal,
        &source.spec.definition,
        &source.encoder,
        &mut source.model,
        next,
    );
    let before = image(&mut source.journal);
    assert_eq!(
        source.journal.fence_split_genesis(old_request),
        Err(CellExecutionError::CommitConflict)
    );
    assert_eq!(image(&mut source.journal), before);
    // The older API deliberately remains a shadow export. Its original child
    // state can still be opened after the unfenced parent has advanced.
    let target = Fixture::new();
    let shadow = checked(TraceJournal::open_with_split_genesis(
        target.file("children"),
        target.witness(),
        old_genesis,
        /*max_records*/ 64,
    ));
    let child = checked(shadow.snapshot(&children()[0].partition.scope))
        .checkpoint
        .unwrap_or_else(|| panic!("missing child"));
    let parent = checked(source.journal.snapshot(&source.spec.scope))
        .checkpoint
        .unwrap_or_else(|| panic!("missing parent"));
    assert_eq!(child.trace_q61(), &[8, 2]);
    assert_ne!(
        child.trace_q61(),
        &[parent.trace_q61()[2], parent.trace_q61()[0]]
    );
}

#[path = "cell_parent_fence_population_tests.rs"]
mod population;

#[path = "cell_parent_fence_process_tests.rs"]
mod process;
