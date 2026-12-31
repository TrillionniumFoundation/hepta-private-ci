use std::cell::Cell;

use pretty_assertions::assert_eq;

use super::NativeInvoker;
use crate::Error;
use crate::MutationDisposition;
use crate::PromptRegistry;
use crate::TestMust;
use crate::revision_profile_tests::admitted_fixture;
use crate::revision_profile_tests::digest;
use crate::revision_profile_tests::factor;
use crate::revision_profile_tests::id;
use codex_utils_hia_native::NativeAbiError;

thread_local! {
    static INVOKER: Cell<Option<NativeInvoker>> = const { Cell::new(None) };
    static CALLS: Cell<u64> = const { Cell::new(0) };
}

pub(super) fn invoker() -> Option<NativeInvoker> {
    INVOKER.get()
}

fn with_invoker<T>(invoke: NativeInvoker, action: impl FnOnce() -> T) -> (T, u64) {
    struct Restore(Option<NativeInvoker>);
    impl Drop for Restore {
        fn drop(&mut self) {
            INVOKER.set(self.0);
        }
    }
    let _restore = Restore(INVOKER.replace(Some(invoke)));
    CALLS.set(0);
    let result = action();
    (result, CALLS.get())
}

fn counting(source: &[u8], output: &mut [u8], workspace: &mut [u8]) -> Result<u32, NativeAbiError> {
    CALLS.set(CALLS.get() + 1);
    codex_utils_hia_native::prompt_lifecycle_revision(source, output, workspace)
}

fn refused(_: &[u8], output: &mut [u8], _: &mut [u8]) -> Result<u32, NativeAbiError> {
    CALLS.set(CALLS.get() + 1);
    output.fill(0xa5);
    Err(NativeAbiError::InvalidRequest)
}

fn wrong_length(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    counting(source, output, workspace).map(|length| length - 1)
}

fn wrong_echo(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let length = counting(source, output, workspace)?;
    output[16] ^= 1;
    Ok(length)
}

fn wrong_revision(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let length = counting(source, output, workspace)?;
    output[8..16].fill(0);
    Ok(length)
}

fn unknown_status(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let length = counting(source, output, workspace)?;
    output[..8].copy_from_slice(&99_u64.to_le_bytes());
    output[8..16].fill(0);
    Ok(length)
}

fn errors_with_payload(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    let length = counting(source, output, workspace)?;
    output[..8].copy_from_slice(&3_u64.to_le_bytes());
    Ok(length)
}

#[test]
fn active_registration_calls_native_and_exact_replay_does_not() {
    let mut registry = PromptRegistry::new(64).must("registry");
    let original = factor();
    let (result, calls) = with_invoker(counting, || registry.register_factor(original.clone()));
    assert_eq!(
        result.must("register").disposition,
        MutationDisposition::Inserted
    );
    assert_eq!(calls, 1);
    let before = registry.clone();
    let (result, calls) = with_invoker(refused, || registry.register_factor(original.clone()));
    assert_eq!(
        result.must("idempotent replay").disposition,
        MutationDisposition::Unchanged
    );
    assert_eq!(calls, 0);
    assert_eq!(registry, before);
    let mut new_factor = original;
    new_factor.factor_id = id("factor:new");
    let (result, calls) = with_invoker(refused, || registry.register_factor(new_factor));
    assert_eq!(result, Err(Error::NativeBoundary));
    assert_eq!(calls, 1);
    assert_eq!(registry, before);
}

#[test]
fn all_native_boundary_failures_precede_lifecycle_events_and_realization_mutation() {
    let failures: [NativeInvoker; 6] = [
        refused,
        wrong_length,
        wrong_echo,
        wrong_revision,
        unknown_status,
        errors_with_payload,
    ];
    for invoke in failures {
        for revoke in [false, true] {
            let mut registry = admitted_fixture();
            let before = registry.clone();
            let (result, calls) = with_invoker(invoke, || {
                if revoke {
                    registry.revoke_factor_governed(
                        &factor().factor_id,
                        &id("actor"),
                        digest("reason"),
                        1,
                    )
                } else {
                    registry.retire_factor_governed(
                        &factor().factor_id,
                        &id("actor"),
                        digest("reason"),
                    )
                }
            });
            assert_eq!(result, Err(Error::NativeBoundary));
            assert_eq!(calls, 1);
            assert_eq!(registry, before);
        }
    }
}

#[cfg(unix)]
#[path = "prompt_lifecycle_revision_durable_tests.rs"]
mod durable;
