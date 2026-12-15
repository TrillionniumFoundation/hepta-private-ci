use codex_hepta_infer_worker_host::native_app_server::NativeDurableCaptureV1;
use core_test_support::responses;

pub(super) async fn mount_response(
    server: &wiremock::MockServer,
    label: &str,
) -> responses::ResponseMock {
    responses::mount_sse_once(
        server,
        responses::sse(vec![
            responses::ev_response_created(label),
            responses::ev_message_item_added(label, ""),
            responses::ev_output_text_delta("physical durable-capture qualification"),
            responses::ev_assistant_message(label, "physical durable-capture qualification"),
            responses::ev_completed(label),
        ]),
    )
    .await
}

pub(super) fn capture_reason(capture: &NativeDurableCaptureV1) -> &str {
    match capture {
        NativeDurableCaptureV1::NoAttempt { reason }
        | NativeDurableCaptureV1::JournalUnavailable { reason, .. }
        | NativeDurableCaptureV1::Pending { reason, .. }
        | NativeDurableCaptureV1::SignedIntentStored { reason, .. }
        | NativeDurableCaptureV1::AppendRefused { reason, .. } => reason,
        NativeDurableCaptureV1::ConfigurationMissing => "configuration missing",
        NativeDurableCaptureV1::KnownCommit { .. } => "known commit",
        NativeDurableCaptureV1::HistoricalOutcomeReceipt { .. } => "historical Outcome receipt",
        NativeDurableCaptureV1::NoReceiptObserved { .. } => "no receipt observed",
    }
}
