use super::*;
use pretty_assertions::assert_eq;

const FIRST: CellTemporalMemSlotV1 = CellTemporalMemSlotV1::First;
const LATEST: CellTemporalMemSlotV1 = CellTemporalMemSlotV1::Latest;

fn consume(
    owner: &mut Journal,
    model: &mut RecordedModel,
    seen: &CellTemporalMemObservationV1,
    slot: CellTemporalMemSlotV1,
    name: &str,
    time: u64,
) -> (CellStepInputV1, CellDecisionReceiptV1) {
    let mut input = request(name, time, /*observation*/ 0);
    input.observation = checked(owner.temporal_mem_observation(seen, slot));
    let inferred =
        checked(owner.infer_temporal_mem_with_clock(seen, slot, input.clone(), model, || time));
    let proposal = checked(decide_cell(inferred, time + 1));
    (input, checked(commit_cell_step(owner, proposal, time + 2)))
}

#[test]
fn a_hold_after_equal_zero_rewrite_preserves_two_distinct_writers_across_recovery() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let trace = initialize(&mut owner, &mut model);
    let first = write(&mut owner, "first", CellMemActionV1::Write(0));
    let a = owner.head;
    let second = write(&mut owner, "equal", CellMemActionV1::Write(0));
    let b = owner.head;
    let held = write(&mut owner, "held", CellMemActionV1::Hold);
    let before = checked(pair(&owner, &trace, &held));
    let (query, receipt) = consume(
        &mut owner,
        &mut model,
        &before,
        FIRST,
        "read-first",
        /*time*/ 20,
    );
    let end1 = owner.head;
    let after = checked(pair(&owner, &receipt, &held));
    let (next, following) = consume(
        &mut owner,
        &mut model,
        &after,
        LATEST,
        "read-latest",
        /*time*/ 30,
    );
    let end2 = owner.head;
    let queries = [(&next, LATEST), (&query, FIRST)];
    write(&mut owner, "later", CellMemActionV1::Write(0));
    let head = owner.head;
    let found = checked(owner.witnessed_temporal_mem_uses(&queries));
    assert_eq!(found.len(), 2);
    for (line, origin, anchor, commit, checkpoint, decision) in [
        (&found[0], second, b, end2, after, following),
        (&found[1], first, a, end1, before, receipt),
    ] {
        assert_eq!(line.write.operation_digest, origin.digest());
        assert_eq!(line.evidence.source, checkpoint);
        assert_eq!(
            line.evidence.source.memory.receipt.operation_digest,
            held.digest()
        );
        assert_eq!(line.evidence.receipt, decision);
        assert_eq!(Some(line.write_anchor), anchor);
        assert_eq!(Some(line.commit_anchor), commit);
        assert_eq!(Some(line.evidence.observed_at), head);
    }
    drop(owner);
    let mut owner = bound_owner(&fixture);
    assert_eq!(checked(owner.witnessed_temporal_mem_uses(&queries)), found);
    assert_eq!(owner.head, head);
    assert_eq!((model.calls, model.reads), (3, 0));
}

#[test]
fn reset_and_frontier_reuse_of_same_value_and_epoch_never_restore_the_old_writer() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let mut trace = initialize(&mut owner, &mut model);
    let mut history = Vec::new();
    for (i, name) in ["past", "reset", "frontier"].into_iter().enumerate() {
        if i == 1 {
            write(&mut owner, "clear", CellMemActionV1::Reset);
        }
        if i == 2 {
            checked(owner.reset_mem_at_frontier(
                &mem_spec().scope,
                d("frontier"),
                /*epoch*/ 2,
            ));
        }
        let origin = write(&mut owner, name, CellMemActionV1::Write(-1));
        let anchor = owner.head;
        let seen = checked(pair(&owner, &trace, &origin));
        let (query, committed) = consume(
            &mut owner,
            &mut model,
            &seen,
            FIRST,
            &format!("from-{name}"),
            20 + 10 * i as u64,
        );
        history.push((query, anchor, origin));
        trace = committed;
    }
    drop(owner);
    let mut owner = bound_owner(&fixture);
    let queries: Vec<_> = history.iter().map(|(input, _, _)| (input, FIRST)).collect();
    let result = checked(owner.witnessed_temporal_mem_uses(&queries));
    assert_eq!(result.len(), 3);
    for (item, (_, anchor, origin)) in result.iter().zip(&history) {
        assert_eq!(Some(item.write_anchor), *anchor);
        assert_eq!(item.write.operation_digest, origin.digest());
    }
    assert_eq!(
        result[0].write.after.checkpoint,
        result[2].write.after.checkpoint
    );
    assert_ne!(
        result[0].write.after.writer_epoch,
        result[2].write.after.writer_epoch
    );
}

#[test]
fn invalid_duplicate_over_budget_and_pending_queries_cannot_return_a_partial_result() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let trace = initialize(&mut owner, &mut model);
    let origin = write(&mut owner, "write", CellMemActionV1::Write(7));
    let before = checked(pair(&owner, &trace, &origin));
    let (query, receipt) = consume(
        &mut owner, &mut model, &before, FIRST, "read", /*time*/ 20,
    );
    let seen = checked(pair(&owner, &receipt, &origin));
    let mut next = request("pending", /*time*/ 30, /*observation*/ 0);
    next.observation = checked(owner.temporal_mem_observation(&seen, LATEST));
    drop(checked(owner.infer_temporal_mem_with_clock(
        &seen,
        LATEST,
        next.clone(),
        &mut model,
        || 30,
    )));
    let head = owner.head;
    let valid = (&query, FIRST);
    assert_eq!(
        owner.witnessed_temporal_mem_uses(&[]),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(
        owner.witnessed_temporal_mem_uses(&[valid; 65]),
        Err(CellExecutionError::CapacityExceeded)
    );
    assert_eq!(
        owner.witnessed_temporal_mem_uses(&[valid, valid]),
        Err(CellExecutionError::OperationConflict)
    );
    assert_eq!(
        owner.witnessed_temporal_mem_uses(&[valid, (&next, LATEST)]),
        Err(CellExecutionError::InferencePending)
    );
    let mut unknown = next;
    unknown.operation_id = id("unknown");
    assert_eq!(
        owner.witnessed_temporal_mem_uses(&[valid, (&unknown, LATEST)]),
        Err(CellExecutionError::OperationConflict)
    );
    let result = checked(owner.witnessed_temporal_mem_uses(&[valid]));
    assert_eq!(result[0].evidence.receipt, receipt);
    assert_eq!(owner.head, head);
    assert!(owner.healthy);
}

#[path = "cell_temporal_forecast_tests.rs"]
mod forecast;
