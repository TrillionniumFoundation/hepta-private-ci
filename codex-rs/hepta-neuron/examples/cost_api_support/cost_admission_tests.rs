use super::*;
use pretty_assertions::assert_eq;
use serde_json::json;

#[test]
fn cost_harness_schedule_rejects_missing_duplicate_and_noninteger_cases() {
    let order: Vec<_> = (0..CASES).collect();
    let mut value = json!({"native_sweeps": vec![order; 22]});
    assert!(schedules(&value).is_ok());
    value["native_sweeps"][3][5] = json!(4);
    assert!(schedules(&value).is_err());
    value["native_sweeps"][3][5] = json!(5.0);
    assert!(schedules(&value).is_err());
    value["native_sweeps"][3][5] = json!(5);
    value["native_sweeps"].as_array_mut().unwrap().pop();
    assert!(schedules(&value).is_err());
}

#[test]
fn cost_harness_digest_parser_preserves_every_byte_and_rejects_ambiguous_text() {
    let bytes = std::array::from_fn(|index| index as u8 * 7);
    let expected = Digest32::from_array(bytes);
    assert_eq!(digest(&json!(expected.to_string())).unwrap(), expected);
    for invalid in [
        "0".repeat(/*n*/ 63),
        "0".repeat(/*n*/ 65),
        "g".repeat(/*n*/ 64),
        format!(" {expected}"),
    ] {
        assert!(digest(&json!(invalid)).is_err());
    }
    assert!(digest(&json!(42)).is_err());
}
