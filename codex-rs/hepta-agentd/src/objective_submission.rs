//! Original publication path shared by statically selected execution profiles.
//!
//! Static selection lets a finite Organ reuse admission without linking the
//! model/App Server execution branch. It does not select an effect owner or
//! change replay, generation, signature, publication or Notes operation checks.

use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::ObjectiveRunError;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Revision;

use crate::authbus_trust::hex_bytes;

use super::*;

struct OriginalObjectiveDiagnostic {
    started: std::time::Instant,
    phase: &'static str,
}

impl OriginalObjectiveDiagnostic {
    fn start() -> Self {
        let mut value = Self {
            started: std::time::Instant::now(),
            phase: "begin",
        };
        value.mark("begin");
        value
    }

    fn mark(&mut self, phase: &'static str) {
        self.phase = phase;
        eprintln!(
            "HEPTA_A_OBJECTIVE phase={} elapsed_us={}",
            phase,
            self.started.elapsed().as_micros()
        );
    }

    fn returned<T, E>(&mut self, phase: &'static str, result: &Result<T, E>) {
        self.mark(phase);
        match result {
            Ok(_) => eprintln!("HEPTA_A_OBJECTIVE result={} ok=true", phase),
            Err(error) => eprintln!(
                "HEPTA_A_OBJECTIVE result={} ok=false variant={:?}",
                phase,
                std::mem::discriminant(error)
            ),
        }
    }
}

impl Drop for OriginalObjectiveDiagnostic {
    fn drop(&mut self) {
        eprintln!(
            "HEPTA_A_OBJECTIVE phase=scope_drop last={} elapsed_us={}",
            self.phase,
            self.started.elapsed().as_micros()
        );
    }
}

/// Original owner-retained facts passed to statically selected execution.
/// Only the Full canonical branch constructs the public borrowed view.
struct ObjectiveExecutionInput<'a> {
    objective: AgentdPublishedObjectiveInputV1<'a>,
    record: &'a RunStartRecordV1,
    publication: &'a codex_hepta_learning_ledger::RunStartAppendReceipt,
    authenticated_subject: &'a StableId,
    requested_run_id: &'a StableId,
    generation: u64,
}

/// An internal composition decision, never supplied in an IPC request.
trait ObjectiveExecutionProfile {
    fn require_ready(agentd: &AgentdState) -> Result<(), AgentdError>;

    fn execute<'a>(
        agentd: &'a AgentdState,
        input: &'a ObjectiveExecutionInput<'a>,
    ) -> impl std::future::Future<Output = Result<&'static str, AgentdError>> + Send + 'a;
}

struct FullObjectiveExecution;
struct FiniteDesktopExecution;
#[cfg(target_os = "linux")]
struct FiniteNotesExecution;

impl ObjectiveExecutionProfile for FullObjectiveExecution {
    fn require_ready(agentd: &AgentdState) -> Result<(), AgentdError> {
        authbus_ingress::require_ready(agentd)
    }

