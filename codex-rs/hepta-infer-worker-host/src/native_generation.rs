//! Finite portfolio decisions on the actual asynchronous native model path.
//! Prompts and state projections are fixed by one admitted structure contract.

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionSessionV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_types::Digest32;
use serde::Serialize;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeBoundaryStatus;
use super::NativeRunOutput;
use super::Result;

#[path = "native_generation_profile.rs"]
mod profile;
pub use profile::NativeGenerationCompletionModeV2;
pub use profile::NativeGenerationProfileV1;
pub use profile::NativeGenerationProfileV2;

#[path = "native_generation_continuation.rs"]
mod continuation;
pub use continuation::NativeGenerationContinuationV1;

#[path = "native_generation_binding.rs"]
pub(super) mod binding;
pub use binding::NativeEncodedQueryV1;
pub use binding::NativeGenerationActionEntryV1;
pub use binding::NativeGenerationBindingFutureV1;
pub use binding::NativeGenerationFinalUseV1;
pub use binding::NativeGenerationNduPolicyV1;
pub use binding::NativeGenerationStepInputsV1;
pub use binding::NativeGenerationStepProviderV1;
pub use binding::NativeGenerationStepQueryV1;
pub use binding::NativeGenerationUseV1;
pub use binding::NativeProjectionCellPortV1;
pub use binding::NativeProjectionCellReadbackV1;
pub use binding::NativeProjectionConsequenceModelV1;
pub use binding::NativeProjectionContractV1;
pub use binding::NativeProjectionEncoderV1;
pub use binding::NativeProjectionHostFutureV1;
pub use binding::NativeProjectionSourceFrameV1;
pub use binding::NativeProjectionStepProviderV1;
pub use binding::NativeProjectionWorkV1;

#[path = "native_generation_exact_candidate.rs"]
mod exact_candidate;
pub use exact_candidate::NativeGenerationRunOutputV2;
pub use exact_candidate::NativeGenerationStepV2;

