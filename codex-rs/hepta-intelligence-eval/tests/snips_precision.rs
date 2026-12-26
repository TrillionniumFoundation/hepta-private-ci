//! Data-only numeric fixtures through public APIs; no model or real observations.

use std::fmt::Debug;

use codex_hepta_intelligence_eval::ClusterAssignment;
use codex_hepta_intelligence_eval::ClusterConfidenceError;
use codex_hepta_intelligence_eval::ClusterConfidencePlan;
use codex_hepta_intelligence_eval::OpeAction;
use codex_hepta_intelligence_eval::OpeError;
use codex_hepta_intelligence_eval::OpeInterval;
use codex_hepta_intelligence_eval::OpePlan;
use codex_hepta_intelligence_eval::OpeRow;
use codex_hepta_intelligence_eval::estimate_cluster_intervals_strict_support_v3 as estimate_cluster_intervals;
use codex_hepta_intelligence_eval::estimate_ope_strict_support_v3 as estimate_ope;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const SCALE: u64 = 1 << 32;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

struct Fixture {
    ope: OpePlan,
    confidence: ClusterConfidencePlan,
    rows: Vec<OpeRow>,
    assignments: Vec<ClusterAssignment>,
}

fn fixture(behavior_raw: u64, evaluation_raw: u64, outcomes: [FixedQ32; 2]) -> Fixture {
    let rows: Vec<_> = outcomes
        .into_iter()
        .enumerate()
        .map(|(index, outcome)| OpeRow {
            decision_id: id(&format!("snips-{index}")),
            chosen_action: id("a"),
            complete_candidates: true,
            actions: [
                ("a", behavior_raw, evaluation_raw),
                ("b", SCALE - behavior_raw, SCALE - evaluation_raw),
            ]
            .into_iter()
            .map(|(name, behavior, evaluation)| OpeAction {
                action_id: id(name),
                behavior_probability: must(ProbabilityQ32::from_raw(behavior)),
                evaluation_probability: must(ProbabilityQ32::from_raw(evaluation)),
                predicted_outcome: FixedQ32::ZERO,
            })
            .collect(),
            finalized_outcome: Some(outcome),
            outcome_observed_at: 50,
            outcome_evidence: Digest32::of_bytes(b"numeric-fixture-outcome"),
            outcome_model_evidence: Digest32::of_bytes(b"numeric-fixture-zero-model"),
        })
        .collect();
    let assignments = rows
        .iter()
        .map(|row| ClusterAssignment {
            decision_id: row.decision_id.clone(),
            cluster_id: row.decision_id.clone(),
        })
        .collect();
    Fixture {
        ope: OpePlan {
            plan_digest: Digest32::of_bytes(b"numeric-fixture-ope"),
            outcome_watermark: 100,
            minimum_rows: 2,
            minimum_ess: FixedQ32::from_raw(2 << 32),
            maximum_weight: FixedQ32::from_raw(4 << 32),
        },
        confidence: ClusterConfidencePlan {
            plan_digest: Digest32::of_bytes(b"numeric-fixture-confidence"),
            assumptions_digest: Digest32::of_bytes(b"numeric-fixture-two-clusters"),
            family_alpha_ppm: 50_000,
            simultaneous_comparisons: 1,
            minimum_clusters: 2,
        },
        rows,
        assignments,
    }
}

