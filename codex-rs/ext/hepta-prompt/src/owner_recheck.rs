//! Keep existing-dispatch output checks distinct from new-attempt admission.
use std::sync::Arc;

use super::PromptRuntimeAttachmentV1;
use super::PromptRuntimeAttemptLease;
use super::PromptRuntimeDispatchRecordV1;
use super::PromptRuntimeExtension;
use super::PromptRuntimeHost;
use super::PromptRuntimeHostError;
use super::PromptRuntimePrepareFn;
use super::PromptRuntimePrepareFuture;
use super::PromptRuntimePrepareRequest;
use super::PromptRuntimeTurnState;

pub(super) type PromptRuntimeOutputPrepareFn =
    dyn Fn(PromptRuntimeDispatchRecordV1) -> PromptRuntimePrepareFuture + Send + Sync + 'static;

pub(super) fn output_recheck_from_prepare(
    prepare: Arc<PromptRuntimePrepareFn>,
) -> Arc<PromptRuntimeOutputPrepareFn> {
    Arc::new(move |record| {
        prepare(PromptRuntimePrepareRequest {
            thread_id: record.thread_id,
            turn_id: record.turn_id,
            model_context_window: None,
        })
    })
}

impl PromptRuntimeHostError {
    /// Refuse this recheck without asserting that an injected attachment was
    /// withdrawn. A later attempt must query the owner again; this error never
    /// grants retry, provider dispatch, output or delivery authority.
    pub fn pending_owner_recheck(
        reason_code: impl Into<String>,
        detail: impl Into<String>,
    ) -> Self {
        Self {
            reason_code: reason_code.into(),
            detail: detail.into(),
            retry_owner_recheck: true,
        }
    }
}

impl PromptRuntimeHost {
    /// Install the owner's exact-dispatch output recheck. Hosts without a
    /// distinct in-flight dispatch ledger retain their existing prepare check.
    pub fn with_output_prepare<P>(mut self, prepare: P) -> Self
    where
        P: Fn(PromptRuntimeDispatchRecordV1) -> PromptRuntimePrepareFuture + Send + Sync + 'static,
    {
        self.prepare_output = Arc::new(prepare);
        self
    }
}

impl PromptRuntimeExtension {
    pub(super) fn verify_rechecked_attachment(
        &self,
        state: &PromptRuntimeTurnState,
        attachment: &PromptRuntimeAttachmentV1,
        observed: Result<Option<PromptRuntimeAttachmentV1>, PromptRuntimeHostError>,
    ) -> Result<(), PromptRuntimeHostError> {
        // Withdrawal, replacement and ordinary owner errors remain permanent
        // for the turn. Only an explicit pending recheck can query the owner
        // again after reconciliation, and every output error closes its lease.
        let error = match observed {
            Ok(Some(current)) if &current == attachment => {
                return state.owner_refusal.get().cloned().map_or(Ok(()), Err);
            }
            Ok(Some(_)) => PromptRuntimeHostError::new(
                "prompt_runtime_cached_binding_changed",
                "an injected attachment changed; recompile in a fresh turn",
            ),
            Ok(None) => PromptRuntimeHostError::new(
                "prompt_runtime_cached_attachment_removed",
                "the owner no longer exposes the injected attachment",
            ),
            Err(error) if error.retry_owner_recheck => {
                return Err(state.owner_refusal.get().cloned().unwrap_or(error));
            }
            Err(error) => error,
        };
        Err(state.owner_refusal.get_or_init(|| error).clone())
    }

    pub(super) async fn verify_output_attachment(
        &self,
        state: &PromptRuntimeTurnState,
        dispatch: PromptRuntimeDispatchRecordV1,
        attachment: &PromptRuntimeAttachmentV1,
    ) -> Result<(), PromptRuntimeHostError> {
        if let Some(error) = state.owner_refusal.get() {
            return Err(error.clone());
        }
        let observed = (self.host.prepare_output)(dispatch).await;
        self.verify_rechecked_attachment(state, attachment, observed)
    }
}

impl PromptRuntimeAttemptLease {
    pub(super) fn dispatch_record(&self) -> PromptRuntimeDispatchRecordV1 {
        PromptRuntimeDispatchRecordV1 {
            compilation_id: self.attachment.compilation_id.clone(),
            context_attachment_digest: self.attachment.context_attachment_digest,
            context_payload_digest: self.attachment.context_payload_digest,
            source_binding_digest: self.attachment.source_binding_digest,
            thread_id: self.thread_id.clone(),
            turn_id: self.turn_id.clone(),
            attempt_id: self.attempt_id.clone(),
            request_binding_id: self.request_binding_id.clone(),
            provider_request_digest: self.provider_request_digest,
            dispatched_unix_ms: self.dispatch_unix_ms,
        }
    }
}
