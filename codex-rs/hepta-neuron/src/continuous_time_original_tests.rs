use super::*;
use pretty_assertions::assert_eq;

mod original {
    use super::*;
    include!("../../../hia/tests/fixtures/neuron_interval_plan/original_functions.rs");
}

fn checked<T, E: fmt::Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn identity() -> HcsnClockIdentityV1 {
    HcsnClockIdentityV1 {
        clock_epoch: Digest32::of_bytes(b"interval-original-clock"),
        scope_digest: Digest32::of_bytes(b"interval-original-scope"),
        generation: checked(Generation::new(/*value*/ 7)),
        writer_epoch: 11,
        model_digest: Digest32::of_bytes(b"interval-original-model"),
    }
}

fn checkpoint(profile: &HcsnTimeProfileV1, start: u64, sequence: u64) -> HcsnClockCheckpointV1 {
    let mut value = checked(HcsnClockCheckpointV1::initial(
        profile,
        identity(),
        start,
        Digest32::of_bytes(b"interval-original-state"),
    ));
    value.sequence = sequence;
    if sequence != 0 {
        value.predecessor_digest = Digest32::of_bytes(b"interval-original-predecessor");
    }
    value.digest = value.calculate_digest();
    value
}

fn compare(
    profile: &HcsnTimeProfileV1,
    identity: HcsnClockIdentityV1,
    previous: &HcsnClockCheckpointV1,
    end: u64,
) {
    let before = previous.clone();
    assert_eq!(
        plan_hcsn_interval_v1(profile, identity, previous, end),
        original::plan_hcsn_interval_v1(profile, identity, previous, end)
    );
    assert_eq!(previous, &before);
}

