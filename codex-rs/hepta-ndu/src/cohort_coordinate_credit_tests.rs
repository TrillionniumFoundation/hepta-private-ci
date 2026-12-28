use pretty_assertions::assert_eq;

use super::super::CohortAssessmentInputV2;
use super::super::CohortContextInputV2;
use super::super::CohortPostProfileV2;
use super::super::CohortPostProgramInputV2;
use super::super::CohortRecordInputV2;
use super::super::CohortSourceInputV2;
use super::super::CohortValuationBindingInputV2;
use super::super::CohortValuationInputV2;
use super::super::CohortWaitingCostProfileV2;
use super::super::EpisodeCohortV2;
use super::super::tests::digest;
use super::super::tests::fixture_account;
use super::super::tests::fixture_input;
use super::super::tests::fixture_record;
use super::super::tests::id;
use super::*;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;

const Q: i64 = 1_i64 << 32;

pub(in crate::cohort_event_source_v2) fn source(
    records: Vec<CohortRecordInputV2>,
    initial: i64,
) -> CohortSourceInputV2 {
    let mut input = fixture_input(records);
    input.context = CohortContextInputV2::new(
        id("query"),
        id("action"),
        input.context.public.clone(),
        0,
        11,
        FixedQ32::from_raw(initial),
        [FixedQ32::from_raw(0); 2],
    );
    input
}
pub(in crate::cohort_event_source_v2) fn completed(
    input: &CohortSourceInputV2,
    gross: &[i64],
    post: u8,
    limit: u64,
) -> (crate::EpisodeWorkAccountV1, EpisodeCohortV2) {
    let account = fixture_account(limit);
    let mut episode = EpisodeCohortV2::new(&account).unwrap();
    episode.prepare(input).unwrap();
    while episode.next_partition().unwrap().is_some() {}
    let original = episode.retained_source().unwrap();
    let mut row_program = vec![Digest32::ZERO; gross.len()];
    let mut programs = Vec::new();
    for partition in episode.partition_attempts() {
        for (key, members) in partition.done_memberships() {
            let definition = digest(&format!("coordinate-program-{}", programs.len()));
            for index in members {
                row_program[*index] = definition;
            }
            programs.push(CohortPostProgramInputV2::new(
                key.clone(),
                id("fixed-post"),
                definition,
                post,
                CohortPostProfileV2::HeldPreferenceNoNewSignalNoNewFee,
            ));
        }
    }
    let assessments = original
        .records()
        .iter()
        .enumerate()
        .map(|(index, record)| {
            CohortAssessmentInputV2::new(
                record.sample_id().clone(),
                record.evidence(),
                row_program[index],
                FixedQ32::from_raw(gross[index]),
            )
        })
        .collect();
    let plan = CohortValuationInputV2::new(
        CohortValuationBindingInputV2::new(
            original.digest(),
            original.origin().terminal_assessor(),
            original.origin().units(),
            digest("fixed-coordinate-policy"),
            CohortWaitingCostProfileV2::OnlyPublicCompletionFee,
        ),
        programs,
        assessments,
    );
    episode.prepare_fixed_policy_valuation(&plan).unwrap();
    episode.evaluate_fixed_policy_valuation().unwrap();
    (account, episode)
}
pub(in crate::cohort_event_source_v2) fn one() -> CohortSourceInputV2 {
    source(
        vec![fixture_record("a", 1, "done", "public", 0, "private", 0)],
        0,
    )
}

#[test]
fn cohort_coordinate_primal_identity_and_same_counter_are_retained() {
    let input = source(
        vec![
            fixture_record("a", 1, "done", "public", 0, "private-a", 0),
            fixture_record("b", 1, "done", "public", Q, "private-b", 0),
        ],
        0,
    );
    let (account, mut episode) = completed(&input, &[-Q, -2 * Q], 1, 1_000_000);
    let original_value = episode.valuation_progress().receipt().unwrap().value();
    let original_source = episode
        .retained_source()
        .unwrap()
        .canonical_bytes()
        .to_vec();
    let original_assessment = episode.valuation_progress().canonical_prefix().to_vec();
    let calls = (
        episode.valuation_progress().terminal_calls(),
        episode.valuation_progress().transport_calls(),
    );
    let before = episode.local_spent_units();
    let receipt = episode.continuous_coordinate_pullback().unwrap();
    assert_eq!(receipt.binding().original_value(), original_value);
    assert_eq!(receipt.row_counts(), (2, 2, 1, 2));
    assert_eq!(
        receipt.scope(),
        CohortCoordinateScopeV1::FixedUnitRowsFixedPublicPartitionSmoothRiccati
    );
    assert_eq!(receipt.authority(), AuthorityPosture::DENY_ALL);
    assert!(receipt.synthetic());
    let charged = receipt.charged_units();
    assert_eq!(episode.local_spent_units(), before + charged);
    assert_eq!(account.snapshot().issued_counters, 1);
    assert_eq!(account.snapshot().spent_units, episode.local_spent_units());
    assert_eq!(
        episode.retained_source().unwrap().canonical_bytes(),
        original_source.as_slice()
    );
    assert_eq!(
        episode.valuation_progress().canonical_prefix(),
        original_assessment.as_slice()
    );
    assert_eq!(
        (
            episode.valuation_progress().terminal_calls(),
            episode.valuation_progress().transport_calls()
        ),
        calls
    );
    assert_eq!(
        episode.coordinate_credit_progress().logical_numeric_calls(),
        (3, 2, 2)
    );
}

