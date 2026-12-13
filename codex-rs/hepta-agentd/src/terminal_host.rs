//! Explicit in-process composition for signed ObjectiveStart and terminal Replay.
//! Staging is host-only. It neither admits the objective nor appends a Decision.
//! The ordinary daemon reauthenticates the published RunStart before calling build.

use std::collections::BTreeMap;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_authbus::SignedMessage;
use codex_hepta_learning_artifacts::LearningArtifactOwnerService;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use codex_hepta_learning_ledger::HistoricalAppendReceiptV1;
use codex_hepta_learning_ledger::LearningEvidenceRoleV1;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdIntelligenceInvocationProviderV1;
use crate::AgentdIntelligenceInvocationV1;
use crate::AgentdIntelligenceProductRunnerV1;
use crate::AgentdIntuitionPolicyHostV1;
use crate::AgentdSharedReplayHostV1;
use crate::AuthBusObjectiveIngress;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::SharedTerminalRuntimeBootstrapV1;
use crate::SharedTerminalRuntimeHandleV1;
use crate::authbus_ingress::now_ms;
use crate::authbus_trust::TextTrust;
use crate::authbus_trust::hex_bytes;

/// Activated owners must be supplied by the trusted embedder. The evaluator
/// used by the canonical runner is independent of the policy/ledger trust.
pub struct AgentdTerminalOwnersV4 {
    pub runner: AgentdIntelligenceProductRunnerV1,
    pub evaluation_trust: ActivatedLearningTrustV1,
    pub policy: Arc<AgentdIntuitionPolicyHostV1>,
    pub learning: Arc<IntuitionPolicyLearningSink>,
    pub replay: AgentdSharedReplayHostV1,
    pub artifacts: LearningArtifactOwnerService,
    /// Bounds both the queue and the number of live staged runs (1..=64).
    pub capacity: usize,
}

/// The host retains this endpoint while passing the resulting config to run.
pub struct AgentdTerminalHostV4 {
    provider: Arc<Provider>,
    trust_file: PathBuf,
    policy: Arc<AgentdIntuitionPolicyHostV1>,
    learning: Arc<IntuitionPolicyLearningSink>,
    queue: SharedTerminalRuntimeHandleV1,
}

/// Only Staged makes a future ObjectiveStart eligible for one provider lookup.
/// A historical receipt can be unacknowledged. Neither variant grants dispatch.
pub enum AgentdTerminalStageV4 {
    Staged(Option<Box<NativeTerminalDecisionV1>>),
    Historical(Box<HistoricalAppendReceiptV1>),
}

struct Staged {
    authentication: RunStartAuthenticationV1,
    preference: Digest32,
    model_tuple: Digest32,
    artifacts: Digest32,
    profile: Digest32,
    invocation: AgentdIntelligenceInvocationV1,
}

#[derive(Default)]
struct Staging {
    pending: BTreeMap<StableId, Staged>,
    // Retain the signed identity after a single handoff. In-flight and failed
    // attempts cannot be mistaken for permission to execute the run again.
    claimed: BTreeMap<StableId, RunStartAuthenticationV1>,
}

struct Provider {
    identity: AgentdIdentity,
    capacity: usize,
    staged: Mutex<Staging>,
}