#[test]
fn original_interval_decisions_cover_full_u64_timestamps_and_all_substep_modes() {
    for gap in [1, 10_000, MAX_DELTA_MICROS] {
        for horizon in [1, MAX_DELTA_MICROS] {
            let mut modes = vec![HcsnIntegrationV1::ValueKernel];
            for step in [1, gap] {
                for limit in [1, MAX_SUBSTEPS] {
                    modes.push(HcsnIntegrationV1::PopulationGrid {
                        step_micros: step,
                        max_substeps: limit,
                    });
                    modes.push(HcsnIntegrationV1::PopulationAge {
                        max_step_micros: step,
                        max_substeps: limit,
                    });
                }
            }
            for integration in modes {
                let profile = HcsnTimeProfileV1 {
                    maximum_gap_micros: gap,
                    forecast_horizon_micros: horizon,
                    integration,
                };
                let (step, limit) = match integration {
                    HcsnIntegrationV1::ValueKernel => (gap, 1),
                    HcsnIntegrationV1::PopulationGrid {
                        step_micros,
                        max_substeps,
                    } => (step_micros, max_substeps),
                    HcsnIntegrationV1::PopulationAge {
                        max_step_micros,
                        max_substeps,
                    } => (max_step_micros, max_substeps),
                };
                let budget_edge = step.saturating_mul(u64::from(limit));
                for start in [
                    0,
                    1,
                    (1_u64 << 32) - 1,
                    (1_u64 << 63) - 1,
                    1_u64 << 63,
                    u64::MAX - MAX_DELTA_MICROS,
                    u64::MAX - 1,
                    u64::MAX,
                ] {
                    for sequence in [0, u64::MAX - 1, u64::MAX] {
                        let previous = checkpoint(&profile, start, sequence);
                        for delta in [
                            0,
                            1,
                            step - 1,
                            step,
                            step + 1,
                            gap,
                            gap + 1,
                            budget_edge,
                            budget_edge.saturating_add(1),
                            u64::MAX,
                        ] {
                            compare(&profile, identity(), &previous, start.wrapping_add(delta));
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn original_mixed_error_precedence_survives_the_feature_boundary() {
    let profile = HcsnTimeProfileV1 {
        maximum_gap_micros: 100,
        forecast_horizon_micros: 50,
        integration: HcsnIntegrationV1::PopulationGrid {
            step_micros: 10,
            max_substeps: 2,
        },
    };
    for case in 0..15 {
        let mut changed = profile;
        let mut caller = identity();
        let mut previous = checkpoint(&profile, u64::MAX - 100, u64::MAX);
        let mut end = u64::MAX;
        match case {
            0 => {
                caller.writer_epoch = 0;
                changed.maximum_gap_micros = 0;
            }
            1 => changed.maximum_gap_micros = 0,
            2 => changed.forecast_horizon_micros = MAX_DELTA_MICROS + 1,
            3 => {
                changed.integration = HcsnIntegrationV1::PopulationGrid {
                    step_micros: 0,
                    max_substeps: MAX_SUBSTEPS + 1,
                };
            }
            4 => {
                caller.clock_epoch = Digest32::of_bytes(b"other-clock");
                changed.forecast_horizon_micros += 1;
            }
            5 => changed.forecast_horizon_micros += 1,
            6 => end = previous.last_micros,
            7 => {
                previous.sequence = 0;
                end = previous.last_micros;
            }
            8 => {
                previous.sequence = 0;
                previous.last_micros = u64::MAX - 101;
            }
            9 => previous.sequence = 0,
            10 => {
                previous.sequence = 0;
                previous.last_micros = 0;
                end = 31;
            }
            11 => {
                previous.sequence = 0;
                previous.last_micros = 0;
                end = 30;
            }
            12 => {
                previous.sequence = 0;
                previous.last_micros = 0;
                end = 20;
            }
            13 => {
                previous.sequence = 0;
                previous.last_micros = 0;
                end = 19;
            }
            14 => {
                previous.sequence = u64::MAX - 1;
                previous.last_micros = 0;
                end = 10;
            }
            _ => unreachable!(),
        }
        previous.digest = previous.calculate_digest();
        compare(&changed, caller, &previous, end);
    }
}

#[test]
fn original_public_batch_and_commit_consumers_keep_the_existing_anchor_and_budget() {
    for integration in [
        HcsnIntegrationV1::ValueKernel,
        HcsnIntegrationV1::PopulationGrid {
            step_micros: 1,
            max_substeps: MAX_SUBSTEPS,
        },
        HcsnIntegrationV1::PopulationAge {
            max_step_micros: 3,
            max_substeps: MAX_SUBSTEPS,
        },
    ] {
        let profile = HcsnTimeProfileV1 {
            maximum_gap_micros: MAX_SUBSTEPS.into(),
            forecast_horizon_micros: 1,
            integration,
        };
        let initial = checkpoint(&profile, u64::MAX - 10_000, /*sequence*/ 7);
        let before = initial.clone();
        let ends: Vec<_> = (1..=MAX_BATCH_INTERVALS)
            .map(|index| initial.last_micros + index as u64)
            .collect();
        let plans = checked(plan_hcsn_batch_v1(&profile, identity(), &initial, &ends));
        assert_eq!(
            Ok(plans.clone()),
            original::plan_hcsn_batch_v1(&profile, identity(), &initial, &ends)
        );
        for state in [Digest32::ZERO, Digest32::of_bytes(b"real-final-state")] {
            assert_eq!(
                commit_hcsn_batch_v1(&profile, identity(), &initial, &plans, state),
                original::commit_hcsn_batch_v1(&profile, identity(), &initial, &plans, state)
            );
            assert_eq!(
                commit_hcsn_interval_v1(&profile, identity(), &initial, &plans[0], state),
                original::commit_hcsn_interval_v1(&profile, identity(), &initial, &plans[0], state)
            );
        }
        let mut forged = plans.clone();
        forged[0].substeps += 1;
        assert_eq!(
            commit_hcsn_batch_v1(&profile, identity(), &initial, &forged, Digest32::ZERO),
            original::commit_hcsn_batch_v1(&profile, identity(), &initial, &forged, Digest32::ZERO)
        );
        for invalid in [
            Vec::new(),
            vec![ends[0]; MAX_BATCH_INTERVALS + 1],
            vec![ends[0], ends[0]],
        ] {
            assert_eq!(
                plan_hcsn_batch_v1(&profile, identity(), &initial, &invalid),
                original::plan_hcsn_batch_v1(&profile, identity(), &initial, &invalid)
            );
        }
        assert_eq!(initial, before);
    }
}
