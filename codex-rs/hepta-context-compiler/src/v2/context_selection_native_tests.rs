use super::*;
use crate::v2::context_selection_native;
use codex_utils_hia_native::NativeAbiError;
use pretty_assertions::assert_eq;

#[test]
fn native_selection_keeps_ratio_value_and_exact_identity_ties() {
    let snapshot = verified_snapshot(
        "snapshot:native",
        /*observed_unix_ms*/ 10,
        /*revocation_epoch*/ 1,
        Vec::new(),
    );
    let left = candidate(
        "item:a",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 1,
        FixedQ32::from_raw(1_i64 << 31),
        &snapshot,
    )
    .0;
    let right = candidate(
        "item:z",
        ContextRoleV2::UntrustedEvidence,
        /*token_count*/ 2,
        FixedQ32::ONE,
        &snapshot,
    )
    .0;
    let by_id = BTreeMap::from([
        (right.item_id.clone(), right.clone()),
        (left.item_id.clone(), left.clone()),
    ]);
    assert_eq!(
        context_selection_native::select(&by_id, &BTreeSet::new(), /*token_budget*/ 2),
        Ok((2, vec![right], vec![left.item_id]))
    );
}

#[test]
fn native_selector_errors_and_malformed_results_never_fall_back() {
    let snapshot = verified_snapshot(
        "snapshot:native",
        /*observed_unix_ms*/ 10,
        /*revocation_epoch*/ 1,
        Vec::new(),
    );
    let rows = ["item:a", "item:z"].map(|name| {
        candidate(
            name,
            ContextRoleV2::UntrustedEvidence,
            /*token_count*/ 1,
            FixedQ32::ONE,
            &snapshot,
        )
        .0
    });
    let by_id = rows
        .into_iter()
        .map(|row| (row.item_id.clone(), row))
        .collect();
    let mandatory = BTreeSet::new();
    let mut calls = 0;
    let result = context_selection_native::select_with(
        &by_id,
        &mandatory,
        /*token_budget*/ 1,
        |_, _, _| {
            calls += 1;
            Err(NativeAbiError::InvalidRequest)
        },
    );
    assert!(matches!(
        result,
        Err(ContextCompilerV2Error::NativeBoundary(_))
    ));
    assert_eq!(calls, 1);
    for length in [0, 47, 49, u32::MAX] {
        let result = context_selection_native::select_with(
            &by_id,
            &mandatory,
            /*token_budget*/ 1,
            |_, _, _| Ok(length),
        );
        assert!(matches!(
            result,
            Err(ContextCompilerV2Error::NativeBoundary(_))
        ));
    }
    for (offset, value) in [
        (0, 0),
        (8, 2),
        (16, 1),
        (24, 2),
        (32, 3),
        (40, 3),
        (48, 2),
        (56, 0),
    ] {
        let result = context_selection_native::select_with(
            &by_id,
            &mandatory,
            /*token_budget*/ 1,
            |source, output, workspace| {
                let written = codex_utils_hia_native::context_selection(source, output, workspace)?;
                output[offset..offset + 8].copy_from_slice(&u64::to_le_bytes(value));
                Ok(written)
            },
        );
        assert!(
            matches!(result, Err(ContextCompilerV2Error::NativeBoundary(_))),
            "offset {offset}"
        );
    }
}

#[test]
fn native_mandatory_refusal_preserves_the_original_error_and_checks_its_payload() {
    let snapshot = verified_snapshot(
        "snapshot:native",
        /*observed_unix_ms*/ 10,
        /*revocation_epoch*/ 1,
        Vec::new(),
    );
    let row = candidate(
        "item:trusted",
        ContextRoleV2::TrustedInstruction,
        /*token_count*/ 2,
        FixedQ32::ONE,
        &snapshot,
    )
    .0;
    let mandatory = BTreeSet::from([row.item_id.clone()]);
    let by_id = BTreeMap::from([(row.item_id.clone(), row)]);
    assert_eq!(
        context_selection_native::select(&by_id, &mandatory, /*token_budget*/ 1),
        Err(ContextCompilerV2Error::InsufficientMandatoryBudget {
            required_tokens: 2,
            token_budget: 1
        }),
    );
    for (offset, value) in [(8, 0), (16, 1), (24, 1), (32, 1), (40, 1)] {
        let result = context_selection_native::select_with(
            &by_id,
            &mandatory,
            /*token_budget*/ 1,
            |source, output, workspace| {
                let written = codex_utils_hia_native::context_selection(source, output, workspace)?;
                output[offset..offset + 8].copy_from_slice(&u64::to_le_bytes(value));
                Ok(written)
            },
        );
        assert!(
            matches!(result, Err(ContextCompilerV2Error::NativeBoundary(_))),
            "offset {offset}"
        );
    }
}
