use super::*;
use pretty_assertions::assert_eq;

use crate::cell_head_evaluation_test_support::*;

#[test]
fn persisted_policy_reconstructs_exact_head_and_executes_the_same_q24_forward() -> TestResult {
    let policy = policy([Q, Q / 2, -Q, Q], /*uncertainty*/ 0, /*margin*/ 0)?;
    let encoded = encode_cell_head_policy_v1(&policy);
    let decoded = decode_cell_head_policy_v1(&encoded)?;
    assert_eq!(decoded, policy);
    let features = batch("roundtrip-input", [Q, Q / 2])?;
    assert_eq!(decoded.evaluate(&features)?, policy.evaluate(&features)?);
    assert_eq!(encode_cell_head_policy_v1(&decoded), encoded);
    Ok(())
}

#[test]
fn every_truncated_prefix_and_trailing_data_are_rejected() -> TestResult {
    let encoded = encode_cell_head_policy_v1(&policy(
        [Q, 0, 0, Q],
        /*uncertainty*/ 0,
        /*margin*/ 0,
    )?);
    for end in 0..encoded.len() {
        assert!(decode_cell_head_policy_v1(&encoded[..end]).is_err());
    }
    let mut extra = encoded.clone();
    extra.push(0);
    assert_eq!(
        decode_cell_head_policy_v1(&extra),
        Err(CellHeadPolicyErrorV1::Encoding)
    );
    let mut corrupt = encoded;
    let last = corrupt.len() - 1;
    corrupt[last] ^= 1;
    assert_eq!(
        decode_cell_head_policy_v1(&corrupt),
        Err(CellHeadPolicyErrorV1::Head(
            CellHeadError::ParameterDigestMismatch
        ))
    );
    Ok(())
}

#[test]
fn action_order_and_abstention_are_executed_semantics() -> TestResult {
    let base = policy([Q, 0, 0, 0], /*uncertainty*/ 0, /*margin*/ 0)?;
    let reversed = CellHeadPolicyV1::new(
        base.head().clone(),
        vec![id("b"), id("a")],
        id("abstain"),
        /*minimum_margin_q24*/ 0,
    )?;
    let features = batch("ordered-actions", [Q, 0])?;
    assert_eq!(base.evaluate(&features)?.0, id("a"));
    assert_eq!(
        decode_cell_head_policy_v1(&encode_cell_head_policy_v1(&reversed))?
            .evaluate(&features)?
            .0,
        id("b")
    );
    assert_ne!(
        encode_cell_head_policy_v1(&base),
        encode_cell_head_policy_v1(&reversed)
    );
    for candidate in [
        policy([Q, 0, Q, 0], /*uncertainty*/ 0, /*margin*/ 0)?,
        policy([Q, 0, Q - 1, 0], /*uncertainty*/ 0, /*margin*/ 2)?,
        policy([Q, 0, 0, 0], /*uncertainty*/ Q + 1, /*margin*/ 0)?,
    ] {
        assert_eq!(candidate.evaluate(&features)?.0, id("abstain"));
    }
    assert!(
        CellHeadPolicyV1::new(
            base.head().clone(),
            vec![id("a"), id("a")],
            id("abstain"),
            /*minimum_margin_q24*/ 0
        )
        .is_err()
    );
    Ok(())
}
