//! Retained/current complete policy-bound NDU consumer exercise.
mod error;
mod evaluation_digest;
mod evaluator;
mod fixed;
mod model;
#[cfg(feature = "hia-native")]
mod pareto_native;
#[cfg(feature = "hia-native")]
mod scalarization_native;
#[cfg(not(feature = "hia-native"))]
mod scoring;

pub use error::NduError;
pub use fixed::mul_q32_ties_even;
pub use model::*;

use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use evaluator::evaluate_candidates_with_policy;
use evaluator::legacy_evaluation_policy;

#[derive(Clone)]
struct Case {
    set: ContributionSet,
    profile: UtilityProfile,
    scalarization: Option<ScalarizationProfile>,
    policy: EvaluationPolicyV1,
}

fn id(text: &str) -> StableId {
    StableId::new(text).unwrap()
}
fn axis(index: usize) -> StableId {
    id(&format!("axis-{index:02}"))
}
fn number(value: i64) -> FixedQ32 {
    FixedQ32::from_raw(value)
}
fn cell(axis: StableId, raw: i64) -> AxisValue {
    AxisValue {
        axis,
        value: number(raw),
    }
}

fn case(rows: Vec<Vec<i64>>, directions: &[AxisDirection], tolerance: i64) -> Case {
    let profile = UtilityProfile {
        profile_id: id("pareto-policy-consumer"),
        axis_registry_digest: Digest32::of_bytes(b"registry"),
        normalization_manifest_digest: Digest32::of_bytes(b"normalization"),
        dimensions: directions
            .iter()
            .copied()
            .enumerate()
            .map(|(i, d)| (axis(i), d))
            .collect(),
        risk_ceilings: vec![AxisLimit {
            axis: id("risk"),
            maximum: FixedQ32::ONE,
        }],
        resource_ceilings: vec![AxisLimit {
            axis: id("resource"),
            maximum: FixedQ32::ONE,
        }],
        required_organs: RequiredOrganSet {
            organ_ids: vec![id("organ")],
        },
    };
    let mut policy = legacy_evaluation_policy(&profile).unwrap();
    for value in &mut policy.pareto_absolute_tolerances {
        value.value = number(tolerance);
    }
    let objective_digest = Digest32::of_bytes(b"objective");
    let generation = Generation::new(1).unwrap();
    let contributions = rows
        .into_iter()
        .enumerate()
        .map(|(i, values)| UtilityContribution {
            candidate_id: if i == 0 {
                id("abstain")
            } else {
                id(&format!("candidate-{i:03}"))
            },
            organ_id: id("organ"),
            objective_digest,
            generation,
            feasibility: FeasibilityPosture::Feasible,
            utility: values
                .into_iter()
                .enumerate()
                .map(|(a, v)| cell(axis(a), v))
                .collect(),
            risk: vec![cell(id("risk"), 0)],
            resource: vec![cell(id("resource"), 0)],
            uncertainty: (0..directions.len()).map(|a| cell(axis(a), 0)).collect(),
            support_digest: Digest32::of_bytes(format!("support-{i}").as_bytes()),
        })
        .collect();
    Case {
        set: ContributionSet {
            objective_digest,
            generation,
            contributions,
        },
        profile,
        scalarization: None,
        policy,
    }
}

fn weights(case: &mut Case, raw: &[i64]) {
    case.scalarization = Some(ScalarizationProfile {
        profile_id: id("weights"),
        weights: raw
            .iter()
            .copied()
            .enumerate()
            .map(|(i, raw)| cell(axis(i), raw))
            .collect(),
    });
}

fn emit(label: &str, case: Case) {
    let result =
        evaluate_candidates_with_policy(case.set, case.profile, case.scalarization, case.policy);
    match &result {
        Ok(value) => println!("{label}\tOK:{:?}\t{result:?}", value.base.disposition),
        Err(error) => println!("{label}\tERR:{}:{error:?}\t{result:?}", error.code()),
    }
}

