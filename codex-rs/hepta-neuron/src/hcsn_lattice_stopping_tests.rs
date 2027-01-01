use super::*;
use pretty_assertions::assert_eq;

const HEAD: &[u8] = include_bytes!("../fixtures/hcsn-lattice-stopping-v1.json");

#[test]
fn actual_authored_head_preserves_every_exact_state_and_transition() {
    let pin = "e6c90bf0dae86c27b17aefe2d5bfec81a4a6d157d261094a68582b9ee3aa9fd6"
        .parse()
        .expect("frozen head");
    assert_eq!(HEAD.len(), 1226);
    let head = HcsnLatticeStoppingHeadV1::load(HEAD, pin).expect("real authored parameters");
    for state in 0..9 {
        let p = head.query(state).expect("declared belief state");
        assert_eq!(p.head_digest, pin);
        assert_eq!(p.belief, BELIEFS[usize::from(state)]);
        assert_eq!(p.action, ACTIONS[usize::from(state)]);
        assert_eq!(
            p.value,
            [
                [2160, 2077, 2000, 1965, 2000, 2077, 2160, 2240, 2240][usize::from(state)],
                2240
            ]
        );
        for observation in [-1, 1] {
            if (1..=5).contains(&state) {
                assert_eq!(
                    head.advance(state, observation).expect("interior"),
                    (i16::from(state) + i16::from(observation)) as u8
                );
            } else {
                assert!(head.advance(state, observation).is_err());
            }
        }
    }
    for state in [9, 10, 255] {
        assert!(head.query(state).is_err());
    }
    for observation in [-128, 0, 2, 127] {
        assert!(head.advance(3, observation).is_err());
    }
}

#[test]
fn complete_head_identity_and_scientific_contract_reject_substitution() {
    assert!(HcsnLatticeStoppingHeadV1::load(HEAD, Digest32::ZERO).is_err());
    let original: serde_json::Value = serde_json::from_slice(HEAD).expect("JSON");
    for field in 0..9 {
        let mut value = original.clone();
        match field {
            0 => value["value"]["numerators"][3] = serde_json::json!(1966),
            1 => value["children"][3] = serde_json::json!([2, 5]),
            2 => value["dynamics"]["transition_hazard"] = serde_json::json!([1, 4]),
            3 => value["objective"]["horizon"] = serde_json::json!("wall-clock"),
            4 => value["objective"]["observation_cost"] = serde_json::json!([2, 128]),
            5 => value["objective"]["observation_cost"] = serde_json::json!([9, 332]),
            6 => value["initial_domain"]["beliefs"][3] = serde_json::json!([2, 3]),
            7 => value["unknown"] = serde_json::json!(true),
            8 => value["objective"]["terminal_required"] = serde_json::json!(false),
            _ => unreachable!(),
        }
        let bytes = serde_json::to_vec(&value).expect("JSON");
        assert!(HcsnLatticeStoppingHeadV1::load(&bytes, Digest32::of_bytes(&bytes)).is_err());
    }
    let duplicate = String::from_utf8(HEAD.to_vec())
        .expect("UTF8")
        .replacen(
            '{',
            "{\"schema\":\"hepta.hcsn-lattice-stopping-head.v1\",",
            1,
        )
        .into_bytes();
    assert!(HcsnLatticeStoppingHeadV1::load(&duplicate, Digest32::of_bytes(&duplicate)).is_err());
    let mut changed = HEAD.to_vec();
    changed.push(b'\n');
    assert!(HcsnLatticeStoppingHeadV1::load(&changed, Digest32::of_bytes(&changed)).is_err());
    let large = vec![b' '; MAX_BYTES + 1];
    assert!(HcsnLatticeStoppingHeadV1::load(&large, Digest32::of_bytes(&large)).is_err());
}
