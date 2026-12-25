//! Explicit finite generation control over the existing model worker boundary.
//! The host prepares already-authorized requests and supplies the task validator.
//! Driver success alone never completes a task. No backend retry is performed.

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::fmt;
use std::str::FromStr;

use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationCompletionModelV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionDecisionV1;
use codex_hepta_ndu::GenerationExecutionError;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionSessionV1;
use codex_hepta_ndu::GenerationExecutionSnapshotV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_types::Digest32;

use super::Error;
use super::ExecutionStatus;
use super::InferenceExecutionObservation;
use super::InferenceWorker;
use super::ModelDriver;
use super::ModelManifest;
use super::WorkerRequest;

#[path = "model_worker_encoder_completion.rs"]
mod encoder_completion;
pub use encoder_completion::GenerationEncoderBindingV1;
pub use encoder_completion::GenerationEncoderErrorV1;
pub use encoder_completion::GenerationEncoderStepReceiptV1;

#[path = "model_worker_local_candidate.rs"]
mod local_candidate;
pub use local_candidate::LocalCandidateCompletionErrorV1;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum GenerationWorkerInterpretationV1 {
    Refined {
        next_state: usize,
        observation_digest: Digest32,
    },
    Completed,
}

/// Bind a host validator's interpretation to actual worker output bytes.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct GenerationWorkerEvidenceV1 {
    pub task_digest: Digest32,
    pub validator_digest: Digest32,
    pub output_digest: Digest32,
    pub interpretation: GenerationWorkerInterpretationV1,
}

/// A host-owned validator must inspect the actual output for the pinned task.
/// It may read its artifact store using the observation's output identity. It
/// must not manufacture completion from worker success or use evaluation labels
/// unavailable to the deployed task. The worker does not authenticate this port.
pub trait GenerationOutputValidatorV1 {
    fn validate(
        &mut self,
        decision: &GenerationExecutionDecisionV1,
        observation: &InferenceExecutionObservation,
    ) -> Result<GenerationWorkerEvidenceV1, String>;
}

#[derive(Clone, Debug, PartialEq)]
pub struct GenerationWorkerStepReceiptV1 {
    pub decision: GenerationExecutionDecisionV1,
    pub execution: InferenceExecutionObservation,
    pub evidence: GenerationWorkerEvidenceV1,
    pub after: GenerationExecutionSnapshotV1,
    pub phase: GenerationExecutionPhaseV1,
}

#[derive(Debug)]
pub enum GenerationWorkerErrorV1 {
    Control(GenerationExecutionError),
    Worker(Error),
    BindingMismatch,
    DecisionMismatch,
    ReusedRequest,
    Terminal(Box<InferenceExecutionObservation>),
    Validation {
        reason: String,
        execution: Box<InferenceExecutionObservation>,
    },
}

impl From<GenerationExecutionError> for GenerationWorkerErrorV1 {
    fn from(error: GenerationExecutionError) -> Self {
        Self::Control(error)
    }
}

impl From<Error> for GenerationWorkerErrorV1 {
    fn from(error: Error) -> Self {
        Self::Worker(error)
    }
}

impl fmt::Display for GenerationWorkerErrorV1 {
    fn fmt(&self, output: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(output, "{self:?}")
    }
}

impl StdError for GenerationWorkerErrorV1 {}

/// One worker generation and loaded model are pinned for this bounded session.
/// Modeled units and actual observed tokens/memory remain separate in receipts.
#[derive(Debug)]
pub struct GenerationWorkerSessionV1 {
    control: GenerationExecutionSessionV1,
    config: GenerationExecutionConfigV1,
    worker_id: String,
    worker_generation: u64,
    manifest: ModelManifest,
    used_requests: BTreeSet<String>,
    last_candidate: Option<GenerationWorkerStepReceiptV1>,
    local_preparation:
        Option<codex_hepta_infer_core::durable_control::local_candidate::LocalCandidateRecordV1>,
}

impl GenerationWorkerSessionV1 {
    pub fn new<D: ModelDriver>(
        worker: &InferenceWorker<D>,
        model_id: &str,
        config: GenerationExecutionConfigV1,
        model: GenerationCompletionModelV1,
    ) -> Result<Self, GenerationWorkerErrorV1> {
        let loaded = worker.models.get(model_id).ok_or(Error::ModelNotLoaded)?;
        Ok(Self {
            control: GenerationExecutionSessionV1::new(config, model)?,
            config,
            worker_id: worker.worker_id.clone(),
            worker_generation: worker.generation,
            manifest: loaded.manifest.clone(),
            used_requests: BTreeSet::new(),
            last_candidate: None,
            local_preparation: None,
        })
    }

