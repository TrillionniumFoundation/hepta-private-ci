use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use codex_utils_hia_native::NativeAbiError;
use codex_utils_hia_native::NativeBuffer;

use super::ContextItem;
use super::ContextRole;
use super::Error;
use super::select_with;
use crate::CompilationRequest;
use crate::compile;

fn item(name: &str, role: ContextRole, token_count: u64) -> ContextItem {
    ContextItem {
        item_id: StableId::new(name).unwrap(),
        role,
        content_digest: Digest32::of_bytes(name.as_bytes()),
        source_digest: Digest32::of_bytes(b"source"),
        token_count,
        contains_secret: false,
    }
}

fn request(items: Vec<ContextItem>, token_budget: u64) -> CompilationRequest {
    CompilationRequest {
        compilation_id: StableId::new("compile:v1-native").unwrap(),
        run_snapshot_digest: Digest32::of_bytes(b"snapshot"),
        objective_digest: Digest32::of_bytes(b"objective"),
        token_budget,
        items,
    }
}

#[test]
fn full_width_required_cost_keeps_every_carry_in_the_exact_error() {
    let budget = 10;
    let items = vec![
        item("a", ContextRole::TrustedInstruction, u64::MAX),
        item("b", ContextRole::TrustedInstruction, u64::MAX),
        item("c", ContextRole::TrustedInstruction, u64::MAX),
        item("d", ContextRole::TrustedInstruction, /*token_count*/ 1),
    ];
    assert_eq!(
        compile(request(items, budget)),
        Err(Error::InsufficientContext {
            required_tokens: 3 * u128::from(u64::MAX) + 1,
            token_budget: budget,
        })
    );
}

#[test]
fn maximum_item_floor_does_not_narrow_or_stop_at_the_first_over_budget_item() {
    let budget = 1_000_000;
    let items = (0..super::MAX_ITEMS)
        .map(|index| {
            item(
                &format!("required:{index:04}"),
                ContextRole::TrustedInstruction,
                u64::MAX,
            )
        })
        .collect();
    assert_eq!(
        compile(request(items, budget)),
        Err(Error::InsufficientContext {
            required_tokens: super::MAX_ITEMS as u128 * u128::from(u64::MAX),
            token_budget: budget,
        })
    );
}

#[test]
fn oversized_optional_rows_do_not_consume_later_capacity_or_change_role_order() {
    let budget = 3;
    let items = vec![
        item("c", ContextRole::UntrustedEvidence, /*token_count*/ 4),
        item("b", ContextRole::UntrustedEvidence, /*token_count*/ 2),
        item("x", ContextRole::TrustedInstruction, /*token_count*/ 1),
        item("a", ContextRole::UntrustedEvidence, u64::MAX),
    ];
    let result = compile(request(items, budget)).unwrap();
    let ids = |values: Vec<StableId>| {
        values
            .into_iter()
            .map(|value| value.to_string())
            .collect::<Vec<_>>()
    };
    assert_eq!(
        (
            ids(result.trusted_instruction_ids),
            ids(result.untrusted_evidence_ids),
            ids(result.omitted_ids),
            result.used_tokens
        ),
        (
            vec!["x".to_string()],
            vec!["b".to_string()],
            vec!["a".to_string(), "c".to_string()],
            budget
        )
    );
}

#[test]
fn item_validation_still_precedes_the_native_mandatory_floor() {
    let budget = 1;
    let mut value = item("required", ContextRole::TrustedInstruction, u64::MAX);
    value.content_digest = Digest32::ZERO;
    assert_eq!(
        compile(request(vec![value], budget)),
        Err(Error::EmptyDigest("context item"))
    );
}

#[test]
fn native_failures_do_not_select_a_rust_fallback() {
    let budget = 10;
    let items = vec![item(
        "required",
        ContextRole::TrustedInstruction,
        /*token_count*/ 1,
    )];
    let mandatory = BTreeSet::from([items[0].item_id.clone()]);
    for error in [
        NativeAbiError::InvalidRequest,
        NativeAbiError::InsufficientBuffer,
        NativeAbiError::InvalidResult(u64::MAX),
        NativeAbiError::BufferTooLarge {
            buffer: NativeBuffer::Source,
            actual: usize::MAX,
        },
    ] {
        assert!(matches!(
            select_with(items.clone(), &mandatory, budget, |_, _, _| Err(error)),
            Err(Error::NativeBoundary(_))
        ));
    }
}

#[test]
fn malformed_native_headers_and_mandatory_flags_close_the_compilation() {
    let budget = 10;
    let items = vec![item(
        "required",
        ContextRole::TrustedInstruction,
        /*token_count*/ 1,
    )];
    let mandatory = BTreeSet::from([items[0].item_id.clone()]);
    for (offset, value) in [
        (0, 2_u64),
        (8, 2),
        (16, 999),
        (24, 1),
        (32, 999),
        (40, 99),
        (48, 2),
        (48, 0),
    ] {
        let result = select_with(
            items.clone(),
            &mandatory,
            budget,
            |source, output, workspace| {
                let written =
                    codex_utils_hia_native::context_v1_selection(source, output, workspace)?;
                output[offset..offset + 8].copy_from_slice(&value.to_le_bytes());
                Ok(written)
            },
        );
        assert!(matches!(result, Err(Error::NativeBoundary(_))));
    }
}
