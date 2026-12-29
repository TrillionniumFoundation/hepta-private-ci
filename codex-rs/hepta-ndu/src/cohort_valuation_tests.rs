use pretty_assertions::assert_eq;

use super::super::tests::digest;
use super::super::tests::fixture_account;
use super::super::tests::fixture_input;
use super::super::tests::fixture_record;
use super::super::tests::id;
use super::*;
use crate::CountedRiccatiAtomV1;
use crate::CountedRiccatiContextV1;
use crate::CountedRiccatiServiceV1;
use crate::evaluate_counted_riccati_v1;
use crate::riccati_common_clock::transport_counted_sums_v2;

pub(super) fn source(records: Vec<CohortRecordInputV2>) -> CohortSourceInputV2 {
    let mut input = fixture_input(records);
    input.context = CohortContextInputV2::new(
        id("query"),
        id("action"),
        input.context.public.clone(),
        0,
        11,
        FixedQ32::from_raw(0),
        [FixedQ32::from_raw(0); 2],
    );
    input
}
pub(super) fn prepared(
    input: &CohortSourceInputV2,
    limit: u64,
) -> (crate::EpisodeWorkAccountV1, EpisodeCohortV2) {
    let account = fixture_account(limit);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(input).unwrap();
    while episode.next_partition().unwrap().is_some() {}
    (account, episode)
}
pub(super) fn plan(
    episode: &EpisodeCohortV2,
    gross: &[i64],
    duration: u8,
) -> CohortValuationInputV2 {
    let original = episode.retained_source().unwrap();
    assert_eq!(gross.len(), original.sample_count());
    let mut row_program = vec![Digest32::ZERO; gross.len()];
    let mut programs = Vec::new();
    for part in episode.partition_attempts() {
        for (key, members) in part.done_memberships() {
            let definition = digest(&format!("program-{}", programs.len()));
            for row in members {
                row_program[*row] = definition;
            }
            programs.push(CohortPostProgramInputV2::new(
                key.clone(),
                id("fixed-take"),
                definition,
                duration,
                CohortPostProfileV2::HeldPreferenceNoNewSignalNoNewFee,
            ));
        }
    }
    let assessments = original
        .records()
        .iter()
        .enumerate()
        .map(|(i, row)| {
            CohortAssessmentInputV2::new(
                row.sample_id().clone(),
                row.evidence(),
                row_program[i],
                FixedQ32::from_raw(gross[i]),
            )
        })
        .collect();
    CohortValuationInputV2::new(
        CohortValuationBindingInputV2::new(
            original.digest(),
            original.origin().terminal_assessor(),
            original.origin().units(),
            digest("fixed-policy"),
            CohortWaitingCostProfileV2::OnlyPublicCompletionFee,
        ),
        programs,
        assessments,
    )
}
fn old_receipt(points: &[(i64, u32)], cost: i64, duration: u8) -> crate::CountedRiccatiReceiptV1 {
    let context = CountedRiccatiContextV1 {
        objective_digest: digest("objective"),
        units_digest: digest("units"),
        conditional_law_digest: digest("law"),
        source_counts_digest: digest("counts"),
        continuation_digest: digest("continuation"),
        preference_digest: digest("preference"),
        preference_axes_q32: [FixedQ32::from_raw(0); 2],
        clock: 0,
        deadline: 11,
        accumulated_cost_q32: FixedQ32::from_raw(0),
    };
    let children = points
        .iter()
        .enumerate()
        .map(|(i, (value, count))| CountedRiccatiAtomV1 {
            atom_digest: digest(&format!("atom-{i}")),
            evidence_digest: digest(&format!("evidence-{i}")),
            count: *count,
            value: RiccatiIntervalV1::point(FixedQ32::from_raw(*value)).unwrap(),
            child_clock: duration,
            child_accumulated_cost_q32: FixedQ32::from_raw(cost),
        })
        .collect();
    evaluate_counted_riccati_v1(
        &context,
        &CountedRiccatiServiceV1 {
            duration,
            terminal_fee_q32: FixedQ32::from_raw(cost),
            sample_count: points.iter().map(|row| row.1).sum(),
            children,
        },
    )
    .unwrap()
}