impl AgentdConfig {
    /// Install all four required components or return no runnable configuration.
    /// No file, service, trust or background task is created implicitly.
    pub fn with_terminal_product_v4(
        self,
        owners: AgentdTerminalOwnersV4,
    ) -> Result<(Self, AgentdTerminalHostV4), AgentdError> {
        let trust_file = self
            .authbus_trust_file()
            .ok_or_else(|| AgentdError::Invalid("terminal product requires AuthBus trust".into()))?
            .to_path_buf();
        if self.authbus_checkpoint_file().is_none() || self.objective_profile_file().is_none() {
            return Err(AgentdError::Invalid(
                "terminal product requires AuthBus trust, checkpoint and objective profile".into(),
            ));
        }
        let identity = self.identity().clone();
        let runner = owners
            .runner
            .with_evaluation_trust(owners.evaluation_trust)
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let (bootstrap, queue) = SharedTerminalRuntimeBootstrapV1::new(
            identity.agent_id.clone(),
            identity.spawn_generation,
            owners.replay,
            Arc::clone(&owners.learning),
            owners.artifacts,
            owners.capacity,
        )
        .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let provider = Arc::new(Provider {
            identity,
            capacity: owners.capacity,
            staged: Mutex::new(Staging::default()),
        });
        let config = self
            .with_intelligence_product_runner(Arc::new(runner))?
            .with_intelligence_invocation_provider(provider.clone())?
            .with_intuition_policy_host(Arc::clone(&owners.policy))?
            .with_shared_terminal_runtime(bootstrap)?;
        Ok((
            config,
            AgentdTerminalHostV4 {
                provider,
                trust_file,
                policy: owners.policy,
                learning: owners.learning,
                queue,
            },
        ))
    }
}

impl AgentdTerminalHostV4 {
    pub fn queue(&self) -> &SharedTerminalRuntimeHandleV1 {
        &self.queue
    }

