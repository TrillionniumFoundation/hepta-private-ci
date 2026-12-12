use std::collections::BTreeMap;
use std::collections::BTreeSet;

use crate::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::FixedQ32;
use codex_hepta_types::ProbabilityQ32;
use codex_hepta_types::StableId;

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
    InformationCostJournalV1::new(
        context().owner_epoch_digest,
        hash("accounting"),
        amount(/*value*/ 10),
    )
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
            continuation: amount(/*value*/ 8),
            outcome_fee: amount(/*value*/ 2),
        },
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(1_u64 << 30).unwrap(),
            continuation: amount(/*value*/ 4),
            outcome_fee: FixedQ32::ZERO,
        },
    ];
    let value = information_backup_v1(&branches, amount(/*value*/ 2)).unwrap();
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
            continuation: amount(/*value*/ 4),
            outcome_fee: FixedQ32::ZERO,
        },
        InformationBranchV1 {
            weight: ProbabilityQ32::from_raw(3_u64 << 30).unwrap(),
            continuation: amount(/*value*/ 8),
            outcome_fee: FixedQ32::ZERO,
        },
    ];
    assert_eq!(actual.root_utility, 5.0);
    assert_eq!(
        information_backup_v1(&branches, amount(/*value*/ 2))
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
        continuation: FixedQ32::from_raw(/*raw*/ -1),
        outcome_fee: FixedQ32::ZERO,
    };
    assert_eq!(
        information_backup_v1(&[branch], FixedQ32::ZERO)
            .unwrap()
            .value_q64,
        -(1_i128 << 31)
    );
    assert_eq!(
        FixedQ32::from_raw(/*raw*/ -1)
            .checked_mul(FixedQ32::from_raw(1_i64 << 31))
            .unwrap(),
        FixedQ32::ZERO
    );
}

#[test]
fn positive_planning_fee_breaks_single_state_free_keep_guarantee() {
    let c = context();
    let p = profile();
    let q = [law("one-law", /*gain*/ 0)];
    assert_eq!(
        gross_common_keep_choice_v1(&q),
        Ok(GrossKeepChoiceV1::Proposed)
    );
    let fee = cost(&p, &c, FixedQ32::from_raw(/*raw*/ 1));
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

#[test]
fn same_policy_two_law_keep_is_gross_only_and_gain_must_cover_every_law() {
    let c = context();
    let p = profile();
    let fee = cost(&p, &c, amount(/*value*/ 1));
    let conflict = [law("own", 2 * Q), law("external", -Q)];
    assert_eq!(
        gross_common_keep_choice_v1(&conflict),
        Ok(GrossKeepChoiceV1::Keep)
    );
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&fee),
            &conflict,
            &ledger()
        ),
        InformationPreSpendV1::AbstainNoStrictNetGain {
            minimum_advantage_q64: -2 * Q
        }
    );
    let both = [law("own", 2 * Q), law("external", 3 * Q)];
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&fee),
            &both,
            &ledger()
        ),
        InformationPreSpendV1::ConditionalPlan {
            minimum_advantage_q64: Q
        }
    );
}

#[test]
fn stale_theta_or_accounting_contract_abstains_before_spending() {
    let c = context();
    let p = profile();
    let quote = cost(&p, &c, amount(/*value*/ 1));
    let mut changed = c.clone();
    changed.theta_digest = hash("different-theta");
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &changed,
            InformationCostKnowledgeV1::Declared(&quote),
            &[law("law", 2 * Q)],
            &ledger()
        ),
        InformationPreSpendV1::AbstainUnknown(InformationCostErrorV1::SnapshotMismatch)
    );
    let mut different = quote;
    different.accounting_manifest_digest = hash("different-units-and-prices");
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&different),
            &[law("law", 2 * Q)],
            &ledger()
        ),
        InformationPreSpendV1::AbstainUnknown(InformationCostErrorV1::SnapshotMismatch)
    );
}

#[test]
fn no_implicit_multi_axis_scalarization_or_law_average() {
    let c = context();
    let mut p = profile();
    p.dimensions.push((id("other"), AxisDirection::Maximize));
    let quote = cost(&p, &c, amount(/*value*/ 1));
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&quote),
            &[law("law", 2 * Q)],
            &ledger()
        ),
        InformationPreSpendV1::AbstainUnknown(InformationCostErrorV1::UnsupportedUtilityAxes)
    );
    let mut invalid = law("law", Q);
    invalid.keep_q64 -= 1;
    assert_eq!(
        gross_common_keep_choice_v1(&[invalid]),
        Err(InformationCostErrorV1::KeepIdentityMismatch)
    );
}

