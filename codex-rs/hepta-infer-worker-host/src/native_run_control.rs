//! Local durable admission around the actual App Server driver.

use super::control_backend::NativeExecutionAuthority;
use super::control_backend::NativeRunControl;
use crate::control_port::NativeControlPort;
use crate::output_protection::NativeOutputProtector;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeOwnerBinding;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use sha2::Digest;
use sha2::Sha256;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeContextDelivery;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunRequest;
use super::NativeRunStatus;
use super::Result;
use super::context::NativeContextRequest;

/// Explicit local capacity policy; the first request pins the journal's limit.
/// This limits admitted runs, not provider tokens, billing or device memory.
pub struct NativeAdmission {
    pub request_id: String,
    pub maximum_in_flight: usize,
}

/// Admission identity and input payload for one signed model execution.
/// The verified plan and output protector remain separate authority inputs.
pub struct NativeAuthorizedRunInput {
    pub admission: NativeAdmission,
    pub prompt: String,
    pub context_query: Option<String>,
}

/// Exact Agentd intelligence handoff that must already be attached before a
/// physical App Server turn can start.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct NativeIntelligenceRunBinding {
    pub run_id: String,
    pub expected_revision: u64,
    pub context_digest: String,
    pub envelope_digest: String,
}

/// A retained canonical cutoff. The monotonic limit is process-local; the
/// original wall cutoff is also bound into this request's durable source digest.
pub struct NativeBoundedIntelligenceRunV1 {
    pub admission: NativeAdmission,
    pub prompt: String,
    pub context_query: Option<String>,
    pub intelligence: NativeIntelligenceRunBinding,
    pub deadline: std::time::Instant,
    pub deadline_ms: u64,
}

struct NativeRunBoundaries<'a> {
    context_delivery: NativeContextDelivery,
    intelligence: Option<&'a NativeIntelligenceRunBinding>,
    original_deadline: Option<super::NativeOriginalDeadline>,
}

struct NativeRunExecution<'a, 'b> {
    boundaries: NativeRunBoundaries<'a>,
    execution_deadline: super::deadline::ExecutionDeadline,
    progress: &'b mut NativeRunProgress,
}

#[derive(Default)]
pub(super) struct NativeRunProgress {
    pub(super) capture: Option<super::PendingNativeTurn>,
    pub(super) owner_binding: Option<NativeOwnerBinding>,
    pub(super) thread: Option<super::PendingThread>,
}

