use super::*;
use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;
use std::cell::Cell;
use std::cell::RefCell;

use crate::WorkCancellationV1;
use crate::WorldModelSampleV1;
use crate::fit_joint_transition_model;

thread_local! {
    static CALLS: Cell<usize> = const { Cell::new(0) };
    static FAULT: Cell<Option<Fault>> = const { Cell::new(None) };
    static CANCEL: RefCell<Option<(usize, WorkCancellationV1)>> = const { RefCell::new(None) };
}

#[derive(Clone, Copy)]
enum Fault {
    Request,
    Count,
    Completion,
    Length,
}

fn counted(source: &[u8], output: &mut [u8], workspace: &mut [u8]) -> Result<u32, NativeAbiError> {
    CALLS.set(CALLS.get() + 1);
    let written = codex_utils_hia_native::joint_action_table_owner(source, output, workspace)?;
    CANCEL.with_borrow(|request| {
        if let Some((ordinal, cancellation)) = request
            && *ordinal == CALLS.get()
        {
            cancellation.cancel();
        }
    });
    match FAULT.get() {
        Some(Fault::Request) => output[0] ^= 1,
        Some(Fault::Count) => output[104] ^= 1,
        Some(Fault::Completion) => output[72..80].copy_from_slice(&5_u64.to_le_bytes()),
        Some(Fault::Length) => return Ok(written - 1),
        None => {}
    }
    Ok(written)
}

fn id(value: &str) -> StableId {
    StableId::new(value).unwrap()
}

fn fixture() -> (
    JointWorldModelV1,
    FrozenJointEntropicTargetV1,
    Vec<StableId>,
) {
    let actions: Vec<_> = (0..64)
        .map(|index| id(&format!("action-{index}")))
        .collect();
    let samples = actions
        .iter()
        .enumerate()
        .map(|(index, action)| WorldModelSampleV1 {
            sample_id: id(&format!("sample-{index}")),
            state_id: id("state"),
            action_id: action.clone(),
            next_state_id: id("next"),
            outcome: FixedQ32::from_raw(index as i64),
            evidence_digest: Digest32::of_bytes(format!("evidence-{index}").as_bytes()),
        })
        .collect();
    let model =
        fit_joint_transition_model(id("model"), Digest32::of_bytes(b"dataset"), samples).unwrap();
    let target = FrozenJointEntropicTargetV1::new(
        id("target"),
        Digest32::of_bytes(b"net-reward-contract"),
        1.0,
        vec![(id("next"), 0.25)],
    )
    .unwrap();
    (model, target, actions)
}

#[test]
fn full_native_results_match_original_body_at_every_action_count_and_work_boundary() {
    let (model, target, actions) = fixture();
    for count in 1..=64 {
        for budget in [3 * count as u64 - 1, 3 * count as u64] {
            let (control, _) = WorkControlV1::new(60_000, budget).unwrap();
            let expected = evaluate_joint_action_table_rust(
                &model,
                &id("state"),
                &actions[..count],
                &target,
                &control,
            );
            CALLS.set(0);
            let actual = native::evaluate(
                &model,
                &id("state"),
                &actions[..count],
                &target,
                &control,
                counted,
            );
            assert_eq!(actual, expected);
            assert_eq!(
                CALLS.get(),
                if budget == 3 * count as u64 {
                    6 * count + 4
                } else {
                    3 * count + 1
                }
            );
            assert_eq!(
                evaluate_joint_action_table_controlled_v1(
                    &model,
                    &id("state"),
                    &actions[..count],
                    &target,
                    &control
                ),
                expected
            );
        }
    }
}

#[test]
fn error_precedence_and_caller_order_match_original_complete_result() {
    let (model, target, actions) = fixture();
    let cases = [
        Vec::new(),
        vec![id("absent"), id("absent")],
        vec![actions[0].clone(), id("absent")],
        vec![
            actions[1].clone(),
            actions[0].clone(),
            actions[1].clone(),
            actions[0].clone(),
        ],
        (0..65).map(|_| actions[0].clone()).collect(),
        actions.iter().rev().cloned().collect(),
    ];
    for requested in cases {
        let (control, _) = WorkControlV1::new(60_000, 192).unwrap();
        assert_eq!(
            native::evaluate(&model, &id("state"), &requested, &target, &control, counted),
            evaluate_joint_action_table_rust(&model, &id("state"), &requested, &target, &control)
        );
    }
}

#[test]
fn malformed_native_replies_fail_after_one_real_call_without_rust_fallback() {
    let (model, target, actions) = fixture();
    let (control, _) = WorkControlV1::new(60_000, 192).unwrap();
    for fault in [
        Fault::Request,
        Fault::Count,
        Fault::Completion,
        Fault::Length,
    ] {
        CALLS.set(0);
        FAULT.set(Some(fault));
        let result = native::evaluate(&model, &id("state"), &actions, &target, &control, counted);
        FAULT.set(None);
        assert_eq!(result, Err(JointActionTableError::NativeBoundary));
        assert_eq!(CALLS.get(), 1);
    }
}

#[test]
fn cancellation_at_each_live_native_boundary_returns_no_partial_table() {
    let (model, target, actions) = fixture();
    for ordinal in 1..=9 {
        let (control, cancellation) = WorkControlV1::new(60_000, 3).unwrap();
        CALLS.set(0);
        CANCEL.set(Some((ordinal, cancellation)));
        let result = native::evaluate(
            &model,
            &id("state"),
            &actions[..1],
            &target,
            &control,
            counted,
        );
        CANCEL.set(None);
        assert!(
            matches!(
                result,
                Err(JointActionTableError::WorkControl(
                    WorkControlError::Cancelled
                )) | Err(JointActionTableError::Entropic(
                    JointEntropicError::WorkControl(WorkControlError::Cancelled)
                ))
            ),
            "{result:?}"
        );
        assert!(CALLS.get() >= ordinal && CALLS.get() <= 9);
    }
}

#[test]
fn original_first_checkpoint_precedes_invalid_actions_and_native_entry() {
    let (model, target, _) = fixture();
    let (control, cancellation) = WorkControlV1::new(60_000, 1).unwrap();
    cancellation.cancel();
    CALLS.set(0);
    assert_eq!(
        native::evaluate(&model, &id("state"), &[], &target, &control, counted),
        evaluate_joint_action_table_rust(&model, &id("state"), &[], &target, &control)
    );
    assert_eq!(CALLS.get(), 0);
}
