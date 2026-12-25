//! A delayed preview from two real register readbacks in the optional HIA test.
use super::*;
use crate::PlasticityTrustRegionV1;
use crate::TemporalCreditArmV1;
use crate::TemporalSplitV1;
use pretty_assertions::assert_eq;

pub(super) fn consume_second(
    owner: &mut Journal,
    model: &mut RecordedModel,
    seen: &CellTemporalMemObservationV1,
) {
    let slot = CellTemporalMemSlotV1::Latest;
    let mut input = request("third-trace", /*time*/ 30, /*observation*/ 0);
    input.observation = checked(owner.temporal_mem_observation(seen, slot));
    persist("third-observation", &input.observation);
    let inferred = checked(owner.infer_temporal_mem_with_clock(seen, slot, input, model, || 30));
    let proposed = checked(decide_cell(inferred, /*now_micros*/ 31));
    let receipt = checked(commit_cell_step(owner, proposed, /*now_micros*/ 32));
    assert_eq!(model.features, vec![vec![5 * Q, 5 * Q]]);
    persist("third-trace", receipt.semantic_request_digest.as_array());
    persist("preview", preview(owner).as_array());
}

pub(super) fn preview(owner: &mut Journal) -> Digest32 {
    let slot = CellTemporalMemSlotV1::Latest;
    let mut prior = request("next-trace", /*time*/ 20, /*observation*/ 0);
    prior.observation = checked(std::fs::read("next-observation"));
    let mut next = request("third-trace", /*time*/ 30, /*observation*/ 0);
    next.observation = checked(std::fs::read("third-observation"));
    let lines = checked(owner.witnessed_temporal_mem_uses(&[(&prior, slot), (&next, slot)]));
    assert_eq!(lines[1].write.operation_id, id("five"));
    assert_eq!(
        lines[0].evidence.receipt,
        lines[1].evidence.source.trace.receipt
    );
    let plan = CellTemporalForecastPlanV1 {
        first: lines[0].commit_anchor,
        cutoff: lines[1].commit_anchor,
        split: TemporalSplitV1::Training,
        maximum_feedback_frames: lines[1].commit_anchor.sequence - lines[0].commit_anchor.sequence,
        decay_per_frame_q24: Q,
        trust_region: PlasticityTrustRegionV1 {
            learning_rate_q24: Q / 2,
            maximum_group_delta_q24: Q,
            maximum_global_l1_q24: 2 * Q,
        },
    };
    let proposal = checked(owner.preview_temporal_forecast(
        &[&prior, &next],
        plan,
        TemporalCreditArmV1::Routed,
    ));
    assert_eq!(proposal.matched_feedback_count, 1);
    assert_eq!(proposal.unobserved_action_count, 1);
    assert_eq!(proposal.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(proposal.group_deltas[0].delta_q24, 15 * Q / 128);
    assert_eq!(proposal.group_deltas[1].delta_q24, 5 * Q / 64);
    if std::env::var(PHASE).as_deref() == Ok("2")
        && let Some(mut peer) = checked(crate::cell_forecast_socket_tests::CreditPeer::open(
            /*scenario*/ 1,
        ))
    {
        let inputs = [&prior, &next];
        for (spec, arm) in [
            (plan, TemporalCreditArmV1::Routed),
            (plan, TemporalCreditArmV1::NoEligibility),
            (
                CellTemporalForecastPlanV1 {
                    maximum_feedback_frames: 0,
                    ..plan
                },
                TemporalCreditArmV1::Routed,
            ),
            (
                CellTemporalForecastPlanV1 {
                    decay_per_frame_q24: Q - 11,
                    trust_region: PlasticityTrustRegionV1 {
                        maximum_group_delta_q24: Q / 11,
                        maximum_global_l1_q24: Q / 9,
                        ..plan.trust_region
                    },
                    ..plan
                },
                TemporalCreditArmV1::Routed,
            ),
        ] {
            let reference = checked(owner.preview_temporal_forecast(&inputs, spec, arm));
            let actual =
                checked(owner.preview_temporal_forecast_native(&inputs, spec, arm, &mut peer));
            assert_eq!(actual, reference);
        }
    }
    proposal.causal_training_digest
}
