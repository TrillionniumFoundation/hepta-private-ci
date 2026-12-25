use super::*;
use crate::PlasticityTrustRegionV1;
use crate::TemporalCreditArmV1;
use crate::TemporalSplitV1;
use codex_hepta_types::AuthorityPosture;
use pretty_assertions::assert_eq;

const ROUTED: TemporalCreditArmV1 = TemporalCreditArmV1::Routed;
const FOUR: i32 = 4 << 24;

fn series(
    owner: &mut Journal,
    model: &mut RecordedModel,
    values: &[i32],
) -> (Vec<CellStepInputV1>, Vec<JournalAnchor>) {
    let mut trace = initialize(owner, model);
    let mut inputs = Vec::new();
    let mut commits = Vec::new();
    for (i, &value) in values.iter().enumerate() {
        let writer = write(owner, &format!("value-{i}"), CellMemActionV1::Write(value));
        let seen = checked(pair(owner, &trace, &writer));
        let (query, committed) = consume(
            owner,
            model,
            &seen,
            LATEST,
            &format!("consume-{i}"),
            20 + i as u64 * 10,
        );
        inputs.push(query);
        commits.push(checked(owner.head.ok_or("head")));
        trace = committed;
    }
    (inputs, commits)
}

fn plan(first: JournalAnchor, cutoff: JournalAnchor) -> CellTemporalForecastPlanV1 {
    CellTemporalForecastPlanV1 {
        first,
        cutoff,
        split: TemporalSplitV1::Training,
        maximum_feedback_frames: cutoff.sequence - first.sequence,
        decay_per_frame_q24: Q,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q / 2,
            maximum_group_delta_q24: Q,
            maximum_global_l1_q24: 2 * Q,
        },
    }
}

#[test]
fn exact_residual_gradient_counts_each_committed_successor_once_and_withholds_last() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (inputs, anchors) = series(&mut owner, &mut model, &[FOUR, FOUR, FOUR]);
    let batch: Vec<_> = inputs.iter().collect();
    let interval = plan(anchors[0], anchors[2]);
    let r = checked(owner.preview_temporal_forecast(&batch, interval, ROUTED));
    assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(
        (
            r.matched_feedback_count,
            r.unobserved_action_count,
            r.expired_feedback_count
        ),
        (2, 1, 0)
    );
    // Each pair has (1/2,1/2) eligibility and modulator 1/4, at rate 1/2.
    assert_eq!(r.group_deltas[0].group_id, id("forecast-memory"));
    assert_eq!(r.group_deltas[1].group_id, id("forecast-trace"));
    assert_eq!(
        [r.group_deltas[0].delta_q24, r.group_deltas[1].delta_q24],
        [Q / 8, Q / 8]
    );
    let none = checked(owner.preview_temporal_forecast(
        &batch,
        interval,
        TemporalCreditArmV1::NoEligibility,
    ));
    assert!(none.group_deltas.iter().all(|g| g.delta_q24 == 0));
    let expired = checked(owner.preview_temporal_forecast(
        &batch,
        CellTemporalForecastPlanV1 {
            maximum_feedback_frames: 0,
            ..interval
        },
        ROUTED,
    ));
    assert_eq!(
        (
            expired.matched_feedback_count,
            expired.expired_feedback_count
        ),
        (0, 2)
    );
    assert!(expired.group_deltas.iter().all(|g| g.delta_q24 == 0));
    let head = owner.head;
    drop(owner);
    let mut owner = bound_owner(&fixture);
    assert_eq!(
        checked(owner.preview_temporal_forecast(&batch, interval, ROUTED)),
        r
    );
    assert_eq!(owner.head, head);
    assert_eq!((model.calls, model.reads), (4, 0));
}

#[test]
fn earlier_training_key_and_deltas_survive_a_later_negative_target_and_reset() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (inputs, anchors) = series(&mut owner, &mut model, &[FOUR, FOUR]);
    let first = plan(anchors[0], anchors[1]);
    let mut batch: Vec<_> = inputs.iter().collect();
    let r = checked(owner.preview_temporal_forecast(&batch, first, ROUTED));
    let prior = checked(owner.witnessed_temporal_mem_use(&inputs[1], LATEST));
    let writer = write(&mut owner, "negative", CellMemActionV1::Write(-FOUR));
    let seen = checked(pair(&owner, &prior.receipt, &writer));
    let (query, _) = consume(
        &mut owner, &mut model, &seen, LATEST, "after", /*time*/ 40,
    );
    batch.push(&query);
    let last = checked(owner.head.ok_or("last"));
    assert_eq!(
        owner.preview_temporal_forecast(&batch, first, ROUTED),
        Err(CellExecutionError::OperationConflict)
    );
    let complete = checked(owner.preview_temporal_forecast(&batch, plan(anchors[0], last), ROUTED));
    assert_eq!(complete.matched_feedback_count, 2);
    assert!(complete.group_deltas.iter().all(|g| g.delta_q24 == 0));
    assert_ne!(complete.causal_training_digest, r.causal_training_digest);
    write(&mut owner, "reset", CellMemActionV1::Reset);
    drop(owner);
    let mut owner = bound_owner(&fixture);
    assert_eq!(
        checked(owner.preview_temporal_forecast(&batch[..2], first, ROUTED)),
        r
    );
}

