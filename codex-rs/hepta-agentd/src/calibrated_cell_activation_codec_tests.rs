//! Canonical wire qualification using the original authored request fixture.
use super::*;
use crate::PredecisionInputErrorV1;
use crate::descriptive_calibrated_request_bytes_v1 as encode;
use crate::descriptive_calibrated_request_from_bytes_v1 as decode;
use pretty_assertions::assert_eq;

#[test]
fn descriptive_request_roundtrip_retains_all_wire_fields() -> TestResult {
    for risk in [RiskClass::Low, RiskClass::Elevated, RiskClass::High] {
        for assignment in [
            AssignmentModeV1::Deterministic,
            AssignmentModeV1::CounterBased {
                random_stream_digest: digest("codec-stream"),
                draw: ProbabilityQ32::ONE,
                abstain_probability: ProbabilityQ32::ZERO,
            },
        ] {
            let mut input = request()?;
            input.risk_class = risk;
            input.assignment = assignment;
            input.candidates[0].utility = FixedQ32::from_raw(i64::MIN);
            input.candidates[1].utility = FixedQ32::from_raw(i64::MAX);
            let original = encode(&input)?;
            let restored = decode(&original)?;
            assert_eq!(encode(&restored)?, original);
            assert_eq!(restored.decision_id, input.decision_id);
            assert_eq!(restored.candidates[0].utility.raw(), i64::MIN);
            assert_eq!(restored.candidates[1].utility.raw(), i64::MAX);
        }
    }
    Ok(())
}

#[test]
fn descriptive_request_rejects_noncanonical_and_invalid_public_values() -> TestResult {
    let original = encode(&request()?)?;
    let mut whitespace = original.clone();
    whitespace.push(b'\n');
    assert!(matches!(
        decode(&whitespace),
        Err(PredecisionInputErrorV1::Corrupt)
    ));
    assert!(decode(&[0xff]).is_err());
    let mutations: [fn(&mut serde_json::Value); 7] = [
        |v| v[0] = serde_json::json!("unknown-wire-profile"),
        |v| v[1] = serde_json::json!(""),
        |v| v[4] = serde_json::json!(3),
        |v| v[3][2] = serde_json::json!((1_u64 << 32) + 1),
        |v| v[3][3] = serde_json::json!(u64::from(u32::MAX) + 1),
        |v| v[9][0][0] = serde_json::json!(""),
        |v| v[9][0][4] = serde_json::json!((1_u64 << 32) + 1),
    ];
    for mutate in mutations {
        let mut value: serde_json::Value = serde_json::from_slice(&original)?;
        mutate(&mut value);
        assert!(decode(&serde_json::to_vec(&value)?).is_err());
    }
    Ok(())
}

#[test]
fn descriptive_request_keeps_original_candidate_and_byte_bounds() -> TestResult {
    let mut input = request()?;
    input.candidates.clear();
    assert!(matches!(
        encode(&input),
        Err(PredecisionInputErrorV1::Capacity)
    ));
    input = request()?;
    let candidate = input.candidates[0].clone();
    input.candidates = vec![candidate; 129];
    assert!(matches!(
        encode(&input),
        Err(PredecisionInputErrorV1::Capacity)
    ));
    assert!(matches!(
        decode(&vec![b' '; 64 * 1024 + 1]),
        Err(PredecisionInputErrorV1::Capacity)
    ));
    Ok(())
}
