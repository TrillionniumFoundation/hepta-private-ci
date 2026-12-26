use super::*;
use pretty_assertions::assert_eq;

mod original {
    use super::*;
    include!("../../../hia/tests/fixtures/neuron_plasticity/original_step.rs");
}

fn checked<T, E: std::fmt::Debug>(value: Result<T, E>) -> T {
    match value {
        Ok(value) => value,
        Err(error) => panic!("fixture failed: {error:?}"),
    }
}

fn row(size: usize, index: usize, value: i64) -> Vec<i64> {
    let mut values = vec![0; size];
    values[index % size] = value;
    values
}

fn compare(
    history: &[EligibilityTraceSampleV1],
    modulator: &IndependentModulatorV1,
    groups: &[ParameterGroupMapV1],
    trust: PlasticityTrustRegionV1,
) {
    let before = (history.to_vec(), modulator.clone(), groups.to_vec());
    assert_eq!(
        accumulate_plasticity(history, modulator, groups, trust),
        original::accumulate_plasticity(history, modulator, groups, trust)
    );
    assert_eq!(
        before,
        (history.to_vec(), modulator.clone(), groups.to_vec())
    );
}

fn fixture(
    d: usize,
    m: usize,
    count: usize,
) -> (
    Vec<EligibilityTraceSampleV1>,
    IndependentModulatorV1,
    Vec<ParameterGroupMapV1>,
    PlasticityTrustRegionV1,
) {
    let history = vec![EligibilityTraceSampleV1 {
        checkpoint_digest: Digest32::of_bytes(b"plasticity-original-checkpoint"),
        eligibility_q24: row(d, 0, 4 * Q),
    }];
    let modulator = IndependentModulatorV1 {
        observation_receipt_digest: Digest32::of_bytes(b"plasticity-original-outcome"),
        values_q24: vec![Q; m],
    };
    let groups = (0..count)
        .map(|index| ParameterGroupMapV1 {
            group_id: checked(StableId::new(format!("group:{index:03}"))),
            eligibility_projection_q24: row(d, index, Q),
            modulator_projection_q24: row(m, index, if index % 2 == 0 { Q } else { -Q }),
        })
        .collect();
    let trust = PlasticityTrustRegionV1 {
        learning_rate_q24: Q,
        maximum_group_delta_q24: Q,
        maximum_global_l1_q24: Q,
    };
    (history, modulator, groups, trust)
}

#[test]
fn original_full_statistics_and_digests_match_mixed_signed_histories() {
    for seed in 0..257_usize {
        let d = 1 + seed % 31;
        let m = 1 + seed % MAX_MODULATORS;
        let (mut history, mut modulator, mut groups, mut trust) = fixture(d, m, 1 + seed % 19);
        history.clear();
        for index in 0..1 + seed % 11 {
            history.push(EligibilityTraceSampleV1 {
                checkpoint_digest: Digest32::of_bytes(
                    format!("checkpoint:{seed}:{index}").as_bytes(),
                ),
                eligibility_q24: row(
                    d,
                    seed + index,
                    if index % 2 == 0 { 4 * Q } else { -4 * Q + 1 },
                ),
            });
        }
        for (index, value) in modulator.values_q24.iter_mut().enumerate() {
            *value = [0, 1, -1, Q / 2, -Q / 2, Q - 1, Q, -Q][(seed + index) % 8];
        }
        trust.learning_rate_q24 = [0, 1, Q / 2, Q - 1, Q][seed % 5];
        trust.maximum_group_delta_q24 = [1, Q / 2, Q, 4 * Q][seed % 4];
        trust.maximum_global_l1_q24 = [1, Q / 4, Q, 4 * Q][seed % 4];
        groups.reverse();
        compare(&history, &modulator, &groups, trust);
    }
}