    pub fn snapshot(&self) -> GenerationExecutionSnapshotV1 {
        self.control.snapshot()
    }

    pub fn phase(&self) -> GenerationExecutionPhaseV1 {
        self.control.phase()
    }

    pub fn completion(&self) -> Option<GenerationCompletionEvidenceV1> {
        self.control.completion()
    }

    /// Borrows this session's owner records without recording or executing work.
    /// Modeled units and caller completion are not physical MAC, decoder, or
    /// complete-policy evidence.
    pub fn observed_path(&self) -> codex_hepta_ndu::GenerationOwnerObservedPathV1<'_> {
        self.control.observed_path()
    }

    pub fn plan(&self) -> Result<GenerationExecutionDecisionV1, GenerationWorkerErrorV1> {
        Ok(self.control.plan(self.control.snapshot())?)
    }

    pub fn execute<D: ModelDriver, V: GenerationOutputValidatorV1>(
        &mut self,
        worker: &mut InferenceWorker<D>,
        now_ms: u64,
        decision: GenerationExecutionDecisionV1,
        request: WorkerRequest,
        validator: &mut V,
    ) -> Result<GenerationWorkerStepReceiptV1, GenerationWorkerErrorV1> {
        if decision != self.plan()? {
            return Err(GenerationWorkerErrorV1::DecisionMismatch);
        }
        if worker.worker_id != self.worker_id
            || worker.generation != self.worker_generation
            || worker
                .models
                .get(&self.manifest.model_id)
                .is_none_or(|loaded| loaded.manifest != self.manifest)
        {
            return Err(GenerationWorkerErrorV1::BindingMismatch);
        }
        worker.validate_run_request(now_ms, &self.manifest.model_id, &request)?;
        if self.used_requests.contains(&request.request_id) {
            return Err(GenerationWorkerErrorV1::ReusedRequest);
        }
        self.control.begin(decision.before)?;
        self.used_requests.insert(request.request_id.clone());
        let execution = match worker.run(now_ms, &self.manifest.model_id, request) {
            Ok(observed) => observed,
            Err(error) => {
                let reason = if worker.poisoned {
                    GenerationExecutionStopV1::Indeterminate
                } else {
                    GenerationExecutionStopV1::Rejected
                };
                self.control.stop(decision.version, reason)?;
                return Err(GenerationWorkerErrorV1::Worker(error));
            }
        };
        if execution.status != ExecutionStatus::Succeeded || !execution.terminal_observed {
            let reason = match execution.status {
                ExecutionStatus::Indeterminate => GenerationExecutionStopV1::Indeterminate,
                ExecutionStatus::Cancelled => GenerationExecutionStopV1::Rejected,
                ExecutionStatus::Failed | ExecutionStatus::Succeeded => {
                    GenerationExecutionStopV1::Failed
                }
            };
            self.control.stop(decision.version, reason)?;
            return Err(GenerationWorkerErrorV1::Terminal(Box::new(execution)));
        }
        let validated = (|| {
            let evidence = validator.validate(&decision, &execution)?;
            let output = execution.output_digest.as_deref().ok_or("missing output")?;
            let output = Digest32::from_str(output).map_err(|error| error.to_string())?;
            if evidence.task_digest != self.config.task_digest
                || evidence.validator_digest != self.config.validator_digest
                || evidence.output_digest != output
            {
                return Err("task, validator or output binding mismatch".to_string());
            }
            match evidence.interpretation {
                GenerationWorkerInterpretationV1::Refined {
                    next_state,
                    observation_digest,
                } => self.control.observe_refinement(
                    decision.version,
                    next_state,
                    observation_digest,
                ),
                GenerationWorkerInterpretationV1::Completed => {
                    self.control
                        .observe_emission(GenerationCompletionEvidenceV1 {
                            session_id: self.config.session_id,
                            version: decision.version,
                            task_digest: evidence.task_digest,
                            validator_digest: evidence.validator_digest,
                            output_digest: output,
                        })
                }
            }
            .map_err(|error| error.to_string())?;
            Ok(evidence)
        })();
        let evidence = match validated {
            Ok(evidence) => evidence,
            Err(reason) => {
                self.control
                    .stop(decision.version, GenerationExecutionStopV1::Failed)?;
                return Err(GenerationWorkerErrorV1::Validation {
                    reason,
                    execution: Box::new(execution),
                });
            }
        };
        let receipt = GenerationWorkerStepReceiptV1 {
            decision,
            execution,
            evidence,
            after: self.snapshot(),
            phase: self.phase(),
        };
        if matches!(
            evidence.interpretation,
            GenerationWorkerInterpretationV1::Refined { .. }
        ) {
            self.last_candidate = Some(receipt.clone());
        }
        Ok(receipt)
    }
}