#[test]
fn cohort_valuation_equal_fee_one_group_matches_truthful_original_v1() {
    let input = source(vec![
        fixture_record("a", 1, "done", "public", Q / 2, "hidden-a", -Q),
        fixture_record("b", 1, "done", "public", Q / 2, "hidden-b", Q),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q, -2 * Q], 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    let actual = episode.evaluate_fixed_policy_valuation().unwrap().value();
    let original = old_receipt(&[(-3 * Q / 2, 1), (-5 * Q / 2, 1)], Q / 2, 1);
    assert_eq!(actual, original.value);
    assert_eq!(episode.valuation_progress().transport_calls(), 2);
}

#[test]
fn cohort_valuation_numeric_mean_preserves_original_counted_rounding() {
    let original = old_receipt(&[(-Q, 2), (-Q + 1, 1)], 0, 3);
    let actual = transport_counted_sums_v2(
        [FixedQ32::from_raw(0); 2],
        3,
        3,
        -3 * i128::from(Q) + 1,
        -3 * i128::from(Q) + 1,
    )
    .unwrap();
    assert_eq!(actual.mean_interval, original.mean_interval);
    assert_eq!(
        actual.mean_rounding_extra_raw_numerator,
        original.mean_rounding_extra_raw_numerator
    );
    assert_eq!(actual.exp_lower_q48, original.exp_lower_q48);
    assert_eq!(actual.exp_upper_q48, original.exp_upper_q48);
    assert_eq!(actual.value, original.value);
}

#[test]
fn cohort_valuation_random_done_cost_and_done_clock_remain_per_edge() {
    let input = source(vec![
        fixture_record("a", 1, "same", "public", 0, "hidden-a", 0),
        fixture_record("b", 1, "same", "public", Q, "hidden-b", 0),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q, -2 * Q], 1);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    let progress = episode.valuation_progress();
    assert_eq!(
        progress.age_attempts()[0]
            .edges()
            .iter()
            .map(|edge| edge.cumulative_cost().raw())
            .collect::<Vec<_>>(),
        [0, Q]
    );
    assert!(
        progress.age_attempts()[0]
            .edges()
            .iter()
            .all(|edge| edge.clock() == 1)
    );
    assert!(
        progress
            .done_attempts()
            .iter()
            .all(|done| done.terminal_clock() == 2)
    );
    assert_eq!(
        progress
            .terminals()
            .iter()
            .map(|row| row.net().unwrap().lower.raw())
            .collect::<Vec<_>>(),
        [-Q, -3 * Q]
    );
}

#[test]
fn cohort_valuation_cost_joint_difference_needs_the_declared_post_segment() {
    fn value(swapped: bool, post: u8) -> RiccatiIntervalV1 {
        let fees = if swapped { [Q, 0] } else { [0, Q] };
        let input = source(vec![
            fixture_record("a", 1, "gross-one", "public", fees[0], "hidden-a", 0),
            fixture_record("b", 1, "gross-two", "public", fees[1], "hidden-b", 0),
        ]);
        let (_, mut episode) = prepared(&input, 1_000_000);
        let input = plan(&episode, &[-Q, -2 * Q], post);
        episode.prepare_fixed_policy_valuation(&input).unwrap();
        episode.evaluate_fixed_policy_valuation().unwrap().value()
    }
    // Canonical Q48 P=0, not the separate hand-proof profile E=2.
    assert_eq!(value(false, 0), value(true, 0));
    assert!(value(false, 1).lower > value(true, 1).upper);
}

#[test]
fn cohort_valuation_prefix_and_done_fee_are_subtracted_once_at_terminal() {
    let mut input = source(vec![fixture_record(
        "a",
        1,
        "done",
        "public",
        Q / 4,
        "hidden",
        0,
    )]);
    input.context.accumulated_cost = FixedQ32::from_raw(Q / 4);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q], 1);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    let terminal = &episode.valuation_progress().terminals()[0];
    assert_eq!(terminal.gross().raw(), -Q);
    assert_eq!(terminal.cumulative_cost().raw(), Q / 2);
    assert_eq!(terminal.net().unwrap().lower.raw(), -3 * Q / 2);
    assert_eq!(episode.valuation_progress().terminal_calls(), 1);
}