#[test]
fn unknown_outcome_is_not_refunded_replayed_or_called_free_abstain() {
    let c = context();
    let p = profile();
    let quote = cost(&p, &c, amount(/*value*/ 1));
    let mut journal = ledger();
    let event = journal
        .reserve_phase(
            &c,
            InformationPhaseV1::Plan,
            hash("accounting"),
            amount(/*value*/ 1),
        )
        .unwrap();
    journal
        .observe(event, InformationCostObservationV1::Unknown)
        .unwrap();
    assert_eq!(journal.observed_total(), Ok(None));
    assert_eq!(journal.reserved_total(), amount(/*value*/ 1));
    assert_eq!(
        journal.reserve_phase(
            &c,
            InformationPhaseV1::Plan,
            hash("accounting"),
            FixedQ32::ZERO
        ),
        Err(InformationCostErrorV1::DuplicatePhase)
    );
    assert_eq!(
        journal.observe(
            event,
            InformationCostObservationV1::Measured(FixedQ32::ZERO)
        ),
        Err(InformationCostErrorV1::ObservationAlreadySealed)
    );
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&quote),
            &[law("law", 2 * Q)],
            &journal
        ),
        InformationPreSpendV1::UnknownAlreadyCharged { event_id: event }
    );
}

#[test]
fn successful_inverse_adds_its_cost_and_does_not_erase_failed_plan() {
    let c = context();
    let mut journal = ledger();
    let plan = journal
        .reserve_phase(
            &c,
            InformationPhaseV1::Plan,
            hash("accounting"),
            amount(/*value*/ 2),
        )
        .unwrap();
    journal
        .observe(
            plan,
            InformationCostObservationV1::Measured(amount(/*value*/ 1)),
        )
        .unwrap();
    let inverse = journal
        .reserve_phase(
            &c,
            InformationPhaseV1::Inverse,
            hash("accounting"),
            amount(/*value*/ 1),
        )
        .unwrap();
    journal
        .observe(
            inverse,
            InformationCostObservationV1::Measured(amount(/*value*/ 1)),
        )
        .unwrap();
    assert_eq!(journal.observed_total(), Ok(Some(amount(/*value*/ 2))));
    assert_eq!(journal.reserved_total(), amount(/*value*/ 3));
    assert_eq!(journal.entries().count(), 2);
}

#[test]
fn phase_cannot_mix_new_model_or_units_under_the_original_intent() {
    let c = context();
    let mut journal = ledger();
    journal
        .reserve_phase(
            &c,
            InformationPhaseV1::Plan,
            hash("accounting"),
            amount(/*value*/ 1),
        )
        .unwrap();
    let mut changed = c.clone();
    changed.model_snapshot_digest = hash("another-model");
    assert_eq!(
        journal.reserve_phase(
            &changed,
            InformationPhaseV1::Validate,
            hash("accounting"),
            amount(/*value*/ 1)
        ),
        Err(InformationCostErrorV1::SnapshotMismatch)
    );
    assert_eq!(
        journal.reserve_phase(
            &c,
            InformationPhaseV1::Validate,
            hash("another-price"),
            amount(/*value*/ 1)
        ),
        Err(InformationCostErrorV1::SnapshotMismatch)
    );
}

#[test]
fn cost_overrun_is_observed_not_clipped_and_fences_new_reservations() {
    let c = context();
    let mut journal = ledger();
    let event = journal
        .reserve_phase(
            &c,
            InformationPhaseV1::Plan,
            hash("accounting"),
            amount(/*value*/ 1),
        )
        .unwrap();
    journal
        .observe(
            event,
            InformationCostObservationV1::Measured(amount(/*value*/ 2)),
        )
        .unwrap();
    assert!(journal.observed_overrun());
    assert_eq!(journal.observed_total(), Ok(Some(amount(/*value*/ 2))));
    assert_eq!(
        journal.reserve_phase(
            &c,
            InformationPhaseV1::Execute,
            hash("accounting"),
            amount(/*value*/ 1)
        ),
        Err(InformationCostErrorV1::ReservationExceeded)
    );
}

#[test]
fn overflowing_utility_difference_is_unknown_and_not_a_plan() {
    let c = context();
    let p = profile();
    let quote = cost(&p, &c, FixedQ32::ZERO);
    let overflow = InformationLawValueV1 {
        law_digest: hash("law"),
        baseline_q64: i128::MIN,
        keep_q64: i128::MIN,
        proposed_q64: i128::MAX,
    };
    assert_eq!(
        information_pre_spend_v1(
            &p,
            &c,
            InformationCostKnowledgeV1::Declared(&quote),
            &[overflow],
            &ledger()
        ),
        InformationPreSpendV1::AbstainUnknown(InformationCostErrorV1::Arithmetic)
    );
}
