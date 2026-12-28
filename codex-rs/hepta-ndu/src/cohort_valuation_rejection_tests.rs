use pretty_assertions::assert_eq;

use super::super::tests::digest;
use super::super::tests::fixture_record;
use super::tests::plan;
use super::tests::prepared;
use super::tests::source;
use super::*;
use crate::RiccatiErrorV1;

fn one() -> CohortSourceInputV2 {
    source(vec![fixture_record(
        "a", 1, "done", "public", 0, "private", 0,
    )])
}

#[test]
fn cohort_valuation_extra_program_and_missing_assessment_are_not_discarded() {
    for extra_program in [false, true] {
        let (_, mut episode) = prepared(&one(), 1_000_000);
        let mut input = plan(&episode, &[-Q], 0);
        if extra_program {
            input.programs.push(input.programs[0].clone());
        } else {
            input.assessments.clear();
        }
        assert_eq!(
            episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
            CohortErrorV2::AssessmentShape
        );
        assert!(!episode.valuation_progress().prepared());
    }
}

#[test]
fn cohort_valuation_reordered_assessment_preserves_raw_rejected_prefix() {
    let input = source(vec![
        fixture_record("a", 1, "done", "public", 0, "private-a", 0),
        fixture_record("b", 1, "done", "public", 0, "private-b", 0),
    ]);
    let (_, mut episode) = prepared(&input, 1_000_000);
    let mut input = plan(&episode, &[-Q, -2 * Q], 0);
    input.assessments.swap(0, 1);
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::AssessmentBinding { row: 0 }
    );
    let progress = episode.valuation_progress();
    assert_eq!(progress.assessments()[0].sample().as_str(), "b");
    assert_eq!(progress.validated_assessments(), 0);
    let before = episode.local_spent_units();
    assert_eq!(
        episode.prepare_fixed_policy_valuation(&input).unwrap_err(),
        CohortErrorV2::AssessmentBinding { row: 0 }
    );
    assert_eq!(episode.local_spent_units(), before);
}

