use pretty_assertions::assert_eq;

use super::tests::fixture_account;
use super::tests::fixture_input;
use super::tests::fixture_record;
use super::tests::fixture_three;
use super::tests::id;
use super::*;
use crate::episode_work::EpisodeWorkAccountV1;
use codex_hepta_bellman_operator::WorkControlV1;

fn expect_prepare_error(input: CohortSourceInputV2, expected: CohortErrorV2) {
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    assert_eq!(episode.prepare(&input).unwrap_err(), expected);
    assert_eq!(episode.first_error(), Some(expected));
    assert!(episode.retained_source().is_none());
    let spent = episode.local_spent_units();
    assert_eq!(episode.next_partition().unwrap_err(), expected);
    assert_eq!(episode.local_spent_units(), spent);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn cohort_rejects_zero_duration_before_losing_any_initial_member() {
    let mut input = fixture_three();
    input.records[0].completion = CohortCompletionInputV2::Complete {
        duration: 0,
        mark: CohortPublicFieldInputV2::Public(id("done")),
        public_next_state: CohortPublicFieldInputV2::Public(id("public")),
        paid_fee: CohortPublicFieldInputV2::Public(FixedQ32::from_raw(0)),
    };
    expect_prepare_error(input, CohortErrorV2::InvalidDuration { row: 0 });
}

#[test]
fn cohort_rejects_duration_past_the_declared_deadline() {
    let input = fixture_input(vec![fixture_record(
        "a", 4, "done", "public", 0, "private", 0,
    )]);
    expect_prepare_error(input, CohortErrorV2::InvalidDuration { row: 0 });
}

#[test]
fn cohort_unknown_and_right_censored_are_not_zero_completions() {
    for (status, error) in [
        (
            CohortCompletionInputV2::Unknown,
            CohortErrorV2::UnknownCompletion { row: 1 },
        ),
        (
            CohortCompletionInputV2::RightCensored { through: 2 },
            CohortErrorV2::RightCensored { row: 1 },
        ),
        (
            CohortCompletionInputV2::Missing,
            CohortErrorV2::MissingCompletionMetadata { row: 1 },
        ),
    ] {
        let mut input = fixture_three();
        input.records[1].completion = status.clone();
        let account = fixture_account(1_000_000);
        let mut episode = EpisodeCohortV2::new(&account).unwrap();
        assert_eq!(episode.prepare(&input).unwrap_err(), error);
        let prefix = episode.preparation();
        assert_eq!(prefix.validated_records(), 1);
        assert_eq!(prefix.received_records().len(), 2);
        assert_eq!(prefix.received_records()[1].completion(), &status);
        assert!(!prefix.canonical_prefix().is_empty());
        assert!(episode.retained_source().is_none());
    }
}

#[test]
fn cohort_requires_independently_public_next_state() {
    let mut input = fixture_three();
    if let CohortCompletionInputV2::Complete {
        public_next_state, ..
    } = &mut input.records[0].completion
    {
        *public_next_state = CohortPublicFieldInputV2::Hidden;
    }
    expect_prepare_error(
        input,
        CohortErrorV2::HiddenPublicField {
            row: 0,
            field: "public_next_state",
        },
    );
}

#[test]
fn cohort_missing_public_mark_is_not_filled_from_evidence() {
    let mut input = fixture_three();
    if let CohortCompletionInputV2::Complete { mark, .. } = &mut input.records[0].completion {
        *mark = CohortPublicFieldInputV2::Missing;
    }
    expect_prepare_error(
        input,
        CohortErrorV2::MissingPublicField {
            row: 0,
            field: "mark",
        },
    );
}

#[test]
fn cohort_hidden_completion_fee_cannot_enter_the_public_cost_state() {
    let mut input = fixture_three();
    if let CohortCompletionInputV2::Complete { paid_fee, .. } = &mut input.records[0].completion {
        *paid_fee = CohortPublicFieldInputV2::Hidden;
    }
    expect_prepare_error(
        input,
        CohortErrorV2::HiddenPublicField {
            row: 0,
            field: "paid_fee",
        },
    );
}

#[test]
fn cohort_duplicate_samples_and_renamed_evidence_are_both_rejected() {
    let mut duplicate_sample = fixture_three();
    duplicate_sample.records[1].sample_id = duplicate_sample.records[0].sample_id.clone();
    expect_prepare_error(duplicate_sample, CohortErrorV2::DuplicateSample { row: 1 });
    let mut duplicate_evidence = fixture_three();
    duplicate_evidence.records[1].evidence = duplicate_evidence.records[0].evidence;
    expect_prepare_error(
        duplicate_evidence,
        CohortErrorV2::DuplicateEvidence { row: 1 },
    );
}

#[test]
fn cohort_state_or_committed_action_cannot_change_inside_one_source() {
    let mut input = fixture_three();
    input.records[1].action_id = id("another-action");
    expect_prepare_error(input, CohortErrorV2::RowBinding { row: 1 });
    let mut input = fixture_three();
    input.records[1].state_id = id("another-query");
    expect_prepare_error(input, CohortErrorV2::RowBinding { row: 1 });
}

#[test]
fn cohort_outcome_range_remains_the_old_join_range() {
    let mut input = fixture_three();
    input.records[0].outcome = FixedQ32::from_raw(Q + 1);
    expect_prepare_error(input, CohortErrorV2::OutcomeRange { row: 0 });
}

#[test]
fn cohort_branch_fee_checks_full_cost_once_without_relaxing_old_domains() {
    let input = fixture_input(vec![fixture_record(
        "a",
        1,
        "done",
        "public",
        4 * Q,
        "private",
        0,
    )]);
    expect_prepare_error(input, CohortErrorV2::CostDomain { row: 0 });
    let input = fixture_input(vec![fixture_record(
        "a", 1, "done", "public", -1, "private", 0,
    )]);
    expect_prepare_error(input, CohortErrorV2::CostDomain { row: 0 });
}

#[test]
fn cohort_other_public_signals_cannot_be_silently_merged_by_age() {
    let mut input = fixture_three();
    input.profile = CohortObservationProfileV2::OtherSignals;
    expect_prepare_error(input, CohortErrorV2::UnsupportedObservationProfile);
}

#[test]
fn cohort_empty_or_oversized_input_is_rejected_before_copying_rows() {
    let row = fixture_record("a", 1, "done", "public", 0, "private", 0);
    for rows in [Vec::new(), vec![row; COHORT_MAX_SAMPLES_V2 + 1]] {
        let account = fixture_account(1_000_000);
        let mut episode = EpisodeCohortV2::new(&account).unwrap();
        assert_eq!(
            episode.prepare(&fixture_input(rows)).unwrap_err(),
            CohortErrorV2::Shape
        );
        assert!(episode.preparation().received_records().is_empty());
        assert!(episode.preparation().canonical_prefix().is_empty());
    }
}

#[test]
fn cohort_precharge_rejects_before_any_source_copy_or_hash() {
    let account = fixture_account(1);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    let error = episode.prepare(&fixture_three()).unwrap_err();
    assert_eq!(
        error,
        CohortErrorV2::Episode(EpisodeWorkFailureV1::Control(
            WorkControlError::OperationBudgetExceeded
        ))
    );
    assert!(episode.preparation().received_records().is_empty());
    assert!(episode.preparation().canonical_prefix().is_empty());
    assert_eq!(episode.local_spent_units(), 1);
    assert_eq!(account.snapshot().spent_units, 1);
}

#[test]
fn cohort_partial_partition_and_first_budget_failure_are_retained() {
    let input = fixture_three();
    let probe_account = fixture_account(1_000_000);
    let mut probe = EpisodeCohortV2::new(&probe_account).unwrap();
    probe.prepare(&input).unwrap();
    let preparation_cost = probe.local_spent_units();
    let account = fixture_account(preparation_cost + 1_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&input).unwrap();
    let error = episode.next_partition().unwrap_err();
    let prefix = &episode.partition_attempts()[0];
    assert_eq!(prefix.current_indices(), &[0, 1, 2]);
    assert_eq!(prefix.assigned_records(), 0);
    assert!(!prefix.complete());
    assert_eq!(episode.retained_source_references(), 3);
    assert_eq!(
        episode.retained_source().unwrap().records(),
        input.records.as_slice()
    );
    let spent = episode.local_spent_units();
    assert_eq!(episode.next_partition().unwrap_err(), error);
    assert_eq!(episode.local_spent_units(), spent);
    assert_eq!(episode.partition_attempts().len(), 1);
    assert_eq!(account.snapshot().issued_counters, 1);
}

#[test]
fn cohort_shared_cancellation_stops_before_a_new_partition_allocation() {
    let (control, cancellation) = WorkControlV1::new(60_000, 1_000_000).unwrap();
    let account = EpisodeWorkAccountV1::new(control);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&fixture_three()).unwrap();
    cancellation.cancel();
    let spent = episode.local_spent_units();
    assert_eq!(
        episode.next_partition().unwrap_err(),
        CohortErrorV2::Episode(EpisodeWorkFailureV1::Control(WorkControlError::Cancelled))
    );
    assert!(episode.partition_attempts().is_empty());
    assert_eq!(episode.local_spent_units(), spent);
    assert!(episode.retained_source().is_some());
}

