use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use super::PairedPolicyProjectionErrorV1;
use super::project_paired_policy_v1;
use crate::OpeAction;
use crate::OpePlan;
use crate::OpeRow;
use crate::estimate_ope;

const Q: u64 = 1_u64 << 32;

fn probabilities(values: &[u64]) -> Vec<ProbabilityQ32> {
    values
        .iter()
        .copied()
        .map(ProbabilityQ32::from_raw)
        .collect::<Result<Vec<_>, _>>()
        .expect("bounded fixture probabilities")
}

fn compositions(total: u64) -> Vec<[u64; 3]> {
    let mut result = Vec::new();
    for first in 0..=total {
        for second in 0..=total - first {
            result.push([first, second, total - first - second]);
        }
    }
    result
}

#[test]
fn agrees_with_complete_independent_sixteenth_grid_oracle() {
    let inputs = compositions(/*total*/ 4);
    let all_candidates = compositions(/*total*/ 16);
    let mut cases = 0;
    for behavior in &inputs {
        for baseline in &inputs {
            if behavior
                .iter()
                .zip(baseline)
                .any(|(mu, old)| *mu == 0 && *old != 0)
            {
                continue;
            }
            for bound in 0..=4 {
                // Independently enumerate every point on the full 1/16 grid.
                // In these cases all exact box endpoints lie on this grid.
                let feasible: Vec<_> = all_candidates
                    .iter()
                    .filter(|candidate| {
                        candidate
                            .iter()
                            .zip(baseline)
                            .zip(behavior)
                            .all(|((value, old), mu)| value.abs_diff(4 * old) <= bound * mu)
                    })
                    .collect();
                assert!(!feasible.is_empty());
                for proposal in &inputs {
                    let actual = project_paired_policy_v1(
                        &probabilities(&behavior.map(|v| v * (Q / 4))),
                        &probabilities(&baseline.map(|v| v * (Q / 4))),
                        &probabilities(&proposal.map(|v| v * (Q / 4))),
                        ProbabilityQ32::from_raw(bound * (Q / 4)).expect("fixture bound"),
                    )
                    .expect("normalized supported inputs");
                    let raw: Vec<_> = actual.iter().map(|v| v.raw()).collect();
                    assert_eq!(raw.iter().sum::<u64>(), Q);
                    assert!(raw.iter().all(|v| v % (Q / 16) == 0));
                    assert!(
                        raw.iter()
                            .zip(baseline)
                            .zip(behavior)
                            .all(|((value, old), mu)| {
                                u128::from(value.abs_diff(old * (Q / 4))) * u128::from(Q)
                                    <= u128::from(bound * (Q / 4)) * u128::from(mu * (Q / 4))
                            })
                    );
                    let distance: u64 = raw
                        .iter()
                        .zip(proposal)
                        .map(|(value, target)| value.abs_diff(target * (Q / 4)))
                        .sum();
                    let oracle = feasible
                        .iter()
                        .map(|candidate| {
                            candidate
                                .iter()
                                .zip(proposal)
                                .map(|(value, target)| value.abs_diff(4 * target))
                                .sum::<u64>()
                        })
                        .min()
                        .expect("baseline is feasible")
                        * (Q / 16);
                    assert_eq!(distance, oracle);
                    cases += 1;
                }
            }
        }
    }
    assert_eq!(cases, 6975);
}

#[test]
fn rejects_one_raw_unit_of_normalization_error_in_each_role() {
    let valid = probabilities(&[Q / 2, Q / 2]);
    for wrong in [Q / 2 - 1, Q / 2 + 1] {
        let invalid = probabilities(&[Q / 2, wrong]);
        for (behavior, baseline, proposal) in [
            (&invalid, &valid, &valid),
            (&valid, &invalid, &valid),
            (&valid, &valid, &invalid),
        ] {
            assert_eq!(
                project_paired_policy_v1(behavior, baseline, proposal, ProbabilityQ32::ONE),
                Err(PairedPolicyProjectionErrorV1::InvalidDistribution)
            );
        }
    }
}

#[test]
fn rejects_incomplete_and_over_limit_action_vectors() {
    let valid = probabilities(&[Q / 2, Q / 2]);
    assert_eq!(
        project_paired_policy_v1(&[], &[], &[], ProbabilityQ32::ZERO),
        Err(PairedPolicyProjectionErrorV1::ActionLimit)
    );
    assert_eq!(
        project_paired_policy_v1(&valid, &[ProbabilityQ32::ONE], &valid, ProbabilityQ32::ONE),
        Err(PairedPolicyProjectionErrorV1::MismatchedActions)
    );
    let mut oversized = vec![ProbabilityQ32::ZERO; 129];
    oversized[0] = ProbabilityQ32::ONE;
    assert_eq!(
        project_paired_policy_v1(&oversized, &oversized, &oversized, ProbabilityQ32::ONE),
        Err(PairedPolicyProjectionErrorV1::ActionLimit)
    );
}