#[test]
fn cohort_valuation_age_chain_keeps_still_cost_and_zero_hazard_tick() {
    let input = source(vec![
        fixture_record("a", 1, "fast", "leaf", Q / 4, "hidden-a", 0),
        fixture_record("b", 3, "slow", "leaf", Q / 2, "hidden-b", 0),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q, -2 * Q], 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    let receipt = episode.evaluate_fixed_policy_valuation().unwrap();
    assert_eq!(
        (receipt.terminal_calls(), receipt.transport_calls()),
        (2, 5)
    );
    let ages = episode.valuation_progress().age_attempts();
    assert_eq!(
        ages.iter()
            .map(|age| (age.age(), age.sample_count()))
            .collect::<Vec<_>>(),
        [(2, 1), (1, 1), (0, 2)]
    );
    let zero_hazard = &ages[1];
    assert_eq!(zero_hazard.edges().len(), 1);
    assert_eq!(zero_hazard.edges()[0].done_program(), None);
    assert_eq!(zero_hazard.edges()[0].cumulative_cost().raw(), 0);
    let first = &ages[2];
    assert_eq!(
        first
            .edges()
            .iter()
            .map(|edge| edge.clock())
            .collect::<Vec<_>>(),
        [1, 1]
    );
    assert_eq!(
        first
            .edges()
            .iter()
            .map(|edge| edge.cumulative_cost().raw())
            .collect::<Vec<_>>(),
        [0, Q / 4]
    );
    assert_eq!(first.accumulated_count(), first.sample_count());
}

#[test]
fn cohort_valuation_hidden_labels_do_not_create_programs_or_assessments() {
    let input = source(vec![
        fixture_record("a", 1, "done", "public", 0, "hidden-a", -Q),
        fixture_record("b", 1, "done", "public", 0, "hidden-b", Q),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q, -3 * Q], 1);
    assert_eq!(input.programs.len(), 1);
    assert_eq!(input.assessments[0].program, input.assessments[1].program);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    assert_eq!(episode.valuation_progress().programs().len(), 1);
    assert_eq!(episode.valuation_progress().done_attempts()[0].count(), 2);
    assert_eq!(
        episode.valuation_progress().done_attempts()[0].sums(),
        (-4 * i128::from(Q), -4 * i128::from(Q))
    );
}

#[test]
fn cohort_valuation_counted_mass_above_64_keeps_mean_extra() {
    let records = (0..65)
        .map(|i| fixture_record(&format!("sample-{i}"), 1, "done", "public", 0, "private", 0))
        .collect();
    let (_, mut episode) = prepared(&source(records), 10_000_000);
    let mut gross = vec![-Q; 65];
    gross[64] += 1;
    let input = plan(&episode, &gross, 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    let arithmetic = episode.valuation_progress().done_attempts()[0]
        .arithmetic()
        .unwrap();
    assert_eq!(arithmetic.sample_count, 65);
    assert_eq!(arithmetic.mean_interval.lower.raw(), -Q);
    assert_eq!(arithmetic.mean_interval.upper.raw(), -Q + 1);
    assert_eq!(arithmetic.mean_rounding_extra_raw_numerator, 65);
}

#[test]
fn cohort_valuation_same_counter_pays_source_partitions_and_all_numerics() {
    let input = source(vec![fixture_record(
        "a", 1, "done", "public", 0, "private", 0,
    )]);
    let (account, mut episode) = prepared(&input, 1_000_000);
    let before = episode.local_spent_units();
    let refs = episode.retained_source_references();
    let input = plan(&episode, &[-Q], 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    assert!(episode.local_spent_units() > before + 2 * COHORT_NUMERIC_WORK_V2);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert_eq!(account.snapshot().spent_units, episode.local_spent_units());
    assert_eq!(episode.retained_source_references(), refs + 3);
}

#[test]
fn cohort_valuation_extreme_endpoints_and_deny_all_are_preserved() {
    for gross in [0, -4 * Q] {
        let input = source(vec![fixture_record(
            "a", 1, "done", "public", 0, "private", 0,
        )]);
        let (_, mut episode) = prepared(&input, 1_000_000);
        let input = plan(&episode, &[gross], 3);
        episode.prepare_fixed_policy_valuation(&input).unwrap();
        let receipt = episode.evaluate_fixed_policy_valuation().unwrap();
        assert_eq!(
            receipt.value(),
            RiccatiIntervalV1::point(FixedQ32::from_raw(gross)).unwrap()
        );
        assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
        assert!(receipt.synthetic());
        assert_eq!(episode.valuation_progress().age_attempts().len(), 1);
    }
}
