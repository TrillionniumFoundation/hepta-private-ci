//! Named inputs for one final-use-authorized TaskFlow effect attempt.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;

use crate::AuthorizedEffectIntent;
use crate::TaskFlowFence;

/// Caller-supplied data for the existing synchronous and asynchronous effect seams.
///
/// Constructing this value grants no authority. The automation owner still checks
/// the claimed step, payload, fence and binding before consuming the signed grant,
/// recording the provider attempt and invoking the separately supplied driver.
pub struct AuthorizedTaskFlowEffectInput<'a> {
    pub intent: &'a AuthorizedEffectIntent,
    pub wire_payload: &'a [u8],
    pub fence: &'a TaskFlowFence,
    pub signed_grant: &'a SignedFinalUseGrant,
    pub expected_binding: &'a FinalUseBinding,
    pub command_id: &'a str,
    pub now_ms: u64,
}