/// Session identity is explicit. The existing request identity owns the stable
/// step namespace, so changing a profile cannot silently dispatch a new run.
pub struct NativeGenerationAdmissionV1 {
    pub session_id: u64,
    pub request: NativeAdmission,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum NativeGenerationActionV1 {
    Emit,
    Refine { index: usize },
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum NativeGenerationStatusV1 {
    Completed,
    Rejected,
    Failed,
    Indeterminate,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct NativeGenerationStepV1 {
    pub version: u64,
    pub state_before: usize,
    pub action: NativeGenerationActionV1,
    pub modeled_cost_units: u32,
    pub modeled_value: f64,
    pub request_id: String,
    /// None means the native boundary returned an error without an observation.
    /// The final report's stop_reason explains this last attempted step.
    pub execution: Option<NativeRunOutput>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct NativeGenerationRunOutputV1 {
    pub schema_version: u16,
    pub session_id: u64,
    pub profile_digest: String,
    pub task_digest: String,
    pub status: NativeGenerationStatusV1,
    pub remaining_units: u32,
    pub output_digest: Option<String>,
    pub stop_reason: Option<String>,
    pub steps: Vec<NativeGenerationStepV1>,
}

impl AppServerModelDriver {
    /// Execute fixed profile actions through the existing final-use authorizer,
    /// exact-generation App Server connection and durable native journal.
    /// Reopening the same request reconstructs decisions from original observed
    /// outputs; the native owner never repeats a possibly dispatched step.
    pub async fn run_generation(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV1,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV1> {
        self.run_generation_inner(durable, admission, task, profile, None, None, cancellation)
            .await
    }

    /// The existing loop with an explicit current-input producer. The default
    /// CLI has no such producer and retains its rejection guard.
    pub async fn run_generation_with_provider(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV1,
        policy: &NativeGenerationNduPolicyV1,
        provider: Option<&mut dyn NativeGenerationStepProviderV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV1> {
        let provider = provider.ok_or("native per-step provider is unavailable")?;
        if policy.native_profile() != profile.digest() {
            return Err("native per-step policy names a different profile".into());
        }
        let binding = binding::NativeGenerationBindingSessionV1 {
            policy,
            provider,
            timeout: self.config.timeout.min(super::RPC_TIMEOUT),
        };
        self.run_generation_inner(
            durable,
            admission,
            task,
            profile,
            Some(binding),
            None,
            cancellation,
        )
        .await
    }

    /// Explicit complete-payoff opt-in. The same original session owns every
    /// action; the current-input provider still revalidates each actual effect.
    /// A missing provider, incomplete table or mismatched scope rejects before
    /// any modeled action charge or Native dispatch.
    pub async fn run_generation_with_continuation(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV1,
        continuation: NativeGenerationContinuationV1,
        policy: &NativeGenerationNduPolicyV1,
        provider: Option<&mut dyn NativeGenerationStepProviderV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV1> {
        let provider = provider.ok_or("native per-step provider is unavailable")?;
        if policy.native_profile() != profile.digest() {
            return Err("native per-step policy names a different profile".into());
        }
        let binding = binding::NativeGenerationBindingSessionV1 {
            policy,
            provider,
            timeout: self.config.timeout.min(super::RPC_TIMEOUT),
        };
        self.run_generation_inner(
            durable,
            admission,
            task,
            profile,
            Some(binding),
            Some(continuation),
            cancellation,
        )
        .await
    }

    async fn run_generation_inner(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV1,
        mut binding: Option<binding::NativeGenerationBindingSessionV1<'_>>,
        continuation: Option<NativeGenerationContinuationV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV1> {
        if task.is_empty()
            || task.len() > super::MAX_PROMPT_BYTES
            || admission.request.request_id.is_empty()
            || admission.request.request_id.len() > 128
            || !admission
                .request
                .request_id
                .bytes()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(&byte))
            || !(1..=256).contains(&admission.request.maximum_in_flight)
        {
            return Err("invalid native generation task or admission".into());
        }
        profile.admit_prompt_capacity(&task, admission.session_id)?;
        let config = GenerationExecutionConfigV1 {
            session_id: admission.session_id,
            task_digest: Digest32::of_bytes(task.as_bytes()),
            validator_digest: profile.digest(),
            initial_state: profile.initial_state(),
            initial_observation_digest: Digest32::of_bytes(task.as_bytes()),
        };
        let (mut control, continuation) = match continuation {
            None => (
                GenerationExecutionSessionV1::new(config, profile.model())?,
                None,
            ),
            Some(input) => {
                if binding.is_none() {
                    return Err("Native continuation requires the current-input provider".into());
                }
                let (session, receipt) = input.start(config, &profile)?;
                (session, Some(receipt))
            }
        };
        let namespace = Digest32::of_bytes(admission.request.request_id.as_bytes());
        let mut steps = Vec::new();
        let mut previous = String::new();
        let stop_reason = loop {
            let decision = control.plan(control.snapshot())?;
            let prompt = profile.prompt(&task, &decision, &previous)?;
            let request_id = format!("ndu:{namespace}:{}", decision.version);
            let query = if binding.is_some() {
                Some(
                    NativeGenerationStepQueryV1::new(
                        &self.config,
                        &profile,
                        admission.request.maximum_in_flight,
                        decision,
                        request_id.clone(),
                        &task,
                        &previous,
                        Some(&prompt),
                    )?
                    .with_continuation(continuation)?,
                )
            } else {
                None
            };
            control.begin(decision.before)?;
            let mut step = NativeGenerationStepV1 {
                version: decision.version,
                state_before: decision.before.state,
                action: match decision.action {
                    GenerationActionV1::Emit => NativeGenerationActionV1::Emit,
                    GenerationActionV1::Refine(index) => NativeGenerationActionV1::Refine { index },
                },
                modeled_cost_units: decision.cost_units,
                modeled_value: decision.value,
                request_id,
                execution: None,
            };
            let execution = match async {
                let mut gate = match (binding.as_mut(), query) {
                    (Some(binding), Some(query)) => Some(
                        binding
                            .prepare(
                                query,
                                NativeGenerationUseV1::Admission {
                                    now_ms: super::unix_time_ms()?,
                                },
                            )
                            .await?,
                    ),
                    (None, None) => None,
                    _ => return Err("native per-step query/provider presence differs".into()),
                };
                self.run_generation_native(
                    durable,
                    NativeAdmission {
                        request_id: step.request_id.clone(),
                        maximum_in_flight: admission.request.maximum_in_flight,
                    },
                    prompt,
                    gate.as_mut(),
                    cancellation,
                )
                .await
            }
            .await
            {
                Ok(execution) => execution,
                Err(error) => {
                    let reason = match durable.native_record(&step.request_id) {
                        None => GenerationExecutionStopV1::Rejected,
                        Some(record)
                            if record.pre_dispatch_stop.is_some()
                                || record.dispatch_rejection.is_some() =>
                        {
                            GenerationExecutionStopV1::Rejected
                        }
                        Some(_) => GenerationExecutionStopV1::Indeterminate,
                    };
                    steps.push(step);
                    control.stop(decision.version, reason)?;
                    break Some(error.to_string().chars().take(1024).collect());
                }
            };
            let feedback: Result<()> = if !execution.succeeded() {
                Err(
                    "native output lacks successful completion with verified owner authority"
                        .into(),
                )
            } else {
                profile
                    .project_output(&execution.output)
                    .and_then(|next_state| {
                        let output_digest = Digest32::of_bytes(execution.output.as_bytes());
                        match decision.action {
                            GenerationActionV1::Refine(_) => control
                                .observe_refinement(decision.version, next_state, output_digest)
                                .map_err(Into::into),
                            GenerationActionV1::Emit if next_state == decision.before.state => {
                                control
                                    .observe_emission(GenerationCompletionEvidenceV1 {
                                        session_id: config.session_id,
                                        version: decision.version,
                                        task_digest: config.task_digest,
                                        validator_digest: config.validator_digest,
                                        output_digest,
                                    })
                                    .map_err(Into::into)
                            }
                            GenerationActionV1::Emit => {
                                Err("emission changed the selected output portfolio".into())
                            }
                        }
                    })
            };
            let failed_stop = if !execution.terminal_observed {
                GenerationExecutionStopV1::Indeterminate
            } else {
                match execution.boundary_status {
                    NativeBoundaryStatus::Cancelled
                    | NativeBoundaryStatus::TimedOut
                    | NativeBoundaryStatus::Interrupted => GenerationExecutionStopV1::Rejected,
                    NativeBoundaryStatus::Succeeded
                    | NativeBoundaryStatus::Failed
                    | NativeBoundaryStatus::Quarantined
                    | NativeBoundaryStatus::Indeterminate => GenerationExecutionStopV1::Failed,
                }
            };
            previous.clone_from(&execution.output);
            step.execution = Some(execution);
            steps.push(step);
            if let Err(error) = feedback {
                control.stop(decision.version, failed_stop)?;
                break Some(error.to_string().chars().take(1024).collect());
            }
            if control.phase() == GenerationExecutionPhaseV1::Sealed {
                break None;
            }
        };
        let status = match control.phase() {
            GenerationExecutionPhaseV1::Sealed => NativeGenerationStatusV1::Completed,
            GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Rejected) => {
                NativeGenerationStatusV1::Rejected
            }
            GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Failed) => {
                NativeGenerationStatusV1::Failed
            }
            GenerationExecutionPhaseV1::Stopped(GenerationExecutionStopV1::Indeterminate) => {
                NativeGenerationStatusV1::Indeterminate
            }
            GenerationExecutionPhaseV1::Ready
            | GenerationExecutionPhaseV1::AwaitRefinement
            | GenerationExecutionPhaseV1::AwaitOutputs => {
                return Err("native generation ended without a terminal control state".into());
            }
        };
        Ok(NativeGenerationRunOutputV1 {
            schema_version: 1,
            session_id: config.session_id,
            profile_digest: config.validator_digest.to_string(),
            task_digest: config.task_digest.to_string(),
            status,
            remaining_units: control.snapshot().remaining_units,
            output_digest: control
                .completion()
                .map(|evidence| evidence.output_digest.to_string()),
            stop_reason,
            steps,
        })
    }
}

#[cfg(test)]
#[path = "native_generation_tests.rs"]
mod tests;
