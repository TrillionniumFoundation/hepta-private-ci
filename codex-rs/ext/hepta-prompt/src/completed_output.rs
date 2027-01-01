//! Digests copied from Core's physical streaming completion callback.
//! These bindings do not establish Objective success, usefulness, or permission.

use std::str::FromStr;

use codex_extension_api::ModelProviderSha256Digest;
use codex_hepta_types::Digest32;

use super::PromptRuntimeError;

/// Exact physical completion evidence. A plain value is not an owner capability.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct PromptRuntimeCompletedOutputV1 {
    pub response_id_digest: Digest32,
    pub response_items_digest: Digest32,
    pub token_usage_digest: Digest32,
}

impl PromptRuntimeCompletedOutputV1 {
    pub fn validate(&self) -> Result<(), PromptRuntimeError> {
        if self.response_id_digest.is_zero()
            || self.response_items_digest.is_zero()
            || self.token_usage_digest.is_zero()
        {
            return Err(PromptRuntimeError::InvalidTerminalRecord);
        }
        Ok(())
    }

    pub(super) fn from_provider(
        response_id: &ModelProviderSha256Digest,
        response_items: &ModelProviderSha256Digest,
        token_usage: &ModelProviderSha256Digest,
    ) -> Result<Self, PromptRuntimeError> {
        let value = Self {
            response_id_digest: Digest32::from_str(response_id.as_str())
                .map_err(|_| PromptRuntimeError::InvalidTerminalRecord)?,
            response_items_digest: Digest32::from_str(response_items.as_str())
                .map_err(|_| PromptRuntimeError::InvalidTerminalRecord)?,
            token_usage_digest: Digest32::from_str(token_usage.as_str())
                .map_err(|_| PromptRuntimeError::InvalidTerminalRecord)?,
        };
        value.validate()?;
        Ok(value)
    }
}
