use super::*;
use crate::cell_test_support::checked;
use crate::cell_test_support::d;
use pretty_assertions::assert_eq;

fn numeric() -> serde_json::Value {
    serde_json::json!({
        "schema":"hepta.program-cell.numeric.v1", "state_width":2,
        "event_width":3, "output_width":2, "rule_count":3, "initial_state":[0,0],
        "guard_weights":[1,0,0,0,1, 0,0,1,0,0, 0,0,0,0,1],
        "guard_bias":[-1,0,0], "update_weights":[-1,1,0, 1,0,0],
        "output_weights":[1,0,0, 0,0,1]
    })
}

fn load(value: &serde_json::Value) -> Result<ProgramCellConfigV1, CellExecutionError> {
    ProgramCellConfigV1::parse_numeric(
        &checked(serde_json::to_vec(value)),
        d("normalization"),
        checked(Generation::new(/*value*/ 1)),
    )
}

fn tick(sequence: u64, event: usize) -> CellKernelTickV1 {
    let mut drive = vec![0; 4];
    drive[event] = Q;
    CellKernelTickV1 {
        scope_digest: d("scope"),
        objective_digest: d("objective"),
        body_digest: d("body"),
        ndu_digest: d("ndu"),
        input_digest: d("input"),
        sequence,
        monotonic_micros: sequence * 10,
        drive_q24: drive,
        prediction_q24: vec![0; 4],
    }
}

#[test]
fn actual_steps_cover_set_clear_priority_keep_and_no_match() {
    let config = checked(load(&numeric()));
    let mut prior = None;
    for (index, event, expected) in [
        (1, 0, vec![Q, 0, 0, 0]),
        (2, 2, vec![0, Q, Q, 0]),
        (3, 2, vec![0, Q, 0, Q]),
        (4, 1, vec![0, Q, 0, 0]),
    ] {
        let (next, signal) = checked(config.step(&tick(index, event), prior.as_ref()));
        assert_eq!(
            signal,
            CellKernelSignalV1 {
                active_fraction_ppm: (expected.iter().filter(|&&v| v > 0).count() * 1_000_000 / 4)
                    as u32,
                prediction_error_q24: expected.iter().sum::<i64>() / 4,
                activation_q24: expected.clone(),
                projection_count: 0,
            }
        );
        assert_eq!(
            next.state_bits(),
            expected[..2]
                .iter()
                .map(|&v| u8::from(v == Q))
                .collect::<Vec<_>>()
        );
        assert_eq!(next.digest(), next.calculate_digest());
        prior = Some(next);
    }
}

#[test]
fn malformed_numeric_wire_is_rejected_instead_of_reinterpreted() {
    for (field, replacement) in [
        ("state_width", serde_json::json!(33)),
        ("event_width", serde_json::json!(0)),
        ("rule_count", serde_json::json!(0)),
        ("output_width", serde_json::json!(0)),
        ("initial_state", serde_json::json!([0, 2])),
        ("guard_bias", serde_json::json!([0, 0, 0])),
        (
            "guard_weights",
            serde_json::json!([1, 0, 0, 1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1]),
        ),
        (
            "guard_weights",
            serde_json::json!([1, 0, 0, -1, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 1]),
        ),
        ("update_weights", serde_json::json!([-1, 2, 0, 1, 0, 0])),
        ("output_weights", serde_json::json!([true, 0, 0, 0, 0, 1])),
        ("rule_text", serde_json::json!("not accepted")),
    ] {
        let mut value = numeric();
        value[field] = replacement;
        assert!(
            matches!(load(&value), Err(CellExecutionError::InvalidDefinition)),
            "{field}"
        );
    }
    let bytes = checked(serde_json::to_vec(&numeric()));
    let parsed = checked(load(&numeric()));
    assert_eq!(parsed.model_digest(), Digest32::of_bytes(&bytes));
    let mut duplicate = b"{\"state_width\":2,".to_vec();
    duplicate.extend_from_slice(&bytes[1..]);
    assert!(
        ProgramCellConfigV1::parse_numeric(&duplicate, d("normalization"), parsed.generation())
            .is_err()
    );
}

#[test]
fn frontier_and_numeric_drive_rejection_leave_prior_state_unchanged() {
    let config = checked(load(&numeric()));
    let (prior, _) = checked(config.step(&tick(/*sequence*/ 1, /*event*/ 0), /*previous*/ None));
    let saved = prior.clone();
    for variant in 0..7 {
        let mut request = tick(/*sequence*/ 2, /*event*/ 2);
        match variant {
            0 => request.drive_q24[0] = Q,
            1 => request.drive_q24[3] = Q,
            2 => request.drive_q24[2] = Q - 1,
            3 => request.prediction_q24[0] = 1,
            4 => request.monotonic_micros = 10,
            5 => request.sequence = 3,
            6 => request.scope_digest = d("other"),
            _ => unreachable!(),
        }
        assert!(config.step(&request, Some(&prior)).is_err());
        assert_eq!(prior, saved);
    }
    let mut edited = numeric();
    edited["update_weights"][0] = serde_json::json!(0);
    assert!(
        checked(load(&edited))
            .step(&tick(/*sequence*/ 2, /*event*/ 2), Some(&prior))
            .is_err()
    );
    assert!(
        config
            .step(&tick(/*sequence*/ 2, /*event*/ 2), Some(&prior))
            .is_ok()
    );
}
