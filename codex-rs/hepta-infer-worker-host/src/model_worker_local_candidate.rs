//! Explicit local stopping semantics. V1 execute still generates on Emit;
//! this opt-in port revalidates and seals the last actually observed candidate.
//! Its finite model must value that candidate, not a fresh terminal draw.

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as OwnerError;
use codex_hepta_infer_core::durable_control::local_candidate::LocalCandidateBindingV1;
use codex_hepta_infer_core::durable_control::local_candidate::LocalCandidatePhaseV1;
use codex_hepta_infer_core::durable_control::local_candidate::LocalCandidateRecordV1;
use codex_hepta_infer_core::durable_control::local_candidate::MAX_LOCAL_CANDIDATE_BYTES_V1;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_types::Digest32;
use serde_json::json;

use super::GenerationOutputValidatorV1;
use super::GenerationWorkerErrorV1;
use super::GenerationWorkerInterpretationV1;
use super::GenerationWorkerSessionV1;

#[derive(Debug)]
pub enum LocalCandidateCompletionErrorV1 {
    Worker(GenerationWorkerErrorV1),
    Owner(OwnerError),
    MissingCandidate,
    BindingMismatch,
    Validation(String),
}

impl std::fmt::Display for LocalCandidateCompletionErrorV1 {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for LocalCandidateCompletionErrorV1 {}
impl From<GenerationWorkerErrorV1> for LocalCandidateCompletionErrorV1 {
    fn from(error: GenerationWorkerErrorV1) -> Self {
        Self::Worker(error)
    }
}
impl From<OwnerError> for LocalCandidateCompletionErrorV1 {
    fn from(error: OwnerError) -> Self {
        Self::Owner(error)
    }
}

impl GenerationWorkerSessionV1 {
    /// Persist an internal candidate and reserve the selected Emit decision.
    /// The same pinned host validator must explicitly accept these existing
    /// bytes as Completed. No driver is available here. Source semantic_digest
    /// must equal the pinned task digest; authorization is not created here.
    pub fn prepare_local_candidate_completion<V: GenerationOutputValidatorV1>(
        &mut self,
        owner: &mut DurableInferenceControl,
        run_id: &str,
        principal_id: &str,
        output_bytes: Vec<u8>,
        validator: &mut V,
    ) -> Result<LocalCandidateRecordV1, LocalCandidateCompletionErrorV1> {
        let candidate = self
            .last_candidate
            .as_ref()
            .ok_or(LocalCandidateCompletionErrorV1::MissingCandidate)?;
        let decision = self.plan()?;
        if decision.action != GenerationActionV1::Emit
            || candidate.after != decision.before
            || output_bytes.len() > MAX_LOCAL_CANDIDATE_BYTES_V1
            || Digest32::of_bytes(&output_bytes) != candidate.evidence.output_digest
        {
            return Err(LocalCandidateCompletionErrorV1::BindingMismatch);
        }
        let evidence = validator
            .validate(&decision, &candidate.execution)
            .map_err(LocalCandidateCompletionErrorV1::Validation)?;
        if evidence.task_digest != self.config.task_digest
            || evidence.validator_digest != self.config.validator_digest
            || evidence.output_digest != candidate.evidence.output_digest
            || evidence.interpretation != GenerationWorkerInterpretationV1::Completed
        {
            return Err(LocalCandidateCompletionErrorV1::BindingMismatch);
        }
        let source = owner
            .get(&candidate.execution.request_id)
            .ok_or(OwnerError::RequestNotFound)?;
        if source.consumed_tokens != candidate.execution.consumed_tokens {
            return Err(LocalCandidateCompletionErrorV1::BindingMismatch);
        }
        // Stable JSON primitives bind the complete decision (including f64
        // bits), predecessor observation, budget, and every loaded model field.
        let decision_bytes = serde_json::to_vec(&json!({
            "session_id": decision.before.session_id, "version": decision.version,
            "predecessor_version": decision.before.version, "state": decision.before.state,
            "remaining_refinements": decision.before.remaining_refinements,
            "remaining_units": decision.before.remaining_units,
            "observation_digest": decision.before.observation_digest.to_string(),
            "action": "complete_local_candidate", "value_bits": decision.value.to_bits(),
            "cost_units": decision.cost_units,
        }))
        .map_err(|_| LocalCandidateCompletionErrorV1::BindingMismatch)?;
        let m = &self.manifest;
        let manifest_bytes = serde_json::to_vec(&json!({
            "model_id": m.model_id, "model_digest": m.model_digest,
            "weights_digest": m.weights_digest, "tokenizer_digest": m.tokenizer_digest,
            "preprocessor_digest": m.preprocessor_digest, "quantization_digest": m.quantization_digest,
            "runtime_digest": m.runtime_digest, "device_digest": m.device_digest,
            "maximum_tokens": m.maximum_tokens,
        })).map_err(|_| LocalCandidateCompletionErrorV1::BindingMismatch)?;
        let binding = LocalCandidateBindingV1 {
            run_id: run_id.to_string(),
            principal_id: principal_id.to_string(),
            session_id: self.config.session_id,
            decision_version: decision.version,
            decision_digest: Digest32::of_parts(&[
                b"hepta.local-candidate.decision.v1\0",
                &decision_bytes,
            ])
            .to_string(),
            task_digest: self.config.task_digest.to_string(),
            profile_digest: self.config.validator_digest.to_string(),
            model_digest: m.model_digest.clone(),
            model_manifest_digest: Digest32::of_parts(&[
                b"hepta.local-candidate.model.v1\0",
                &manifest_bytes,
            ])
            .to_string(),
            worker_id: self.worker_id.clone(),
            worker_generation: self.worker_generation,
            source_request_id: candidate.execution.request_id.clone(),
            source_reservation_id: candidate.execution.reservation_id.clone(),
            source_payload_digest: candidate.execution.payload_digest.clone(),
            source_revision: source.revision,
            source_observation_digest: source
                .terminal_observation_digest
                .clone()
                .ok_or(OwnerError::TerminalObservationMissing)?,
            source_consumed_tokens: source.consumed_tokens,
            source_usage_units: source.usage_units,
            output_digest: evidence.output_digest.to_string(),
        };
        let prepared = match owner.prepare_local_candidate(binding, output_bytes) {
            Ok(record) => record,
            Err(error) => {
                if matches!(error, OwnerError::Io(_) | OwnerError::WriterUnavailable) {
                    self.control
                        .begin(decision.before)
                        .map_err(GenerationWorkerErrorV1::from)?;
                    self.control
                        .stop(decision.version, GenerationExecutionStopV1::Indeterminate)
                        .map_err(GenerationWorkerErrorV1::from)?;
                }
                return Err(error.into());
            }
        };
        self.control
            .begin(decision.before)
            .map_err(GenerationWorkerErrorV1::from)?;
        self.local_preparation = Some(prepared.clone());
        Ok(prepared)
    }