    /// Stage the owner's already-signed material before submitting the signed
    /// objective. Persist its original predecessor, sequence, qualification,
    /// completeness receipt and signatures independently before dispatch.
    /// The returned intent is suitable for HistoricalDecision and later
    /// PrepareNativeTerminal. It is not an append acknowledgement.
    pub fn stage(
        &self,
        objective: &AuthBusObjectiveIngress,
        invocation: AgentdIntelligenceInvocationV1,
    ) -> Result<AgentdTerminalStageV4, AgentdError> {
        if self.queue.is_closed() {
            return Err(AgentdError::Invalid("terminal owner closed".into()));
        }
        let identity = &self.provider.identity;
        let request = &invocation.request;
        let inputs = &invocation.inputs;
        let body = &objective.body;
        let generation = request.snapshot.body_generation().get();
        let payload = super::objective_payload(identity, body, generation)?;
        let message = SignedMessage {
            claims: super::objective_claims(identity, objective, &payload)?,
            signature: hex_bytes(&objective.signature_hex)?,
        };
        let issuer = TextTrust::load(&self.trust_file, identity)?.issuer()?;
        message
            .authenticate(
                &issuer,
                super::objective_scope(identity),
                Digest32::of_bytes(&payload),
                now_ms()?,
            )
            .map_err(|_| AgentdError::Invalid("terminal objective signature".into()))?;
        let claims = message.claims;
        let authentication = RunStartAuthenticationV1 {
            issuer_id: claims.issuer_id,
            key_epoch: claims.key_epoch.get(),
            message_id: claims.message_id,
            sequence: claims.sequence,
            expires_at_ms: claims.expires_at_ms,
            scope_digest: claims.scope_digest,
            signed_body_digest: claims.payload_digest,
            signature: message.signature,
        };
        let source = decode_source_envelope_json_v1(body.source_envelope_json.as_bytes())
            .map_err(|_| AgentdError::Invalid("terminal objective source".into()))?;
        let now = now_ms()?;
        if authentication.expires_at_ms <= now
            || authentication.expires_at_ms.saturating_sub(now) > 300_000
            || request.run_id.as_str() != body.run_id
            || request.snapshot.authority_epoch() != body.authority_epoch
            || identity.spawn_generation.checked_add(1) != Some(generation)
            || inputs.objective_envelope != source
            || inputs.objective_context.revision.get() != body.objective_revision
            || inputs.neural_tick.objective_digest != request.snapshot.objective_digest()
            || inputs.neural_tick.body_digest
                != super::parse_digest(&body.runtime_body_digest, "body")?
            || inputs.prompt_request.registry_snapshot_digest
                != super::parse_digest(&body.prompt_registry_digest, "prompt registry")?
            || inputs.context_request.run_snapshot_digest != request.snapshot.digest()
            || inputs.intuition_request.objective_digest != request.snapshot.objective_digest()
            || request.legal_candidates.state_digest != request.snapshot.objective_digest()
            || !request
                .legal_candidates
                .candidates
                .iter()
                .map(|c| &c.candidate_id)
                .eq(inputs
                    .intuition_request
                    .candidates
                    .iter()
                    .map(|c| &c.candidate_id))
        {
            return Err(AgentdError::Invalid("terminal invocation binding".into()));
        }
        let product = invocation
            .intuition_product
            .as_ref()
            .ok_or_else(|| AgentdError::Invalid("terminal product evidence required".into()))?;
        // Only this host uses the exact sparse successor as the policy state.
        // Check it before preparing a Decision or returning a historical receipt.
        // The canonical runner still validates the live NDU predecessor at execution.
        let (_, signal) = codex_hepta_neuron::sparse_tick(
            &inputs.neural_config,
            &inputs.neural_tick,
            inputs.neural_previous.as_ref(),
        )
        .map_err(|_| AgentdError::Invalid("terminal neural tick".into()))?;
        if inputs.intuition_request.state_digest != signal.checkpoint_after {
            return Err(AgentdError::Invalid("terminal policy checkpoint".into()));
        }
        let prepared = self
            .policy
            .prepare_v3(
                &identity.agent_id,
                identity.spawn_generation,
                inputs.intuition_request.clone(),
                product.profile.clone(),
                product.scoring.clone(),
                product.assignment.clone(),
                product.qualification(),
                request.run_id.clone(),
                request.snapshot.digest(),
                now_ms()?,
            )
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let payload = prepared
            .decision_signing_payload()
            .map_err(|error| AgentdError::Invalid(error.to_string()))?;
        let intent = match (
            prepared.production_decision(),
            payload,
            &product.decision_evidence,
        ) {
            (Some(decision), Some(bytes), Some(evidence))
                if inputs.signed_evaluation.is_some()
                    && evidence.principal_id == product.completeness_evidence.principal_id =>
            {
                let historical = self
                    .learning
                    .with_writer(|writer| {
                        writer
                            .verifier()
                            .verify(
                                LearningEvidenceRoleV1::Generator,
                                evidence,
                                &bytes,
                                now_ms()?,
                            )
                            .map_err(|_| {
                                AgentdError::Invalid("terminal Decision signature".into())
                            })?;
                        writer
                            .historical_decision_receipt(
                                product.expected_ledger_head,
                                decision,
                                evidence,
                            )
                            .map_err(|error| AgentdError::Invalid(error.to_string()))
                    })
                    .map_err(|error| AgentdError::Invalid(error.to_string()))??;
                if let Some(receipt) = historical {
                    let staged = self.provider.staged.lock().map_err(|_| {
                        AgentdError::Protocol("terminal staging unavailable".into())
                    })?;
                    if staged
                        .claimed
                        .get(&request.run_id)
                        .is_some_and(|original| original != &authentication)
                    {
                        return Err(AgentdError::Invalid("terminal objective conflict".into()));
                    }
                    return Ok(AgentdTerminalStageV4::Historical(Box::new(receipt)));
                }
                Some(Box::new(NativeTerminalDecisionV1 {
                    predecessor: product.expected_ledger_head,
                    decision: decision.clone(),
                    evidence: evidence.clone(),
                }))
            }
            (None, None, None) => None,
            _ => {
                return Err(AgentdError::Invalid(
                    "terminal Decision or evaluation evidence".into(),
                ));
            }
        };
        let key = request.run_id.clone();
        let entry = Staged {
            authentication,
            preference: super::parse_digest(&body.preference_state_digest, "preference")?,
            model_tuple: super::parse_digest(&body.model_tuple_digest, "model tuple")?,
            artifacts: super::parse_digest(&body.artifact_set_digest, "artifacts")?,
            profile: inputs
                .objective_profile
                .digest()
                .map_err(|_| AgentdError::Invalid("terminal objective profile".into()))?,
            invocation,
        };
        let mut staged = self
            .provider
            .staged
            .lock()
            .map_err(|_| AgentdError::Protocol("terminal staging unavailable".into()))?;
        let current = now_ms()?;
        staged
            .pending
            .retain(|_, item| item.authentication.expires_at_ms > current);
        staged
            .claimed
            .retain(|_, auth| auth.expires_at_ms > current);
        if staged.pending.contains_key(&key) || staged.claimed.contains_key(&key) {
            return Err(AgentdError::Invalid(
                "terminal run already staged or claimed".into(),
            ));
        }
        if staged.pending.len() >= self.provider.capacity
            || staged.pending.len() + staged.claimed.len() >= super::MAX_RUN_START_RECORDS
        {
            return Err(AgentdError::Invalid("terminal staging full".into()));
        }
        if entry.authentication.expires_at_ms <= current || self.queue.is_closed() {
            return Err(AgentdError::Invalid(
                "terminal request expired or owner closed".into(),
            ));
        }
        staged.pending.insert(key, entry);
        Ok(AgentdTerminalStageV4::Staged(intent))
    }