impl AppServerModelDriver {
    /// Reserves before any provider call, journals dispatch before `turn/start`,
    /// and commits real observations before returning them to the caller.
    /// Reopening a possibly dispatched run never invokes a model again.
    pub async fn run(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let mut backend = NativeRunControl::Direct(control);
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: None,
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    /// Keep retrieval and final owner revalidation while selecting only whether
    /// that verified snapshot is attached to the model turn. Withhold is part
    /// of durable admission; an original request cannot switch policy on replay.
    pub async fn run_with_context_delivery(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: String,
        context_query: String,
        delivery: NativeContextDelivery,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let mut backend = NativeRunControl::Direct(control);
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            Some(context_query),
            NativeRunBoundaries {
                context_delivery: delivery,
                intelligence: None,
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    /// Execute the physical turn only after the exact Agentd intelligence
    /// envelope has reached ContextAttached. The worker cannot mint this binding.
    pub async fn run_intelligence(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        intelligence: NativeIntelligenceRunBinding,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let mut backend = NativeRunControl::Direct(control);
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: Some(&intelligence),
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    /// Preserve one original canonical cutoff through native preparation,
    /// FinalUse claim, turn entry and terminal observation. Cleanup remains the
    /// existing bounded interrupt/settlement path, never another dispatch.
    pub async fn run_intelligence_until(
        &self,
        control: &mut DurableInferenceControl,
        input: NativeBoundedIntelligenceRunV1,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let NativeBoundedIntelligenceRunV1 {
            admission,
            prompt,
            context_query,
            intelligence,
            deadline,
            deadline_ms,
        } = input;
        let original_deadline = super::NativeOriginalDeadline {
            monotonic: tokio::time::Instant::from_std(deadline),
            wall_ms: deadline_ms,
        };
        super::remaining_before(original_deadline.wall_ms, original_deadline.monotonic)?;
        let mut backend = NativeRunControl::Direct(control);
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: Some(&intelligence),
                original_deadline: Some(original_deadline),
            },
            cancellation,
        )
        .await
    }

    /// Execute an independently signed model/quota/resource/data plan through
    /// the single-writer actor. Existing direct callers retain their own API.
    pub async fn run_authorized(
        &self,
        control: &mut dyn NativeControlPort,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        plan: &VerifiedExecutionPlan,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let mut backend = NativeRunControl::Authorized {
            control,
            authority: NativeExecutionAuthority {
                plan,
                output_protector: None,
            },
        };
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: None,
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    /// Execute an exact signed plan with the host's independently operated vault.
    pub async fn run_authorized_with_output_protector(
        &self,
        control: &mut dyn NativeControlPort,
        input: NativeAuthorizedRunInput,
        plan: &VerifiedExecutionPlan,
        output_protector: &dyn NativeOutputProtector,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let NativeAuthorizedRunInput {
            admission,
            prompt,
            context_query,
        } = input;
        let mut backend = NativeRunControl::Authorized {
            control,
            authority: NativeExecutionAuthority {
                plan,
                output_protector: Some(output_protector),
            },
        };
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: None,
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    /// Bind both the current Agentd intelligence handoff and the signed plan.
    pub async fn run_intelligence_authorized(
        &self,
        control: &mut dyn NativeControlPort,
        input: NativeAuthorizedRunInput,
        intelligence: NativeIntelligenceRunBinding,
        plan: &VerifiedExecutionPlan,
        output_protector: Option<&dyn NativeOutputProtector>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let NativeAuthorizedRunInput {
            admission,
            prompt,
            context_query,
        } = input;
        let mut backend = NativeRunControl::Authorized {
            control,
            authority: NativeExecutionAuthority {
                plan,
                output_protector,
            },
        };
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            context_query,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: Some(&intelligence),
                original_deadline: None,
            },
            cancellation,
        )
        .await
    }

    async fn run_bound(
        &self,
        control: &mut NativeRunControl<'_>,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        boundaries: NativeRunBoundaries<'_>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        // Keep this process-local budget separate from the durable request digest.
        let execution_deadline =
            super::deadline::ExecutionDeadline::new(super::unix_time_ms()?, self.config.timeout)?;
        let execution_deadline = match boundaries.original_deadline {
            Some(original) => {
                execution_deadline.with_cutoffs(original.wall_ms, original.monotonic)?
            }
            None => execution_deadline,
        };
        let request_id = admission.request_id.clone();
        let mut progress = NativeRunProgress::default();
        let result = self
            .run_bound_inner(
                control,
                admission,
                prompt,
                context_query,
                NativeRunExecution {
                    boundaries,
                    execution_deadline,
                    progress: &mut progress,
                },
                cancellation,
            )
            .await;
        if let Some(thread) = progress.thread.take() {
            thread.finish().await;
        }
        if let Ok(output) = &result {
            crate::native_observability::record_output(&request_id, output);
        }
        result
    }

    async fn run_bound_inner(
        &self,
        control: &mut NativeRunControl<'_>,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        execution: NativeRunExecution<'_, '_>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let NativeRunExecution {
            boundaries,
            execution_deadline,
            progress,
        } = execution;
        let NativeRunBoundaries {
            context_delivery,
            intelligence,
            original_deadline,
        } = boundaries;
        if let Some(original) = original_deadline {
            super::remaining_before(original.wall_ms, original.monotonic)?;
        }
        if prompt.is_empty() || prompt.len() > super::MAX_PROMPT_BYTES {
            return Err("prompt must contain 1..32768 bytes".into());
        }
        if context_query
            .as_ref()
            .is_some_and(|query| query.is_empty() || query.len() > 2048)
        {
            return Err("context query must contain 1..2048 bytes".into());
        }
        if control.is_authorized() && self.observation_owner.is_some() {
            return Err(
                "signed execution cannot publish through a plaintext turn-capture owner".into(),
            );
        }
        let source_payload = native_source_payload_digest(
            &prompt,
            &context_query,
            &self.config.agentd_socket,
            self.config.timeout.as_millis(),
            intelligence,
            self.observation_owner
                .as_ref()
                .and_then(|owner| owner.teacher_profile()),
        )?;
        let source_payload = match context_delivery {
            NativeContextDelivery::Attach => source_payload,
            NativeContextDelivery::Withhold => digest(&serde_json::to_vec(&(
                "hepta.native-context-intervention.v1",
                source_payload,
                "delivery_off",
            ))?),
        };
        let payload_digest = match original_deadline {
            None => source_payload,
            Some(original) => digest(&serde_json::to_vec(&(
                "hepta.native-intelligence-original-deadline.v1",
                source_payload,
                original.wall_ms,
            ))?),
        };
        let request = NativeRequest {
            request_id: admission.request_id,
            principal_id: self.config.agent_id.to_string(),
            worker_generation: self.config.generation,
            model: self.config.model.clone(),
            payload_digest,
        };
        let record = control
            .reserve_native(request, admission.maximum_in_flight)
            .await?;
        let record = control.bind_execution(record).await?;
        if record.state == NativeReservationState::AbortPendingOwner {
            let owner = AgentdClient::new(
                self.config.agentd_socket.clone(),
                self.config.agent_id.clone(),
                self.config.generation,
            )?;
            super::pre_effect::reconcile_abort(control, &record.request.request_id, &owner).await?;
            return Err("original request aborted before effect; no redispatch".into());
        }
        if record.state == NativeReservationState::Reserved
            && let Some(binding) = record.owner_binding.as_ref()
        {
            // A prior process persisted this exact prepared binding. It cannot
            // create a second physical request with a new thread/connection.
            let owner = AgentdClient::new(
                self.config.agentd_socket.clone(),
                self.config.agent_id.clone(),
                self.config.generation,
            )?;
            super::pre_effect::stop_before_dispatch(
                control,
                &record.request.request_id,
                &owner,
                binding.clone(),
                "recovered owner-bound request before dispatch",
            )
            .await?;
            return Err("recovered original owner binding aborted; no redispatch".into());
        }
        if let Some(reason) = &record.pre_dispatch_stop {
            return Err(format!("request stopped before dispatch: {reason}").into());
        }
        if let Some(rejection) = &record.dispatch_rejection {
            return Err(format!(
                "turn/start was explicitly rejected before start ({:?}): {}",
                rejection.status, rejection.reason
            )
            .into());
        }
        if record.state != NativeReservationState::Reserved {
            let record = self
                .finish_terminal_publication(control, &record.request.request_id)
                .await?;
            if record
                .observation
                .as_ref()
                .is_some_and(|output| output.terminal_observed)
            {
                let request_id = record.request.request_id.clone();
                let output = normalized_live_output(record, /*transient_plaintext*/ None)?;
                self.capture_material_after_settle(control, &request_id)?;
                return Ok(output);
            }
            // Direct recovery retains the current exact-owner reconciliation.
            // Signed execution requires its independently verified recovery receipt.
            if !control.is_authorized()
                && let Some(reconciled) = self.reconcile_existing(&record, &prompt).await?
            {
                control
                    .settle_native(&record.request.request_id, reconciled)
                    .await?;
                let settled = self
                    .finish_terminal_publication(control, &record.request.request_id)
                    .await?;
                let output = normalized_live_output(settled, /*transient_plaintext*/ None)?;
                self.capture_material_after_settle(control, &record.request.request_id)?;
                return Ok(output);
            }
            if record.observation.is_some() {
                return normalized_live_output(record, /*transient_plaintext*/ None);
            }
            let dispatch = record
                .dispatch
                .as_ref()
                .ok_or("missing durable dispatch binding")?;
            let output = NativeRunOutput {
                thread_id: dispatch.thread_id.clone(),
                turn_id: record.turn_id.clone().unwrap_or_default(),
                model: record.request.model.clone(),
                model_provider: dispatch.model_provider.clone(),
                status: NativeRunStatus::Indeterminate,
                boundary_status: codex_hepta_infer_core::durable_control::native::NativeBoundaryStatus::Indeterminate,
                output: String::new(),
                observed_output_tokens: None,
                terminal_observed: false,
                owner_authority: NativeOwnerAuthority::Unverified,
                stop_reason: Some(
                    "reopened after possible dispatch; thread/read found no exact terminal evidence; reservation held, no replay"
                        .to_string(),
                ),
                codex_terminal_correlation_digest: None,
            };
            control
                .settle_native(&record.request.request_id, output)
                .await?;
            let settled = self
                .finish_terminal_publication(control, &record.request.request_id)
                .await?;
            return normalized_live_output(settled, /*transient_plaintext*/ None);
        }
        let request_id = record.request.request_id;
        match self
            .run_once(
                control,
                NativeRunRequest {
                    request_id: &request_id,
                    prompt,
                    context: NativeContextRequest {
                        query: context_query,
                        delivery: context_delivery,
                    },
                    intelligence,
                    execution_deadline,
                },
                cancellation,
                progress,
            )
            .await
        {
            Ok(output) => {
                if !output.terminal_observed && cancellation.is_cancelled() {
                    control.cancel_native(&request_id).await?;
                }
                let transient_plaintext = control.transient_output(&output.output);
                let settled = control.settle_native(&request_id, output).await?;
                if settled
                    .observation
                    .as_ref()
                    .is_some_and(|value| value.terminal_observed)
                    && let Some(thread) = progress.thread.as_mut()
                {
                    thread.terminal_durable();
                }
                let settled = self
                    .finish_terminal_publication(control, &request_id)
                    .await?;
                if progress.capture.is_some() {
                    super::terminal_publication::ensure_capture_qualified(&settled)?;
                }
                let output = normalized_live_output(settled, transient_plaintext)?;
                if let (Some(owner), Some(pending)) =
                    (&self.observation_owner, progress.capture.take())
                {
                    owner.publish(&self.config, &request_id, pending, &output)?;
                }
                self.capture_material_after_settle(control, &request_id)?;
                Ok(output)
            }
            Err(error) => {
                if control
                    .native_record(&request_id)
                    .await?
                    .is_some_and(|record| record.state == NativeReservationState::Reserved)
                {
                    let reason: String = error.to_string().chars().take(1024).collect();
                    if intelligence.is_some() {
                        if let Some(binding) = progress.owner_binding.clone() {
                            let owner = AgentdClient::new(
                                self.config.agentd_socket.clone(),
                                self.config.agent_id.clone(),
                                self.config.generation,
                            )?;
                            super::pre_effect::stop_before_dispatch(
                                control,
                                &request_id,
                                &owner,
                                binding,
                                &reason,
                            )
                            .await?;
                        }
                        // Without an authenticated handoff, no negative owner
                        // acknowledgement can be fabricated. Keep the reservation.
                    } else {
                        // Preserve the existing generic Reserved-only stop.
                        control
                            .stop_native_before_dispatch(&request_id, reason)
                            .await?;
                    }
                }
                if let Err(material_error) =
                    self.capture_material_after_settle(control, &request_id)
                {
                    return Err(format!(
                        "{error}; material finalization unavailable: {material_error}"
                    )
                    .into());
                }
                Err(error)
            }
        }
    }
}

/// Preserve durable cancellation/owner-loss normalization. Only a fresh
/// successful signed result can attach its transient plaintext for this caller.
pub(super) fn normalized_live_output(
    record: codex_hepta_infer_core::durable_control::native::NativeRunRecord,
    transient_plaintext: Option<(String, u64)>,
) -> Result<NativeRunOutput> {
    super::terminal_publication::ensure_returnable(&record)?;
    let mut output = record
        .observation
        .ok_or("durable execution settlement omitted its normalized observation")?;
    if let Some((plaintext, delete_after_unix_ms)) = transient_plaintext {
        // The owner may have committed before expiry while its reply was
        // delayed. Recheck disclosure authority after that await.
        output.output = if output.succeeded() && super::unix_time_ms()? < delete_after_unix_ms {
            plaintext
        } else {
            String::new()
        };
    }
    Ok(output)
}

fn native_source_payload_digest(
    prompt: &str,
    context_query: &Option<String>,
    socket: &std::path::Path,
    timeout_ms: u128,
    intelligence: Option<&NativeIntelligenceRunBinding>,
    teacher_profile: Option<&super::NativeTeacherProfileV1>,
) -> Result<String> {
    let bytes = match intelligence {
        None => serde_json::to_vec(&(
            "hepta.native-request.v1",
            prompt,
            context_query,
            socket,
            timeout_ms,
        ))?,
        Some(binding) => serde_json::to_vec(&(
            "hepta.native-intelligence-request.v2",
            prompt,
            context_query,
            socket,
            timeout_ms,
            &binding.run_id,
            binding.expected_revision,
            &binding.context_digest,
            &binding.envelope_digest,
        ))?,
    };
    let original = digest(&bytes);
    match teacher_profile {
        None => Ok(original),
        Some(profile) => Ok(digest(&serde_json::to_vec(&(
            "hepta.native-teacher-request.v1",
            original,
            profile.digest().to_string(),
        ))?)),
    }
}

pub(super) fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[cfg(test)]
#[path = "native_run_control_tests.rs"]
mod tests;