#[test]
fn skip_reorder_wrong_anchor_and_frozen_evaluation_are_rejected() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (inputs, a) = series(&mut owner, &mut model, &[FOUR, FOUR, -FOUR, FOUR]);
    let view = plan(a[0], a[3]);
    let full: Vec<_> = inputs.iter().collect();
    let gap = [&inputs[0], &inputs[2], &inputs[3]];
    let swap = [&inputs[0], &inputs[2], &inputs[1], &inputs[3]];
    for ids in [gap.as_slice(), swap.as_slice()] {
        assert_eq!(
            owner.preview_temporal_forecast(ids, view, ROUTED),
            Err(CellExecutionError::OperationConflict)
        );
    }
    let mut wrong = view;
    wrong.first.checkpoint_digest = a[1].checkpoint_digest;
    assert_eq!(
        owner.preview_temporal_forecast(&full, wrong, ROUTED),
        Err(CellExecutionError::OperationConflict)
    );
    let frozen = CellTemporalForecastPlanV1 {
        split: TemporalSplitV1::FrozenEvaluation,
        ..view
    };
    assert_eq!(
        owner.preview_temporal_forecast(&full, frozen, ROUTED),
        Err(CellExecutionError::InvalidInput)
    );
    assert!(owner.healthy);
}

#[test]
fn hidden_memory_operation_or_host_reset_cannot_supply_a_label() {
    for name in ["hold", "reset", "frontier", "overwrite"] {
        let fixture = Fixture::new();
        let mut owner = bound_owner(&fixture);
        let mut model = RecordedModel::default();
        let (inputs, a) = series(&mut owner, &mut model, &[FOUR]);
        let prior = checked(owner.witnessed_temporal_mem_use(&inputs[0], LATEST));
        if name == "frontier" {
            checked(owner.reset_mem_at_frontier(&mem_spec().scope, d("new"), /*epoch*/ 2));
        } else {
            let action = match name {
                "hold" => CellMemActionV1::Hold,
                "reset" => CellMemActionV1::Reset,
                _ => CellMemActionV1::Write(FOUR),
            };
            write(&mut owner, "unreported", action);
        }
        let writer = write(&mut owner, "next", CellMemActionV1::Write(FOUR));
        let seen = checked(pair(&owner, &prior.receipt, &writer));
        let (query, _) = consume(
            &mut owner, &mut model, &seen, LATEST, "after", /*time*/ 30,
        );
        let view = plan(a[0], checked(owner.head.ok_or("last")));
        assert_eq!(
            owner.preview_temporal_forecast(&[&inputs[0], &query], view, ROUTED),
            Err(CellExecutionError::OperationConflict)
        );
        assert!(owner.healthy);
    }
}

#[test]
fn already_admitted_target_committing_later_is_not_new_feedback() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let trace = initialize(&mut owner, &mut model);
    let first = write(&mut owner, "initial", CellMemActionV1::Write(FOUR));
    let seen = checked(pair(&owner, &trace, &first));
    let query = observation(&owner, &seen);
    let inferred = checked(owner.infer_temporal_mem_with_clock(
        &seen,
        LATEST,
        query.clone(),
        &mut model,
        || 20,
    ));
    let snapshot = checked(owner.mem_snapshot(&mem_spec().scope));
    let early = CellMemStepInputV1 {
        operation_id: id("early"),
        macro_sequence: snapshot.checkpoint.macro_sequence() + 1,
        snapshot,
        action: CellMemActionV1::Write(-FOUR),
    };
    let CellMemStepEntryV1::Ready(prepared) = checked(owner.prepare_mem(early.clone())) else {
        panic!("unexpected duplicate");
    };
    let token = checked(owner.admit_mem(*prepared));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 21));
    let receipt = checked(commit_cell_step(
        &mut owner, proposed, /*now_micros*/ 22,
    ));
    let start = checked(owner.head.ok_or("first"));
    let returned = checked(run_cell_mem(token, &mut LiteralPort::default()));
    checked(owner.commit_mem(returned));
    let after = checked(pair(&owner, &receipt, &early));
    let (last, _) = consume(
        &mut owner, &mut model, &after, LATEST, "final", /*time*/ 30,
    );
    let view = plan(start, checked(owner.head.ok_or("last")));
    let history = checked(owner.witnessed_temporal_mem_uses(&[(&query, LATEST), (&last, LATEST)]));
    assert!(history[1].write_admission_anchor.sequence < start.sequence);
    assert!(history[1].write_anchor.sequence > start.sequence);
    let pair = [&query, &last];
    assert_eq!(
        owner.preview_temporal_forecast(&pair, view, ROUTED),
        Err(CellExecutionError::OperationConflict)
    );
    assert!(owner.healthy);
}

#[path = "cell_forecast_native_tests.rs"]
mod native;