#[test]
fn refuses_an_unsupported_baseline() {
    let behavior = probabilities(&[Q, 0]);
    let unsupported = probabilities(&[0, Q]);
    assert_eq!(
        project_paired_policy_v1(&behavior, &unsupported, &behavior, ProbabilityQ32::ONE),
        Err(PairedPolicyProjectionErrorV1::UnsupportedBaseline)
    );
}

#[test]
fn repairs_the_full_128_action_vector_in_canonical_order() {
    let baseline = probabilities(&[Q / 128; 128]);
    let mut proposal = vec![ProbabilityQ32::ZERO; 128];
    proposal[127] = ProbabilityQ32::ONE;
    let mut expected = vec![5 * (Q / 512); 63];
    expected.extend([3 * (Q / 512); 64]);
    expected.push(5 * (Q / 512));
    assert_eq!(
        project_paired_policy_v1(
            &baseline,
            &baseline,
            &proposal,
            ProbabilityQ32::from_raw(Q / 4).expect("quarter bound")
        ),
        Ok(probabilities(&expected))
    );
}

// Exact vectors retained from the original Colab outcome SHA256
// 373a5597a37a1881675a3a962e56a50452ca51905b050442b105ff8bc39bb359.
#[test]
fn matches_all_six_original_colab_boundary_vectors() {
    type ProjectionCase<'a> = (&'a [u64], &'a [u64], &'a [u64], u64, &'a [u64]);
    let cases: &[ProjectionCase<'_>] = &[
        // tiny_propensity_cannot_move
        (
            &[1, 4294967295],
            &[1, 4294967295],
            &[4294967296, 0],
            1073741824,
            &[1, 4294967295],
        ),
        // zero_support_proposal
        (
            &[4294967296, 0, 0],
            &[4294967296, 0, 0],
            &[0, 4294967296, 0],
            4294967296,
            &[4294967296, 0, 0],
        ),
        // three_action_repair
        (
            &[2147483648, 1073741824, 1073741824],
            &[1073741824, 2147483648, 1073741824],
            &[0, 0, 4294967296],
            2147483648,
            &[1073741824, 1610612736, 1610612736],
        ),
        // positive_bound_less_than_raw_cell
        (
            &[1, 1, 4294967294],
            &[1, 1, 4294967294],
            &[4294967294, 1, 1],
            1,
            &[1, 1, 4294967294],
        ),
        // maximum_cross_product
        (
            &[4294967296],
            &[4294967296],
            &[4294967296],
            4294967296,
            &[4294967296],
        ),
        // zero_bound
        (
            &[2147483648, 2147483648],
            &[0, 4294967296],
            &[4294967296, 0],
            0,
            &[0, 4294967296],
        ),
    ];
    for &(behavior, baseline, proposal, bound, expected) in cases {
        assert_eq!(
            project_paired_policy_v1(
                &probabilities(behavior),
                &probabilities(baseline),
                &probabilities(proposal),
                ProbabilityQ32::from_raw(bound).expect("original bound")
            ),
            Ok(probabilities(expected))
        );
    }
}

#[test]
fn constructed_probabilities_work_with_the_existing_ope_point_core() {
    let behavior = probabilities(&[Q / 2, Q / 2]);
    let candidate = project_paired_policy_v1(
        &behavior,
        &behavior,
        &probabilities(&[Q, 0]),
        ProbabilityQ32::from_raw(Q / 4).expect("quarter bound"),
    )
    .expect("projection");
    let plan = OpePlan {
        plan_digest: Digest32::of_bytes(b"projection-ope-synthetic-fixture"),
        outcome_watermark: 1,
        minimum_rows: 2,
        minimum_ess: FixedQ32::ONE,
        maximum_weight: FixedQ32::from_raw(5_i64 << 30),
    };
    // These are declared synthetic interoperability rows, not task-return data.
    let rows: Vec<_> = [
        ("positive", "a", FixedQ32::ONE),
        ("negative", "b", FixedQ32::ZERO),
    ]
    .into_iter()
    .map(|(decision, chosen, reward)| OpeRow {
        decision_id: StableId::new(decision).expect("fixture decision"),
        chosen_action: StableId::new(chosen).expect("fixture action"),
        complete_candidates: true,
        actions: ["a", "b"]
            .into_iter()
            .enumerate()
            .map(|(index, action)| OpeAction {
                action_id: StableId::new(action).expect("fixture action"),
                behavior_probability: behavior[index],
                evaluation_probability: candidate[index],
                predicted_outcome: FixedQ32::ZERO,
            })
            .collect(),
        finalized_outcome: Some(reward),
        outcome_observed_at: 1,
        outcome_evidence: Digest32::of_bytes(b"synthetic-reward-fixture"),
        outcome_model_evidence: Digest32::of_bytes(b"synthetic-zero-model-fixture"),
    })
    .collect();
    let estimate =
        estimate_ope(&plan, &rows).expect("existing OPE accepts constructed probabilities");
    let value = FixedQ32::from_raw(5_i64 << 29);
    assert_eq!(
        (
            estimate.ips,
            estimate.snips,
            estimate.doubly_robust,
            estimate.maximum_observed_weight,
            estimate.authority
        ),
        (
            value,
            value,
            value,
            plan.maximum_weight,
            AuthorityPosture::DENY_ALL
        )
    );
}
