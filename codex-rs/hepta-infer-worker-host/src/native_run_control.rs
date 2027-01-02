//! Local durable admission around the actual App Server driver.

use super::control_backend::NativeExecutionAuthority;
use super::control_backend::NativeRunControl;
use crate::control_port::NativeControlPort;
use crate::output_protection::NativeOutputProtector;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use sha2::Digest;
use sha2::Sha256;
use tokio_util::sync::CancellationToken;

use super::AppServerModelDriver;
use super::NativeOwnerAuthority;
use super::NativeRunOutput;
use super::NativeRunRequest;
use super::NativeRunStatus;
use super::Result;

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
            /*intelligence*/ None,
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
            Some(&intelligence),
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
            None,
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
            None,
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
            Some(&intelligence),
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
        intelligence: Option<&NativeIntelligenceRunBinding>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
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
        let request = NativeRequest {
            request_id: admission.request_id,
            principal_id: self.config.agent_id.to_string(),
            worker_generation: self.config.generation,
            model: self.config.model.clone(),
            payload_digest: bind_thread_history(
                native_source_payload_digest(
                    &prompt,
                    &context_query,
                    &self.config.agentd_socket,
                    self.config.timeout.as_millis(),
                    intelligence,
                )?,
                self.persistent_thread_history,
            )?,
        };
        let record = control
            .reserve_native(request, admission.maximum_in_flight)
            .await?;
        let record = control.bind_execution(record).await?;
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
            if let Some(output) = record
                .observation
                .as_ref()
                .filter(|output| output.terminal_observed)
            {
                return Ok(output.clone());
            }
            // Direct recovery retains the current exact-owner reconciliation.
            // Signed execution requires its independently verified recovery receipt.
            if !control.is_authorized()
                && let Some(reconciled) = self.reconcile_existing(&record, &prompt).await?
            {
                let settled = control
                    .settle_native(&record.request.request_id, reconciled)
                    .await?;
                return settled.observation.ok_or_else(|| {
                    "durable reconciliation omitted its normalized observation".into()
                });
            }
            if let Some(output) = record.observation {
                return Ok(output);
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
            let settled = control
                .settle_native(&record.request.request_id, output)
                .await?;
            return normalized_live_output(settled, None);
        }
        let request_id = record.request.request_id;
        let mut pending_capture = None;
        match self
            .run_once(
                control,
                NativeRunRequest {
                    request_id: &request_id,
                    prompt,
                    context_query,
                    intelligence,
                    cancellation,
                },
                &mut pending_capture,
            )
            .await
        {
            Ok(output) => {
                if !output.terminal_observed && cancellation.is_cancelled() {
                    control.cancel_native(&request_id).await?;
                }
                let transient_plaintext = control.transient_output(&output.output);
                let settled = control.settle_native(&request_id, output).await?;
                let output = normalized_live_output(settled, transient_plaintext)?;
                if let (Some(owner), Some(pending)) = (&self.observation_owner, pending_capture) {
                    owner.publish(&self.config, &request_id, pending, &output)?;
                }
                Ok(output)
            }
            Err(error) => {
                if control
                    .native_record(&request_id)
                    .await?
                    .is_some_and(|record| record.state == NativeReservationState::Reserved)
                {
                    // Only Reserved proves turn/start could not have happened.
                    let reason: String = error.to_string().chars().take(1024).collect();
                    control
                        .stop_native_before_dispatch(&request_id, reason)
                        .await?;
                }
                Err(error)
            }
        }
    }
}

// Keep both existing default request domains byte-for-byte compatible.
pub(super) fn bind_thread_history(source_digest: String, persistent: bool) -> Result<String> {
    if persistent {
        Ok(digest(&serde_json::to_vec(&(
            "hepta.native-persistent-thread-history.v1",
            source_digest,
            super::PERSISTENT_HISTORY_POLICY,
        ))?))
    } else {
        Ok(source_digest)
    }
}

/// Preserve durable cancellation/owner-loss normalization. Only a fresh
/// successful signed result can attach its transient plaintext for this caller.
pub(super) fn normalized_live_output(
    record: codex_hepta_infer_core::durable_control::native::NativeRunRecord,
    transient_plaintext: Option<(String, u64)>,
) -> Result<NativeRunOutput> {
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

pub(super) fn native_source_payload_digest(
    prompt: &str,
    context_query: &Option<String>,
    socket: &std::path::Path,
    timeout_ms: u128,
    intelligence: Option<&NativeIntelligenceRunBinding>,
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
    Ok(digest(&bytes))
}

pub(super) fn digest(bytes: &[u8]) -> String {
    format!("{:x}", Sha256::digest(bytes))
}

#[cfg(test)]
#[path = "native_run_control_tests.rs"]
mod tests;
