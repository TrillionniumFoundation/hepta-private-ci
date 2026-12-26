use std::error::Error as StdError;

use super::*;

#[test]
fn arithmetic_scores_drive_the_existing_budget_selection() -> Result<(), Box<dyn StdError>> {
    let quarter = FixedQ32::ONE.checked_div(FixedQ32::from_raw(/*raw*/ 4_i64 << 32))?;
    let higher_score = quarter.checked_mul(FixedQ32::from_raw(/*raw*/ 3_i64 << 32))?;
    let lower_score = quarter.checked_add(quarter)?;
    assert_eq!(higher_score.raw(), 3_i64 << 30);
    assert_eq!(lower_score.raw(), 1_i64 << 31);

    let snapshot = verified_snapshot(
        "snapshot:arithmetic",
        /*observed_unix_ms*/ 10,
        /*revocation_epoch*/ 1,
        Vec::new(),
    );
    let (higher, _) = candidate(
        "item:computed-higher",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 10,
        higher_score,
        &snapshot,
    );
    let (lower, _) = candidate(
        "item:computed-lower",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 10,
        lower_score,
        &snapshot,
    );
    let left = compile_v2(request(
        vec![lower.clone(), higher.clone()],
        /*token_budget*/ 10,
    ))?;
    let right = compile_v2(request(
        vec![higher.clone(), lower.clone()],
        /*token_budget*/ 10,
    ))?;
    left.validate()?;
    assert_eq!(left, right);
    assert_eq!(left.receipt().selected_item_ids(), &[higher.item_id]);
    assert_eq!(left.receipt().omitted_item_ids(), &[lower.item_id]);
    assert_eq!(left.receipt().used_tokens(), 10);
    Ok(())
}

#[test]
fn toward_zero_scores_preserve_selection_and_range_admission() -> Result<(), Box<dyn StdError>> {
    let rounded =
        FixedQ32::from_raw(/*raw*/ 3).checked_mul(FixedQ32::from_raw(/*raw*/ 1_i64 << 31))?;
    assert_eq!(rounded.raw(), 1);
    let snapshot = verified_snapshot(
        "snapshot:rounding",
        /*observed_unix_ms*/ 10,
        /*revocation_epoch*/ 1,
        Vec::new(),
    );
    let (lower, _) = candidate(
        "item:a-rounded",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 10,
        rounded,
        &snapshot,
    );
    let (higher, _) = candidate(
        "item:z-reference",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 10,
        FixedQ32::from_raw(/*raw*/ 2),
        &snapshot,
    );
    // Rounding the first score up would tie the values and select the earlier ID.
    let compiled = compile_v2(request(
        vec![lower.clone(), higher.clone()],
        /*token_budget*/ 10,
    ))?;
    assert_eq!(compiled.receipt().selected_item_ids(), &[higher.item_id]);
    assert_eq!(compiled.receipt().omitted_item_ids(), &[lower.item_id]);

    let negative = FixedQ32::ZERO.checked_sub(rounded)?;
    let (invalid, _) = candidate(
        "item:negative",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 10,
        negative,
        &snapshot,
    );
    assert_eq!(
        compile_v2(request(vec![invalid], /*token_budget*/ 10)),
        Err(ContextCompilerV2Error::ValueOutOfRange(
            "item:negative".to_string()
        ))
    );
    Ok(())
}
