//! Explicit V2 completion of the exact native refinement already observed.
//! Emit is local journal work, with no new provider dispatch or authority grant.

use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::Error as OwnerError;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
use codex_hepta_infer_core::durable_control::native_candidate::NativeCandidateBindingV1;
use codex_hepta_infer_core::durable_control::native_candidate::NativeCandidatePhaseV1;
use codex_hepta_infer_core::durable_control::native_candidate::NativeCandidateRecordV1;
use codex_hepta_ndu::GenerationActionV1;
use codex_hepta_ndu::GenerationCompletionEvidenceV1;
use codex_hepta_ndu::GenerationExecutionConfigV1;
use codex_hepta_ndu::GenerationExecutionPhaseV1;
use codex_hepta_ndu::GenerationExecutionSessionV1;
use codex_hepta_ndu::GenerationExecutionSnapshotV1;
use codex_hepta_ndu::GenerationExecutionStopV1;
use codex_hepta_types::Digest32;
use serde::Serialize;
use serde_json::json;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeAdmission;
use super::NativeBoundaryStatus;
use super::NativeGenerationActionV1;
use super::NativeGenerationAdmissionV1;
use super::NativeGenerationCompletionModeV2;
use super::NativeGenerationContinuationV1;
use super::NativeGenerationNduPolicyV1;
use super::NativeGenerationProfileV2;
use super::NativeGenerationStatusV1;
use super::NativeGenerationStepProviderV1;
use super::NativeGenerationStepQueryV1;
use super::NativeGenerationUseV1;
use super::NativeRunOutput;
use super::Result;
use super::binding::NativeGenerationBindingSessionV1;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct NativeGenerationStepV2 {
    pub version: u64,
    pub state_before: usize,
    pub action: NativeGenerationActionV1,
    pub modeled_cost_units: u32,
    pub modeled_value: f64,
    /// Refine owns a native request; Emit owns a local completion identity.
    pub request_id: String,
    /// Emit deliberately has no new execution. Its real source is in completion.
    /// A failed Refine may also lack an observation; see the final stop_reason.
    pub execution: Option<NativeRunOutput>,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct NativeGenerationRunOutputV2 {
    pub schema_version: u16,
    pub completion_mode: NativeGenerationCompletionModeV2,
    pub session_id: u64,
    pub profile_digest: String,
    pub task_digest: String,
    pub status: NativeGenerationStatusV1,
    pub remaining_units: u32,
    pub output_digest: Option<String>,
    pub stop_reason: Option<String>,
    pub steps: Vec<NativeGenerationStepV2>,
    /// The owner receipt preserves the original source and unknown usage. A
    /// Prepared receipt alone does not establish successful completion.
    pub completion: Option<NativeCandidateRecordV1>,
}

impl AppServerModelDriver {
    /// Refine uses the existing exact-generation, final-use authorized native
    /// path. Emit seals its existing bytes locally, not a fresh model output or
    /// a remote delivery. Historical owner readiness is not a new permission.
    pub async fn run_generation_exact_candidate(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV2,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV2> {
        self.run_generation_exact_inner(durable, admission, task, profile, None, None, cancellation)
            .await
    }

    /// Current per-step NDU admission for the same native Refine/local Emit loop.
    /// A local seal remains the original owner's observed-output completion.
    pub async fn run_generation_exact_candidate_with_provider(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV2,
        policy: &NativeGenerationNduPolicyV1,
        provider: Option<&mut dyn NativeGenerationStepProviderV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV2> {
        let provider = provider.ok_or("native per-step provider is unavailable")?;
        if policy.native_profile() != profile.digest() {
            return Err("native per-step policy names a different exact-candidate profile".into());
        }
        let binding = NativeGenerationBindingSessionV1 {
            policy,
            provider,
            timeout: self.config.timeout.min(super::super::RPC_TIMEOUT),
        };
        self.run_generation_exact_inner(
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

    /// Complete finite g/c supplied before the first Refine. Emit retains V2's
    /// exact observed-candidate semantics and never invokes another decoder.
    pub async fn run_generation_exact_candidate_with_continuation(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV2,
        continuation: NativeGenerationContinuationV1,
        policy: &NativeGenerationNduPolicyV1,
        provider: Option<&mut dyn NativeGenerationStepProviderV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV2> {
        let provider = provider.ok_or("native per-step provider is unavailable")?;
        if policy.native_profile() != profile.digest() {
            return Err("native per-step policy names a different exact-candidate profile".into());
        }
        let binding = NativeGenerationBindingSessionV1 {
            policy,
            provider,
            timeout: self.config.timeout.min(super::super::RPC_TIMEOUT),
        };
        self.run_generation_exact_inner(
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

    async fn run_generation_exact_inner(
        &self,
        durable: &mut DurableInferenceControl,
        admission: NativeGenerationAdmissionV1,
        task: String,
        profile: NativeGenerationProfileV2,
        mut binding: Option<NativeGenerationBindingSessionV1<'_>>,
        continuation: Option<NativeGenerationContinuationV1>,
        cancellation: &CancellationToken,
    ) -> Result<NativeGenerationRunOutputV2> {
        if task.is_empty()
            || task.len() > super::super::MAX_PROMPT_BYTES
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
        let completion_mode = profile.completion_mode;
        let profile = profile.profile;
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
        let mut candidate: Option<(GenerationExecutionSnapshotV1, NativeRunRecord)> = None;
        let mut completion = None;
        let stop_reason = loop {
            let decision = control.plan(control.snapshot())?;
            let prompt = match decision.action {
                GenerationActionV1::Refine(_) => Some(profile.prompt(&task, &decision, &previous)?),
                GenerationActionV1::Emit => None,
            };
            // The namespace deliberately excludes all variable parameters.
            // V2's full digest is already in each Refine's actual prompt.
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
                        prompt.as_deref(),
                    )?
                    .with_continuation(continuation)?,
                )
            } else {
                None
            };
            control.begin(decision.before)?;
            let mut step = NativeGenerationStepV2 {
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
            if decision.action == GenerationActionV1::Emit {
                let local_gate: Result<Option<super::binding::NativeGenerationStepGateV1<'_>>> =
                    async {
                        match (binding.as_mut(), query) {
                            (Some(binding), Some(query)) => {
                                let source = candidate
                                    .as_ref()
                                    .ok_or("local completion has no successful refinement")?
                                    .1
                                    .clone();
                                Ok(Some(
                                    binding
                                        .prepare(
                                            query,
                                            NativeGenerationUseV1::LocalSeal {
                                                now_ms: super::super::unix_time_ms()?,
                                                source,
                                            },
                                        )
                                        .await?,
                                ))
                            }
                            (None, None) => Ok(None),
                            _ => Err("native local query/provider presence differs".into()),
                        }
                    }
                    .await;
                let mut commit_attempted = false;
                let sealed: Result<()> = (|| {
                    let gate: Option<super::binding::NativeGenerationStepGateV1<'_>> = local_gate?;
                    let (snapshot, latest) = candidate
                        .as_ref()
                        .ok_or("local completion has no successful refinement")?;
                    if *snapshot != decision.before
                        || profile.project_output(&previous)? != decision.before.state
                        || Digest32::of_bytes(previous.as_bytes())
                            != decision.before.observation_digest
                        || durable.native_record(&latest.request.request_id) != Some(latest)
                    {
                        return Err(
                            "local completion no longer matches the evaluated candidate".into()
                        );
                    }
                    let existing = durable.native_candidate(&step.request_id).cloned();
                    let committed = existing
                        .as_ref()
                        .filter(|record| record.phase == NativeCandidatePhaseV1::Committed);
                    if cancellation.is_cancelled() && committed.is_none() {
                        return Err("cancelled before local candidate completion".into());
                    }
                    // Committed receipts retain their historical source even if
                    // the same native request later gains token-usage evidence.
                    let source = committed.map_or(latest, |record| &record.source);
                    if source.request != latest.request
                        || source.request.principal_id != self.config.agent_id.to_string()
                        || source.request.worker_generation != self.config.generation
                        || source.request.model != self.config.model
                        || source.state != NativeReservationState::Released
                        || !source
                            .observation
                            .as_ref()
                            .is_some_and(|output| output.succeeded() && output.output == previous)
                    {
                        return Err(
                            "local completion source identity or observation changed".into()
                        );
                    }
                    let decision_bytes = serde_json::to_vec(&json!({
                        "session_id": decision.before.session_id,
                        "version": decision.version,
                        "before_version": decision.before.version,
                        "state": decision.before.state,
                        "remaining_refinements": decision.before.remaining_refinements,
                        "remaining_units": decision.before.remaining_units,
                        "observation_digest": decision.before.observation_digest.to_string(),
                        "action": completion_mode,
                        "value_bits": decision.value.to_bits(),
                        "cost_units": decision.cost_units,
                    }))?;
                    let original_decision_digest = Digest32::of_parts(&[
                        b"hepta.native-candidate.decision.v1\0",
                        &decision_bytes,
                    ]);
                    let decision_digest = match gate.as_ref() {
                        None => original_decision_digest,
                        Some(gate) => Digest32::of_parts(&[
                            b"hepta.native-candidate.current-ndu-decision.v1\0",
                            original_decision_digest.as_array(),
                            gate.local_binding_digest()?.as_array(),
                        ]),
                    };
                    let binding = NativeCandidateBindingV1 {
                        run_id: step.request_id.clone(),
                        principal_id: self.config.agent_id.to_string(),
                        session_id: config.session_id,
                        decision_version: decision.version,
                        decision_digest: decision_digest.to_string(),
                        task_digest: config.task_digest.to_string(),
                        profile_digest: config.validator_digest.to_string(),
                        source_request_id: source.request.request_id.clone(),
                        source_revision: source.revision,
                        output_digest: decision.before.observation_digest.to_string(),
                    };
                    let prepared = if let Some(record) = committed {
                        if record.binding != binding || record.output_bytes != previous.as_bytes() {
                            return Err(OwnerError::Conflict.into());
                        }
                        record.clone()
                    } else {
                        durable.prepare_native_candidate(binding, previous.as_bytes().to_vec())?
                    };
                    completion = Some(prepared.clone());
                    commit_attempted = true;
                    completion =
                        Some(durable.commit_native_candidate(
                            &step.request_id,
                            &prepared.preparation_digest,
                        )?);
                    control.observe_emission(GenerationCompletionEvidenceV1 {
                        session_id: config.session_id,
                        version: decision.version,
                        task_digest: config.task_digest,
                        validator_digest: config.validator_digest,
                        output_digest: decision.before.observation_digest,
                    })?;
                    Ok(())
                })();
                steps.push(step);
                if let Err(error) = sealed {
                    let reason = if commit_attempted
                        || matches!(
                            error.downcast_ref::<OwnerError>(),
                            Some(OwnerError::Io(_) | OwnerError::WriterUnavailable)
                        ) {
                        GenerationExecutionStopV1::Indeterminate
                    } else {
                        GenerationExecutionStopV1::Rejected
                    };
                    control.stop(decision.version, reason)?;
                    break Some(error.to_string().chars().take(1024).collect());
                }
                break None;
            }
            let execution = match async {
                let mut gate = match (binding.as_mut(), query) {
                    (Some(binding), Some(query)) => Some(
                        binding
                            .prepare(
                                query,
                                NativeGenerationUseV1::Admission {
                                    now_ms: super::super::unix_time_ms()?,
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
                    prompt.ok_or("refinement omitted its bound prompt")?,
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
                                || record.dispatch_rejection.is_some()
                                || matches!(
                                    error.downcast_ref::<OwnerError>(),
                                    Some(OwnerError::Conflict)
                                ) =>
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
            let feedback: Result<()> = (|| {
                if !execution.succeeded() {
                    return Err(
                        "native output lacks successful completion with verified owner authority"
                            .into(),
                    );
                }
                let next_state = profile.project_output(&execution.output)?;
                let source = durable
                    .native_record(&step.request_id)
                    .ok_or("successful refinement has no durable native source")?
                    .clone();
                if source.state != NativeReservationState::Released
                    || source.observation.as_ref() != Some(&execution)
                {
                    return Err("refinement differs from its durable native source".into());
                }
                control.observe_refinement(
                    decision.version,
                    next_state,
                    Digest32::of_bytes(execution.output.as_bytes()),
                )?;
                candidate = Some((control.snapshot(), source));
                Ok(())
            })();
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
        Ok(NativeGenerationRunOutputV2 {
            schema_version: 2,
            completion_mode,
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
            completion,
        })
    }
}
