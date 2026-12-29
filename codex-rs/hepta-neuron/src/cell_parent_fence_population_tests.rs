use super::*;
use pretty_assertions::assert_eq;

#[test]
fn other_partition_pending_capacity_and_later_shared_heads_do_not_change_the_freeze() {
    for max_records in [4, 8] {
        let fixture = Fixture::new();
        let parent = spec("parent", /*width*/ 4, /*generation*/ 1);
        let other = spec("other", /*width*/ 2, /*generation*/ 1);
        let specs = vec![parent.clone(), other.clone()];
        let mut journal = checked(TraceJournal::open(
            fixture.file("source"),
            fixture.witness(),
            specs.clone(),
            max_records,
        ));
        let encoder = RawEncoder::default();
        let mut model = Echo::default();
        let input = raw_input(&parent, "parent-initial", /*time*/ 10, &[2, -2, 8, -8]);
        let source_request = checked(canonical_cell_step_request_digest_v1(
            &parent.definition,
            &input,
        ));
        commit(
            &mut journal,
            &parent.definition,
            &encoder,
            &mut model,
            input.clone(),
        );
        let parent_snapshot = checked(journal.snapshot(&parent.scope));
        let prior_choice = checked(journal.prepare_split_genesis(
            &parent.scope,
            &input.operation_id,
            source_request,
            id("cohort-freeze"),
            children(),
        ));
        let other_input = raw_input(&other, "other-pending", /*time*/ 20, &[1; 2]);
        let prepared = checked(prepare_cell_step(
            &other.definition,
            &journal,
            &encoder,
            other_input,
            /*now_micros*/ 20,
        ));
        let inferred = checked(infer_cell(
            prepared,
            &mut journal,
            &mut model,
            /*now_micros*/ 20,
        ));
        let chosen = checked(journal.prepare_split_genesis(
            &parent.scope,
            &input.operation_id,
            source_request,
            id("cohort-freeze"),
            children(),
        ));
        let request = CellTemporalSplitFenceRequestV1 {
            scope: parent.scope.clone(),
            source_operation_id: input.operation_id,
            source_request_digest: source_request,
            migration_operation_id: id("cohort-freeze"),
            children: children(),
            expected_genesis_digest: chosen.identity(),
        };
        let before = image(&mut journal);
        let mut stale_selection = request.clone();
        stale_selection.expected_genesis_digest = prior_choice.identity();
        assert_ne!(prior_choice.identity(), chosen.identity());
        assert_eq!(
            journal.fence_split_genesis(stale_selection),
            Err(CellExecutionError::CommitConflict)
        );
        assert_eq!(image(&mut journal), before);
        if max_records == 4 {
            assert_eq!(
                journal.fence_split_genesis(request),
                Err(CellExecutionError::CapacityExceeded)
            );
            assert_eq!(image(&mut journal), before);
            checked(commit_cell_step(
                &mut journal,
                checked(decide_cell(inferred, /*now_micros*/ 20)),
                /*now_micros*/ 20,
            ));
            assert_eq!(checked(journal.parent_fence_receipt(&parent.scope)), None);
            checked(journal.require_writable(&parent.scope));
            continue;
        }
        let frozen = checked(journal.fence_split_genesis(request.clone()));
        assert_eq!(frozen.0, chosen);
        checked(commit_cell_step(
            &mut journal,
            checked(decide_cell(inferred, /*now_micros*/ 20)),
            /*now_micros*/ 20,
        ));
        assert_ne!(journal.head, Some(frozen.1.fence_frame_anchor));
        let before_retry = image(&mut journal);
        assert_eq!(
            checked(journal.fence_split_genesis(request.clone())),
            frozen
        );
        assert_eq!(image(&mut journal), before_retry);
        drop(journal);
        let mut journal = checked(TraceJournal::open(
            fixture.file("source"),
            fixture.witness(),
            specs,
            max_records,
        ));
        assert_eq!(image(&mut journal), before_retry);
        commit(
            &mut journal,
            &other.definition,
            &encoder,
            &mut model,
            raw_input(&other, "other-after-cold-open", /*time*/ 30, &[2; 2]),
        );
        let after_other = image(&mut journal);
        assert_eq!(checked(journal.fence_split_genesis(request)), frozen);
        assert_eq!(image(&mut journal), after_other);
        assert_eq!(checked(journal.snapshot(&parent.scope)), parent_snapshot);
        assert_eq!(
            journal.require_writable(&parent.scope),
            Err(CellExecutionError::PartitionFenced)
        );
        checked(journal.require_writable(&other.scope));
    }
}

