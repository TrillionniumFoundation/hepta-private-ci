//! Cell/kernel integration controls. Snapshot corruption is confined to this
//! kernel child test module; production checkpoint fields remain private.

use std::cell::Cell;

use super::*;
use crate::cell::CellPreparationModeV1;
use crate::cell::prepare_from_snapshot;
use crate::cell_test_support::Encoder;
use crate::cell_test_support::Model;
use crate::cell_test_support::RecordedControl;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use crate::cell_test_support::definition;
use crate::cell_test_support::id;
use crate::cell_test_support::input;
use crate::cell_test_support::owner;
use crate::cell_test_support::proposal;
use crate::cell_test_support::scope;
use crate::*;
use pretty_assertions::assert_eq;

struct CountingEncoder(Cell<usize>);

impl CellInputEncoderV1 for CountingEncoder {
    fn encode(
        &self,
        request: &CellEncodingRequestV1<'_>,
    ) -> Result<CellEncodedInputV1, CellExecutionError> {
        self.0.set(self.0.get() + 1);
        Encoder.encode(request)
    }
}

#[test]
fn cell_preflight_rejects_stale_time_and_objective_before_encoding_or_dispatch() {
    let mut observations = Vec::new();
    for case in ["older", "equal", "objective"] {
        let mut owner = owner(&["run1"]);
        let first = proposal(&mut owner, input("run1"));
        checked(commit_cell_step(&mut owner, first, /*now_micros*/ 13));
        let before = checked(owner.snapshot(&scope("run1")));
        let encoder = CountingEncoder(Cell::new(0));
        let mut model = Model {
            calls: 0,
            latency: 20,
        };
        let mut request = input("run1");
        request.operation_id = id("successor");
        match case {
            "older" => request.monotonic_micros = 9,
            "equal" => request.monotonic_micros = 10,
            "objective" => {
                request.monotonic_micros = 20;
                request.objective_digest = d("other-objective");
            }
            _ => unreachable!(),
        }
        let result = prepare_cell_step(
            &definition(),
            &owner,
            &encoder,
            request,
            /*now_micros*/ 20,
        )
        .and_then(|prepared| infer_cell(prepared, &mut owner, &mut model, /*now_micros*/ 21))
        .and_then(|inferred| decide_cell(inferred, /*now_micros*/ 22))
        .map(|_| ());
        observations.push((
            case,
            result,
            encoder.0.get(),
            model.calls,
            checked(owner.pending_inference(&scope("run1"))).is_some(),
            checked(owner.snapshot(&scope("run1"))) == before,
        ));
    }
    assert_eq!(
        observations,
        ["older", "equal", "objective"]
            .into_iter()
            .map(|case| (
                case,
                Err(CellExecutionError::StateTransitionRejected),
                0,
                0,
                false,
                true,
            ))
            .collect::<Vec<_>>(),
    );
}

#[test]
fn cell_preflight_rejects_incompatible_or_exhausted_checkpoint_before_encoding() {
    let mut observations = Vec::new();
    for case in [
        "scope",
        "objective",
        "body",
        "config",
        "corrupt",
        "sequence",
    ] {
        let mut owner = owner(&["run1"]);
        let first = proposal(&mut owner, input("run1"));
        checked(commit_cell_step(&mut owner, first, /*now_micros*/ 13));
        let before = checked(owner.snapshot(&scope("run1")));
        let mut snapshot = before.clone();
        let checkpoint = match snapshot.checkpoint.as_mut() {
            Some(checkpoint) => checkpoint,
            None => panic!("first commit must retain its checkpoint"),
        };
        match case {
            "scope" => checkpoint.scope = d("other-scope"),
            "objective" => checkpoint.objective = d("other-objective"),
            "body" => checkpoint.body = d("other-body"),
            "config" => checkpoint.config = d("other-config"),
            "corrupt" => {}
            "sequence" => checkpoint.sequence = u64::MAX,
            _ => unreachable!(),
        }
        checkpoint.digest = if case == "corrupt" {
            Digest32::ZERO
        } else {
            checkpoint.calculate_digest()
        };
        let encoder = CountingEncoder(Cell::new(0));
        let mut model = Model {
            calls: 0,
            latency: 20,
        };
        let mut request = input("run1");
        request.operation_id = id("successor");
        request.monotonic_micros = 20;
        let result = prepare_from_snapshot(
            &definition(),
            snapshot,
            &encoder,
            request,
            /*now_micros*/ 20,
            CellPreparationModeV1::Fresh,
        )
        .and_then(|prepared| infer_cell(prepared, &mut owner, &mut model, /*now_micros*/ 21))
        .map(|_| ());
        observations.push((
            case,
            result,
            encoder.0.get(),
            model.calls,
            checked(owner.pending_inference(&scope("run1"))).is_some(),
            checked(owner.snapshot(&scope("run1"))) == before,
        ));
    }
    assert_eq!(
        observations,
        [
            "scope",
            "objective",
            "body",
            "config",
            "corrupt",
            "sequence"
        ]
        .into_iter()
        .map(|case| (
            case,
            Err(if case == "sequence" {
                CellExecutionError::CapacityExceeded
            } else {
                CellExecutionError::StateTransitionRejected
            }),
            0,
            0,
            false,
            true,
        ))
        .collect::<Vec<_>>(),
    );
}

#[test]
fn cell_preflight_preserves_legal_successor_readback_and_exact_replay() {
    let mut owner = owner(&["run1"]);
    let first = proposal(&mut owner, input("run1"));
    checked(commit_cell_step(&mut owner, first, /*now_micros*/ 13));
    let encoder = CountingEncoder(Cell::new(0));
    let mut control = RecordedControl::new();
    let mut request = input("run1");
    request.operation_id = id("successor");
    request.monotonic_micros = 20;
    let prepared = checked(prepare_cell_step(
        &definition(),
        &owner,
        &encoder,
        request.clone(),
        /*now_micros*/ 20,
    ));
    let mut samples = 0;
    drop(checked(infer_cell_with_clock(
        prepared,
        &mut owner,
        &mut control,
        || {
            let time = [21, 24][samples];
            samples += 1;
            time
        },
    )));
    let pending = checked(owner.pending_inference(&scope("run1")));
    let recovered = checked(recover_cell_inference(
        &definition(),
        &owner,
        &encoder,
        request.clone(),
        &mut control,
        /*now_micros*/ 30,
    ));
    assert_eq!(checked(owner.pending_inference(&scope("run1"))), pending);
    let proposal = checked(decide_cell(recovered, /*now_micros*/ 31));
    let receipt = checked(commit_cell_step(
        &mut owner, proposal, /*now_micros*/ 32,
    ));
    let replay = checked(enter_cell_step(
        &definition(),
        &owner,
        &encoder,
        request,
        /*now_micros*/ 40,
    ));
    assert!(matches!(replay, CellStepEntryV1::Replayed(actual) if *actual == receipt));
    let snapshot = checked(owner.snapshot(&scope("run1")));
    assert_eq!(
        (
            encoder.0.get(),
            control.executions,
            control.reads,
            samples,
            snapshot.checkpoint.as_ref().map(SparseCheckpoint::sequence),
            receipt.cost.queue_age_micros
        ),
        (2, 1, 1, 2, Some(2), 6),
    );
    assert_eq!(checked(owner.pending_inference(&scope("run1"))), None);
}
