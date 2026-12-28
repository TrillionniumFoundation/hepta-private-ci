use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::*;
use crate::RegisteredAxisV1;
use crate::RegisteredDomainV1;

fn registry() -> RegisteredGrammarV1 {
    RegisteredGrammarV1 {
        schema_digest: Digest32::from_array([1; 32]),
        axes: BTreeMap::from([(
            StableId::new("action").unwrap(),
            RegisteredAxisV1 {
                unit: StableId::new("unit").unwrap(),
                domain: RegisteredDomainV1::Action,
            },
        )]),
        evidence_sources: BTreeSet::new(),
    }
}

fn budget() -> OracleBudgetV1 {
    OracleBudgetV1 {
        max_calls: 257,
        wall_time: Duration::MAX,
    }
}

fn header(source: &[u8], output: &mut [u8], status: u64, calls: u64) {
    let fields = [1, status, 0, calls, 1, 0, 0, source.len() as u64];
    for (index, value) in fields.into_iter().enumerate() {
        output[index * 8..index * 8 + 8].copy_from_slice(&value.to_le_bytes());
    }
}

fn put(output: &mut [u8], offset: usize, value: u64) {
    output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
}

#[test]
fn malformed_initial_metadata_is_a_boundary_failure() {
    for (offset, value) in [
        (0, 0),
        (8, 5),
        (16, 1),
        (24, 1),
        (32, 2),
        (40, 1),
        (48, 1),
        (56, 0),
    ] {
        let mut calls = 0;
        let receipt = check_with(&registry(), Vec::new(), budget(), |source, output, _| {
            calls += 1;
            header(source, output, /*status*/ 0, /*calls*/ 0);
            put(output, offset, value);
            Ok(64)
        });
        assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
        assert_eq!(receipt.oracle_calls, 0);
        assert_eq!(calls, 1);
    }
}

#[test]
fn invalid_return_width_is_never_a_domain_outcome() {
    for width in [0, 1, 63, u32::MAX] {
        let receipt = check_with(&registry(), Vec::new(), budget(), |_, _, _| Ok(width));
        assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
        assert_eq!(receipt.oracle_calls, 0);
    }
}

#[test]
fn initial_success_cannot_skip_the_clocked_oracle() {
    let receipt = check_with(&registry(), Vec::new(), budget(), |source, output, _| {
        header(source, output, /*status*/ 2, /*calls*/ 0);
        put(output, /*offset*/ 48, /*value*/ 1);
        output[64..96].fill(/*value*/ 0);
        put(output, /*offset*/ 72, /*value*/ 1);
        Ok(96)
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
}

#[test]
fn repeated_need_oracle_does_not_hide_a_missing_solve() {
    let mut invoked = 0;
    let receipt = check_with(&registry(), Vec::new(), budget(), |source, output, _| {
        header(source, output, /*status*/ 0, invoked);
        invoked += 1;
        Ok(64)
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
    assert_eq!(receipt.oracle_calls, 1);
    assert_eq!(invoked, 2);
}

#[test]
fn contradictory_assignment_flags_fail_at_commit() {
    let mut stage = 0;
    let receipt = check_with(&registry(), Vec::new(), budget(), |source, output, _| {
        let result = match stage {
            0 => {
                header(source, output, /*status*/ 0, /*calls*/ 0);
                Ok(64)
            }
            1 => {
                header(source, output, /*status*/ 1, /*calls*/ 1);
                Ok(64)
            }
            _ => {
                header(source, output, /*status*/ 2, /*calls*/ 1);
                put(output, /*offset*/ 48, /*value*/ 1);
                output[64..96].fill(/*value*/ 0);
                put(output, /*offset*/ 64, /*value*/ 1);
                put(output, /*offset*/ 72, /*value*/ 1);
                Ok(96)
            }
        };
        stage += 1;
        result
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
    assert_eq!(receipt.oracle_calls, 1);
    assert_eq!(stage, 3);
}

#[test]
fn bridge_error_after_solving_keeps_the_consumed_call() {
    let mut stage = 0;
    let receipt = check_with(&registry(), Vec::new(), budget(), |source, output, _| {
        let result = match stage {
            0 => {
                header(source, output, /*status*/ 0, /*calls*/ 0);
                Ok(64)
            }
            1 => {
                header(source, output, /*status*/ 1, /*calls*/ 1);
                Ok(64)
            }
            _ => Err(NativeAbiError::InvalidRequest),
        };
        stage += 1;
        result
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
    assert_eq!(receipt.oracle_calls, 1);
    assert_eq!(stage, 3);
}

#[test]
fn expired_clock_does_not_mask_a_boundary_failure() {
    let mut limits = budget();
    limits.wall_time = Duration::ZERO;
    let receipt = check_with(&registry(), Vec::new(), limits, |_, _, _| {
        Err(NativeAbiError::InvalidRequest)
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::NativeBoundary);
    assert_eq!(receipt.oracle_calls, 0);
}

#[test]
fn zero_call_budget_stops_after_validation() {
    let mut limits = budget();
    limits.max_calls = 0;
    let mut invoked = 0;
    let receipt = check_with(&registry(), Vec::new(), limits, |source, output, _| {
        invoked += 1;
        header(source, output, /*status*/ 0, /*calls*/ 0);
        Ok(64)
    });
    assert_eq!(receipt.outcome, FeasibilityOutcomeV1::Exhausted);
    assert_eq!(receipt.oracle_calls, 0);
    assert_eq!(receipt.schema_digest, registry().schema_digest);
    assert_eq!(receipt.original_constraints, Vec::new());
    assert_eq!(invoked, 1);
}

#[test]
fn original_unsupported_still_precedes_zero_time_and_calls() {
    let mut input = registry();
    input.schema_digest = Digest32::ZERO;
    let receipt = check_feasibility_v1(
        &input,
        Vec::new(),
        OracleBudgetV1 {
            max_calls: 0,
            wall_time: Duration::ZERO,
        },
    );
    assert_eq!(
        receipt.outcome,
        FeasibilityOutcomeV1::Unsupported {
            reason: "invalid registered profile",
            atom_ids: Vec::new(),
        }
    );
    assert_eq!(receipt.oracle_calls, 0);
}
