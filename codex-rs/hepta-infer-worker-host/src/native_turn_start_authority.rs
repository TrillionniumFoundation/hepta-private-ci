//! Read-only predispatch input made by the actual native driver.
//!
//! This is not an observed response, a permission, or a deserializable receipt.
//! An operator issuer can compare the original typed payload and live endpoint
//! identity with its previously frozen task before it signs a FinalUse grant.

use codex_app_server_protocol::TurnStartParams;
use codex_hepta_codex_adapter::CodexOperationIntent;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_types::Digest32;

use super::Result;
use super::final_use_binding;

/// The original values immediately before FinalUse claim. Construction is
/// confined to this driver's module; getters cannot rewrite the sent payload.
pub struct NativeTurnStartAuthorizationRequestV1<'a> {
    agent_id: &'a AgentId,
    params: &'a TurnStartParams,
    intent: &'a CodexOperationIntent,
    model: &'a str,
    model_provider: &'a str,
    binding: FinalUseBinding,
}

impl<'a> NativeTurnStartAuthorizationRequestV1<'a> {
    pub(super) fn new(
        agent_id: &'a AgentId,
        params: &'a TurnStartParams,
        intent: &'a CodexOperationIntent,
        model: &'a str,
        model_provider: &'a str,
    ) -> Result<Self> {
        if Digest32::of_bytes(&serde_json::to_vec(params)?) != intent.payload_digest
            || intent.thread_id.as_str() != params.thread_id
        {
            return Err("native final-use input differs from the prepared payload".into());
        }
        Ok(Self {
            agent_id,
            params,
            intent,
            model,
            model_provider,
            binding: final_use_binding(agent_id, intent, model, model_provider)?,
        })
    }

    pub fn agent_id(&self) -> &AgentId {
        self.agent_id
    }
    pub fn params(&self) -> &TurnStartParams {
        self.params
    }
    pub fn intent(&self) -> &CodexOperationIntent {
        self.intent
    }
    pub fn model(&self) -> &str {
        self.model
    }
    pub fn model_provider(&self) -> &str {
        self.model_provider
    }
    pub fn binding(&self) -> &FinalUseBinding {
        &self.binding
    }
}