#[test]
fn tiny_weights_preserve_constant_rewards_after_all_public_gates() {
    for (reward_raw, legacy_ips_raw) in [(1 << 31, 0), (3 << 30, 1)] {
        let reward = FixedQ32::from_raw(reward_raw);
        let fixture = fixture(3 * SCALE / 4, /*evaluation_raw*/ 1, [reward; 2]);
        let point = must(estimate_ope(&fixture.ope, &fixture.rows));
        assert_eq!(
            (point.snips, point.ips.raw(), point.doubly_robust.raw()),
            (reward, legacy_ips_raw, legacy_ips_raw)
        );
        assert_eq!(point.effective_sample_size, fixture.ope.minimum_ess);
        assert_eq!(point.maximum_observed_weight.raw(), 1);
        let clustered = must(estimate_cluster_intervals(
            &fixture.ope,
            &fixture.confidence,
            &fixture.rows,
            &fixture.assignments,
        ));
        assert_eq!(clustered.point, point);
        assert_eq!(
            (clustered.cluster_count, clustered.largest_cluster_rows),
            (2, 1)
        );
        assert_eq!(
            clustered.snips,
            OpeInterval {
                lower: FixedQ32::ZERO,
                upper: FixedQ32::ONE,
            }
        );
        assert_eq!(clustered.authority, AuthorityPosture::DENY_ALL);
    }
}

#[test]
fn snips_is_invariant_under_exact_observed_weight_scaling() {
    let reward = FixedQ32::from_raw(1 << 30);
    for (evaluation_raw, legacy_ips_raw) in [(1, 0), (2, 1), (4, 2)] {
        let fixture = fixture(SCALE / 2, evaluation_raw, [reward; 2]);
        let point = must(estimate_ope(&fixture.ope, &fixture.rows));
        assert_eq!(
            (point.snips, point.ips.raw(), point.doubly_robust.raw()),
            (reward, legacy_ips_raw, legacy_ips_raw)
        );
    }
}

#[test]
fn snips_rounds_only_its_final_quotient_ties_to_even() {
    for (left, right, expected) in [(0, 1, 0), (1, 2, 2), (2, 3, 2), (1, 1, 1)] {
        let fixture = fixture(
            3 * SCALE / 4,
            /*evaluation_raw*/ 1,
            [FixedQ32::from_raw(left), FixedQ32::from_raw(right)],
        );
        let point = must(estimate_ope(&fixture.ope, &fixture.rows));
        assert_eq!(point.snips.raw(), expected);
        assert!((left..=right).contains(&point.snips.raw()));
    }
}

#[test]
fn zero_weight_rows_contribute_nothing_but_all_zero_weights_still_reject() {
    let half = FixedQ32::from_raw(1 << 31);
    let mut fixture = fixture(
        3 * SCALE / 4,
        /*evaluation_raw*/ 1,
        [FixedQ32::ONE, half],
    );
    fixture.ope.minimum_ess = FixedQ32::ONE;
    fixture.rows[0].actions[0].evaluation_probability = ProbabilityQ32::ZERO;
    fixture.rows[0].actions[1].evaluation_probability = ProbabilityQ32::ONE;
    assert_eq!(must(estimate_ope(&fixture.ope, &fixture.rows)).snips, half);
    fixture.rows[1].actions[0].evaluation_probability = ProbabilityQ32::ZERO;
    fixture.rows[1].actions[1].evaluation_probability = ProbabilityQ32::ONE;
    assert_eq!(
        estimate_ope(&fixture.ope, &fixture.rows),
        Err(OpeError::InsufficientSupport)
    );
    assert_eq!(
        estimate_cluster_intervals(
            &fixture.ope,
            &fixture.confidence,
            &fixture.rows,
            &fixture.assignments,
        ),
        Err(ClusterConfidenceError::Ope(OpeError::InsufficientSupport))
    );
}

#[test]
fn maximum_legal_weight_keeps_the_original_ips_and_dr_values() {
    let mut fixture = fixture(SCALE / 64, 50 * SCALE / 64, [FixedQ32::ONE; 2]);
    let fifty = FixedQ32::from_raw(50 << 32);
    fixture.ope.maximum_weight = fifty;
    let clustered = must(estimate_cluster_intervals(
        &fixture.ope,
        &fixture.confidence,
        &fixture.rows,
        &fixture.assignments,
    ));
    assert_eq!(
        (
            clustered.point.snips,
            clustered.point.ips,
            clustered.point.doubly_robust,
        ),
        (FixedQ32::ONE, fifty, fifty)
    );
}
