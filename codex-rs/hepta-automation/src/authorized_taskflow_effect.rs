//! Borrowed inputs for an authorized durable TaskFlow effect attempt.

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::SignedFinalUseGrant;

use crate::AuthorizedEffectIntent;
use crate::TaskFlowFence;

/// Inputs validated by both synchronous and asynchronous effect execution.
///
/// Constructing this request grants no authority. The automation owner checks
/// the durable claim, exact payload and binding before consuming final use.
pub struct AuthorizedTaskFlowEffectRequest<'a> {
    pub intent: &'a AuthorizedEffectIntent,
    pub wire_payload: &'a [u8],
    pub fence: &'a TaskFlowFence,
    pub signed_grant: &'a SignedFinalUseGrant,
    pub expected_binding: &'a FinalUseBinding,
    pub command_id: &'a str,
    pub now_ms: u64,
}