#[test]
fn population_can_fence_a_genesis_source_and_cold_retry_after_its_sibling_advances() {
    let source = Source::new();
    let original = checked(source.prepare(children()));
    let specs: Vec<_> = children()
        .into_iter()
        .map(|child| child.partition)
        .collect();
    let fixture = Fixture::new();
    let mut run = checked(TraceRun::open_with_split_genesis(
        fixture.file("children"),
        fixture.witness(),
        original.clone(),
        /*max_records*/ 64,
    ));
    let encoder = RawEncoder::default();
    let mut model = Echo::default();
    let input = raw_input(&specs[0], "child-source", /*time*/ 13, &[1, 3]);
    let decision = checked(run.step(&encoder, &mut model, input.clone(), || 13));
    let snapshot = checked(run.snapshot(&specs[0].scope));
    let next = raw_input(&specs[0], "old-child-token", /*time*/ 14, &[1, 3]);
    let pending =
        match checked(run.prepare_deferred_step(&encoder, next.clone(), /*now_micros*/ 14)) {
            CellDeferredPreparationV1::Ready(step) => *step,
            CellDeferredPreparationV1::Replayed(_) => panic!("expected unadmitted token"),
        };
    let grandchildren: Vec<_> = ["grand-a", "grand-b"]
        .into_iter()
        .enumerate()
        .map(|(index, name)| {
            let mut partition = spec(name, /*width*/ 1, /*generation*/ 3);
            partition
                .definition
                .candidates
                .retain(|candidate| candidate.kind == CellCandidateKindV1::Abstain);
            partition.definition.candidates[0].activation_index = 0;
            CellTemporalSplitChildV1 {
                partition,
                indices: vec![index],
            }
        })
        .collect();
    let source_request = checked(canonical_cell_step_request_digest_v1(
        &specs[0].definition,
        &input,
    ));
    let chosen = checked(run.prepare_split_genesis(
        &specs[0].scope,
        &input.operation_id,
        source_request,
        id("split-child"),
        grandchildren.clone(),
    ));
    let request = CellTemporalSplitFenceRequestV1 {
        scope: specs[0].scope.clone(),
        source_operation_id: input.operation_id.clone(),
        source_request_digest: source_request,
        migration_operation_id: id("split-child"),
        children: grandchildren.clone(),
        expected_genesis_digest: chosen.identity(),
    };
    let frozen = checked(run.fence_split_genesis(request.clone()));
    assert_eq!(frozen.0, chosen);
    assert_eq!(checked(run.snapshot(&specs[0].scope)), snapshot);
    let calls = (encoder.0.borrow().len(), model.0);
    assert!(matches!(
        run.admit_deferred_step(pending, /*now_micros*/ 14),
        Err(CellExecutionError::PartitionFenced)
    ));
    assert!(matches!(
        run.prepare_deferred_step(&encoder, next, /*now_micros*/ 14),
        Err(CellExecutionError::PartitionFenced)
    ));
    assert_eq!(
        run.reset_at_frontier(&specs[0].scope, d("new-frontier"), /*writer_epoch*/ 99),
        Err(CellExecutionError::PartitionFenced)
    );
    assert_eq!(
        run.prepare_split_genesis(
            &specs[0].scope,
            &input.operation_id,
            source_request,
            id("split-child"),
            grandchildren,
        ),
        Err(CellExecutionError::PartitionFenced)
    );
    assert_eq!(
        checked(run.step(&encoder, &mut model, input, || 14)),
        decision
    );
    assert_eq!((encoder.0.borrow().len(), model.0), calls);
    checked(run.step(
        &encoder,
        &mut model,
        raw_input(&specs[1], "sibling-advance", /*time*/ 14, &[-1, -3]),
        || 14,
    ));
    assert_eq!(checked(run.fence_split_genesis(request.clone())), frozen);
    drop(run);
    let mut run = checked(TraceRun::reopen_with_split_genesis(
        fixture.file("children"),
        fixture.witness(),
        source.spec,
        specs.clone(),
        original.identity(),
        /*max_records*/ 64,
    ));
    assert_eq!(checked(run.snapshot(&specs[0].scope)), snapshot);
    assert_eq!(
        checked(run.parent_fence_receipt(&specs[0].scope)),
        Some(frozen.1.clone())
    );
    assert_eq!(checked(run.fence_split_genesis(request)), frozen);
    assert_eq!(
        run.step(
            &encoder,
            &mut model,
            raw_input(
                &specs[0],
                "blocked-after-cold-open",
                /*time*/ 15,
                &[1, 3]
            ),
            || 15
        ),
        Err(CellExecutionError::PartitionFenced)
    );
    checked(run.step(
        &encoder,
        &mut model,
        raw_input(
            &specs[1],
            "sibling-cold-advance",
            /*time*/ 15,
            &[-1, -3],
        ),
        || 15,
    ));
}
