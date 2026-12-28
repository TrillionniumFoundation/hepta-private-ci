use super::protocol;
use super::transport::map_deadline;
use codex_hepta_neuron::CellMemRegisterV1;
use pretty_assertions::assert_eq;
use serde_json::json;

#[test]
fn actual_grid_refuses_rounding_and_unpaired_validity() {
    let register = CellMemRegisterV1 {
        generation: 7,
        memory_epoch: 1,
        revision: 1,
        request_sequence: 1,
        present: true,
        value_q24: -2048 * 8192,
    };
    assert_eq!(protocol::actual([register; 2]).unwrap(), [-2048, -2048, 1]);
    let mut changed = register;
    changed.value_q24 += 1;
    assert!(protocol::actual([register, changed]).is_err());
    changed.value_q24 = 0;
    changed.present = false;
    assert!(protocol::actual([register, changed]).is_err());
    changed.value_q24 = 8192;
    assert!(protocol::actual([changed; 2]).is_err());
}

#[test]
fn observer_uses_only_current_visible_pair_and_rejects_zero_mass() {
    let initial = protocol::initial();
    assert!(protocol::observe(&initial, [0, -2048]).is_err());
    assert!(protocol::observe(&[[0; 7]; 2], [0, 2048]).is_err());
    let first = protocol::observe(&initial, [0, 2048]).unwrap();
    let reset = protocol::observe(&first, [1, -2048]).unwrap();
    let hold = protocol::observe(&reset, [1, -2048]).unwrap();
    assert_eq!(hold, [[0; 7], [1, 0, 0, 0, 0, 0, 0]]);
    assert_eq!(initial, protocol::initial());
}

#[test]
fn planner_gate_rejects_rebinding_and_modified_return_copies() {
    let rows = protocol::observe(&protocol::initial(), [0, 2048]).unwrap();
    let source = protocol::frame(&rows, [0, 0, 0], 2048, 2).unwrap();
    // A synthetic wire-gate unit fixture, not a HIA execution or numerical proof.
    let output: Vec<u8> = [
        1_u64,
        1,
        9,
        1,
        8,
        10 * 2048_u64.pow(2) * 100 * 16,
        1,
        1,
        2,
        2,
        2,
        1,
    ]
    .into_iter()
    .flat_map(u64::to_le_bytes)
    .collect();
    let request =
        json!({"source_hex": protocol::hex(&source), "binding": {"owner": "a", "deadline": 100}});
    let reply = json!({"source_hex": protocol::hex(&source), "binding": request["binding"],
        "workspace_hex": "", "output_hex": protocol::hex(&output), "core_status": 96, "action": 1});
    assert_eq!(protocol::action(&request, &reply).unwrap(), 1);
    for (key, value) in [
        ("action", json!(2)),
        ("core_status", json!(1_u64 << 32 | 96)),
        ("binding", json!({"owner": "b", "deadline": 100})),
        ("source_hex", json!("00")),
        ("workspace_hex", json!("00")),
        ("output_hex", json!("00")),
    ] {
        let mut changed = reply.clone();
        changed[key] = value;
        assert!(protocol::action(&request, &changed).is_err(), "{key}");
    }
}

#[test]
fn original_clock_mapping_never_renews_during_ipc() {
    let origin = 9_000_000_u64;
    let budget = 100_000;
    for delay_before_sample in [0, 1, 999, 10_001] {
        for delay_after_sample in [0, 1, 999, 10_001] {
            let total = delay_before_sample + delay_after_sample;
            let deadline = map_deadline(origin + delay_before_sample, budget, total).unwrap();
            assert_eq!(deadline, origin + budget - delay_after_sample);
            assert!(deadline <= origin + budget);
        }
    }
    assert!(map_deadline(origin, budget, budget).is_err());
    assert!(map_deadline(origin, budget, budget + 1).is_err());
    assert!(map_deadline(u64::MAX, budget, 0).is_err());
}
