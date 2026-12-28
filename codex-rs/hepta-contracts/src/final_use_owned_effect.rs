//! Owned lifetime for the original active-effect fence.

use super::ActiveDispatchGuard;
use super::FinalUseAuthority;
use super::FinalUseBinding;
use super::FinalUseError;
use super::SignedFinalUseGrant;
use super::VerifiedUseToken;
use super::claim_final_use;

/// Source-visible markers for the two privileged owned-effect entrypoints.
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_STREAMING_CLAIM: &str =
    "claim_streaming_final_use_guard";
pub const HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_OWNED_EFFECT: &str = "enter_verified_effect_guard";

/// Retains the original owner's active-effect fence until dropped.
///
/// Move this guard into the effect future before returning it. The fence is
/// already active before the first poll and is released if that future is
/// dropped or unwinds. Dropping the guard never refunds the claimed nonce.
/// This value cannot be cloned, deserialized or constructed by callers.
#[must_use = "retain the guard for the complete effect lifetime"]
pub struct OwnedFinalUseEffectGuard {
    _guard: ActiveDispatchGuard,
}

impl FinalUseAuthority {
    /// Enter through the original same-owner, binding and live-revocation
    /// checks, retaining their active-effect fence without holding the mutex.
    /// A consumed token remains consumed even if entry is rejected.
    pub fn enter_verified_effect_guard(
        &self,
        token: VerifiedUseToken,
        expected: &FinalUseBinding,
    ) -> Result<OwnedFinalUseEffectGuard, FinalUseError> {
        let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_OWNED_EFFECT;
        let guard = self.enter_verified_effect(token, expected)?;
        Ok(OwnedFinalUseEffectGuard { _guard: guard })
    }
}

/// Claim using the original signed-admission entrypoint, then enter its owned
/// effect fence. Mandatory-control admission retains its existing rejection;
/// this helper does not manufacture control evidence or an alternate claim.
pub fn claim_streaming_final_use_guard(
    authority: &FinalUseAuthority,
    signed: &SignedFinalUseGrant,
    expected: &FinalUseBinding,
) -> Result<OwnedFinalUseEffectGuard, FinalUseError> {
    let _boundary = HEPTA_PRIVILEGED_BOUNDARY_FINAL_USE_STREAMING_CLAIM;
    let token = claim_final_use(authority, signed, expected)?;
    authority.enter_verified_effect_guard(token, expected)
}
