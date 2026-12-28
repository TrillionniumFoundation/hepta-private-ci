use super::super::evaluate_joint_counted_riccati_metered_v1;
use super::*;
use crate::EpisodePredictionAccountingV2;
use crate::EpisodeWorkAccountV1;
use crate::EpisodeWorkFailureV1;
use crate::episode_work_meter::EpisodeWorkMeter;
use codex_hepta_bellman_operator::JointSampleSourceV1;
use codex_hepta_bellman_operator::JointTransitionAtomV1;
use codex_hepta_bellman_operator::joint_transition_pair_count_v2;
use pretty_assertions::assert_eq;
use pretty_assertions::assert_ne;
use std::mem::size_of;

fn lookup_units(model: &JointWorldModelV1) -> u64 {
    2 * (size_of::<StableId>() as u64 + 128) + 256 * joint_transition_pair_count_v2(model) as u64
}

fn body_units(samples: u64, atoms: u64) -> u64 {
    samples * (size_of::<JointSampleSourceV1>() as u64 + 128)
        + atoms * (size_of::<JointTransitionAtomV1>() as u64 + 128)
        + size_of::<JointWorldModelPredictionV1>() as u64
        + 3 * 128
}

fn evaluate_in_account(
    account: &EpisodeWorkAccountV1,
    model: &JointWorldModelV1,
    request: &JointCountedRequestV1,
) -> (Result<JointCountedReceiptV1, JointCountedErrorV1>, u64) {
    let mut counter = checked(account.counter());
    let mut work = counter.spent();
    let result = {
        let mut meter = checked(EpisodeWorkMeter::new(&mut counter, work));
        evaluate_joint_counted_riccati_metered_v1(model, request, &mut meter, &mut work)
    };
    assert_eq!(work, counter.spent());
    (result, work)
}

#[test]
fn explicit_profile_keeps_owned_values_and_original_local_and_account_modes() {
    let (model, request) = fixture("profile");
    let local = checked(evaluate_once(&model, &request));
    let old = EpisodeWorkAccountV1::new(control(/*max_operations*/ 20_000_000));
    let (legacy, _) = evaluate_in_account(&old, &model, &request);
    let legacy = checked(legacy);
    let sized = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control(
        /*max_operations*/ 20_000_000,
    ));
    let alias = sized.clone();
    let (result, total) = evaluate_in_account(&alias, &model, &request);
    let result = checked(result);
    assert_eq!(
        old.prediction_accounting(),
        EpisodePredictionAccountingV2::MaximumCloneV1
    );
    assert_eq!(
        alias.prediction_accounting(),
        EpisodePredictionAccountingV2::TrustedShapeOwnedV2,
    );
    assert_eq!(local.charged_work_units, legacy.charged_work_units);
    assert_eq!(
        result.charged_work_units,
        1 + 1
            + lookup_units(&model)
            + body_units(/*samples*/ 3, /*atoms*/ 2)
            + 256 * 2
            + (512 + 164 * 2)
            + (512 + 164)
            + 4096
            + 256 * 2,
    );
    assert!(result.charged_work_units < JOINT_COUNTED_PREDICTION_COPY_WORK_V1);
    assert_eq!(total, result.cumulative_work_units);
    assert_eq!(sized.snapshot(), alias.snapshot());
    let mut detached = sized.snapshot();
    detached.spent_units = 0;
    detached.maximum_units = 2_000_000_000;
    assert_ne!(detached, sized.snapshot());
    assert_eq!(
        (result.prediction, result.service, result.numeric),
        (local.prediction, local.service, local.numeric),
    );
    assert_eq!(legacy.numeric.authority, AuthorityPosture::DENY_ALL);
}

#[test]
fn lookup_is_prepaid_before_an_unsupported_pair_is_observed() {
    let (model, mut request) = fixture("lookup");
    request.state_id = id("unsupported");
    // Counter setup + original entry + fixed shape read fit; lookup does not.
    let account =
        EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control(/*max_operations*/ 3));
    let (result, work) = evaluate_in_account(&account, &model, &request);
    assert!(matches!(
        result,
        Err(JointCountedErrorV1::Episode(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded,
        ))),
    ));
    assert_eq!(work, 3);
    let retained = account.snapshot();
    assert_eq!(retained.first_rejected_units, Some(lookup_units(&model)));
    assert!(account.counter().is_err());
    assert_eq!(account.snapshot(), retained);
}

