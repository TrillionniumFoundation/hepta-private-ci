//! Match the original request plan against the actual encoded Responses body.
//! Complete-byte tokenization, Memory coverage and final host configuration
//! remain mandatory in the wrapped original Memory observer.

use codex_extension_api::EphemeralModelInputFinalUseBinding;
use codex_hepta_context_compiler::MAX_PROVIDER_FINAL_REQUEST_BYTES_V2;
use codex_protocol::models::ContentItem;
use serde_json::Value;

use crate::AgentdError;
use crate::prompt_runtime::PromptContextObservation;

use super::invalid;

pub(super) fn require_original_request(
    original: &PromptContextObservation,
    binding: &EphemeralModelInputFinalUseBinding,
    body: &[u8],
) -> Result<(), AgentdError> {
    if body.is_empty() || body.len() > MAX_PROVIDER_FINAL_REQUEST_BYTES_V2 {
        return Err(invalid(
            "canonical encoded request exceeds the original full-body bounds",
        ));
    }
    original
        .require_runtime_dispatch(binding)
        .map_err(invalid)?;
    let plan = original.memory_turn_input().map_err(invalid)?;
    if binding.thread_id != plan.thread_id.to_string() {
        return Err(invalid(
            "actual provider binding belongs to another planned thread",
        ));
    }
    let request: Value = serde_json::from_slice(body).map_err(invalid)?;
    if request.get("model").and_then(Value::as_str) != Some(binding.model.as_str()) {
        return Err(invalid(
            "actual encoded model differs from the canonical owner selection",
        ));
    }
    let input = request
        .get("input")
        .and_then(Value::as_array)
        .ok_or_else(|| invalid("actual canonical request has no complete input array"))?;
    let (memory, before_memory) = input
        .split_last()
        .ok_or_else(|| invalid("actual canonical request has no required Memory input"))?;
    if memory.get("role").and_then(Value::as_str) != Some("user") {
        return Err(invalid(
            "actual canonical request has no final quoted Memory slot",
        ));
    }
    // Core appends the attempt-local quoted Memory message after the real
    // persisted current user input. Search only user roles before that slot;
    // a matching older message cannot hide a different current user message.
    let actual_user = before_memory
        .iter()
        .rfind(|item| item.get("role").and_then(Value::as_str) == Some("user"))
        .ok_or_else(|| invalid("actual canonical request has no original user input"))?;
    let expected_user = serde_json::to_value(vec![ContentItem::InputText {
        text: plan.user_text.clone(),
    }])
    .map_err(invalid)?;
    if actual_user.get("type").and_then(Value::as_str) != Some("message")
        || actual_user.get("content") != Some(&expected_user)
    {
        return Err(invalid(
            "actual current user text differs from the pre-admission request plan",
        ));
    }
    // Core preserves each original selected fragment as one ContentItem.
    // Require both the complete ordered sequence and its exact multiplicities;
    // unrelated host sections cannot substitute for this source's own items.
    original
        .require_selected_developer_content(before_memory)
        .map_err(invalid)?;
    Ok(())
}