fn main() {
    use AxisDirection::Maximize as Max;
    use AxisDirection::Minimize as Min;
    let extremes = [
        i64::MIN,
        i64::MIN + 1,
        -(1_i64 << 32),
        -1,
        0,
        1,
        1_i64 << 32,
        i64::MAX - 1,
        i64::MAX,
    ];
    for direction in [Max, Min] {
        for tolerance in [0, 1, 1_i64 << 32, i64::MAX] {
            for left in extremes {
                for right in extremes {
                    emit(
                        "full-signed-pair",
                        case(vec![vec![left], vec![right]], &[direction], tolerance),
                    );
                }
            }
        }
    }
    emit("explicit-abstain", case(vec![vec![0]], &[Max], 0));
    let tradeoff = case(vec![vec![-1, -1], vec![2, 0], vec![0, 2]], &[Max, Max], 0);
    emit("pareto-slow", tradeoff.clone());
    let mut weighted = tradeoff.clone();
    weights(&mut weighted, &[1 << 32, 0]);
    emit("scalar-winner", weighted);
    let mut weighted = tradeoff.clone();
    weights(&mut weighted, &[1 << 31, 1 << 31]);
    emit("scalar-tie", weighted);
    let cycle = case(
        vec![vec![0, 0, 0], vec![2, 1, 0], vec![0, 2, 1], vec![1, 0, 2]],
        &[Max, Max, Max],
        1,
    );
    for a in 0..4 {
        for b in 0..4 {
            for c in 0..4 {
                for d in 0..4 {
                    if [a, b, c, d]
                        .iter()
                        .collect::<std::collections::BTreeSet<_>>()
                        .len()
                        != 4
                    {
                        continue;
                    }
                    let mut value = cycle.clone();
                    value.set.contributions = [a, b, c, d]
                        .map(|i| cycle.set.contributions[i].clone())
                        .to_vec();
                    emit("cycle-permutation", value);
                }
            }
        }
    }
    let mut seed = 0x4e44555041524554_u64;
    for dimensions in 1..=8 {
        for count in [1, 2, 7, 32, 128] {
            for variant in 0..4 {
                let directions: Vec<_> = (0..dimensions)
                    .map(|a| if a % 2 == 0 { Max } else { Min })
                    .collect();
                let rows = (0..count)
                    .map(|i| {
                        (0..dimensions)
                            .map(|_| {
                                seed ^= seed << 13;
                                seed ^= seed >> 7;
                                seed ^= seed << 17;
                                match variant {
                                    0 => extremes[i % extremes.len()],
                                    1 => 0,
                                    2 => (seed as i64) % 100,
                                    _ => seed as i64,
                                }
                            })
                            .collect()
                    })
                    .collect();
                let mut value = case(
                    rows,
                    &directions,
                    if variant % 2 == 0 { 0 } else { i64::MAX },
                );
                if variant >= 2 {
                    let q = (1_i64 << 32) / dimensions as i64;
                    let mut raw = vec![q; dimensions];
                    raw[dimensions - 1] += (1_i64 << 32) - q * dimensions as i64;
                    weights(&mut value, &raw);
                }
                value.set.contributions.reverse();
                emit("bounded-matrix", value);
            }
        }
    }
    for operator in [
        AggregationOperator::Sum,
        AggregationOperator::Maximum,
        AggregationOperator::Minimum,
        AggregationOperator::RequireEqual,
    ] {
        let mut value = case(vec![vec![0, 0], vec![4, -2]], &[Max, Min], 1);
        let mut extra = value.set.contributions[1].clone();
        extra.organ_id = id("other-organ");
        value.set.contributions.push(extra);
        for rules in [
            &mut value.policy.utility_rules,
            &mut value.policy.risk_rules,
            &mut value.policy.resource_rules,
            &mut value.policy.uncertainty_rules,
        ] {
            for rule in rules {
                rule.operator = operator;
            }
        }
        emit("aggregation-operators", value);
    }
    let basic = case(vec![vec![0], vec![1]], &[Max], 0);
    let mut value = basic.clone();
    value.set.contributions[1].feasibility = FeasibilityPosture::HardConstraintViolation;
    emit("hard-filter", value);
    let mut value = basic.clone();
    value.set.contributions[1].risk[0].value = number((1 << 32) + 1);
    emit("risk-filter", value);
    let mut value = basic.clone();
    value.set.contributions[1].resource[0].value = number((1 << 32) + 1);
    emit("resource-filter", value);
    macro_rules! bad {
        ($name:literal, $value:ident, $body:block) => {{
            let mut $value = basic.clone(); $body emit($name, $value);
        }};
    }
    bad!("empty-axis-registry", v, {
        v.profile.axis_registry_digest = Digest32::ZERO;
    });
    bad!("empty-normalization", v, {
        v.profile.normalization_manifest_digest = Digest32::ZERO;
    });
    bad!("empty-dimensions", v, {
        v.profile.dimensions.clear();
    });
    bad!("too-many-dimensions", v, {
        v.profile.dimensions = (0..9).map(|a| (axis(a), Max)).collect();
    });
    bad!("too-many-organs", v, {
        v.profile.required_organs.organ_ids = (0..33).map(|a| id(&format!("organ-{a}"))).collect();
    });
    bad!("duplicate-dimension", v, {
        v.profile.dimensions.push(v.profile.dimensions[0].clone());
    });
    bad!("negative-ceiling", v, {
        v.profile.risk_ceilings[0].maximum = number(-1);
    });
    bad!("empty-objective", v, {
        v.set.objective_digest = Digest32::ZERO;
    });
    bad!("empty-contributions", v, {
        v.set.contributions.clear();
    });
    bad!("too-many-contributions", v, {
        v.set.contributions = vec![v.set.contributions[0].clone(); 4097];
    });
    bad!("mixed-objective", v, {
        v.set.contributions[0].objective_digest = Digest32::of_bytes(b"other");
    });
    bad!("mixed-generation", v, {
        v.set.contributions[0].generation = Generation::new(2).unwrap();
    });
    bad!("duplicate-rule", v, {
        v.policy
            .utility_rules
            .push(v.policy.utility_rules[0].clone());
    });
    bad!("missing-rule", v, {
        v.policy.utility_rules.clear();
    });
    bad!("unexpected-rule", v, {
        v.policy.utility_rules.push(AxisAggregationRule {
            axis: id("unknown"),
            operator: AggregationOperator::Sum,
        });
    });
    bad!("negative-tolerance", v, {
        v.policy.pareto_absolute_tolerances[0].value = number(-1);
    });
    bad!("empty-support", v, {
        v.set.contributions[0].support_digest = Digest32::ZERO;
    });
    bad!("duplicate-contribution", v, {
        v.set.contributions.push(v.set.contributions[0].clone());
    });
    bad!("duplicate-axis", v, {
        let duplicate = v.set.contributions[0].utility[0].clone();
        v.set.contributions[0].utility.push(duplicate);
    });
    bad!("unknown-axis", v, {
        v.set.contributions[0].utility[0].axis = id("unknown");
    });
    bad!("missing-abstain", v, {
        v.set.contributions[0].candidate_id = id("not-abstain");
    });
    bad!("missing-organ", v, {
        v.profile.required_organs.organ_ids.push(id("required"));
    });
    bad!("missing-utility", v, {
        v.set.contributions[0].utility.clear();
    });
    bad!("missing-uncertainty", v, {
        v.set.contributions[0].uncertainty.clear();
    });
    bad!("missing-risk", v, {
        v.set.contributions[0].risk.clear();
    });
    bad!("abstain-infeasible", v, {
        v.set.contributions[0].feasibility = FeasibilityPosture::HardConstraintViolation;
    });
    bad!("conflicting-aggregation", v, {
        let mut extra = v.set.contributions[0].clone();
        extra.organ_id = id("other");
        extra.utility[0].value = number(1);
        v.set.contributions.push(extra);
        v.policy.utility_rules[0].operator = AggregationOperator::RequireEqual;
    });
    bad!("overflow-aggregation", v, {
        v.set.contributions[0].utility[0].value = number(i64::MAX);
        let mut extra = v.set.contributions[0].clone();
        extra.organ_id = id("other");
        v.set.contributions.push(extra);
    });
    emit("too-many-candidates", case(vec![vec![0]; 129], &[Max], 0));
    for raw in [
        vec![1 << 32],
        vec![0, 0],
        vec![-1, (1 << 32) + 1],
        vec![(1 << 32) + 1, -1],
    ] {
        let mut value = tradeoff.clone();
        weights(&mut value, &raw);
        emit("invalid-scalarization", value);
    }
    let mut value = basic;
    let mut rows = Vec::new();
    for index in 0..4096 {
        let mut row = value.set.contributions[index % 2].clone();
        row.organ_id = id(&format!("organ-{index:04}"));
        row.utility[0].value = number(index as i64 % 3);
        rows.push(row);
    }
    value.set.contributions = rows;
    value.profile.required_organs.organ_ids.clear();
    emit("maximum-contributions", value);
}