    async fn execute<'a>(
        agentd: &'a AgentdState,
        input: &'a ObjectiveExecutionInput<'a>,
    ) -> Result<&'static str, AgentdError> {
        let record = input.record;
        // A replayed durable publication cannot prove that an earlier Core
        // turn was never queued or sent. Refuse it before canonical policy work.
        if agentd.objective_memory_turn_route.get().is_some()
            && record.disposition == RunStartObjectiveDispositionV1::Compiled
            && input.publication.disposition != RunStartAppendDisposition::Appended
        {
            return Ok("canonical_memory_replay_refused");
        }
        let disposition = match record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                if let Some(receipt) = agentd.execute_circuit_task_record(record).await? {
                    return match receipt.trace().run().outcome() {
                        Some(codex_hepta_automation::CircuitExitV2::Succeeded) => {
                            Ok("circuit_succeeded")
                        }
                        Some(codex_hepta_automation::CircuitExitV2::Failed) => Ok("circuit_failed"),
                        Some(codex_hepta_automation::CircuitExitV2::Abstained) => {
                            Ok("circuit_abstained")
                        }
                        None => Err(invalid("Circuit task has no terminal outcome")),
                    };
                }
                // Retain the original authenticated subject/request binding before
                // forwarding the richer view of those same published owner facts.
                AgentdPublishedRunStartV1::from_authenticated_publication(
                    agentd.identity(),
                    input.authenticated_subject,
                    input.requested_run_id,
                    input.generation,
                    record,
                    input.publication,
                )?;
                match agentd
                    .start_canonical_intelligence(&input.objective)
                    .await?
                {
                    Some(admission) => {
                        // This terminal event is observational, not a durable
                        // audit or transport acknowledgement. The in-process
                        // result retains the full authenticated policy receipt.
                        if let Some(policy) = admission.policy_receipt() {
                            tracing::info!(
                                policy_receipt_digest = %policy.service_receipt_digest,
                                admission_binding_digest = ?admission.binding_digest(),
                                "canonical intuition admission bound"
                            );
                        }
                        if let Some(turn) = admission.memory_turn_admission() {
                            tracing::info!(
                                thread_id = %turn.thread_id,
                                turn_id = %turn.turn_id,
                                publication_digest = %turn.publication_digest,
                                "canonical Objective input admitted by original Core queue; delivery remains separately observed"
                            );
                        }
                        admission.disposition()
                    }
                    None => {
                        agentd.start_current_run_start_record(record)?;
                        agentd.execute_notes_objective(record).await?;
                        "compiled"
                    }
                }
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => "explicit_abstain",
        };
        Ok(disposition)
    }
}

impl ObjectiveExecutionProfile for FiniteDesktopExecution {
    fn require_ready(agentd: &AgentdState) -> Result<(), AgentdError> {
        // Desktop retains its actual Core/App Server lifetime; Notes Organ
        // readiness alone never admits this two-application profile.
        authbus_ingress::require_ready(agentd)
    }

    async fn execute<'a>(
        agentd: &'a AgentdState,
        input: &'a ObjectiveExecutionInput<'a>,
    ) -> Result<&'static str, AgentdError> {
        let record = input.record;
        match record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                agentd.start_current_run_start_record(record)?;
                agentd.execute_desktop_objective(record).await?;
                Ok("compiled")
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => Ok("explicit_abstain"),
        }
    }
}

#[cfg(target_os = "linux")]
impl ObjectiveExecutionProfile for FiniteNotesExecution {
    fn require_ready(agentd: &AgentdState) -> Result<(), AgentdError> {
        authbus_ingress::require_objective_ready(agentd)
    }

    async fn execute<'a>(
        agentd: &'a AgentdState,
        input: &'a ObjectiveExecutionInput<'a>,
    ) -> Result<&'static str, AgentdError> {
        let record = input.record;
        match record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                agentd.start_current_run_start_record(record)?;
                agentd.execute_notes_objective(record).await?;
                Ok("compiled")
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => Ok("explicit_abstain"),
        }
    }
}

