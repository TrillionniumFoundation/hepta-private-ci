use super::ModelProviderOutputBatch;
use super::ModelProviderOutputDecision;
use super::ModelProviderPolicyError;
use super::PromptRuntimeAttemptLease;
use super::PromptRuntimePrepareRequest;
use super::current_unix_ms;
use super::runtime_policy_error;

impl PromptRuntimeAttemptLease {
    pub(super) async fn authorize_current_output(
        &mut self,
        batch: ModelProviderOutputBatch,
    ) -> Result<ModelProviderOutputDecision, ModelProviderPolicyError> {
        batch.validate()?;
        let expected_sequence = self.last_output_sequence.checked_add(1).ok_or_else(|| {
            ModelProviderPolicyError::new(
                "prompt_runtime_output_sequence_invalid",
                "provider output sequence overflowed",
            )
        })?;
        if batch.sequence != expected_sequence {
            return Err(ModelProviderPolicyError::new(
                "prompt_runtime_output_sequence_invalid",
                "provider output sequence was replayed, skipped, or reordered",
            ));
        }
        self.extension
            .verify_current_attachment(
                &self.turn_state,
                PromptRuntimePrepareRequest {
                    thread_id: self.thread_id.clone(),
                    turn_id: self.turn_id.clone(),
                    model_context_window: None,
                },
                &self.attachment,
            )
            .await
            .map_err(|error| {
                ModelProviderPolicyError::new(
                    error.reason_code().to_owned(),
                    error.detail().to_owned(),
                )
            })?;
        if current_unix_ms().map_err(runtime_policy_error)? >= self.attachment.deadline_ms {
            return Err(ModelProviderPolicyError::new(
                "prompt_runtime_output_expired",
                "the source-bound prompt attachment expired before output release",
            ));
        }
        self.last_output_sequence = batch.sequence;
        Ok(ModelProviderOutputDecision::Allow)
    }
}
