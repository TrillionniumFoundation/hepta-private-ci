//! Active-effect witness for the existing final-use owner.
//!
//! The witness records one verified entry; it is not an authorization token.
//! The existing active-dispatch guard stays owned across the real callback.

use super::ActiveDispatchGuard;
use super::FinalUseAuthority;
use super::FinalUseBinding;
use super::FinalUseError;
use super::VerifiedUseToken;
use super::final_use_binding_witness_sha256;
use crate::VerifiedUseBoundaryV1;
use crate::VerifiedUseTokenWitnessV1;
use std::sync::Arc;
use std::sync::atomic::Ordering;

/// Source-visible marker consumed by the closed-world caller proof.
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_EFFECT_WITNESS: &str =
    "effect_final_use_with_witness";

/// Guard a synchronous effect and return evidence from its actual live entry.
///
/// This consumes the original opaque token and retains the existing active
/// dispatch guard while the callback runs. The owner mutex is released first,
/// so a concurrent revocation receives DispatchInProgress instead of waiting
/// for the effect. Normal return and unwinding both release the original guard.
pub fn effect_final_use_with_witness<T>(
    authority: &FinalUseAuthority,
    token: VerifiedUseToken,
    expected: &FinalUseBinding,
    consumer: impl FnOnce(&VerifiedUseTokenWitnessV1) -> T,
) -> Result<(T, VerifiedUseTokenWitnessV1), FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_EFFECT_WITNESS;
    if !Arc::ptr_eq(&authority.0, &token.owner) || &token.grant.binding != expected {
        return Err(FinalUseError::BindingMismatch);
    }
    let state = authority
        .0
        .state
        .lock()
        .map_err(|_| FinalUseError::Unavailable)?;
    let state = authority.0.ensure_current_effect_state(state)?;
    let now_unix_ms = token.validate_entry(&state.head, authority.now_unix_ms()?)?;
    // Complete all fallible witness construction before charging the
    // existing active-effect fence. The same mutex protects both values.
    let witness = VerifiedUseTokenWitnessV1::final_use(
        authority.0.signer_id.clone(),
        token.grant.grant_id,
        state.head.authority_epoch,
        state.head.revision,
        now_unix_ms,
        VerifiedUseBoundaryV1::DispatchEntry,
        final_use_binding_witness_sha256(expected)?,
    );
    authority
        .0
        .active_dispatches
        .fetch_add(/*val*/ 1, Ordering::AcqRel);
    drop(state);
    let guard = ActiveDispatchGuard {
        owner: Arc::clone(&authority.0),
    };
    let result = consumer(&witness);
    drop(guard);
    Ok((result, witness))
}