#[test]
fn cohort_valuation_bad_net_value_retains_first_terminal_return_and_failure_input() {
    let input = source(vec![
        fixture_record("a", 1, "done", "public", 0, "private-a", 0),
        fixture_record("b", 1, "done", "public", 0, "private-b", 0),
    ]);
    let (account, mut episode) = prepared(&input, 1_000_000);
    let input = plan(&episode, &[-Q, Q], 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    assert_eq!(
        episode.evaluate_fixed_policy_valuation().unwrap_err(),
        CohortErrorV2::Numeric(RiccatiErrorV1::ValueDomain)
    );
    let progress = episode.valuation_progress();
    assert_eq!(
        (progress.terminal_calls(), progress.transport_calls()),
        (2, 0)
    );
    assert!(progress.terminals()[0].complete());
    assert_eq!(progress.terminals()[0].net().unwrap().lower.raw(), -Q);
    assert_eq!(progress.terminals()[1].gross().raw(), Q);
    assert!(progress.terminals()[1].net().is_none());
    assert!(!progress.terminals()[1].complete());
    assert!(progress.receipt().is_none());
    assert!(account.snapshot().first_failure.is_some());
}

#[test]
fn cohort_valuation_terminal_precharge_rejection_precedes_numeric_work() {
    fn ready(limit: u64) -> (crate::EpisodeWorkAccountV1, EpisodeCohortV2) {
        let (account, mut episode) = prepared(&one(), limit);
        let input = plan(&episode, &[-Q], 0);
        episode.prepare_fixed_policy_valuation(&input).unwrap();
        (account, episode)
    }
    let (_, prefix) = ready(1_000_000);
    let spent = prefix.local_spent_units();
    let (account, mut episode) = ready(spent + TERMINAL_WORK);
    assert!(episode.evaluate_fixed_policy_valuation().is_err());
    assert_eq!(episode.local_spent_units(), spent + 1);
    assert_eq!(account.snapshot().first_rejected_units, Some(TERMINAL_WORK));
    assert!(episode.valuation_progress().terminals().is_empty());
    assert_eq!(episode.valuation_progress().terminal_calls(), 0);
    assert_eq!(episode.valuation_progress().transport_calls(), 0);
}

#[test]
fn cohort_valuation_completed_receipt_is_forensic_after_reentry_rejection() {
    let (_, mut episode) = prepared(&one(), 1_000_000);
    let input = plan(&episode, &[-Q], 0);
    episode.prepare_fixed_policy_valuation(&input).unwrap();
    let value = episode.evaluate_fixed_policy_valuation().unwrap().value();
    assert_eq!(
        episode.evaluate_fixed_policy_valuation().unwrap_err(),
        CohortErrorV2::ValuationAlreadyStarted
    );
    assert_eq!(
        episode.valuation_progress().receipt().unwrap().value(),
        value
    );
    assert_eq!(
        (
            episode.valuation_progress().terminal_calls(),
            episode.valuation_progress().transport_calls()
        ),
        (1, 2)
    );
}

#[test]
fn cohort_valuation_existing_reference_limit_is_not_reset() {
    assert_eq!(
        check_reference_room(COHORT_MAX_RETAINED_REFERENCES_V2, 1),
        Err(CohortErrorV2::Shape)
    );
    assert_eq!(
        check_reference_room(COHORT_MAX_RETAINED_REFERENCES_V2 - 3, 3),
        Ok(())
    );
    assert_eq!(
        check_reference_room(u64::MAX, 1),
        Err(CohortErrorV2::Arithmetic)
    );
}

#[test]
fn cohort_valuation_v1_common_fee_rejection_is_unchanged() {
    let context = crate::CountedRiccatiContextV1 {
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
    let children: Vec<_> = [(0, -Q), (Q, -3 * Q)]
        .into_iter()
        .enumerate()
        .map(|(i, (cost, net))| crate::CountedRiccatiAtomV1 {
            atom_digest: digest(&format!("atom-{i}")),
            evidence_digest: digest(&format!("evidence-{i}")),
            count: 1,
            value: RiccatiIntervalV1::point(FixedQ32::from_raw(net)).unwrap(),
            child_clock: 1,
            child_accumulated_cost_q32: FixedQ32::from_raw(cost),
        })
        .collect();
    for fee in [0, Q] {
        let service = crate::CountedRiccatiServiceV1 {
            duration: 1,
            terminal_fee_q32: FixedQ32::from_raw(fee),
            sample_count: 2,
            children: children.clone(),
        };
        assert_eq!(
            crate::evaluate_counted_riccati_v1(&context, &service).unwrap_err(),
            RiccatiErrorV1::Cost
        );
    }
}

#[test]
fn cohort_valuation_numeric_only_helper_rejects_unsupported_domain() {
    use crate::riccati_common_clock::transport_counted_sums_v2 as calc;
    let p = [FixedQ32::from_raw(0); 2];
    assert_eq!(calc(p, 1, 0, 0, 0).unwrap_err(), RiccatiErrorV1::Shape);
    assert_eq!(calc(p, 1, 16_385, 0, 0).unwrap_err(), RiccatiErrorV1::Shape);
    assert_eq!(calc(p, 10, 1, 0, 0).unwrap_err(), RiccatiErrorV1::Clock);
    assert_eq!(
        calc([FixedQ32::from_raw(Q + 1); 2], 1, 1, 0, 0).unwrap_err(),
        RiccatiErrorV1::PreferenceDomain
    );
    assert_eq!(
        calc(p, 1, 1, -4 * i128::from(Q) - 1, 0).unwrap_err(),
        RiccatiErrorV1::ValueDomain
    );
    assert_eq!(
        calc(p, 1, 1, 0, 1).unwrap_err(),
        RiccatiErrorV1::ValueDomain
    );
    assert_eq!(
        calc(p, 1, 1, 0, -1).unwrap_err(),
        RiccatiErrorV1::ValueDomain
    );
}

#[test]
fn cohort_valuation_assessment_change_alters_binding_without_changing_original_source() {
    let (_, mut a) = prepared(&one(), 1_000_000);
    let (_, mut b) = prepared(&one(), 1_000_000);
    let plan_a = plan(&a, &[-Q], 0);
    let plan_b = plan(&b, &[-2 * Q], 0);
    a.prepare_fixed_policy_valuation(&plan_a).unwrap();
    b.prepare_fixed_policy_valuation(&plan_b).unwrap();
    assert_eq!(
        a.retained_source().unwrap().digest(),
        b.retained_source().unwrap().digest()
    );
    assert_ne!(
        Digest32::of_bytes(a.valuation_progress().canonical_prefix()),
        Digest32::of_bytes(b.valuation_progress().canonical_prefix())
    );
    assert_eq!(
        (
            a.valuation_progress().terminal_calls(),
            b.valuation_progress().terminal_calls()
        ),
        (0, 0)
    );
}
