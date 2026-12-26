//! Explicit checkpointed objective compatibility host.
//!
//! This owner uses a separate, retained directory and an independent checkpoint
//! domain. It never opens, migrates or supplies the default RunStart journal,
//! readonly history, Initial Root, or canonical/finite/circuit owner.
//! Admission proof and publication stay in the typed checkpointed owner;
//! only a checked transient field projection can reach the existing runtime.
//! The normal ObjectiveRuntimeHost and all of its default routes remain intact.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::path::Path;
use std::path::PathBuf;
use std::str::FromStr;
use std::sync::Arc;
use std::sync::Mutex;

use codex_hepta_authbus::Error as AuthBusError;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_contracts::AgentId;
use codex_hepta_intelligence::checkpointed_objective_run::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::checkpointed_objective_run::ObjectiveRunError;
use codex_hepta_intelligence::checkpointed_objective_run::compile_and_publish_validated_objective_run_v1;
use codex_hepta_learning_ledger::checkpointed_run_start::DurableRunStartStore;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAppendDisposition;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::checkpointed_run_start::RunStartRecordV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
use codex_hepta_objective::ValidatedAdmissionProfileV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_objective::decode_source_envelope_json_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::Revision;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::AuthBusObjectiveBody;
use crate::AuthBusObjectiveIngress;
use crate::CheckpointedObjectiveRunAdmission;
use crate::ObjectiveRunAdmission;
use crate::ObjectiveRunExecutionBinding;
use crate::authbus_ingress;
use crate::authbus_trust::TextTrust;
use crate::authbus_trust::hex_bytes;
use crate::authbus_trust::invalid;
use crate::authbus_trust::read_private_owner_file;
use crate::objective_publication_validation::ObjectivePublicationValidationV1;
#[path = "checkpointed_objective_checkpoint.rs"]
mod checkpoint;
#[path = "checkpointed_objective_root.rs"]
mod owned_root;
use checkpoint::ObjectiveRunStartCheckpointFile;
use owned_root::ObjectiveRunStartOwnedRoot;

#[path = "checkpointed_objective_canonical.rs"]
mod canonical;
pub use canonical::AgentdCheckpointedIntelligenceInvocationContextV1;
pub use canonical::AgentdCheckpointedIntelligenceInvocationProviderV1;

#[path = "checkpointed_objective_replay.rs"]
mod replay;
use replay::ObjectiveReplayPublication;
use replay::resolve_authenticated_replay;

const MAX_RUN_START_RECORDS: usize = 4_096;

pub(crate) enum ObjectiveStartResult {
    Admitted(Box<CheckpointedObjectiveRunAdmission>),
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}

pub(crate) struct ObjectiveRuntimeHost {
    profile: ValidatedAdmissionProfileV1,
    profile_digest: Digest32,
    state: Mutex<ObjectiveHostState>,
    owned_root: Arc<ObjectiveRunStartOwnedRoot>,
}

struct ObjectiveHostState {
    journal: DurableRunStartStore,
    replay_frontier: ObjectiveReplayFrontier,
    canonical: Option<Arc<canonical::CheckpointedCanonicalCompositionV1>>,
    canonical_sealed: bool,
}

#[derive(Default)]
struct ObjectiveReplayFrontier {
    highest_sequences: BTreeMap<(String, u64), u64>,
    consumed_messages: BTreeSet<(String, u64, String)>,
}

impl ObjectiveReplayFrontier {
    fn consume(&mut self, authentication: &RunStartAuthenticationV1) {
        let issuer = authentication.issuer_id.to_string();
        self.highest_sequences
            .entry((issuer.clone(), authentication.key_epoch))
            .and_modify(|value| *value = (*value).max(authentication.sequence))
            .or_insert(authentication.sequence);
        self.consumed_messages.insert((
            issuer,
            authentication.key_epoch,
            authentication.message_id.to_string(),
        ));
    }
}

impl ObjectiveRuntimeHost {
    pub(crate) fn open(
        identity: &AgentdIdentity,
        profile_file: &Path,
        checkpoint_file: PathBuf,
    ) -> Result<Self, AgentdError> {
        let bytes = read_private_owner_file(profile_file, identity, 262_144)?;
        let profile = decode_admission_profile_json_v1(&bytes)
            .map_err(|error| invalid(&format!("objective profile: {error}")))?;
        if profile.allowed_trusted_source_identities.is_empty() {
            return Err(invalid(
                "objective profile must register at least one signed adapter identity",
            ));
        }
        let profile = ValidatedAdmissionProfileV1::new(profile)
            .map_err(|error| invalid(&format!("objective profile: {error}")))?;
        let profile_digest = profile.profile_digest();
        let (journal, owned_root) =
            open_run_start_store(identity, profile_digest, checkpoint_file)?;
        let replay_frontier = replay_frontier(&journal)?;
        Ok(Self {
            profile,
            profile_digest,
            owned_root,
            state: Mutex::new(ObjectiveHostState {
                journal,
                replay_frontier,
                canonical: None,
                canonical_sealed: false,
            }),
        })
    }

