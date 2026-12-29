use pretty_assertions::assert_eq;

use super::super::tests::digest;
use super::super::tests::fixture_account;
use super::super::tests::fixture_record;
use super::tests::plan;
use super::tests::prepared;
use super::tests::source;
use super::*;

fn one() -> CohortSourceInputV2 {
    source(vec![fixture_record(
        "a", 1, "done", "public", 0, "private", 0,
    )])
}

#[test]
fn cohort_valuation_requires_the_complete_same_source_wait_chain() {
    let input = source(vec![fixture_record(
        "a", 3, "done", "public", 0, "private", 0,
    )]);
    let account = fixture_account(1_000_000);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(&input).unwrap();
    episode.next_partition().unwrap().unwrap();
    let input = plan(&episode, &[-Q], 0);
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::ValuationIncomplete
    );
    assert!(!episode.valuation_progress().prepared());
    assert_eq!(episode.valuation_progress().transport_calls(), 0);
}

#[test]
fn cohort_valuation_source_assessor_units_and_policy_binding_are_required() {
    for field in 0..4 {
        let (_, mut episode) = prepared(&one(), 1_000_000);
        let mut input = plan(&episode, &[-Q], 0);
        match field {
            0 => input.binding.source = digest("other-source"),
            1 => input.binding.terminal_assessor = digest("other-assessor"),
            2 => input.binding.units = digest("other-units"),
            _ => input.binding.frozen_policy = Digest32::ZERO,
        }
        assert_eq!(
            episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
            CohortErrorV2::AssessmentIdentity
        );
        assert!(episode.valuation_progress().binding().is_some());
        assert!(episode.valuation_progress().programs().is_empty());
    }
}

#[test]
fn cohort_valuation_equal_public_labels_do_not_authorize_cross_source_merge() {
    let a = one();
    let mut b = one();
    b.origin.model_revision = digest("independently-declared-source");
    let (_, episode_a) = prepared(&a, 1_000_000);
    let (_, mut episode_b) = prepared(&b, 1_000_000);
    let plan_a = plan(&episode_a, &[-Q], 0);
    let plan_b = plan(&episode_b, &[-Q], 0);
    assert_eq!(plan_a.programs[0].key, plan_b.programs[0].key);
    assert_ne!(
        episode_a.retained_source().unwrap().digest(),
        episode_b.retained_source().unwrap().digest()
    );
    assert_eq!(
        episode_b
            .prepare_fixed_policy_valuation(&plan_a)
            .unwrap_err(),
        CohortErrorV2::AssessmentIdentity
    );
}

#[test]
fn cohort_valuation_waiting_cost_outside_done_is_explicitly_unsupported() {
    let (_, mut episode) = prepared(&one(), 1_000_000);
    let mut input = plan(&episode, &[-Q], 0);
    input.binding.waiting_cost = CohortWaitingCostProfileV2::Other;
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::UnmodeledWaitingCost
    );
    assert_eq!(
        episode
            .valuation_progress()
            .binding()
            .unwrap()
            .waiting_cost(),
        CohortWaitingCostProfileV2::Other
    );
    assert_eq!(episode.valuation_progress().terminal_calls(), 0);
}

#[test]
fn cohort_valuation_rejects_new_post_signal_or_fee_profile() {
    let (_, mut episode) = prepared(&one(), 1_000_000);
    let mut input = plan(&episode, &[-Q], 0);
    input.programs[0].profile = CohortPostProfileV2::Other;
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::PostProgram { program: 0 }
    );
    assert_eq!(episode.valuation_progress().validated_programs(), 0);
    assert_eq!(episode.valuation_progress().programs().len(), 1);
}

#[test]
fn cohort_valuation_post_duration_and_actual_completion_deadline_are_both_checked() {
    for (duration, post) in [(1, 10), (3, 9)] {
        let input = source(vec![fixture_record(
            "a", duration, "done", "public", 0, "private", 0,
        )]);
        let (_, mut episode) = prepared(&input, 1_000_000);
        let input = plan(&episode, &[-Q], post);
        assert_eq!(
            episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
            CohortErrorV2::PostProgram { program: 0 }
        );
        assert_eq!(episode.valuation_progress().transport_calls(), 0);
    }
}

#[test]
fn cohort_valuation_program_from_another_public_cost_key_is_rejected() {
    let (_, mut episode) = prepared(&one(), 1_000_000);
    let other = source(vec![fixture_record(
        "a",
        1,
        "done",
        "public",
        Q / 2,
        "private",
        0,
    )]);
    let (_, other_episode) = prepared(&other, 1_000_000);
    let mut input = plan(&episode, &[-Q], 0);
    input.programs[0].key = plan(&other_episode, &[-Q], 0).programs[0].key.clone();
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::PostProgram { program: 0 }
    );
}

#[test]
fn cohort_valuation_hidden_member_cannot_select_a_second_program() {
    let input = source(vec![
        fixture_record("a", 1, "done", "public", 0, "private-a", -Q),
        fixture_record("b", 1, "done", "public", 0, "private-b", Q),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let mut input = plan(&episode, &[-Q, -2 * Q], 0);
    input.assessments[1].program = digest("hidden-only-other-action");
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::AssessmentBinding { row: 1 }
    );
    assert_eq!(episode.valuation_progress().validated_assessments(), 1);
    assert_eq!(episode.valuation_progress().assessments().len(), 2);
}
