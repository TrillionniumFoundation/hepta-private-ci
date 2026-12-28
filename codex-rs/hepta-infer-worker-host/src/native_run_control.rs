//! Local durable admission around the actual App Server driver.

use super::control_backend::NativeExecutionAuthority;
use super::control_backend::NativeRunControl;
use crate::control_port::NativeControlPort;
use crate::output_protection::NativeOutputProtector;
use codex_hepta_infer_core::control_contracts::VerifiedExecutionPlan;
use codex_hepta_infer_core::durable_control::DurableInferenceControl;
use codex_hepta_infer_core::durable_control::native::NativeRequest;
use codex_hepta_infer_core::durable_control::native::NativeReservationState;
use codex_hepta_infer_core::durable_control::native::NativeRunRecord;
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
use super::generation::binding::NativeGenerationStepGateV1;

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

struct NativeRunBoundaries<'a, 'provider> {
    context_delivery: NativeContextDelivery,
    intelligence: Option<&'a NativeIntelligenceRunBinding>,
    original_deadline: Option<super::NativeOriginalDeadline>,
    step_gate: Option<&'a mut NativeGenerationStepGateV1<'provider>>,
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
                step_gate: None,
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
                step_gate: None,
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
                step_gate: None,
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
                step_gate: None,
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
                step_gate: None,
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
                step_gate: None,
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
                step_gate: None,
            },
            cancellation,
        )
        .await
    }

    pub(super) async fn run_generation_native(
        &self,
        control: &mut DurableInferenceControl,
        admission: NativeAdmission,
        prompt: String,
        step_gate: Option<&mut NativeGenerationStepGateV1<'_>>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let mut backend = NativeRunControl::Direct(control);
        self.run_bound(
            &mut backend,
            admission,
            prompt,
            None,
            NativeRunBoundaries {
                context_delivery: NativeContextDelivery::Attach,
                intelligence: None,
                original_deadline: None,
                step_gate,
            },
            cancellation,
        )
        .await
    }

    /// Pure request construction shared with process preflight. The journal
    /// still owns reservation, capacity, writer health and dispatch admission.
    pub(super) fn bound_native_request(
        &self,
        admission: &NativeAdmission,
        prompt: &str,
        context_query: &Option<String>,
        intelligence: Option<&NativeIntelligenceRunBinding>,
    ) -> Result<NativeRequest> {
        if prompt.is_empty() || prompt.len() > super::MAX_PROMPT_BYTES {
            return Err("prompt must contain 1..32768 bytes".into());
        }
        if context_query
            .as_ref()
            .is_some_and(|query| query.is_empty() || query.len() > 2048)
        {
            return Err("context query must contain 1..2048 bytes".into());
        }
        Ok(NativeRequest {
            request_id: admission.request_id.clone(),
            principal_id: self.config.agent_id.to_string(),
            worker_generation: self.config.generation,
            model: self.config.model.clone(),
            payload_digest: bind_thread_history(
                native_source_payload_digest(
                    prompt,
                    context_query,
                    &self.config.agentd_socket,
                    self.config.timeout.as_millis(),
                    intelligence,
                    self.observation_owner
                        .as_ref()
                        .and_then(|owner| owner.teacher_profile()),
                )?,
                self.persistent_thread_history,
            )?,
        })
    }

    async fn run_bound(
        &self,
        control: &mut NativeRunControl<'_>,
        admission: NativeAdmission,
        prompt: String,
        context_query: Option<String>,
        boundaries: NativeRunBoundaries<'_, '_>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let request_id = admission.request_id.clone();
        let result = self
            .run_bound_inner(
                control,
                admission,
                prompt,
                context_query,
                boundaries,
                cancellation,
            )
            .await;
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
        boundaries: NativeRunBoundaries<'_, '_>,
        cancellation: &CancellationToken,
    ) -> Result<NativeRunOutput> {
        let NativeRunBoundaries {
            context_delivery,
            intelligence,
            original_deadline,
            mut step_gate,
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
        if step_gate.is_some() && (intelligence.is_some() || context_query.is_some()) {
            return Err(
                "native per-step and Agentd context bindings require a separate joint contract"
                    .into(),
            );
        }
        if step_gate.is_some() && control.is_authorized() {
            return Err(
                "native per-step evidence requires the original direct journal owner".into(),
            );
        }
        if control.is_authorized() && self.observation_owner.is_some() {
            return Err(
                "signed execution cannot publish through a plaintext turn-capture owner".into(),
            );
        }
        let mut request =
            self.bound_native_request(&admission, &prompt, &context_query, intelligence)?;
        let source_payload = request.payload_digest.clone();
        let source_payload = match context_delivery {
            NativeContextDelivery::Attach => source_payload,
            NativeContextDelivery::Withhold => digest(&serde_json::to_vec(&(
                "hepta.native-context-intervention.v1",
                source_payload,
                "delivery_off",
            ))?),
        };
        let original_payload_digest = match original_deadline {
            None => source_payload,
            Some(original) => digest(&serde_json::to_vec(&(
                "hepta.native-intelligence-original-deadline.v1",
                source_payload,
                original.wall_ms,
            ))?),
        };
        let payload_digest = match step_gate.as_ref() {
            Some(gate) => gate.source_payload_digest(&original_payload_digest)?,
            None => original_payload_digest.clone(),
        };
        request.payload_digest = payload_digest;
        if let Some(gate) = step_gate.as_deref_mut() {
            gate.bind_native(
                &request,
                &prompt,
                admission.maximum_in_flight,
                &original_payload_digest,
            )?;
        }
        let record = control
            .reserve_native(request, admission.maximum_in_flight)
            .await?;
        let record = control.bind_execution(record).await?;
        reject_native_dispatch_refusal(&record)?;
        if record.state != NativeReservationState::Reserved {
            if let Some(output) = record
                .observation
                .as_ref()
                .filter(|output| output.terminal_observed)
            {
                self.capture_material_after_settle(control, &record.request.request_id)?;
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
                self.capture_material_after_settle(control, &record.request.request_id)?;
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
            return normalized_live_output(settled, /*transient_plaintext*/ None);
        }
        let request_id = record.request.request_id;
        let mut pending_capture = None;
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
                    original_deadline,
                    step_gate,
                },
                cancellation,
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
                self.capture_material_after_settle(control, &request_id)?;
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

// This read-only eligibility check neither reserves a slot nor replaces
// reserve_native's writer, capacity, namespace or journal-budget checks.
pub(super) fn native_preflight_eligible(
    request: &NativeRequest,
    record: Option<&NativeRunRecord>,
) -> Result<bool> {
    let Some(record) = record else {
        return Ok(true);
    };
    if record.request != *request {
        return Err("native request differs from durable reservation".into());
    }
    reject_native_dispatch_refusal(record)?;
    Ok(record.state == NativeReservationState::Reserved)
}

fn reject_native_dispatch_refusal(record: &NativeRunRecord) -> Result<()> {
    if let Some(reason) = &record.pre_dispatch_stop {
        return Err(format!("request stopped before dispatch: {reason}").into());
    }
    // Signed execution retains its independent recovery-receipt requirement.
    // Only an unbound uncertain refusal may use retained read-only history;
    // neither case may start another turn.
    if let Some(rejection) = &record.dispatch_rejection
        && (rejection.retry_safe_before_admission || record.execution_binding.is_some())
    {
        return Err(format!(
            "turn/start was explicitly rejected before start ({:?}): {}",
            rejection.status, rejection.reason
        )
        .into());
    }
    Ok(())
}

// Keep both existing default request domains byte-for-byte compatible.
fn bind_thread_history(source_digest: String, persistent: bool) -> Result<String> {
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

#[cfg(test)]
mod process_preflight_controls {
    use super::*;
    use crate::native_app_server::NativeWorkerConfig;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejection;
    use codex_hepta_infer_core::durable_control::native::NativeDispatchRejectionStatus;
    use pretty_assertions::assert_eq;
    use pretty_assertions::assert_ne;
    use std::time::Duration;

    fn driver(persistent: bool) -> AppServerModelDriver {
        let value = AppServerModelDriver::new(NativeWorkerConfig {
            agentd_socket: std::env::temp_dir().join("hepta-pure-preflight.sock"),
            agent_id: AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap(),
            generation: 1,
            model: "model".to_string(),
            timeout: Duration::from_secs(5),
        })
        .unwrap();
        if persistent {
            value.with_persistent_thread_history()
        } else {
            value
        }
    }

    fn admission() -> NativeAdmission {
        NativeAdmission {
            request_id: "request-1".to_string(),
            maximum_in_flight: 1,
        }
    }

    #[test]
    fn shared_request_keeps_default_and_persistent_history_bindings() {
        let binding = NativeIntelligenceRunBinding {
            run_id: "run-1".to_string(),
            expected_revision: 3,
            context_digest: "a".repeat(64),
            envelope_digest: "b".repeat(64),
        };
        for intelligence in [None, Some(&binding)] {
            let normal = driver(false);
            let retained = driver(true);
            let original = native_source_payload_digest(
                "prompt",
                &None,
                &normal.config.agentd_socket,
                normal.config.timeout.as_millis(),
                intelligence,
                /*teacher_profile*/ None,
            )
            .unwrap();
            let plain = normal
                .bound_native_request(&admission(), "prompt", &None, intelligence)
                .unwrap();
            let persistent = retained
                .bound_native_request(&admission(), "prompt", &None, intelligence)
                .unwrap();
            assert_eq!(plain.payload_digest, original);
            assert_eq!(
                persistent.payload_digest,
                bind_thread_history(original, true).unwrap()
            );
            assert_ne!(plain.payload_digest, persistent.payload_digest);
            assert_eq!(plain.request_id, persistent.request_id);
            assert_eq!(plain.principal_id, persistent.principal_id);
            assert_eq!(plain.worker_generation, persistent.worker_generation);
            assert_eq!(plain.model, persistent.model);
        }
    }

    #[test]
    fn shared_request_rejects_local_bounds_without_journal_or_endpoint() {
        let value = driver(false);
        for prompt in [
            String::new(),
            "x".repeat(super::super::MAX_PROMPT_BYTES + 1),
        ] {
            assert_eq!(
                value
                    .bound_native_request(&admission(), &prompt, &None, None)
                    .unwrap_err()
                    .to_string(),
                "prompt must contain 1..32768 bytes"
            );
        }
        for query in [String::new(), "x".repeat(2049)] {
            assert_eq!(
                value
                    .bound_native_request(&admission(), "prompt", &Some(query), None)
                    .unwrap_err()
                    .to_string(),
                "context query must contain 1..2048 bytes"
            );
        }
    }

    #[test]
    fn preflight_eligibility_preserves_refusal_and_recovery_only_states() {
        let request = driver(false)
            .bound_native_request(&admission(), "prompt", &None, None)
            .unwrap();
        let mut record = NativeRunRecord {
            request: request.clone(),
            prepared_input_v2: None,
            revision: 1,
            state: NativeReservationState::Reserved,
            dispatch: None,
            turn_id: None,
            cancel_requested: false,
            pre_dispatch_stop: None,
            dispatch_rejection: None,
            observation: None,
            execution_binding: None,
            protected_output: None,
            reconciliation: None,
            retirement: None,
        };
        assert!(native_preflight_eligible(&request, None).unwrap());
        assert!(native_preflight_eligible(&request, Some(&record)).unwrap());
        let unchanged = record.clone();
        record.request.model = "another-model".to_string();
        assert_eq!(
            native_preflight_eligible(&request, Some(&record))
                .unwrap_err()
                .to_string(),
            "native request differs from durable reservation"
        );
        record = unchanged.clone();
        record.pre_dispatch_stop = Some("cancelled locally".to_string());
        assert_eq!(
            native_preflight_eligible(&request, Some(&record))
                .unwrap_err()
                .to_string(),
            "request stopped before dispatch: cancelled locally"
        );
        record = unchanged.clone();
        record.dispatch_rejection = Some(NativeDispatchRejection {
            status: NativeDispatchRejectionStatus::Rejected,
            reason: "before start".to_string(),
            response_digest: "c".repeat(64),
            retry_safe_before_admission: true,
        });
        assert!(
            native_preflight_eligible(&request, Some(&record))
                .unwrap_err()
                .to_string()
                .starts_with("turn/start was explicitly rejected before start")
        );
        record = unchanged;
        for state in [
            NativeReservationState::Dispatching,
            NativeReservationState::Running,
            NativeReservationState::Cancelling,
            NativeReservationState::Indeterminate,
            NativeReservationState::Released,
        ] {
            record.state = state;
            let retained = record.clone();
            assert!(!native_preflight_eligible(&request, Some(&record)).unwrap());
            assert_eq!(record, retained);
        }
    }
}