#[test]
fn original_ties_even_and_double_projection_match_all_signs() {
    for sign in [-1, 1] {
        for value in [1, 3, 5, Q - 1, Q + 1, 4 * Q - 1] {
            for learning_rate in [1, Q / 2, Q - 1, Q] {
                let (mut history, mut modulator, mut groups, mut trust) = fixture(1, 1, 3);
                history[0].eligibility_q24[0] = sign * value;
                modulator.values_q24[0] = sign * (Q / 2);
                groups[0].eligibility_projection_q24[0] = Q / 2;
                trust.learning_rate_q24 = learning_rate;
                trust.maximum_group_delta_q24 = 1;
                trust.maximum_global_l1_q24 = 1;
                compare(&history, &modulator, &groups, trust);
            }
        }
    }
}

#[test]
fn original_maximum_history_dimensions_and_group_projection_match() {
    let (_, modulator, mut groups, trust) = fixture(256, 8, 256);
    let history: Vec<_> = (0..MAX_HISTORY)
        .map(|index| EligibilityTraceSampleV1 {
            checkpoint_digest: Digest32::of_bytes(format!("maximum:{index}").as_bytes()),
            eligibility_q24: row(256, index, 4 * Q),
        })
        .collect();
    groups.reverse();
    compare(&history, &modulator, &groups, trust);
    let (history, modulator, groups, trust) = fixture(1, 1, 256);
    compare(&history, &modulator, &groups, trust);
    let result = checked(accumulate_plasticity(&history, &modulator, &groups, trust));
    assert_eq!(result.projection_count, 257);
}

#[test]
fn original_error_precedence_matches_with_multiple_invalid_fields() {
    let (history, modulator, groups, trust) = fixture(2, 2, 2);
    for case in 0..19 {
        let mut h = history.clone();
        let mut m = modulator.clone();
        let mut g = groups.clone();
        let mut t = trust;
        match case {
            0 => {
                h.clear();
                m.observation_receipt_digest = Digest32::ZERO;
            }
            1 => {
                h = vec![h[0].clone(); MAX_HISTORY + 1];
                h[0].eligibility_q24.clear();
            }
            2 => {
                h[0].eligibility_q24.clear();
                h[0].checkpoint_digest = Digest32::ZERO;
            }
            3 => {
                h[0].eligibility_q24 = vec![0; 257];
                h[0].checkpoint_digest = Digest32::ZERO;
            }
            4 => {
                h[0].checkpoint_digest = Digest32::ZERO;
                h[0].eligibility_q24[0] = i64::MIN;
            }
            5 => {
                h.push(h[0].clone());
                h[1].eligibility_q24.clear();
                h[1].checkpoint_digest = Digest32::ZERO;
            }
            6 => {
                h.push(h[0].clone());
                h[1].eligibility_q24 = vec![i64::MIN];
            }
            7 => h[0].eligibility_q24[0] = i64::MIN,
            8 => h[0].eligibility_q24 = vec![4 * Q, 1],
            9 => {
                m.observation_receipt_digest = Digest32::ZERO;
                m.values_q24.clear();
            }
            10 => {
                m.values_q24 = vec![i64::MAX; 9];
                t.learning_rate_q24 = -1;
            }
            11 => {
                m.values_q24[0] = i64::MIN;
                g.clear();
            }
            12 => {
                t.learning_rate_q24 = -1;
                g.clear();
            }
            13 => g.clear(),
            14 => g = vec![g[0].clone(); MAX_GROUPS + 1],
            15 => {
                g[1].group_id = g[0].group_id.clone();
                g[1].eligibility_projection_q24.clear();
            }
            16 => {
                g[0].eligibility_projection_q24.clear();
                g[1].group_id = g[0].group_id.clone();
            }
            17 => {
                g[0].eligibility_projection_q24 = vec![Q, 1];
                g[0].modulator_projection_q24.clear();
            }
            18 => g[0].modulator_projection_q24[0] = i64::MIN,
            _ => unreachable!(),
        }
        compare(&h, &m, &g, t);
    }
}