#[test]
fn cohort_second_preparation_cannot_restart_the_same_private_counter() {
    let input = fixture_three();
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    let original = episode.prepare(&input).unwrap().digest();
    assert_eq!(
        episode.prepare(&input).unwrap_err(),
        CohortErrorV2::AlreadyPrepared
    );
    assert_eq!(episode.retained_source().unwrap().digest(), original);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn cohort_public_group_cap_preserves_the_complete_rejection_prefix() {
    let records = (0..=COHORT_MAX_PUBLIC_GROUPS_V2)
        .map(|index| {
            fixture_record(
                &format!("sample-{index}"),
                1,
                &format!("mark-{index}"),
                "public",
                0,
                "private",
                0,
            )
        })
        .collect();
    let account = fixture_account(2_000_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&fixture_input(records)).unwrap();
    assert_eq!(episode.next_partition().unwrap_err(), CohortErrorV2::Shape);
    let prefix = &episode.partition_attempts()[0];
    assert_eq!(prefix.assigned_records(), COHORT_MAX_PUBLIC_GROUPS_V2);
    assert_eq!(
        prefix.done_memberships().count(),
        COHORT_MAX_PUBLIC_GROUPS_V2
    );
    assert!(!prefix.complete());
    assert_eq!(account.snapshot().issued_counters, 1);
}