    pub(crate) fn reconcile(
        &self,
        agentd: &AgentdState,
        current_generation: u64,
        now_ms: u64,
    ) -> Result<(), AgentdError> {
        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        // Startup attaches the durable service before App Server readiness.
        // Runtime projection is deferred until the daemon owner admits runs.
        if !agentd.automation_admission_ready()? {
            return Ok(());
        }
        require_compatibility_mode(agentd)?;
        let canonical = self.seal_canonical_configuration()?;
        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        let trust = authbus_ingress::attached(agentd)?.trust(agentd)?;
        let mut state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
        })?;
        let retire_before_unix_micros = now_ms
            .checked_mul(1_000)
            .ok_or_else(|| invalid("objective host clock overflow"))?;
        state
            .journal
            .compact_expired_prefix(retire_before_unix_micros)
            .map_err(store_error)?;
        let fence = objective_fence(agentd.identity(), current_generation);
        for record in state.journal.records().map_err(store_error)? {
            if record.snapshot.generation != current_generation
                || record.snapshot.fence_digest != fence
                || record.disposition != RunStartObjectiveDispositionV1::Compiled
                || deadline_is_expired(record.admission.deadline_unix_micros, now_ms)
            {
                continue;
            }
            if !admission_proof_matches_current_profile(&record.admission, &self.profile) {
                // Retained historical bytes stay inert after a profile or
                // compiler upgrade, without blocking unrelated current runs.
                continue;
            }
            if authentication_is_current(record, &trust, agentd.identity(), now_ms)?
                && canonical.is_none()
            {
                agentd.start_checkpointed_run_start_record(record)?;
            }
        }
        Ok(())
    }

    pub(crate) async fn submit(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectiveStartResult, AgentdError> {
        require_compatibility_mode(agentd)?;
        let canonical = self.seal_canonical_configuration()?;
        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        authbus_ingress::require_ready(agentd)?;
        if request.body.frozen_credit_v1.is_some() {
            return Err(invalid(
                "checkpointed compatibility ingress does not accept frozen-credit claims",
            ));
        }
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
            .authenticate_verified(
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
        let mut context = ObjectiveAdmissionContextV1 {
            revision: Revision::new(request.body.objective_revision)
                .map_err(|error| invalid(&format!("objective revision: {error}")))?,
            now_unix_micros,
            selected_profile_digest: self.profile_digest,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: authenticated.claims().issuer_id.clone(),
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
        // but the guard is deliberately dropped before compatibility runtime admission.
        let (publication, record) = {
            let mut state = self.state.lock().map_err(|_| {
                AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
            })?;
            require_replay_admission(&state, &authentication, &run_id)?;
            match resolve_authenticated_replay(
                &state,
                &authentication,
                &run_id,
                authbus_ingress::now_ms()?,
                current_generation,
                objective_fence(agentd.identity(), current_generation),
            )? {
                Some(ObjectiveReplayPublication::Run {
                    publication,
                    record,
                }) => (publication, *record),
                Some(ObjectiveReplayPublication::Conflict { conflict_digest }) => {
                    let retained = state
                        .journal
                        .get_conflict(&run_id)
                        .map_err(store_error)?
                        .ok_or_else(|| invalid("objective conflict proof is unavailable"))?;
                    require_current_admission_proof(&retained.admission, &self.profile)?;
                    return Ok(ObjectiveStartResult::Conflict {
                        run_id: request.body.run_id,
                        conflict_digest: conflict_digest.to_string(),
                    });
                }
                None => {
                    // Admission time is sampled after acquiring the writer lock.
                    let now_unix_micros = authbus_ingress::now_ms()?
                        .checked_mul(1_000)
                        .ok_or_else(|| invalid("objective host clock overflow"))?;
                    context.now_unix_micros = now_unix_micros;
                    state
                        .journal
                        .compact_expired_prefix(now_unix_micros)
                        .map_err(store_error)?;

                    let expected_run_start_head = state.journal.head_digest();
                    let published = match compile_and_publish_validated_objective_run_v1(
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
                            state.replay_frontier.consume(&record.authentication);
                            return Ok(ObjectiveStartResult::Conflict {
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
                    state.replay_frontier.consume(&record.authentication);
                    (published.publication, record)
                }
            }
        };

        require_current_admission_proof(&record.admission, &self.profile)?;
        authbus_ingress::require_ready(agentd)?;
        let current = authbus.trust(agentd)?;
        if deadline_is_expired(
            record.admission.deadline_unix_micros,
            authbus_ingress::now_ms()?,
        ) {
            return Err(invalid(
                "objective deadline expired after durable publication",
            ));
        }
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

        self.owned_root
            .require_identity(agentd.identity(), self.profile_digest)?;
        let (disposition, execution) = match record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                require_compatibility_mode(agentd)?;
                if publication.disposition != RunStartAppendDisposition::IdempotentReplay {
                    context.now_unix_micros = authbus_ingress::now_ms()?
                        .checked_mul(1_000)
                        .ok_or_else(|| invalid("objective host clock overflow"))?;
                    let validation =
                        ObjectivePublicationValidationV1::from_checkpointed_run_start(&record)?;
                    let verified = validation.validate_admission(
                        &source,
                        &self.profile,
                        &context,
                        &run_id,
                        record.snapshot.objective_digest,
                    )?;
                    if verified.output_digest != record.snapshot.objective_digest
                        || verified.authority.grants_any()
                    {
                        return Err(invalid("checkpointed objective validation receipt"));
                    }
                }
                // Exact authenticated replay retains the prior publication;
                // it must not re-admit old source bytes or extend its deadline.
                // Admission-only validation is not a runtime capability.
                // The original two currentness checks and floor cutoff follow.
                let outcome = match canonical {
                    Some(composition) => {
                        self.prepare_checkpointed_canonical(
                            agentd,
                            &record,
                            composition,
                            publication.disposition == RunStartAppendDisposition::IdempotentReplay,
                        )
                        .await?
                    }
                    None => canonical::CheckpointedCanonicalAdmissionV1::Ready(Box::new(
                        agentd.start_checkpointed_run_start_record(&record)?,
                    )),
                };
                match outcome {
                    canonical::CheckpointedCanonicalAdmissionV1::Ready(admitted) => (
                        "compiled",
                        Some(execution_binding_for_receipt(&record, &admitted)?),
                    ),
                    canonical::CheckpointedCanonicalAdmissionV1::Abstained => {
                        ("canonical_abstained", None)
                    }
                    canonical::CheckpointedCanonicalAdmissionV1::SlowPath => {
                        ("canonical_slow_path", None)
                    }
                }
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => ("explicit_abstain", None),
        };

        Ok(ObjectiveStartResult::Admitted(Box::new(
            CheckpointedObjectiveRunAdmission {
                admission: ObjectiveRunAdmission {
                    run_id: record.snapshot.run_id.to_string(),
                    objective_digest: record.snapshot.objective_digest.to_string(),
                    hard_constraint_digest: record.snapshot.hard_constraint_digest.to_string(),
                    publication_digest: publication.record_digest.to_string(),
                    chain_digest: publication.chain_digest.to_string(),
                    disposition: disposition.to_string(),
                    idempotent: publication.disposition
                        == RunStartAppendDisposition::IdempotentReplay,
                    frozen_credit_preview_v1: None,
                },
                execution,
            },
        )))
    }
}

// Historical proof integrity is not current authorization. This owner still
// validates live AuthBus trust, deadline, generation and final-use fence.
fn require_current_admission_proof(
    admission: &codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionBindingV1,
    profile: &ValidatedAdmissionProfileV1,
) -> Result<(), AgentdError> {
    if !admission_proof_matches_current_profile(admission, profile) {
        return Err(invalid(
            "durable objective proof does not match the current compiler profile; an authorized new revision is required",
        ));
    }
    Ok(())
}

fn admission_proof_matches_current_profile(
    admission: &codex_hepta_learning_ledger::checkpointed_run_start::RunStartAdmissionBindingV1,
    profile: &ValidatedAdmissionProfileV1,
) -> bool {
    let Some(proof) = admission.objective_admission_proof.as_ref() else {
        return false;
    };
    let key = profile.reuse_key();
    admission.profile_id == profile.profile().profile_id
        && admission.profile_revision == key.profile_revision
        && admission.profile_digest == key.profile_digest
        && proof.profile_digest() == key.profile_digest
        && proof.admitted_source_digest() == admission.admitted_source_digest
        && proof.compiler_contract_digest() == key.compiler_contract_digest
}

fn objective_execution_binding(
    record: &RunStartRecordV1,
    disposition: &str,
) -> Option<ObjectiveRunExecutionBinding> {
    (disposition == "compiled").then(|| ObjectiveRunExecutionBinding {
        request_digest: record.admission.admitted_source_digest.to_string(),
        objective_digest: record.snapshot.objective_digest.to_string(),
        body_digest: record.runtime_body_digest.to_string(),
        artifact_set_digest: record.snapshot.artifact_set_digest.to_string(),
        authority_epoch: record.snapshot.authority_epoch,
        generation: record.snapshot.generation,
        fence_digest: record.snapshot.fence_digest.to_string(),
        deadline_ms: record.admission.deadline_unix_micros / 1_000,
    })
}

fn execution_binding_for_receipt(
    record: &RunStartRecordV1,
    receipt: &crate::RunReceipt,
) -> Result<ObjectiveRunExecutionBinding, AgentdError> {
    let binding = objective_execution_binding(record, "compiled")
        .ok_or_else(|| invalid("compiled objective execution binding is unavailable"))?;
    if receipt.run_id != record.snapshot.run_id.as_str()
        || receipt.authority_epoch != binding.authority_epoch
        || receipt.generation != binding.generation
        || receipt.fence_digest != binding.fence_digest
        || receipt.deadline_ms != binding.deadline_ms
    {
        return Err(invalid(
            "checkpointed execution receipt changed its admitted runtime binding",
        ));
    }
    Ok(binding)
}

fn objective_payload(
    identity: &AgentdIdentity,
    body: &AuthBusObjectiveBody,
    current_generation: u64,
) -> Result<Vec<u8>, AgentdError> {
    if body.spawn_generation != identity.spawn_generation || current_generation == 0 {
        return Err(invalid("objective generation is invalid"));
    }
    objective_body_payload(body)
}

fn objective_body_payload(body: &AuthBusObjectiveBody) -> Result<Vec<u8>, AgentdError> {
    if body.spawn_generation == 0
        || body.objective_revision == 0
        || body.authority_epoch == 0
        || body.source_envelope_json.is_empty()
        || body.source_envelope_json.len() > AuthBusObjectiveBody::MAX_SOURCE_ENVELOPE_JSON_BYTES
    {
        return Err(invalid(
            "objective generation, revision, authority or source bound is invalid",
        ));
    }
    StableId::new(&body.run_id).map_err(|error| invalid(&format!("objective run id: {error}")))?;
    for (digest, field) in [
        (&body.runtime_body_digest, "runtime body"),
        (&body.preference_state_digest, "preference state"),
        (&body.model_tuple_digest, "model tuple"),
        (&body.prompt_registry_digest, "prompt registry"),
        (&body.artifact_set_digest, "artifact set"),
    ] {
        parse_digest(digest, field)?;
    }
    let bytes = serde_json::to_vec(body)?;
    if bytes.len() > AuthBusObjectiveBody::MAX_CANONICAL_BODY_JSON_BYTES {
        return Err(invalid(
            "encoded objective body exceeds the product contract",
        ));
    }
    Ok(bytes)
}

fn deadline_is_expired(deadline_unix_micros: u64, now_ms: u64) -> bool {
    // ObjectiveFunctionV1 exposes only millisecond precision. Flooring at the
    // final-use boundary is conservative: no sub-millisecond remainder can
    // extend authority beyond the exact admitted deadline.
    deadline_unix_micros / 1_000 <= now_ms
}

// Existing callers continue to use crate::authbus_objective_claims; its
// original public signature and current wire serialization remain unchanged.
fn objective_claims(
    identity: &AgentdIdentity,
    request: &AuthBusObjectiveIngress,
    payload: &[u8],
) -> Result<SignedMessageClaims, AgentdError> {
    objective_claims_for_payload(&identity.agent_id, request, payload)
}

fn objective_claims_for_payload(
    owner: &AgentId,
    request: &AuthBusObjectiveIngress,
    payload: &[u8],
) -> Result<SignedMessageClaims, AgentdError> {
    Ok(SignedMessageClaims {
        issuer_id: StableId::new(&request.issuer_id)
            .map_err(|error| invalid(&format!("objective issuer: {error}")))?,
        key_epoch: Generation::new(request.key_epoch)
            .map_err(|error| invalid(&format!("objective key epoch: {error}")))?,
        message_id: StableId::new(&request.message_id)
            .map_err(|error| invalid(&format!("objective message id: {error}")))?,
        subject_id: StableId::new(owner.as_str())
            .map_err(|error| invalid(&format!("objective subject: {error}")))?,
        scope_digest: objective_scope_for_agent(owner),
        payload_digest: Digest32::of_bytes(payload),
        sequence: request.sequence,
        expires_at_ms: request.expires_at_ms,
    })
}

fn objective_scope(identity: &AgentdIdentity) -> Digest32 {
    objective_scope_for_agent(&identity.agent_id)
}

fn objective_scope_for_agent(owner: &AgentId) -> Digest32 {
    let mut bytes = b"hepta:agentd:signed-objective:v1\0".to_vec();
    bytes.extend_from_slice(owner.as_str().as_bytes());
    Digest32::of_bytes(&bytes)
}

fn objective_fence(identity: &AgentdIdentity, current_generation: u64) -> Digest32 {
    let mut bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    bytes.extend_from_slice(&identity.spawn_generation.to_be_bytes());
    bytes.extend_from_slice(&current_generation.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

fn parse_digest(value: &str, field: &'static str) -> Result<Digest32, AgentdError> {
    let digest =
        Digest32::from_str(value).map_err(|_| invalid(&format!("invalid {field} digest")))?;
    if digest.is_zero() {
        return Err(invalid(&format!("empty {field} digest")));
    }
    Ok(digest)
}

fn open_run_start_store(
    identity: &AgentdIdentity,
    profile_digest: Digest32,
    checkpoint_file: PathBuf,
) -> Result<(DurableRunStartStore, Arc<ObjectiveRunStartOwnedRoot>), AgentdError> {
    let owned_root = Arc::new(ObjectiveRunStartOwnedRoot::open(identity, profile_digest)?);
    let initialize_checkpoint =
        DurableRunStartStore::checkpoint_initialization_allowed(owned_root.path())
            .map_err(store_error)?;
    let checkpoint = ObjectiveRunStartCheckpointFile::open(
        checkpoint_file,
        identity,
        owned_root.clone(),
        initialize_checkpoint,
    )?;
    owned_root.check().map_err(store_error)?;
    let journal = DurableRunStartStore::open(
        owned_root.path().to_path_buf(),
        owned_root.binding(),
        MAX_RUN_START_RECORDS,
        Box::new(checkpoint),
    )
    .map_err(store_error)?;
    owned_root.check().map_err(store_error)?;
    Ok((journal, owned_root))
}

fn replay_frontier(journal: &DurableRunStartStore) -> Result<ObjectiveReplayFrontier, AgentdError> {
    let mut frontier = ObjectiveReplayFrontier::default();
    for (authentication, _) in journal.authentication_records().map_err(store_error)? {
        let message_key = (
            authentication.issuer_id.to_string(),
            authentication.key_epoch,
            authentication.message_id.to_string(),
        );
        if frontier.consumed_messages.contains(&message_key) {
            return Err(invalid(
                "durable objective signed message identity was consumed twice",
            ));
        }
        frontier.consume(authentication);
    }
    Ok(frontier)
}

fn require_replay_admission(
    state: &ObjectiveHostState,
    authentication: &RunStartAuthenticationV1,
    run_id: &StableId,
) -> Result<(), AgentdError> {
    let exact = state
        .journal
        .index_entry(run_id)
        .map_err(store_error)?
        .is_some_and(|entry| &entry.authentication == authentication);
    if exact {
        return Ok(());
    }
    let issuer = authentication.issuer_id.to_string();
    if state.replay_frontier.consumed_messages.contains(&(
        issuer.clone(),
        authentication.key_epoch,
        authentication.message_id.to_string(),
    )) {
        return Err(invalid(
            "objective signed message identity was already consumed",
        ));
    }
    if state
        .replay_frontier
        .highest_sequences
        .get(&(issuer, authentication.key_epoch))
        .is_some_and(|highest| authentication.sequence <= *highest)
    {
        return Err(invalid("objective signed sequence was already consumed"));
    }
    Ok(())
}

fn authentication_is_current(
    record: &RunStartRecordV1,
    trust: &TextTrust,
    identity: &AgentdIdentity,
    now_ms: u64,
) -> Result<bool, AgentdError> {
    let issuer = trust.issuer()?;
    let auth = &record.authentication;
    let key_epoch = Generation::new(auth.key_epoch)
        .map_err(|error| invalid(&format!("objective key epoch: {error}")))?;
    let message = SignedMessage {
        claims: SignedMessageClaims {
            issuer_id: auth.issuer_id.clone(),
            key_epoch,
            message_id: auth.message_id.clone(),
            subject_id: StableId::new(identity.agent_id.as_str())
                .map_err(|error| invalid(&format!("objective subject: {error}")))?,
            scope_digest: auth.scope_digest,
            payload_digest: auth.signed_body_digest,
            sequence: auth.sequence,
            expires_at_ms: auth.expires_at_ms,
        },
        signature: auth.signature.into(),
    };
    match message.authenticate_verified(
        &issuer,
        objective_scope(identity),
        auth.signed_body_digest,
        now_ms,
    ) {
        Ok(_) => Ok(true),
        Err(AuthBusError::Expired | AuthBusError::Revoked | AuthBusError::IssuerMismatch) => {
            Ok(false)
        }
        Err(error) => Err(invalid(&format!(
            "durable objective authentication is invalid: {error}"
        ))),
    }
}

fn store_error(
    error: codex_hepta_learning_ledger::checkpointed_run_start::RunStartStoreError,
) -> AgentdError {
    invalid(&format!("objective run-start journal: {error}"))
}

fn require_compatibility_mode(agentd: &AgentdState) -> Result<(), AgentdError> {
    if agentd.objective_runtime.get().is_some() || agentd.canonical_intelligence_enabled() {
        return Err(invalid(
            "checkpointed compatibility owner cannot replace the configured default or canonical Objective owner",
        ));
    }
    Ok(())
}

/// Transient runtime fields only. This value is never appended to the default
/// journal or used as evidence of a retained default physical frame.
pub(crate) fn runtime_projection(
    record: &RunStartRecordV1,
) -> Result<codex_hepta_learning_ledger::RunStartRecordV1, AgentdError> {
    use codex_hepta_learning_ledger as current;

    codex_hepta_learning_ledger::checkpointed_run_start::DurableRunStartJournal::run_record_digest(
        record,
    )
    .map_err(store_error)?;
    Ok(current::RunStartRecordV1 {
        authentication: current::RunStartAuthenticationV1 {
            issuer_id: record.authentication.issuer_id.clone(),
            key_epoch: record.authentication.key_epoch,
            message_id: record.authentication.message_id.clone(),
            sequence: record.authentication.sequence,
            expires_at_ms: record.authentication.expires_at_ms,
            scope_digest: record.authentication.scope_digest,
            signed_body_digest: record.authentication.signed_body_digest,
            signature: record.authentication.signature,
        },
        admission: current::RunStartAdmissionBindingV1 {
            profile_id: record.admission.profile_id.clone(),
            profile_revision: record.admission.profile_revision,
            profile_digest: record.admission.profile_digest,
            supplied_source_digest: record.admission.supplied_source_digest,
            intent_digest: record.admission.intent_digest,
            admitted_source_digest: record.admission.admitted_source_digest,
            observed_at_unix_micros: record.admission.observed_at_unix_micros,
            deadline_unix_micros: record.admission.deadline_unix_micros,
            authority: record.admission.authority,
        },
        disposition: match record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                current::RunStartObjectiveDispositionV1::Compiled
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => {
                current::RunStartObjectiveDispositionV1::ExplicitAbstain
            }
        },
        snapshot: current::RunStartSnapshotV1 {
            run_id: record.snapshot.run_id.clone(),
            objective_digest: record.snapshot.objective_digest,
            hard_constraint_digest: record.snapshot.hard_constraint_digest,
            preference_state_digest: record.snapshot.preference_state_digest,
            model_tuple_digest: record.snapshot.model_tuple_digest,
            prompt_registry_digest: record.snapshot.prompt_registry_digest,
            artifact_set_digest: record.snapshot.artifact_set_digest,
            authority_epoch: record.snapshot.authority_epoch,
            generation: record.snapshot.generation,
            fence_digest: record.snapshot.fence_digest,
        },
        runtime_body_digest: record.runtime_body_digest,
        objective_semantic_bytes: record.objective_semantic_bytes.clone(),
        objective_function_v1_digest: record.objective_function_v1_digest,
        objective_function_v1_bytes: record.objective_function_v1_bytes.clone(),
    })
}

#[cfg(test)]
#[path = "checkpointed_objective_host_tests.rs"]
mod tests;
