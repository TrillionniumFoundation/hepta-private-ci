//! Failure seams here are test-only; they do not admit bad production models.
use super::*;
use crate::hcsn_qvi_execution_spy as spy;
use crate::hcsn_qvi_tree400_test_support::*;
use pretty_assertions::assert_eq;

#[test]
fn tree400_cursor_prechecks_do_not_enter_a_kernel() -> TestResult {
    let model = output_model()?;
    let mut calls = HcsnQviTree400CallLedgerV1::default();
    let mut cursor = model.start_cursor_accounted(&observed(), &mut calls)?;
    let before = flat_words(cursor.state());
    spy::take();
    assert_eq!(
        cursor
            .advance_accounted(17, cursor.encoded(), &mut calls)
            .err(),
        Some(HcsnQviBoundaryOutputErrorV2::Exit)
    );
    assert_eq!(
        cursor
            .advance_accounted(16, [f64::NAN; 5], &mut calls)
            .err(),
        Some(HcsnQviBoundaryOutputErrorV2::Input)
    );
    assert_eq!(calls.ticks().attempted, 0);
    assert_eq!(calls.attempted_units(), 1);
    assert_eq!(flat_words(cursor.state()), before);
    assert_eq!(spy::take(), [0; 4]);
    Ok(())
}

#[test]
fn tree400_rolled_back_state_does_not_refund_three_completed_kernel_calls() -> TestResult {
    let model = output_model()?;
    let mut calls = HcsnQviTree400CallLedgerV1::default();
    let mut cursor = model.start_cursor_accounted(&observed(), &mut calls)?;
    let before = flat_words(cursor.state());
    spy::take();
    calls.injected_error_after_ticks = Some(3);
    // Inject an outer transaction error after three actual successful step calls.
    // This is not a claim that the admitted model naturally fails at tick three.
    assert_eq!(
        cursor
            .advance_accounted(16, cursor.encoded(), &mut calls)
            .err(),
        Some(HcsnQviBoundaryOutputErrorV2::NumericalFailure)
    );
    assert_eq!(
        (
            calls.ticks().attempted,
            calls.ticks().completed,
            cursor.depth()
        ),
        (3, 3, 0)
    );
    assert_eq!((calls.attempted_units(), calls.completed_units()), (4, 4));
    assert_eq!(flat_words(cursor.state()), before);
    assert_eq!(spy::take(), [0, 3, 0, 0]);
    Ok(())
}

#[test]
fn tree400_actual_error_returns_distinguish_attempted_and_completed_calls() -> TestResult {
    let mut model = output_model()?;
    // Corrupt private fields only inside this descendant test module. These
    // values cannot pass the public model constructor or mutate a live borrow.
    model.parameters.encoder_weights[0][0] = f64::NAN;
    let mut calls = HcsnQviTree400CallLedgerV1::default();
    assert!(
        model
            .start_cursor_accounted(&observed(), &mut calls)
            .is_err()
    );
    assert_eq!(
        (
            calls.initialization().attempted,
            calls.initialization().completed
        ),
        (1, 0)
    );
    let model = output_model()?;
    let mut calls = HcsnQviTree400CallLedgerV1::default();
    let mut cursor = model.start_cursor_accounted(&observed(), &mut calls)?;
    cursor.state.escape[0] = f64::NAN;
    assert!(
        cursor
            .advance_accounted(16, cursor.encoded(), &mut calls)
            .is_err()
    );
    assert_eq!(
        (
            calls.ticks().attempted,
            calls.ticks().completed,
            cursor.depth()
        ),
        (1, 0, 0)
    );
    let mut model = output_model()?;
    model.parameters.head_bias[0] = f64::INFINITY;
    let mut calls = HcsnQviTree400CallLedgerV1::default();
    let cursor = model.start_cursor_accounted(&observed(), &mut calls)?;
    assert_eq!(
        cursor.finish_accounted(&mut calls).err(),
        Some(HcsnQviBoundaryOutputErrorV2::NumericalFailure)
    );
    assert_eq!(
        (calls.paired_head().attempted, calls.paired_head().completed),
        (1, 0)
    );
    assert_eq!((calls.attempted_units(), calls.completed_units()), (3, 1));
    Ok(())
}