    /// Commit the prepared exact bytes. Lost replies are recovered by querying
    /// the durable owner. An uncertain append stops this live session, so its
    /// ordinary generation path cannot retry by calling a model.
    pub fn complete_local_candidate(
        &mut self,
        owner: &mut DurableInferenceControl,
        run_id: &str,
        preparation_digest: &str,
    ) -> Result<LocalCandidateRecordV1, LocalCandidateCompletionErrorV1> {
        let prepared = self
            .local_preparation
            .as_ref()
            .ok_or(LocalCandidateCompletionErrorV1::MissingCandidate)?;
        let current = owner
            .local_candidate(run_id)
            .ok_or(OwnerError::RequestNotFound)?;
        if prepared.binding != current.binding
            || prepared.output_bytes != current.output_bytes
            || prepared.preparation_digest != preparation_digest
            || current.preparation_digest != preparation_digest
        {
            return Err(LocalCandidateCompletionErrorV1::BindingMismatch);
        }
        if self.phase() == GenerationExecutionPhaseV1::Sealed
            && current.phase == LocalCandidatePhaseV1::Committed
        {
            return Ok(current.clone());
        }
        if self.phase() != GenerationExecutionPhaseV1::AwaitOutputs {
            return Err(LocalCandidateCompletionErrorV1::BindingMismatch);
        }
        let version = prepared.binding.decision_version;
        let evidence = GenerationCompletionEvidenceV1 {
            session_id: self.config.session_id,
            version,
            task_digest: self.config.task_digest,
            validator_digest: self.config.validator_digest,
            output_digest: Digest32::of_bytes(&prepared.output_bytes),
        };
        let committed = match owner.commit_local_candidate(run_id, preparation_digest) {
            Ok(record) => record,
            Err(error) => {
                self.control
                    .stop(version, GenerationExecutionStopV1::Indeterminate)
                    .map_err(GenerationWorkerErrorV1::from)?;
                return Err(error.into());
            }
        };
        self.control
            .observe_emission(evidence)
            .map_err(GenerationWorkerErrorV1::from)?;
        Ok(committed)
    }
}