impl ObjectiveRuntimeHost {
    pub(crate) async fn submit(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectiveStartResult, AgentdError> {
        if agentd.desktop_objective.get().is_some() {
            self.require_desktop_owner(agentd)?;
            return self
                .submit_for::<FiniteDesktopExecution>(agentd, request, current_generation)
                .await;
        }
        self.submit_for::<FullObjectiveExecution>(agentd, request, current_generation)
            .await
    }

    #[cfg(target_os = "linux")]
    pub(crate) async fn submit_notes(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectiveStartResult, AgentdError> {
        self.require_notes_owner(agentd)?;
        self.submit_for::<FiniteNotesExecution>(agentd, request, current_generation)
            .await
    }

    pub(super) fn require_desktop_owner(&self, agentd: &AgentdState) -> Result<(), AgentdError> {
        let desktop = agentd
            .desktop_objective
            .get()
            .ok_or_else(|| invalid("finite Desktop execution requires its registered profile"))?;
        let host = agentd.production_operations.get().ok_or_else(|| {
            invalid("finite Desktop execution requires its original dedicated owner")
        })?;
        desktop.validate_host(host)?;
        if desktop.profile_digest != self.profile_digest
            || agentd.notes_objective.get().is_some()
            || agentd.intuition_policy.get().is_some()
            || agentd.intelligence_product.get().is_some()
            || agentd.intelligence_invocation.get().is_some()
            || agentd.circuit_task_enabled()
        {
            return Err(invalid(
                "finite Desktop execution requires its original dedicated owner",
            ));
        }
        Ok(())
    }

    #[cfg(target_os = "linux")]
    pub(super) fn require_notes_owner(&self, agentd: &AgentdState) -> Result<(), AgentdError> {
        let notes = agentd
            .notes_objective
            .get()
            .ok_or_else(|| invalid("finite Notes execution requires its registered profile"))?;
        let host = agentd.production_operations.get().ok_or_else(|| {
            invalid("finite Notes execution requires its original dedicated owner")
        })?;
        notes.validate_host(host)?;
        if notes.profile_digest != self.profile_digest
            || agentd.desktop_objective.get().is_some()
            || agentd.intuition_policy.get().is_some()
            || agentd.intelligence_product.get().is_some()
            || agentd.intelligence_invocation.get().is_some()
            || agentd.circuit_task_enabled()
        {
            return Err(invalid(
                "finite Notes execution requires its original dedicated owner",
            ));
        }
        Ok(())
    }

    async fn submit_for<P: ObjectiveExecutionProfile>(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectiveStartResult, AgentdError> {
        let mut diagnostic = OriginalObjectiveDiagnostic::start();
        P::require_ready(agentd)?;
        diagnostic.mark("first_profile_ready");
        let now_ms = authbus_ingress::now_ms()?;
        let payload = objective_payload(agentd.identity(), &request.body, current_generation)?;
        if request.expires_at_ms <= now_ms || request.expires_at_ms.saturating_sub(now_ms) > 300_000
        {
            return Err(invalid("objective expiry must be within five minutes"));
        }

        let authbus = authbus_ingress::attached(agentd)?;
        let trust = authbus.trust(agentd)?;
        let issuer = trust.issuer()?;
        let signature = hex_bytes::<64>(&request.signature_hex)?;
        let message = SignedMessage {
            claims: objective_claims(agentd.identity(), &request, &payload)?,
            signature: signature.into(),
        };
        let authenticated = message
            .authenticate(
                &issuer,
                objective_scope(agentd.identity()),
                Digest32::of_bytes(&payload),
                now_ms,
            )
            .map_err(|error| invalid(&format!("objective signature: {error}")))?;

        diagnostic.mark("authbus_authenticated");
        let source = decode_source_envelope_json_v1(request.body.source_envelope_json.as_bytes())
            .map_err(|error| invalid(&format!("objective source: {error}")))?;
        diagnostic.mark("notes_source_await_before");
        agentd
            .validate_notes_source(
                self.profile_digest,
                &request.body.run_id,
                source.structured_intent.provenance.source_digest,
            )
            .await?;
        diagnostic.mark("notes_source_await_return");
        diagnostic.mark("desktop_source_await_before");
        agentd
            .validate_desktop_source(
                self.profile_digest,
                &request.body.run_id,
                source.structured_intent.provenance.source_digest,
                &request.body.source_envelope_json,
            )
            .await?;
        diagnostic.mark("desktop_source_await_return");
        let now_unix_micros = now_ms
            .checked_mul(/*rhs*/ 1_000)
            .ok_or_else(|| invalid("objective host clock overflow"))?;
        let context = ObjectiveAdmissionContextV1 {
            revision: Revision::new(request.body.objective_revision)
                .map_err(|error| invalid(&format!("objective revision: {error}")))?,
            now_unix_micros,
            selected_profile_digest: self.profile_digest,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: issuer.issuer_id,
                source_digest: source.structured_intent.provenance.source_digest,
            },
        };

        let runtime_body_digest = parse_digest(&request.body.runtime_body_digest, "runtime body")?;
        let preference_state_digest =
            parse_digest(&request.body.preference_state_digest, "preference state")?;
        let model_tuple_digest = parse_digest(&request.body.model_tuple_digest, "model tuple")?;
        let prompt_registry_digest =
            parse_digest(&request.body.prompt_registry_digest, "prompt registry")?;
        let artifact_set_digest = parse_digest(&request.body.artifact_set_digest, "artifact set")?;
        let run_id = StableId::new(&request.body.run_id)
            .map_err(|error| invalid(&format!("objective run id: {error}")))?;
        let signed_body_digest = authenticated.claims().payload_digest;
        let frozen_credit_preview_v1 = match request.body.frozen_credit_v1.as_ref() {
            None => None,
            #[cfg(feature = "frozen-credit-preview")]
            Some(batch) => Some(
                crate::objective_frozen_credit::propose(
                    batch,
                    objective_scope(agentd.identity()),
                    Digest32::of_bytes(request.body.source_envelope_json.as_bytes()),
                    model_tuple_digest,
                    signed_body_digest,
                    current_generation,
                )
                .map_err(|error| invalid(&format!("frozen credit preview: {error}")))?,
            ),
            #[cfg(not(feature = "frozen-credit-preview"))]
            Some(_) => return Err(invalid("frozen credit preview is disabled")),
        };
        let authentication = RunStartAuthenticationV1 {
            issuer_id: authenticated.claims().issuer_id.clone(),
            key_epoch: authenticated.claims().key_epoch.get(),
            message_id: authenticated.claims().message_id.clone(),
            sequence: authenticated.claims().sequence,
            expires_at_ms: authenticated.claims().expires_at_ms,
            scope_digest: authenticated.claims().scope_digest,
            signed_body_digest: authenticated.claims().payload_digest,
            signature,
        };

        // Durable publication and replay-frontier mutation remain serialized,
        // but the guard is deliberately dropped before seven-owner execution.
        diagnostic.mark("journal_lock_before");
        let (published, record) = {
            let mut state = self.state.lock().map_err(|_| {
                AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
            })?;
            diagnostic.mark("journal_lock_acquired");
            require_replay_admission(&state, &authentication, &run_id)?;

            let expected_run_start_head = state.journal.head_digest();
            diagnostic.mark("publish_before");
            let published = match compile_and_publish_objective_run_v1(
                &source,
                &self.profile,
                &context,
                ObjectiveRunBindingsV1 {
                    authentication,
                    run_id: run_id.clone(),
                    runtime_body_digest,
                    preference_state_digest,
                    model_tuple_digest,
                    prompt_registry_digest,
                    artifact_set_digest,
                    authority_epoch: request.body.authority_epoch,
                    generation: current_generation,
                    fence_digest: objective_fence(agentd.identity(), current_generation),
                    expected_run_start_head,
                },
                &mut state.journal,
            ) {
                Ok(published) => published,
                Err(ObjectiveRunError::Conflict {
                    conflict,
                    publication: _,
                }) => {
                    let record = state
                        .journal
                        .get_conflict(&run_id)
                        .map_err(store_error)?
                        .cloned()
                        .ok_or_else(|| {
                            invalid("durable objective conflict publication disappeared")
                        })?;
                    let key = (
                        record.authentication.issuer_id.to_string(),
                        record.authentication.key_epoch,
                    );
                    state
                        .highest_sequences
                        .entry(key)
                        .and_modify(|value| *value = (*value).max(record.authentication.sequence))
                        .or_insert(record.authentication.sequence);
                    return Ok(ObjectiveStartResult::Conflict {
                        run_id: request.body.run_id,
                        conflict_digest: conflict.conflict_digest.to_string(),
                    });
                }
                Err(error) => {
                    return Err(invalid(&format!("objective publication: {error}")));
                }
            };

            diagnostic.mark("publish_return");
            let record = state
                .journal
                .get(&run_id)
                .map_err(store_error)?
                .cloned()
                .ok_or_else(|| invalid("durable objective publication disappeared"))?;
            let key = (
                record.authentication.issuer_id.to_string(),
                record.authentication.key_epoch,
            );
            state
                .highest_sequences
                .entry(key)
                .and_modify(|value| *value = (*value).max(record.authentication.sequence))
                .or_insert(record.authentication.sequence);
            (published, record)
        };

        diagnostic.mark("journal_guard_dropped");
        P::require_ready(agentd)?;
        diagnostic.mark("second_profile_ready");
        let current = authbus.trust(agentd)?;
        if !authentication_is_current(
            &record,
            &current,
            agentd.identity(),
            authbus_ingress::now_ms()?,
        )? {
            return Err(invalid(
                "objective trust changed after durable publication; retry after reconciliation",
            ));
        }

        diagnostic.mark("fresh_authentication_return");
        if frozen_credit_preview_v1.is_some()
            && record.authentication.signed_body_digest != signed_body_digest
        {
            return Err(invalid(
                "frozen credit replay body differs from the published body",
            ));
        }

        // This is the only constructor boundary for typed objective observations.
        // The exact record was published/read back and its real AuthBus identity
        // was revalidated above. Capture does not claim later turn execution.
        diagnostic.mark("typed_observation_before");
        if let Some(owner) = agentd.objective_input_owner.get() {
            match owner.observe(
                agentd.identity(),
                current_generation,
                &record,
                &published.publication,
            )? {
                input::CaptureDisposition::Captured | input::CaptureDisposition::AlreadyPresent => {
                }
                input::CaptureDisposition::CapacityRefused => {
                    tracing::warn!(
                        run_id = %record.snapshot.run_id,
                        "optional objective input observation capacity refused"
                    );
                }
            }
        }

        diagnostic.mark("typed_observation_return");
        #[cfg(target_os = "linux")]
        {
            diagnostic.mark("retention_await_before");
            let result = self
                .retain_original_run_start_before_execution(agentd, &record, &published)
                .await;
            diagnostic.returned("retention_await_return", &result);
            result?;
        }

        diagnostic.mark("execute_await_before");
        let execution = ObjectiveExecutionInput {
            objective: AgentdPublishedObjectiveInputV1 {
                record: &record,
                source: &source,
                profile: &self.profile,
                context: &context,
                publication: &published.publication,
                compiled: &published.objective,
                prompt_owner: &agentd.prompt_pipeline,
                memory_owner: agentd.objective_candidate_state.get(),
            },
            record: &record,
            publication: &published.publication,
            authenticated_subject: &authenticated.claims().subject_id,
            requested_run_id: &run_id,
            generation: current_generation,
        };
        let result = P::execute(agentd, &execution).await;
        diagnostic.returned("execute_await_return", &result);
        let disposition = result?;

        Ok(ObjectiveStartResult::Admitted(ObjectiveRunAdmission {
            run_id: published.run_start.run_id.to_string(),
            objective_digest: published.run_start.objective_digest.to_string(),
            hard_constraint_digest: published.run_start.hard_constraint_digest.to_string(),
            publication_digest: published.publication.record_digest.to_string(),
            chain_digest: published.publication.chain_digest.to_string(),
            disposition: disposition.to_string(),
            frozen_credit_preview_v1: frozen_credit_preview_v1
                .filter(|_| permits_frozen_credit_preview(disposition)),
            idempotent: published.publication.disposition
                == RunStartAppendDisposition::IdempotentReplay,
        }))
    }
}
