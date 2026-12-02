use std::collections::{BTreeMap, BTreeSet};

use crate::*;
use codex_hepta_types::{Digest32, FixedQ32, ProbabilityQ32, StableId};

const Q: i128 = 1_i128 << 64;

fn id(name: &str) -> StableId {
    StableId::new(name).unwrap()
}
fn hash(name: &str) -> Digest32 {
    Digest32::of_bytes(name.as_bytes())
}
fn amount(value: i64) -> FixedQ32 {
    FixedQ32::from_raw(value * (1_i64 << 32))
}
fn context() -> InformationContextV1 {
    InformationContextV1 {
        owner_epoch_digest: hash("owner-epoch"),
        intent_digest: hash("original-intent"),
        model_snapshot_digest: hash("model"),
        information_state_digest: hash("full-history"),
        objective_digest: hash("objective"),
        theta_digest: hash("theta"),
        numeric_profile_digest: hash("exact-q64"),
    }
}
fn profile() -> UtilityProfile {
    UtilityProfile {
        profile_id: id("profile"),
        axis_registry_digest: hash("units"),
        normalization_manifest_digest: hash("normalization"),
        dimensions: vec![(id("utility"), AxisDirection::Maximize)],
        risk_ceilings: vec![],
        resource_ceilings: vec![],
        required_organs: RequiredOrganSet { organ_ids: vec![] },
    }
}
fn cost(p: &UtilityProfile, c: &InformationContextV1, fee: FixedQ32) -> InformationCostManifestV1 {
    InformationCostManifestV1 {
        context_digest: c.digest().unwrap(),
        accounting_manifest_digest: hash("accounting"),
        utility_profile_digest: canonical_utility_profile_digest(p).unwrap(),
        axis_registry_digest: p.axis_registry_digest,
        normalization_manifest_digest: p.normalization_manifest_digest,
        price_manifest_digest: hash("prices"),
        complete_cost_evidence_digest: hash("complete-fees"),
        utility_axis: id("utility"),
        total_fee_upper: fee,
    }
}
fn ledger() -> InformationCostJournalV1 {
    InformationCostJournalV1::new(context().owner_epoch_digest, hash("accounting"), amount(10))
        .unwrap()
}
fn law(name: &str, gain: i128) -> InformationLawValueV1 {
    InformationLawValueV1 {
        law_digest: hash(name),
        baseline_q64: Q,
        keep_q64: Q,
        proposed_q64: Q + gain,
    }
}

#[test]
fn certain_fee_is_not_scaled_by_stored_branch_mass() {
    let branches = [
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(1_u64 << 31).unwrap(),
            continuation: amount(8),
            outcome_fee: amount(2),
        },
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(1_u64 << 30).unwrap(),
            continuation: amount(4),
            outcome_fee: FixedQ32::ZERO,
        },
    ];
    let value = information_backup_v1(&branches, amount(2)).unwrap();
    assert_eq!(
        value,
        InformationBackupV1 {
            value_q64: 2 * Q,
            weight_sum_q32: 3_u64 << 30
        }
    );
    // Putting the same unconditional fee in every branch incorrectly gives 2.5.
    let wrongly_scaled_fee = (2 * Q) * i128::from(value.weight_sum_q32) / (1_i128 << 32);
    assert_eq!(4 * Q - wrongly_scaled_fee, 5 * Q / 2);
}

#[test]
fn original_graph_solver_agrees_on_fee_placement() {
    let graph = SngrGraphShadowV1 {
        root: "decision".into(),
        legal_actions: BTreeSet::from(["plan".into()]),
        nodes: BTreeMap::from([
            (
                "decision".into(),
                SngrGraphNodeShadowV1::Decision {
                    actions: vec![SngrActionShadowV1 {
                        name: "plan".into(),
                        successor: "chance".into(),
                        compute_cost: 2.0,
                        task_reward: 0.0,
                    }],
                },
            ),
            (
                "chance".into(),
                SngrGraphNodeShadowV1::Chance {
                    outcomes: vec![
                        SngrChanceShadowV1 {
                            successor: "a".into(),
                            probability: 0.25,
                        },
                        SngrChanceShadowV1 {
                            successor: "b".into(),
                            probability: 0.75,
                        },
                    ],
                },
            ),
            ("a".into(), SngrGraphNodeShadowV1::Terminal { utility: 4.0 }),
            ("b".into(), SngrGraphNodeShadowV1::Terminal { utility: 8.0 }),
        ]),
    };
    let actual = evaluate_sngr_graph_shadow(&graph).unwrap();
    let branches = [
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(1_u64 << 30).unwrap(),
            continuation: amount(4),
            outcome_fee: FixedQ32::ZERO,
        },
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(3_u64 << 30).unwrap(),
            continuation: amount(8),
            outcome_fee: FixedQ32::ZERO,
        },
    ];
    assert_eq!(actual.root_utility, 5.0);
    assert_eq!(
        information_backup_v1(&branches, amount(2))
            .unwrap()
            .value_q64,
        5 * Q
    );
    assert!(!actual.authority.grants_any());
}

#[test]
fn exact_backup_does_not_round_away_half_a_q32_unit() {
    let branch = InformationBranchV1 {
        weight: ProbabilityQ32::from_raw(1_u64 << 31).unwrap(),
        continuation: FixedQ32::from_raw(-1),
        outcome_fee: FixedQ32::ZERO,
    };
    assert_eq!(
        information_backup_v1(&[branch], FixedQ32::ZERO)
            .unwrap()
            .value_q64,
        -(1_i128 << 31)
    );
    assert_eq!(
        FixedQ32::from_raw(-1)
            .checked_mul(FixedQ32::from_raw(1_i64 << 31))
            .unwrap(),
        FixedQ32::ZERO
    );
}

#[test]
fn positive_planning_fee_breaks_single_state_free_keep_guarantee() {
    let c = context();
    let p = profile();
    let q = [law("one-law", 0)];
    assert_eq!(
        gross_common_keep_choice_v1(&q),
        Ok(GrossKeepChoiceV1::Proposed)
    );
    let fee = cost(&p, &c, FixedQ32::from_raw(1));
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&fee),
            &q,
            &ledger()
        ),
        InformationPreSpendV1::AbstainNoStrictNetGain {
            minimum_advantage_q64: -(1_i128 << 32)
        }
    );
}

#[test]
fn missing_units_normalization_or_price_never_becomes_zero_cost() {
    let c = context();
    let p = profile();
    let q = [law("law", 100 * Q)];
    let quote = cost(&p, &c, FixedQ32::ZERO);
    assert_eq!(
        information_pre_spend_v1(&p, &c, InformationCostKnowledgeV1::Unknown, &q, &ledger()),
        InformationPreSpendV1::AbstainUnknown(InformationCostErrorV1::MissingPrice)
    );
    for (which, expected) in [
        (0, InformationCostErrorV1::MissingUnits),
        (1, InformationCostErrorV1::MissingNormalization),
        (2, InformationCostErrorV1::MissingPrice),
        (3, InformationCostErrorV1::MissingCostEvidence),
    ] {
        let mut broken = quote.clone();
        match which {
            0 => broken.axis_registry_digest = Digest32::ZERO,
            1 => broken.normalization_manifest_digest = Digest32::ZERO,
            2 => broken.price_manifest_digest = Digest32::ZERO,
            3 => broken.complete_cost_evidence_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        assert_eq!(
            information_pre_spend_v1(
                &p,
                &c,
                InformationCostKnowledgeV1::Declared(&broken),
                &q,
                &ledger()
            ),
            InformationPreSpendV1::AbstainUnknown(expected)
        );
    }
}

