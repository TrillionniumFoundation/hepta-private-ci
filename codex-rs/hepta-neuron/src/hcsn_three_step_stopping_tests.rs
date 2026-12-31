use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

const HEAD: &[u8] = include_bytes!("../fixtures/hcsn-three-step-stopping-v1.json");
const LONG: &[u8] = include_bytes!("../fixtures/hcsn-lattice-stopping-v1.json");

fn load() -> HcsnThreeStepStoppingHeadV1 {
    HcsnThreeStepStoppingHeadV1::load(HEAD, Digest32::of_bytes(HEAD)).expect("actual baseline")
}

#[test]
fn actual_three_step_baseline_preserves_clocked_policy_and_exact_values() {
    let head = load();
    let mut transitions = 0;
    for state in 0..8 {
        let p = head.query(state).expect("declared state");
        assert_eq!(p.observation_count, COUNTS[usize::from(state)]);
        assert_eq!(p.remaining_observations, 3 - p.observation_count);
        if let Some(children) = p.children {
            for (symbol, expected) in [(-1, children[0]), (1, children[1])] {
                let child = head.advance(state, symbol).expect("declared observation");
                assert_eq!(child, expected);
                assert_eq!(
                    head.query(child).expect("child").observation_count,
                    p.observation_count + 1
                );
                transitions += 1;
            }
        } else {
            assert!(head.advance(state, 1).is_err());
        }
    }
    assert_eq!(transitions, 8);
    let initial = head.query(0).expect("initial");
    assert_eq!(initial.value, [2065, 2560]);
    assert_eq!(initial.expected_steps, [19, 8]);
    assert_eq!(initial.success_probability, [135, 160]);
    // Equal beliefs at different clocks have different policies.
    assert_eq!(
        head.query(1).expect("early").belief,
        head.query(6).expect("late").belief
    );
    assert_eq!(head.query(1).expect("early").action, 2);
    assert_eq!(head.query(6).expect("late").action, 1);
    assert!(head.query(8).is_err());
    assert!(head.advance(0, 0).is_err());
}

#[test]
fn stopping_comparison_keeps_one_long_run_objective_and_rejects_changed_cost() {
    let baseline = load();
    let candidate =
        HcsnLatticeStoppingHeadV1::load(LONG, Digest32::of_bytes(LONG)).expect("actual candidate");
    let comparison = baseline
        .compare_initial(&candidate)
        .expect("same objective");
    assert_eq!(comparison.initial_belief, [1, 2]);
    assert_eq!(comparison.observation_cost, [1, 64]);
    assert_eq!(comparison.candidate_value, [1965, 2240]);
    assert_eq!(comparison.baseline_value, [2065, 2560]);
    assert_eq!(comparison.difference, [253, 3584]);
    let mut changed: serde_json::Value = serde_json::from_slice(LONG).expect("candidate JSON");
    changed["objective"]["observation_cost"] = json!([1, 63]);
    changed["value"] =
        json!({"denominator":8820,"numerators":[8505,8173,7865,7725,7865,8173,8505,8820,8820]});
    let bytes = serde_json::to_vec(&changed).expect("canonical adjusted candidate");
    let candidate = HcsnLatticeStoppingHeadV1::load(&bytes, Digest32::of_bytes(&bytes))
        .expect("valid separate cost profile");
    assert!(matches!(
        baseline.compare_initial(&candidate),
        Err(HcsnThreeStepErrorV1::Binding("objective differs"))
    ));
}

#[test]
fn three_step_parameters_reject_identity_clock_and_value_substitution() {
    assert!(HcsnThreeStepStoppingHeadV1::load(HEAD, Digest32::ZERO).is_err());
    assert!(
        HcsnThreeStepStoppingHeadV1::load(
            &vec![b' '; 16_385],
            Digest32::of_bytes(&vec![b' '; 16_385])
        )
        .is_err()
    );
    let original: serde_json::Value = serde_json::from_slice(HEAD).expect("head JSON");
    for target in 0..5 {
        let mut d = original.clone();
        match target {
            0 => d["observation_count"][6] = json!(1),
            1 => d["value"]["numerators"][0] = json!(2066),
            2 => d["objective"]["observation_cost"] = json!([1, 63]),
            3 => d["initial_domain"]["initial_state"] = json!(1),
            4 => d["initial_domain"]["arbitrary_other_state"] = json!("normalize"),
            _ => unreachable!(),
        }
        let bytes = serde_json::to_vec(&d).expect("candidate JSON");
        assert!(HcsnThreeStepStoppingHeadV1::load(&bytes, Digest32::of_bytes(&bytes)).is_err());
    }
}
