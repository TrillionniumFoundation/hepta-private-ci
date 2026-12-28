use pretty_assertions::assert_eq;

use super::*;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use crate::riccati_common_clock::RiccatiContinuationV1;
use crate::riccati_common_clock::RiccatiIntervalV1;
use codex_hepta_types::FixedQ32;

const Q: i64 = 1_i64 << 32;
fn id(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}
fn owner(policy: PolicyV1) -> SessionV1 {
    SessionV1::new(ConfigV1 {
        session_id: 1,
        q_index: 0,
        q_digest: id("query"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [id("initial"); 4],
        policy,
    })
    .expect("original fixed profile")
}
fn service(index: usize, raw: i64) -> RiccatiServiceV1 {
    RiccatiServiceV1 {
        duration: 1,
        terminal_fee_q32: FixedQ32::from_raw(Q / 4_096),
        children: vec![RiccatiContinuationV1 {
            evidence_digest: id(&format!("action-{index}-two-worlds")),
            world_mask: 3,
            value: RiccatiIntervalV1 {
                lower: FixedQ32::from_raw(raw),
                upper: FixedQ32::from_raw(raw),
            },
            child_clock: 1,
            child_accumulated_cost_q32: FixedQ32::from_raw(Q / 4_096),
        }],
    }
}
fn table(snapshot: SnapshotV1) -> RiccatiActionTableV1 {
    RiccatiActionTableV1 {
        snapshot,
        context: RiccatiContextV1 {
            objective_digest: id("fixture-net-full-terminal-cost"),
            units_digest: id("fixture-units"),
            conditional_law_digest: id("same-visible-uniform-worlds"),
            continuation_digest: id("fixture-continuations"),
            preference_digest: id("held-preference"),
            world_mask: 3,
            preference_axes_q32: [FixedQ32::ZERO; 2],
            clock: 0,
            deadline: 11,
            accumulated_cost_q32: FixedQ32::ZERO,
        },
        services: std::array::from_fn(|index| {
            Some(service(index, if index == 3 { -Q } else { -2 * Q }))
        }),
    }
}

#[test]
fn strict_intervals_select_image_with_original_cost_and_pending_ack() {
    let mut current = owner(PolicyV1::Adaptive);
    let snapshot = current.snapshot();
    let input = table(snapshot);
    let r = choose_riccati_common_clock_v1(&mut current, snapshot, &input)
        .expect("unique interval winner");
    assert_eq!((r.selected_index, r.eligible_mask), (3, 31));
    assert_eq!(r.pending.phase, PhaseV1::AwaitRefinement(ModalityV1::Image));
    assert_eq!(r.pending.remaining_macs, snapshot.remaining_macs - 8_704);
    assert_eq!(r.pending.counts, [0, 0, 1, 0]);
    assert_eq!(r.pending.latent_digests, snapshot.latent_digests);
    assert_eq!(r.structural_work_units, 5 * (1 + 40 + 2));
    assert!(!r.authority.grants_any());
    assert_eq!(
        r.services[3]
            .as_ref()
            .expect("selected row")
            .projected_child_clock,
        1
    );
    // A value table is not an ACK. Original owner remains pending.
    let pending = current.clone();
    let mut reused = input.clone();
    reused.snapshot = current.snapshot();
    assert!(choose_riccati_common_clock_v1(&mut current, reused.snapshot, &reused).is_err());
    assert_eq!(current, pending);
}

#[test]
fn overlap_and_partial_menu_preserve_the_original_owner() {
    let mut current = owner(PolicyV1::Adaptive);
    let before = current.clone();
    let mut input = table(current.snapshot());
    input.services = std::array::from_fn(|index| Some(service(index, -Q)));
    let r = choose_riccati_common_clock_v1(&mut current, input.snapshot, &input);
    assert!(matches!(r, Err(RiccatiChoiceErrorV1::AmbiguousIntervals)));
    assert_eq!(current, before);
    input.services[4] = None;
    let r = choose_riccati_common_clock_v1(&mut current, input.snapshot, &input);
    assert!(matches!(r, Err(RiccatiChoiceErrorV1::CompleteMenu)));
    assert_eq!(current, before);
}

#[test]
fn stale_law_snapshot_and_late_cost_mismatch_are_atomic() {
    let mut current = owner(PolicyV1::Adaptive);
    let before = current.clone();
    let mut input = table(current.snapshot());
    input.snapshot.remaining_macs -= 1;
    let expected = current.snapshot();
    let r = choose_riccati_common_clock_v1(&mut current, expected, &input);
    assert!(matches!(
        r,
        Err(RiccatiChoiceErrorV1::Owner(
            PortfolioError::SnapshotMismatch
        ))
    ));
    assert_eq!(current, before);
    input.snapshot = current.snapshot();
    input.services[4].as_mut().expect("last service").children[0].child_accumulated_cost_q32 =
        FixedQ32::ZERO;
    let r = choose_riccati_common_clock_v1(&mut current, input.snapshot, &input);
    assert!(matches!(
        r,
        Err(RiccatiChoiceErrorV1::Service(RiccatiErrorV1::Cost))
    ));
    assert_eq!(current, before);
}

#[test]
fn clean_policy_requires_only_its_real_eligible_emit_row() {
    let mut current = owner(PolicyV1::Clean);
    let mut input = table(current.snapshot());
    for row in &mut input.services[1..] {
        *row = None;
    }
    let r =
        choose_riccati_common_clock_v1(&mut current, input.snapshot, &input).expect("emit only");
    assert_eq!((r.selected_index, r.eligible_mask), (0, 1));
    assert_eq!(r.pending.phase, PhaseV1::AwaitOutputs);
    assert_eq!(r.pending.remaining_macs, 17_408);
    assert_eq!(r.pending.counts, [0; 4]);
}

#[test]
fn actions_cannot_replace_the_common_conditional_support() {
    let mut current = owner(PolicyV1::Adaptive);
    let before = current.clone();
    let mut input = table(current.snapshot());
    input.services[3].as_mut().expect("winner").children[0].world_mask = 1;
    let r = choose_riccati_common_clock_v1(&mut current, input.snapshot, &input);
    assert!(matches!(
        r,
        Err(RiccatiChoiceErrorV1::Service(RiccatiErrorV1::Partition))
    ));
    assert_eq!(current, before);
}

#[test]
fn touching_best_bounds_are_ambiguous_and_all_five_maximum_rows_are_bounded() {
    let mut current = owner(PolicyV1::Adaptive);
    let before = current.clone();
    let mut input = table(current.snapshot());
    for row in input.services.iter_mut().flatten() {
        row.duration = 0;
        row.children[0].child_clock = 0;
        row.children[0].value = RiccatiIntervalV1 {
            lower: FixedQ32::from_raw(-3 * Q),
            upper: FixedQ32::from_raw(-2 * Q),
        };
    }
    input.services[0].as_mut().expect("emit").children[0]
        .value
        .upper = FixedQ32::from_raw(-Q);
    input.services[1].as_mut().expect("text").children[0]
        .value
        .lower = FixedQ32::from_raw(-Q);
    input.services[1].as_mut().expect("text").children[0]
        .value
        .upper = FixedQ32::from_raw(0);
    assert!(matches!(
        choose_riccati_common_clock_v1(&mut current, input.snapshot, &input),
        Err(RiccatiChoiceErrorV1::AmbiguousIntervals)
    ));
    assert_eq!(current, before);

    input.context.world_mask = u64::MAX;
    input.context.preference_axes_q32 = [FixedQ32::from_raw(-Q); 2];
    for (index, row) in input.services.iter_mut().enumerate() {
        let value = if index == 4 { -Q } else { -2 * Q };
        let row = row.as_mut().expect("all five");
        row.duration = 9;
        row.children = (0..32)
            .map(|part| RiccatiContinuationV1 {
                evidence_digest: id(&format!("action-{index}-part-{part}")),
                world_mask: 3_u64 << (2 * part),
                value: RiccatiIntervalV1 {
                    lower: FixedQ32::from_raw(value),
                    upper: FixedQ32::from_raw(value),
                },
                child_clock: 9,
                child_accumulated_cost_q32: FixedQ32::from_raw(Q / 4_096),
            })
            .collect();
    }
    let r = choose_riccati_common_clock_v1(&mut current, input.snapshot, &input)
        .expect("five bounded complete rows");
    assert_eq!(
        (r.selected_index, r.eligible_mask, r.structural_work_units),
        (4, 31, 370)
    );
    assert_eq!(r.pending.phase, PhaseV1::AwaitRefinement(ModalityV1::Video));
}
