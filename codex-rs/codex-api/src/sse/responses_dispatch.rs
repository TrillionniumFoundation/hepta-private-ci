//! Select the response owner while preserving the original non-native build.

pub(super) use super::hia_native_dispatch::ErrorAction;
pub(super) use super::hia_native_dispatch::EventAction;
pub(super) use super::hia_native_dispatch::EventFields;

#[cfg(feature = "hia-native")]
pub(super) use super::hia_native_dispatch::error_action;
#[cfg(feature = "hia-native")]
pub(super) use super::hia_native_dispatch::event_action;

#[cfg(not(feature = "hia-native"))]
pub(super) fn event_action(
    kind: &str,
    fields: EventFields,
) -> Result<EventAction, &'static str> {
    let action = match kind {
        "response.output_item.done" if fields.item => EventAction::OutputItemDone,
        "response.output_text.delta" if fields.delta => EventAction::OutputTextDelta,
        "response.custom_tool_call_input.delta" if fields.delta && fields.item_id => {
            EventAction::ToolCallInputDeltaItemId
        }
        "response.custom_tool_call_input.delta" if fields.delta && fields.call_id => {
            EventAction::ToolCallInputDeltaCallId
        }
        "response.reasoning_summary_text.delta" if fields.delta && fields.summary_index => {
            EventAction::ReasoningSummaryDelta
        }
        "response.reasoning_summary_text.done"
            if fields.item_id && fields.text && fields.summary_index =>
        {
            EventAction::ReasoningSummaryDone
        }
        "response.reasoning_text.delta" if fields.delta && fields.content_index => {
            EventAction::ReasoningContentDelta
        }
        "response.created" if fields.response => EventAction::Created,
        "response.failed" if fields.response => EventAction::FailedResponse,
        "response.failed" => EventAction::FailedMissingResponse,
        "response.incomplete" => EventAction::Incomplete,
        "response.completed" if fields.response => EventAction::Completed,
        "response.output_item.added" if fields.item => EventAction::OutputItemAdded,
        "response.reasoning_summary_part.added" if fields.summary_index => {
            EventAction::ReasoningSummaryPartAdded
        }
        "response.output_item.done"
        | "response.output_text.delta"
        | "response.custom_tool_call_input.delta"
        | "response.reasoning_summary_text.delta"
        | "response.reasoning_summary_text.done"
        | "response.reasoning_text.delta"
        | "response.created"
        | "response.completed"
        | "response.output_item.added"
        | "response.reasoning_summary_part.added" => EventAction::NoEvent,
        "codex.response.metadata"
        | "response.content_part.added"
        | "response.content_part.done"
        | "response.custom_tool_call_input.done"
        | "response.function_call_arguments.delta"
        | "response.function_call_arguments.done"
        | "response.in_progress"
        | "response.metadata"
        | "response.output_text.done"
        | "response.reasoning_summary_part.done"
        | "responsesapi.websocket_timing" => EventAction::IgnoredEvent,
        kind if kind.ends_with(".delta") => EventAction::UnknownDelta,
        _ => EventAction::UnknownEvent,
    };
    Ok(action)
}

#[cfg(not(feature = "hia-native"))]
pub(super) fn error_action(code: Option<&str>) -> Result<ErrorAction, &'static str> {
    Ok(match code {
        Some("context_length_exceeded") => ErrorAction::ContextWindowExceeded,
        Some("insufficient_quota") => ErrorAction::QuotaExceeded,
        Some("usage_not_included") => ErrorAction::UsageNotIncluded,
        Some("cyber_policy") => ErrorAction::CyberPolicy,
        Some("misalignment_policy_violation") => ErrorAction::MisalignmentPolicyViolation,
        Some("invalid_prompt" | "bio_policy") => ErrorAction::InvalidRequest,
        Some("server_is_overloaded" | "slow_down") => ErrorAction::ServerOverloaded,
        Some("rate_limit_exceeded") => ErrorAction::RateLimited,
        _ => ErrorAction::Retryable,
    })
}
