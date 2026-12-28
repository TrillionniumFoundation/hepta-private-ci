use super::*;
use crate::CountedRiccatiContextV1;
use crate::JointCountedContinuationV1;
use crate::RiccatiIntervalV1;
use crate::modality_portfolio::ConfigV1;
use crate::modality_portfolio::ModalityV1;
use crate::modality_portfolio::PhaseV1;
use crate::modality_portfolio::PolicyV1;
use codex_hepta_bellman_operator::WorldModelSampleV1;
use codex_hepta_bellman_operator::fit_joint_transition_model;
use codex_hepta_bellman_operator::predict_joint_transition;
use pretty_assertions::assert_eq;

pub(crate) const Q: i64 = 1_i64 << 32;
pub(crate) fn checked<T, E: std::fmt::Debug>(r: Result<T, E>) -> T {
    match r {
        Ok(v) => v,
        Err(e) => panic!("counted owner fixture: {e:?}"),
    }
}
pub(crate) fn id(s: &str) -> StableId {
    checked(StableId::new(s))
}
pub(crate) fn hash(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
pub(crate) fn limits() -> WorkControlV1 {
    checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 100_000_000,
    ))
    .0
}
fn owner(policy: PolicyV1) -> SessionV1 {
    checked(SessionV1::new(ConfigV1 {
        session_id: 1,
        q_index: 0,
        q_digest: hash("fixture-query"),
        budget_macs: 351_232,
        init_macs: 3_584,
        max_refinements: 2,
        decoder_macs: [6_656, 69_632, 53_248, 200_704],
        refine_macs: [8_704; 4],
        latent_digests: [hash("text"), hash("audio"), hash("image"), hash("video")],
        policy,
    }))
}

/// Explicit synthetic data through the real immutable model API.
/// 65 atoms/action exceed the old 32-atom and 64-world surface.
/// Outcomes are join keys, not extra rewards.
pub(crate) fn fixture(
    snapshot: SnapshotV1,
) -> (
    JointWorldModelV1,
    CountedPortfolioActionMapV1,
    CountedPortfolioTableV1,
) {
    let ids = ["emit", "text", "audio", "image", "video"].map(id);
    let mut samples = Vec::new();
    for (slot, action) in ids.iter().enumerate() {
        for n in 0..65 {
            samples.push(WorldModelSampleV1 {
                sample_id: id(&format!("sample-{slot}-{n}")),
                state_id: id("state"),
                action_id: action.clone(),
                next_state_id: id("state"),
                outcome: FixedQ32::from_raw(n),
                evidence_digest: hash(&format!("evidence-{slot}-{n}")),
            });
        }
    }
    let model = checked(fit_joint_transition_model(
        id("model"),
        hash("dataset"),
        samples,
    ));
    let predictions = ids
        .each_ref()
        .map(|a| checked(predict_joint_transition(&model, &id("state"), a)));
    let context = CountedPortfolioContextV1 {
        model_id: id("model"),
        dataset_digest: hash("dataset"),
        model_digest: predictions[0].model_digest,
        state_id: id("state"),
        objective_digest: hash("complete-terminal-cost"),
        units_digest: hash("units"),
        continuation_digest: hash("fixture-continuation"),
        preference_digest: hash("held-P"),
        preference_axes_q32: [FixedQ32::ZERO; 2],
        clock: 0,
        deadline: 11,
        accumulated_cost_q32: FixedQ32::ZERO,
    };
    let rows = predictions.map(|p| {
        Some(JointCountedRequestV1 {
            model_id: p.model_id,
            dataset_digest: p.dataset_digest,
            state_id: p.state_id,
            action_id: p.action_id,
            context: CountedRiccatiContextV1 {
                objective_digest: context.objective_digest,
                units_digest: context.units_digest,
                conditional_law_digest: p.estimate_digest,
                source_counts_digest: p.model_digest,
                continuation_digest: context.continuation_digest,
                preference_digest: context.preference_digest,
                preference_axes_q32: context.preference_axes_q32,
                clock: context.clock,
                deadline: context.deadline,
                accumulated_cost_q32: context.accumulated_cost_q32,
            },
            duration: 0,
            terminal_fee_q32: FixedQ32::ZERO,
            continuations: p
                .atoms
                .into_iter()
                .enumerate()
                .map(|(i, atom)| JointCountedContinuationV1 {
                    next_state_id: atom.next_state_id,
                    outcome: atom.outcome,
                    value: checked(RiccatiIntervalV1::point(FixedQ32::from_raw(-Q))),
                    child_clock: 0,
                    child_accumulated_cost_q32: FixedQ32::ZERO,
                    evidence_digest: hash(&format!("continuation-{i}")),
                })
                .collect(),
        })
    });
    let mut table = CountedPortfolioTableV1 {
        snapshot,
        query_digest: hash("fixture-query"),
        context: context.clone(),
        rows,
    };
    price(
        &mut table,
        context,
        [-2 * Q, -Q, -2 * Q, -Q / 2, -2 * Q],
        [0; 5],
        [0; 5],
    );
    (model, checked(CountedPortfolioActionMapV1::new(ids)), table)
}