#[test]
fn actual_private_atom_count_is_prepaid_before_copy_or_bad_continuation_join() {
    let (model, mut request) = fixture("shape");
    request.continuations.truncate(/*len*/ 1);
    let prefix = 1 + 1 + 1 + lookup_units(&model);
    // A forged one-atom shape would fit. The real private estimate has two atoms.
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control(
        prefix + body_units(/*samples*/ 3, /*atoms*/ 1),
    ));
    let (result, work) = evaluate_in_account(&account, &model, &request);
    assert!(matches!(
        result,
        Err(JointCountedErrorV1::Episode(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded,
        ))),
    ));
    assert_eq!(work, prefix);
    assert_eq!(
        account.snapshot().first_rejected_units,
        Some(body_units(/*samples*/ 3, /*atoms*/ 2)),
    );
    let retained = account.snapshot();
    assert!(account.counter().is_err());
    assert_eq!(account.snapshot(), retained);
}

#[test]
fn caller_continuation_count_does_not_lower_a_successfully_admitted_copy_charge() {
    let (model, mut request) = fixture("join");
    request.continuations.truncate(/*len*/ 1);
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control(
        /*max_operations*/ 20_000_000,
    ));
    let (result, work) = evaluate_in_account(&account, &model, &request);
    assert!(matches!(
        result,
        Err(JointCountedErrorV1::ContinuationMapping)
    ));
    assert_eq!(
        work,
        1 + 1 + 1 + lookup_units(&model) + body_units(/*samples*/ 3, /*atoms*/ 2)
    );
    // This private helper is not a public strong consumer. Graph/ledger wrappers
    // retain/absorb their ordinary consumer error; no failed work is refunded here.
    assert_eq!(account.snapshot().spent_units, work);
}

#[test]
fn original_cancellation_and_first_failure_survive_profile_and_report_clones() {
    let (model, request) = fixture("cancel");
    let (control, cancellation) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 20_000_000,
    ));
    let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control);
    let alias = account.clone();
    let mut counter = checked(account.counter());
    let mut work = counter.spent();
    let mut meter = checked(EpisodeWorkMeter::new(&mut counter, work));
    cancellation.cancel();
    let result = evaluate_joint_counted_riccati_metered_v1(&model, &request, &mut meter, &mut work);
    assert!(matches!(
        result,
        Err(JointCountedErrorV1::Episode(EpisodeWorkFailureV1::Control(
            WorkControlError::Cancelled,
        ))),
    ));
    assert_eq!(work, 1);
    let retained = account.snapshot();
    assert_eq!(
        retained.first_failure,
        Some(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled))
    );
    assert!(alias.counter().is_err());
    assert_eq!(alias.snapshot(), retained);
    assert_eq!(
        alias.prediction_accounting(),
        EpisodePredictionAccountingV2::TrustedShapeOwnedV2
    );
}

#[test]
fn trusted_view_keeps_the_original_model_and_law_binding_checks() {
    let (model, request) = fixture("binding");
    for variant in 0..4 {
        let mut invalid = request.clone();
        let changed = Digest32::of_bytes(b"other-fixed-source");
        match variant {
            0 => invalid.model_id = id("other-model"),
            1 => invalid.dataset_digest = changed,
            2 => invalid.context.source_counts_digest = changed,
            3 => invalid.context.conditional_law_digest = changed,
            _ => unreachable!(),
        }
        let account = EpisodeWorkAccountV1::new_with_trusted_joint_shape_v2(control(
            /*max_operations*/ 20_000_000,
        ));
        let (result, work) = evaluate_in_account(&account, &model, &invalid);
        assert_eq!(result, Err(JointCountedErrorV1::ModelBinding));
        assert_eq!(
            work,
            1 + 1 + 1 + lookup_units(&model) + body_units(/*samples*/ 3, /*atoms*/ 2),
        );
    }
}
