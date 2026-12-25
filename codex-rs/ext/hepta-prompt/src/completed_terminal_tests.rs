//! Negative terminals must not manufacture physical completed-output evidence.

use super::*;
use codex_extension_api::ModelProviderAttemptLease;

#[tokio::test]
async fn original_prompt_callback_omits_output_for_all_nonstreaming_completion_outcomes() {
    let terminals = [
        ModelProviderTerminal::Rejected {
            reason_code: "provider_rejected".to_owned(),
        },
        ModelProviderTerminal::NotDispatched {
            reason_code: "not_sent".to_owned(),
        },
        ModelProviderTerminal::Indeterminate {
            reason_code: "unknown_after_send".to_owned(),
            partial_response_sha256: Some(provider_digest("partial response")),
        },
        ModelProviderTerminal::CompletedUnary {
            response_items_sha256: provider_digest("unary response"),
        },
    ];
    for (case, terminal) in terminals.into_iter().enumerate() {
        let dispatches = Arc::new(StdMutex::new(Vec::new()));
        let records = Arc::new(StdMutex::new(Vec::new()));
        let lease = PromptRuntimeAttemptLease {
            host: host(dispatches, Arc::clone(&records)),
            attachment: attachment(),
            thread_id: "thread:callback".to_owned(),
            turn_id: "turn:callback".to_owned(),
            attempt_id: format!("attempt:callback:{case}"),
            request_binding_id: format!("request:callback:{case}"),
            provider_request_digest: digest("original callback request"),
            dispatch_unix_ms: current_unix_ms().expect("real clock"),
        };
        Box::new(lease)
            .finish(terminal)
            .await
            .expect("original finish callback");
        let records = records.lock().expect("original host callback");
        assert!(matches!(records.as_slice(), [record] if record.completed_output.is_none()));
        let record = &records[0];
        assert!(matches!(
            (case, record.outcome),
            (0, PromptRuntimeTerminalOutcomeV1::Rejected)
                | (1, PromptRuntimeTerminalOutcomeV1::NotDispatched)
                | (2 | 3, PromptRuntimeTerminalOutcomeV1::Indeterminate)
        ));
        record.validate().expect("original terminal shape");
    }
}
