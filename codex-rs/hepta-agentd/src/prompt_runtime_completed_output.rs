//! Durable representation of the exact completed-output binding.
//! The original Prompt transaction remains the only writer.

use codex_hepta_codex_adapter::PromptRuntimeCompletedOutputV1;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;

#[derive(Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct StoredCompletedOutput {
    response_id_digest: [u8; 32],
    response_items_digest: [u8; 32],
    token_usage_digest: [u8; 32],
}

impl From<&PromptRuntimeCompletedOutputV1> for StoredCompletedOutput {
    fn from(value: &PromptRuntimeCompletedOutputV1) -> Self {
        Self {
            response_id_digest: value.response_id_digest.into_array(),
            response_items_digest: value.response_items_digest.into_array(),
            token_usage_digest: value.token_usage_digest.into_array(),
        }
    }
}

impl From<StoredCompletedOutput> for PromptRuntimeCompletedOutputV1 {
    fn from(value: StoredCompletedOutput) -> Self {
        Self {
            response_id_digest: Digest32::from_array(value.response_id_digest),
            response_items_digest: Digest32::from_array(value.response_items_digest),
            token_usage_digest: Digest32::from_array(value.token_usage_digest),
        }
    }
}