    /// Withdraw future lookups only. In-flight work, durable commits and
    /// training permissions have their own currentness and recovery protocols.
    pub fn withdraw(&self, run_id: &StableId) -> Result<bool, AgentdError> {
        Ok(self
            .provider
            .staged
            .lock()
            .map_err(|_| AgentdError::Protocol("terminal staging unavailable".into()))?
            .pending
            .remove(run_id)
            .is_some())
    }
}

impl AgentdIntelligenceInvocationProviderV1 for Provider {
    fn build(
        &self,
        identity: &AgentdIdentity,
        record: &RunStartRecordV1,
    ) -> Result<AgentdIntelligenceInvocationV1, AgentdError> {
        let mut staged = self
            .staged
            .lock()
            .map_err(|_| AgentdError::Protocol("terminal staging unavailable".into()))?;
        let run_id = &record.snapshot.run_id;
        let entry = staged
            .pending
            .get(run_id)
            .ok_or_else(|| AgentdError::Invalid("unstaged terminal invocation".into()))?;
        let now = now_ms()?;
        if identity != &self.identity
            || record.disposition != RunStartObjectiveDispositionV1::Compiled
            || record.authentication != entry.authentication
            || record.authentication.expires_at_ms <= now
            || record.admission.authority.grants_any()
            || record.snapshot.preference_state_digest != entry.preference
            || record.snapshot.model_tuple_digest != entry.model_tuple
            || record.snapshot.artifact_set_digest != entry.artifacts
            || record.admission.profile_digest != entry.profile
            || record.admission.intent_digest
                != entry.invocation.inputs.objective_envelope.intent_digest
            || record.runtime_body_digest != entry.invocation.inputs.neural_tick.body_digest
            || record.snapshot.prompt_registry_digest
                != entry
                    .invocation
                    .inputs
                    .prompt_request
                    .registry_snapshot_digest
        {
            return Err(AgentdError::Invalid("terminal RunStart binding".into()));
        }
        entry.invocation.validate(identity, record)?;
        let mut invocation = staged
            .pending
            .remove(run_id)
            .ok_or_else(|| AgentdError::Protocol("terminal invocation disappeared".into()))?
            .invocation;
        staged
            .claimed
            .insert(run_id.clone(), record.authentication.clone());
        drop(staged);
        let context = &mut invocation.inputs.objective_context;
        context.now_unix_micros = now
            .checked_mul(1_000)
            .ok_or_else(|| AgentdError::Invalid("terminal host clock".into()))?;
        context.selected_profile_digest = record.admission.profile_digest;
        context.source_authentication = ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
            source_identity: record.authentication.issuer_id.clone(),
            source_digest: record.admission.supplied_source_digest,
        };
        Ok(invocation)
    }
}
