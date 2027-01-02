//! Shared signed Objective publication. This is the original durable writer,
//! separated from subsequent Run/Context preparation so first candidate reads
//! can consume a real publication without starting a run in that request or
//! inventing context. The original RunStart replay contract remains unchanged.

use codex_hepta_authbus::SignedMessage;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::ObjectiveRunError;
use codex_hepta_intelligence::PublishedObjectiveRunV1;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Revision;

use crate::authbus_trust::hex_bytes;

use super::*;

pub(crate) enum ObjectivePublicationResult {
    Published(Box<PublishedObjectiveStart>),
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}

pub(crate) struct PublishedObjectiveStart {
    pub(crate) published: PublishedObjectiveRunV1,
    pub(crate) record: RunStartRecordV1,
    pub(super) source: codex_hepta_objective::ObjectiveSourceEnvelopeV1,
    pub(super) context: ObjectiveAdmissionContextV1,
    frozen_credit_preview_v1:
        Option<codex_hepta_agent_protocol::frozen_credit::FrozenCreditPreviewV1>,
}

impl PublishedObjectiveStart {
    pub(crate) fn into_admission(self, disposition: &str) -> ObjectiveRunAdmission {
        ObjectiveRunAdmission {
            run_id: self.published.run_start.run_id.to_string(),
            objective_digest: self.published.run_start.objective_digest.to_string(),
            hard_constraint_digest: self.published.run_start.hard_constraint_digest.to_string(),
            publication_digest: self.published.publication.record_digest.to_string(),
            chain_digest: self.published.publication.chain_digest.to_string(),
            disposition: disposition.to_string(),
            frozen_credit_preview_v1: self
                .frozen_credit_preview_v1
                .filter(|_| permits_frozen_credit_preview(disposition)),
            idempotent: self.published.publication.disposition
                == RunStartAppendDisposition::IdempotentReplay,
        }
    }
}

impl ObjectiveRuntimeHost {
    pub(crate) fn publish(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectivePublicationResult, AgentdError> {
        authbus_ingress::require_ready(agentd)?;
        let now_ms = authbus_ingress::now_ms()?;
        let payload = objective_payload(agentd.identity(), &request.body, current_generation)?;
        if request.expires_at_ms <= now_ms || request.expires_at_ms.saturating_sub(now_ms) > 300_000
        {
            return Err(invalid("objective expiry must be within five minutes"));
        }

        let authbus = authbus_ingress::attached(agentd)?;
        let trust = authbus.trust(agentd)?;
        let issuer = trust.issuer()?;
        let claims = objective_claims(agentd.identity(), &request, &payload)?;
        let signature: [u8; 64] = hex_bytes(&request.signature_hex)?;
        let message = SignedMessage {
            claims,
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

        let source = decode_source_envelope_json_v1(request.body.source_envelope_json.as_bytes())
            .map_err(|error| invalid(&format!("objective source: {error}")))?;
        let now_unix_micros = now_ms
            .checked_mul(1_000)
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
        let (published, record) = {
            let mut state = self.state.lock().map_err(|_| {
                AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
            })?;
            require_replay_admission(&state, &authentication, &run_id)?;

            let expected_run_start_head = state.journal.head_digest();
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
                    return Ok(ObjectivePublicationResult::Conflict {
                        run_id: request.body.run_id,
                        conflict_digest: conflict.conflict_digest.to_string(),
                    });
                }
                Err(error) => {
                    return Err(invalid(&format!("objective publication: {error}")));
                }
            };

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

        authbus_ingress::require_ready(agentd)?;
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

        Ok(ObjectivePublicationResult::Published(Box::new(
            PublishedObjectiveStart {
                published,
                record,
                source,
                context,
                frozen_credit_preview_v1,
            },
        )))
    }
}