/// Complete terminal reward construction for this toy only.
pub(crate) fn price(
    table: &mut CountedPortfolioTableV1,
    context: CountedPortfolioContextV1,
    gross: [i64; 5],
    duration: [u8; 5],
    fee: [i64; 5],
) {
    table.context = context.clone();
    for (i, row) in table.rows.iter_mut().enumerate() {
        if let Some(row) = row {
            row.context.objective_digest = context.objective_digest;
            row.context.units_digest = context.units_digest;
            row.context.continuation_digest = context.continuation_digest;
            row.context.preference_digest = context.preference_digest;
            row.context.preference_axes_q32 = context.preference_axes_q32;
            row.context.clock = context.clock;
            row.context.deadline = context.deadline;
            row.context.accumulated_cost_q32 = context.accumulated_cost_q32;
            row.duration = duration[i];
            row.terminal_fee_q32 = FixedQ32::from_raw(fee[i]);
            for child in &mut row.continuations {
                child.child_clock = context.clock + duration[i];
                child.child_accumulated_cost_q32 =
                    FixedQ32::from_raw(context.accumulated_cost_q32.raw() + fee[i]);
                child.value = checked(RiccatiIntervalV1::point(FixedQ32::from_raw(
                    gross[i] - child.child_accumulated_cost_q32.raw(),
                )));
            }
        }
    }
}

#[test]
fn complete_five_menu_preserves_original_65_atom_counts_and_selected_macs() {
    let mut o = owner(PolicyV1::Adaptive);
    let before = o.snapshot();
    let (model, map, table) = fixture(before);
    let original = model.clone();
    let mut work = CountedPortfolioWorkV1::default();
    let r = checked(choose_counted_portfolio_v1(
        &mut o,
        before,
        &model,
        &map,
        &table,
        &limits(),
        &mut work,
    ));
    assert_eq!(model, original);
    assert_eq!(
        (
            r.selected_index,
            r.eligible_mask,
            work.attempted_mask,
            work.completed_mask
        ),
        (3, 31, 31, 31)
    );
    assert_eq!(r.pending, o.snapshot());
    assert_eq!(r.pending.phase, PhaseV1::AwaitRefinement(ModalityV1::Image));
    assert_eq!(r.pending.remaining_macs, before.remaining_macs - 8_704);
    assert_eq!(r.pending.counts, [0, 0, 1, 0]);
    assert_eq!(r.authority, AuthorityPosture::DENY_ALL);
    let mut last = 0;
    for row in work.rows.iter().flatten() {
        assert_eq!((row.numeric.sample_count, row.numeric.atoms), (65, 65));
        assert_eq!(row.prediction.sample_count, 65);
        assert!(row.cumulative_work_units > last);
        last = row.cumulative_work_units;
    }
    assert_eq!(
        (last, r.charged_work_units),
        (work.cumulative_units, work.cumulative_units)
    );
}

#[test]
fn missing_menu_mapping_or_common_context_reject_before_prediction() {
    for variant in 0..5 {
        let mut o = owner(PolicyV1::Adaptive);
        let before = o.clone();
        let (model, map, mut t) = fixture(o.snapshot());
        match variant {
            0 => t.rows[4] = None,
            1 => t.rows[4].as_mut().unwrap().action_id = id("text"),
            2 => {
                t.rows[4].as_mut().unwrap().context.accumulated_cost_q32 =
                    FixedQ32::from_raw(/*raw*/ 1)
            }
            3 => {
                t.rows[4].as_mut().unwrap().context.preference_axes_q32[0] =
                    FixedQ32::from_raw(/*raw*/ 1)
            }
            4 => t.query_digest = hash("wrong-query"),
            _ => unreachable!(),
        }
        let mut w = CountedPortfolioWorkV1::default();
        assert!(
            choose_counted_portfolio_v1(&mut o, t.snapshot, &model, &map, &t, &limits(), &mut w)
                .is_err()
        );
        assert_eq!(o, before);
        assert_eq!((w.cumulative_units, w.attempted_mask), (0, 0));
    }
}

