use super::*;
use crate::CellTemporalForecastNativeV1;
use pretty_assertions::assert_eq;

const ELF: &str = "a2b12628f5833af6bb76fd229ee59afc39b44b77b29c19adaa57a93ccdd08854";

#[derive(Default)]
enum Change {
    #[default]
    None,
    Byte(usize),
    ImageAfter,
    Status,
    Disconnected,
}

#[derive(Default)]
struct Literal {
    change: Change,
    calls: usize,
}

impl CellTemporalForecastNativeV1 for Literal {
    fn library_digest(&self) -> Digest32 {
        if matches!(self.change, Change::ImageAfter) && self.calls > 0 {
            d("changed")
        } else {
            checked(ELF.parse())
        }
    }

    fn invoke(&mut self, source: &[u8], output: &mut [u8; 80]) -> Result<u64, CellExecutionError> {
        let step = self.calls;
        self.calls += 1;
        let words: Vec<i64> = source
            .chunks_exact(8)
            .map(|part| i64::from_le_bytes(checked(part.try_into())))
            .collect();
        let reply = match step {
            0 => {
                assert_eq!(words.len(), 27);
                assert_eq!(&words[..6], &[1, 1, 2, 2, 1, 0]);
                assert_eq!(&words[16..], &[Q / 2, Q / 2, Q / 4, Q, 0, Q, 0, Q, Q, 0, 0]);
                [1, 1, 2, 1, Q, 0, 0, 0, Q / 16, Q / 16]
            }
            1 => {
                assert_eq!(
                    words,
                    vec![
                        1,
                        2,
                        2,
                        0,
                        0,
                        1,
                        0,
                        0,
                        0,
                        Q,
                        2 * Q,
                        0,
                        0,
                        0,
                        0,
                        0,
                        Q / 16,
                        Q / 16
                    ]
                );
                [1, 2, 2, 1, 0, Q / 8, 0, 0, Q / 16, Q / 16]
            }
            _ => panic!("unexpected re-dispatch"),
        };
        for (target, value) in output.chunks_exact_mut(8).zip(reply) {
            target.copy_from_slice(&value.to_le_bytes());
        }
        match self.change {
            Change::Byte(pos) if pos / 80 == step => output[pos % 80] ^= 1,
            Change::Status => return Ok((1 << 32) + 80),
            Change::Disconnected => return Err(CellExecutionError::OwnerUnavailable),
            _ => {}
        }
        Ok(80)
    }
}

#[test]
fn full_status_identity_and_each_reply_byte_are_compared_before_return() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (v, anchors) = series(&mut owner, &mut model, &[FOUR, FOUR]);
    let batch: Vec<_> = v.iter().collect();
    let spec = plan(anchors[0], anchors[1]);
    let head = owner.head;
    for pos in 0..160 {
        let mut peer = Literal {
            change: Change::Byte(pos),
            calls: 0,
        };
        assert_eq!(
            owner.preview_temporal_forecast_native(&batch, spec, ROUTED, &mut peer),
            Err(CellExecutionError::ModelBindingMismatch)
        );
        assert_eq!(peer.calls, pos / 80 + 1);
    }
    for (change, expected) in [
        (Change::ImageAfter, CellExecutionError::ModelBindingMismatch),
        (Change::Status, CellExecutionError::ModelBindingMismatch),
        (Change::Disconnected, CellExecutionError::OwnerUnavailable),
    ] {
        let mut peer = Literal { change, calls: 0 };
        assert_eq!(
            owner.preview_temporal_forecast_native(&batch, spec, ROUTED, &mut peer),
            Err(expected)
        );
        assert_eq!(peer.calls, 1);
    }
    let mut peer = Literal::default();
    let frozen = CellTemporalForecastPlanV1 {
        split: TemporalSplitV1::FrozenEvaluation,
        ..spec
    };
    assert_eq!(
        owner.preview_temporal_forecast_native(&batch, frozen, ROUTED, &mut peer),
        Err(CellExecutionError::InvalidInput)
    );
    assert_eq!(peer.calls, 0);
    let expected = checked(owner.preview_temporal_forecast(&batch, spec, ROUTED));
    assert_eq!(
        checked(owner.preview_temporal_forecast_native(&batch, spec, ROUTED, &mut peer)),
        expected
    );
    assert_eq!(peer.calls, 2);
    assert_eq!(owner.head, head);
    assert_eq!((model.calls, model.reads), (3, 0));
    assert!(owner.healthy);
}

#[test]
fn multiple_signed_targets_round_decay_and_clip_groups_in_journal_order() {
    let fixture = Fixture::new();
    let mut owner = bound_owner(&fixture);
    let mut model = RecordedModel::default();
    let (inputs, commits) = series(
        &mut owner,
        &mut model,
        &[
            FOUR,
            -FOUR,
            1,
            2 * FOUR,
            -2 * FOUR,
            FOUR - 7,
            -FOUR + 11,
            FOUR,
        ],
    );
    let batch: Vec<_> = inputs.iter().collect();
    let mut spec = plan(commits[0], commits[7]);
    spec.decay_per_frame_q24 = Q - Q / 17;
    spec.trust_region = PlasticityTrustRegionV1 {
        learning_rate_q24: Q - 3,
        maximum_group_delta_q24: Q / 17,
        maximum_global_l1_q24: Q / 29,
    };
    let reference = checked(owner.preview_temporal_forecast(&batch, spec, ROUTED));
    assert_eq!(reference.matched_feedback_count, 7);
    assert!(reference.projection_count > 0);
    assert!(
        reference
            .group_deltas
            .iter()
            .map(|g| g.delta_q24.abs())
            .sum::<i64>()
            <= Q / 29
    );
    #[cfg(unix)]
    if let Some(mut peer) = checked(crate::cell_forecast_socket_tests::CreditPeer::open(
        /*scenario*/ 2,
    )) {
        for arm in [ROUTED, TemporalCreditArmV1::NoEligibility] {
            for decay in [0, Q / 2, Q - Q / 17, Q] {
                let plan = CellTemporalForecastPlanV1 {
                    decay_per_frame_q24: decay,
                    ..spec
                };
                let expected = checked(owner.preview_temporal_forecast(&batch, plan, arm));
                let actual =
                    checked(owner.preview_temporal_forecast_native(&batch, plan, arm, &mut peer));
                assert_eq!(actual, expected);
            }
        }
    }
}