#[test]
fn cohort_coordinate_zero_terminal_has_exp_gain_and_zero_log_e_credit() {
    let (_, mut episode) = completed(&one(), &[0], 0, 1_000_000);
    let original = episode.valuation_progress().age_attempts()[0]
        .arithmetic()
        .unwrap();
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    let gain = progress.terminal_attempts()[0].gross_credit().unwrap();
    // For m=0, F_m=E exactly. Q48 to Q32 enclosure uses 2^16, independently.
    assert_eq!(gain.lower_raw(), (original.exp_lower_q48 / 65_536) as i64);
    assert_eq!(
        gain.upper_raw(),
        ((original.exp_upper_q48 + 65_535) / 65_536) as i64
    );
    assert!(
        progress
            .local_attempts()
            .iter()
            .all(|row| row.log_e_credit() == Some(ZERO))
    );
    let cost = progress.terminal_attempts()[0]
        .cumulative_cost_credit()
        .unwrap();
    assert_eq!(
        (cost.lower_raw(), cost.upper_raw()),
        (-gain.upper_raw(), -gain.lower_raw())
    );
    assert_eq!(progress.receipt().unwrap().initial_cost_credit().1, cost);
}

#[test]
fn cohort_coordinate_minus_four_has_reciprocal_gain_and_zero_log_e_credit() {
    let (_, mut episode) = completed(&one(), &[-4 * Q], 0, 1_000_000);
    let original = episode.valuation_progress().age_attempts()[0]
        .arithmetic()
        .unwrap();
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    let gain = progress.terminal_attempts()[0].gross_credit().unwrap();
    let unit = (1_u128 << 48) * (1_u128 << 32);
    assert!((gain.lower_raw() as u128) * u128::from(original.exp_upper_q48) <= unit);
    assert!((gain.upper_raw() as u128) * u128::from(original.exp_lower_q48) >= unit);
    assert!(
        progress
            .local_attempts()
            .iter()
            .all(|row| row.log_e_credit() == Some(ZERO))
    );
}

#[test]
fn cohort_coordinate_zero_post_duration_keeps_its_continuous_log_e_derivative() {
    let (_, mut episode) = completed(&one(), &[-2 * Q], 0, 1_000_000);
    episode.continuous_coordinate_pullback().unwrap();
    let post = episode
        .coordinate_credit_progress()
        .local_attempts()
        .iter()
        .find(|row| row.stage() == (CohortCreditStageV1::Post { program: 0 }))
        .unwrap();
    assert_eq!(post.arithmetic().exponent_numerator_q38, 0);
    assert_eq!(
        post.derivatives(),
        Some((
            ONE,
            CohortCotangentQ32V1 {
                lower_raw: -Q,
                upper_raw: -Q
            }
        ))
    );
    let incoming = post.incoming();
    assert_eq!(
        post.log_e_credit(),
        Some(CohortCotangentQ32V1 {
            lower_raw: -incoming.upper_raw(),
            upper_raw: -incoming.lower_raw(),
        })
    );
}

#[test]
fn cohort_coordinate_shared_fee_and_initial_cost_follow_original_row_order() {
    let input = source(
        vec![
            fixture_record("a", 1, "same", "public", 0, "hidden-a", 0),
            fixture_record("b", 1, "other", "public", Q / 4, "hidden-b", 0),
            fixture_record("c", 1, "same", "public", 0, "hidden-c", 0),
        ],
        Q / 4,
    );
    let (_, mut episode) = completed(&input, &[-Q, -Q, -2 * Q], 1, 1_000_000);
    episode.continuous_coordinate_pullback().unwrap();
    let progress = episode.coordinate_credit_progress();
    assert_eq!(
        progress
            .terminal_attempts()
            .iter()
            .map(|r| r.row_and_program())
            .collect::<Vec<_>>(),
        [(0, 0), (1, 1), (2, 0)]
    );
    let mut groups = [ZERO; 2];
    let mut total = ZERO;
    for (index, row) in progress.terminal_attempts().iter().enumerate() {
        assert_eq!(row.evidence(), digest(["a", "b", "c"][index]));
        let gross = row.gross_credit().unwrap();
        let cost = row.cumulative_cost_credit().unwrap();
        assert_eq!(
            (cost.lower_raw(), cost.upper_raw()),
            (-gross.upper_raw(), -gross.lower_raw())
        );
        let group = row.row_and_program().1;
        groups[group] = CohortCotangentQ32V1 {
            lower_raw: groups[group].lower_raw() + cost.lower_raw(),
            upper_raw: groups[group].upper_raw() + cost.upper_raw(),
        };
        total = CohortCotangentQ32V1 {
            lower_raw: total.lower_raw() + cost.lower_raw(),
            upper_raw: total.upper_raw() + cost.upper_raw(),
        };
        assert_eq!(row.fee_sum_after(), Some(groups[group]));
        assert_eq!(row.initial_cost_sum_after(), Some(total));
    }
    assert_eq!(
        progress.done_fee_credits()[0].expected_and_accumulated(),
        (2, 2)
    );
    assert_eq!(
        progress.done_fee_credits()[1].expected_and_accumulated(),
        (1, 1)
    );
    assert_eq!(progress.done_fee_credits()[0].paid_fee().raw(), 0);
    assert_eq!(progress.done_fee_credits()[1].paid_fee().raw(), Q / 4);
    assert_eq!(progress.done_fee_credits()[0].credit(), groups[0]);
    assert_eq!(progress.done_fee_credits()[1].credit(), groups[1]);
    assert_eq!(
        progress.receipt().unwrap().initial_cost_credit(),
        (FixedQ32::from_raw(Q / 4), total)
    );
}