#[test]
fn overlap_is_unresolved_with_owner_unchanged_and_work_retained() {
    let mut o = owner(PolicyV1::Adaptive);
    let before = o.clone();
    let (model, map, mut t) = fixture(o.snapshot());
    for row in t.rows.iter_mut().flatten() {
        for c in &mut row.continuations {
            c.value = RiccatiIntervalV1 {
                lower: FixedQ32::from_raw(-2 * Q),
                upper: FixedQ32::from_raw(-Q),
            };
        }
    }
    let mut w = CountedPortfolioWorkV1::default();
    assert!(matches!(
        choose_counted_portfolio_v1(&mut o, t.snapshot, &model, &map, &t, &limits(), &mut w),
        Err(CountedPortfolioErrorV1::AmbiguousIntervals)
    ));
    assert_eq!(o, before);
    assert_eq!((w.attempted_mask, w.completed_mask), (31, 31));
    assert!(w.cumulative_units > 0);
}

#[test]
fn failed_late_row_retains_shared_counter_and_prior_receipts() {
    let mut o = owner(PolicyV1::Adaptive);
    let before = o.clone();
    let (model, map, mut t) = fixture(o.snapshot());
    t.rows[4].as_mut().unwrap().continuations[0].outcome = FixedQ32::from_raw(/*raw*/ -1);
    let mut w = CountedPortfolioWorkV1::default();
    assert!(matches!(
        choose_counted_portfolio_v1(&mut o, t.snapshot, &model, &map, &t, &limits(), &mut w),
        Err(CountedPortfolioErrorV1::Joint(
            JointCountedErrorV1::ContinuationMapping
        ))
    ));
    assert_eq!(o, before);
    assert_eq!((w.attempted_mask, w.completed_mask), (31, 15));
    assert!(w.rows[..4].iter().all(Option::is_some) && w.rows[4].is_none());
    assert!(w.cumulative_units > w.rows[3].as_ref().unwrap().cumulative_work_units);
}

#[test]
fn cancellation_and_copy_budget_stop_without_owner_change() {
    for cancel in [false, true] {
        let mut o = owner(PolicyV1::Adaptive);
        let before = o.clone();
        let (model, map, t) = fixture(o.snapshot());
        let (control, flag) = checked(WorkControlV1::new(
            /*max_duration_millis*/ 10_000, /*max_operations*/ 1,
        ));
        if cancel {
            flag.cancel();
        }
        let mut w = CountedPortfolioWorkV1::default();
        assert!(
            choose_counted_portfolio_v1(&mut o, t.snapshot, &model, &map, &t, &control, &mut w)
                .is_err()
        );
        assert_eq!(o, before);
        assert_eq!(w.completed_mask, 0);
        assert_eq!(w.cumulative_units, u64::from(!cancel));
        assert_eq!(w.attempted_mask, u8::from(!cancel));
    }
}

#[test]
fn clean_menu_requires_only_emit_and_rejects_extra_rows() {
    let mut o = owner(PolicyV1::Clean);
    let (model, map, mut t) = fixture(o.snapshot());
    let mut bad = CountedPortfolioWorkV1::default();
    assert!(matches!(
        choose_counted_portfolio_v1(&mut o, t.snapshot, &model, &map, &t, &limits(), &mut bad),
        Err(CountedPortfolioErrorV1::CompleteMenu)
    ));
    for row in &mut t.rows[1..] {
        *row = None;
    }
    let mut w = CountedPortfolioWorkV1::default();
    let r = checked(choose_counted_portfolio_v1(
        &mut o,
        t.snapshot,
        &model,
        &map,
        &t,
        &limits(),
        &mut w,
    ));
    assert_eq!(
        (r.selected_index, r.eligible_mask, w.attempted_mask),
        (0, 1, 1)
    );
    assert_eq!(o.snapshot().phase, PhaseV1::AwaitOutputs);
}

#[test]
fn paid_cost_in_terminal_values_can_reverse_strict_winner() {
    let mut chosen = Vec::new();
    for paid in [0, Q] {
        let mut o = owner(PolicyV1::Adaptive);
        let (model, map, mut t) = fixture(o.snapshot());
        let mut c = t.context.clone();
        c.accumulated_cost_q32 = FixedQ32::from_raw(paid);
        // Q32 representative of -19/18, error below one tick versus strict gaps.
        price(
            &mut t,
            c,
            [-19 * Q / 18, -Q, -3 * Q, -3 * Q, -3 * Q],
            [0, 1, 0, 0, 0],
            [0; 5],
        );
        let mut w = CountedPortfolioWorkV1::default();
        chosen.push(
            checked(choose_counted_portfolio_v1(
                &mut o,
                t.snapshot,
                &model,
                &map,
                &t,
                &limits(),
                &mut w,
            ))
            .selected_index,
        );
    }
    assert_eq!(chosen, vec![1, 0]);
}
