//! Signed production objective admission and durable immutable run publication.
//!
//! This path compiles no free text. A registered AuthBus issuer signs one
//! structured objective envelope; Agentd selects a frozen owner-local profile,
//! authenticates the issuer, derives its own generation/fence, atomically
//! persists the publication, and only then exposes the run snapshot to the
//! ephemeral runtime coordinator. No effect authority is granted here.

use std::collections::BTreeMap;
#[cfg(not(unix))]
use std::fs::OpenOptions;
use std::path::Path;
use std::str::FromStr;
use std::sync::Mutex;

use codex_hepta_authbus::Error as AuthBusError;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_intelligence::ObjectiveRunBindingsV1;
use codex_hepta_intelligence::ObjectiveRunError;
use codex_hepta_intelligence::compile_and_publish_objective_run_v1;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::RunStartRecovery;
#[cfg(any(not(windows), test))]
use codex_hepta_learning_ledger::RunStartSnapshotV1;
use codex_hepta_objective::ObjectiveAdmissionContextV1;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::ObjectiveSourceAuthenticationV1;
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
use crate::ObjectiveRunAdmission;
use crate::authbus_ingress;
use crate::authbus_trust::TextTrust;
use crate::authbus_trust::hex_bytes;
use crate::authbus_trust::invalid;
use crate::authbus_trust::read_private_owner_file;

const PRODUCT_SOURCE_JSON_BYTES: usize = 32 * 1024;
const PRODUCT_BODY_JSON_BYTES: usize = 48 * 1024;
const MAX_RUN_START_RECORDS: usize = 4_096;
const RUN_START_DIRECTORY: &str = "objective-run-start-v1";
const RUN_START_FILE: &str = "journal.bin";

#[path = "objective_history.rs"]
mod history;
#[path = "objective_learning_outbox.rs"]
mod learning_outbox;
#[path = "objective_learning_source.rs"]
mod learning_source;

#[cfg(target_os = "linux")]
#[path = "objective_run_start_retention.rs"]
mod run_start_retention;

#[cfg(unix)]
#[path = "objective_run_start_files.rs"]
mod run_start_files;

#[path = "objective_input.rs"]
mod input;
pub use input::AgentdObjectiveInputOwnerV1;
pub use input::AgentdObservedObjectiveInputV1;
pub use input::ObjectiveInputCapacityV1;

#[path = "objective_published_run_start.rs"]
mod published;
pub use published::AgentdPublishedRunStartV1;

pub(crate) enum ObjectiveStartResult {
    Admitted(ObjectiveRunAdmission),
    Conflict {
        run_id: String,
        conflict_digest: String,
    },
}

pub(crate) struct ObjectiveRuntimeHost {
    profile: ObjectiveAdmissionProfileV1,
    profile_digest: Digest32,
    state: Mutex<ObjectiveHostState>,
    #[cfg(target_os = "linux")]
    original_run_start_retention:
        Option<crate::production_launcher::run_start_retention::OriginalInitialRunStartRetainerV1>,
}

struct ObjectiveHostState {
    journal: DurableRunStartJournal,
    highest_sequences: BTreeMap<(String, u64), u64>,
    notes_cursor: usize,
}

impl ObjectiveRuntimeHost {
    pub(crate) fn open(
        identity: &AgentdIdentity,
        profile_file: &Path,
    ) -> Result<Self, AgentdError> {
        let bytes =
            read_private_owner_file(profile_file, identity, /*maximum_bytes*/ 262_144)?;
        let profile = decode_admission_profile_json_v1(&bytes)
            .map_err(|error| invalid(&format!("objective profile: {error}")))?;
        if profile.allowed_trusted_source_identities.is_empty() {
            return Err(invalid(
                "objective profile must register at least one signed adapter identity",
            ));
        }
        let profile_digest = profile
            .digest()
            .map_err(|error| invalid(&format!("objective profile: {error}")))?;
        let journal = open_run_start_journal(identity, profile_digest)?;
        let highest_sequences = replay_frontier(&journal)?;
        Ok(Self {
            profile,
            profile_digest,
            state: Mutex::new(ObjectiveHostState {
                journal,
                highest_sequences,
                notes_cursor: 0,
            }),
            #[cfg(target_os = "linux")]
            original_run_start_retention: None,
        })
    }

    pub(crate) fn with_run_start<T>(
        &self,
        run_id: &StableId,
        read: impl FnOnce(&RunStartRecordV1, Digest32) -> Result<T, AgentdError>,
    ) -> Result<T, AgentdError> {
        let state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
        })?;
        let record = state
            .journal
            .get(run_id)
            .map_err(store_error)?
            .ok_or_else(|| invalid("no compiled durable objective for this run"))?;
        if record.admission.profile_digest != self.profile_digest {
            return Err(invalid(
                "durable objective profile does not match the attached owner",
            ));
        }
        read(record, state.journal.head_digest())
    }

    #[cfg(target_os = "linux")]
    pub(crate) fn reconcile_notes_organ(
        &self,
        agentd: &AgentdState,
        current_generation: u64,
        now_ms: u64,
    ) -> Result<(), AgentdError> {
        if !agentd.objective_admission_ready()? {
            return Ok(());
        }
        let notes = agentd
            .notes_objective
            .get()
            .ok_or_else(|| invalid("finite Notes execution requires its registered profile"))?;
        let host = agentd.production_operations.get().ok_or_else(|| {
            invalid("finite Notes execution requires its original dedicated owner")
        })?;
        notes.validate_host(host)?;
        if notes.profile_digest != self.profile_digest
            || agentd.intuition_policy.get().is_some()
            || agentd.intelligence_product.get().is_some()
            || agentd.intelligence_invocation.get().is_some()
        {
            return Err(invalid(
                "finite Notes execution requires its original dedicated owner",
            ));
        }
        self.reconcile(agentd, current_generation, now_ms)
    }

    pub(crate) fn reconcile(
        &self,
        agentd: &AgentdState,
        current_generation: u64,
        now_ms: u64,
    ) -> Result<(), AgentdError> {
        // Startup attaches the durable service before App Server readiness.
        // Runtime projection is deferred until the daemon owner admits runs.
        if !agentd.objective_admission_ready()? {
            return Ok(());
        }
        let trust = authbus_ingress::attached(agentd)?.trust(agentd)?;
        let state = self.state.lock().map_err(|_| {
            AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
        })?;
        let fence = objective_fence(agentd.identity(), current_generation);
        for record in state.journal.records().map_err(store_error)? {
            if record.snapshot.generation != current_generation
                || record.snapshot.fence_digest != fence
                || record.disposition != RunStartObjectiveDispositionV1::Compiled
                || record.admission.deadline_unix_micros.div_ceil(1_000) <= now_ms
            {
                continue;
            }
            if authentication_is_current(record, &trust, agentd.identity(), now_ms)? {
                if agentd.finite_application_enabled() {
                    agentd.start_finite_application_run_start(record)?;
                    continue;
                }
                // Circuit admission awaits its own authenticated handoff and
                // terminal receipt; startup must not project it as an AppServer run.
                if agentd.circuit_task_enabled() {
                    continue;
                }
                // A missing composition must not bypass Production through
                // startup replay. Admission and recovery use the same profile.
                agentd.require_intuition_host_configuration()?;
                if agentd.canonical_intelligence_enabled()
                    || agentd.intuition_policy.get().is_some()
                    || agentd.intelligence_product.get().is_some()
                    || agentd.intelligence_invocation.get().is_some()
                {
                    // A RunStart publication predates the seven-owner handoff.
                    // Until that exact handoff is durably recovered, startup
                    // must wait for the authenticated ObjectiveStart retry
                    // rather than silently entering the compatibility path.
                    continue;
                }
                agentd.start_current_run_start(&state.journal, &record.snapshot.run_id)?;
            }
        }
        Ok(())
    }

    pub(crate) async fn reconcile_notes(&self, agentd: &AgentdState) -> Result<(), AgentdError> {
        if agentd.notes_objective.get().is_none() && agentd.desktop_objective.get().is_none() {
            return Ok(());
        }
        let records = {
            let mut state = self
                .state
                .lock()
                .map_err(|_| invalid("objective runtime mutex poisoned"))?;
            let records = state.journal.records().map_err(store_error)?;
            let end = (state.notes_cursor + 16).min(records.len());
            let batch = records[state.notes_cursor.min(records.len())..end]
                .iter()
                .map(|record| (**record).clone())
                .collect::<Vec<_>>();
            state.notes_cursor = if end == records.len() { 0 } else { end };
            batch
        };
        for record in records {
            agentd.execute_notes_objective(&record).await?;
            agentd.execute_desktop_objective(&record).await?;
        }
        Ok(())
    }

    pub(crate) async fn submit(
        &self,
        agentd: &AgentdState,
        request: AuthBusObjectiveIngress,
        current_generation: u64,
    ) -> Result<ObjectiveStartResult, AgentdError> {
        authbus_ingress::require_objective_ready(agentd)?;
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
        let signature = hex_bytes::<64>(&request.signature_hex)?;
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
        agentd
            .validate_notes_source(
                self.profile_digest,
                &request.body.run_id,
                source.structured_intent.provenance.source_digest,
            )
            .await?;
        agentd
            .validate_desktop_source(
                self.profile_digest,
                &request.body.run_id,
                source.structured_intent.provenance.source_digest,
                &request.body.source_envelope_json,
            )
            .await?;
        let now_unix_micros = now_ms
            .checked_mul(1_000)
            .ok_or_else(|| invalid("objective host clock overflow"))?;
        let context = ObjectiveAdmissionContextV1 {
            revision: Revision::new(request.body.objective_revision)
                .map_err(|error| invalid(&format!("objective revision: {error}")))?,
            now_unix_micros,
            selected_profile_digest: self.profile_digest,
            source_authentication: ObjectiveSourceAuthenticationV1::AuthorizedAdapter {
                source_identity: issuer.issuer_id().clone(),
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

        authbus_ingress::require_objective_ready(agentd)?;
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

        #[cfg(target_os = "linux")]
        self.retain_original_run_start_before_execution(agentd, &record, &published)
            .await?;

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

        let disposition = match record.disposition {
            RunStartObjectiveDispositionV1::Compiled if agentd.finite_application_enabled() => {
                agentd.start_finite_application_run_start(&record)?;
                agentd.execute_notes_objective(&record).await?;
                agentd.execute_desktop_objective(&record).await?;
                "compiled"
            }
            RunStartObjectiveDispositionV1::Compiled => {
                if let Some(receipt) = agentd.execute_circuit_task_record(&record).await? {
                    match receipt.trace().run().outcome() {
                        Some(codex_hepta_automation::CircuitExitV2::Succeeded) => {
                            "circuit_succeeded"
                        }
                        Some(codex_hepta_automation::CircuitExitV2::Failed) => "circuit_failed",
                        Some(codex_hepta_automation::CircuitExitV2::Abstained) => {
                            "circuit_abstained"
                        }
                        None => return Err(invalid("Circuit task returned no terminal outcome")),
                    }
                } else {
                    let published_run_start =
                        AgentdPublishedRunStartV1::from_authenticated_publication(
                            agentd.identity(),
                            &authenticated.claims().subject_id,
                            &run_id,
                            current_generation,
                            &record,
                            &published.publication,
                        )?;
                    match agentd
                        .start_canonical_intelligence(&published_run_start)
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
                            match agentd
                                .complete_physical_intelligence(&record, &admission)
                                .await?
                            {
                                Some(receipt) => receipt.disposition(),
                                None => admission.disposition(),
                            }
                        }
                        None => {
                            agentd.start_current_run_start_record(&record)?;
                            "compiled"
                        }
                    }
                }
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => "explicit_abstain",
        };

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

/// The final canonical decision can abstain or defer an already compiled objective.
fn permits_frozen_credit_preview(disposition: &str) -> bool {
    matches!(disposition, "compiled" | "canonical_ready")
}

pub(super) fn objective_payload(
    identity: &AgentdIdentity,
    body: &AuthBusObjectiveBody,
    current_generation: u64,
) -> Result<Vec<u8>, AgentdError> {
    if body.spawn_generation != identity.spawn_generation
        || body.objective_revision == 0
        || body.authority_epoch == 0
        || current_generation == 0
        || body.source_envelope_json.is_empty()
        || body.source_envelope_json.len() > PRODUCT_SOURCE_JSON_BYTES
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
    if bytes.len() > PRODUCT_BODY_JSON_BYTES {
        return Err(invalid("encoded objective body exceeds 48 KiB"));
    }
    Ok(bytes)
}

/// Build the exact preimage claims used by original Objective admission.
/// This validates the structured body and binds the original owner/route; it
/// neither signs, admits, advances replay state nor grants effect authority.
pub fn authbus_objective_claims(
    identity: &AgentdIdentity,
    request: &AuthBusObjectiveIngress,
) -> Result<SignedMessageClaims, AgentdError> {
    let payload = objective_payload(identity, &request.body, identity.spawn_generation)?;
    objective_claims(identity, request, &payload)
}

fn objective_claims(
    identity: &AgentdIdentity,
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
        subject_id: StableId::new(identity.agent_id.as_str())
            .map_err(|error| invalid(&format!("objective subject: {error}")))?,
        scope_digest: objective_scope(identity),
        payload_digest: Digest32::of_bytes(payload),
        sequence: request.sequence,
        expires_at_ms: request.expires_at_ms,
    })
}

pub(super) fn objective_scope(identity: &AgentdIdentity) -> Digest32 {
    let mut bytes = b"hepta:agentd:signed-objective:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    Digest32::of_bytes(&bytes)
}

fn objective_fence(identity: &AgentdIdentity, current_generation: u64) -> Digest32 {
    let mut bytes = b"hepta:agentd:objective-fence:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    bytes.extend_from_slice(&identity.spawn_generation.to_be_bytes());
    bytes.extend_from_slice(&current_generation.to_be_bytes());
    Digest32::of_bytes(&bytes)
}

/// Check the original publisher's Running generation, independently of the
/// Cell/model generation. This data binding does not authenticate the record;
/// callers must retain their original session, physical and trust checks.
#[cfg(any(not(windows), test))]
pub(crate) fn run_start_matches_original_publisher(
    identity: &AgentdIdentity,
    snapshot: &RunStartSnapshotV1,
) -> bool {
    identity.spawn_generation != 0
        && identity
            .spawn_generation
            .checked_add(1)
            .is_some_and(|running_generation| {
                snapshot.generation == running_generation
                    && snapshot.fence_digest == objective_fence(identity, running_generation)
            })
}

fn parse_digest(value: &str, field: &'static str) -> Result<Digest32, AgentdError> {
    let digest =
        Digest32::from_str(value).map_err(|_| invalid(&format!("invalid {field} digest")))?;
    if digest.is_zero() {
        return Err(invalid(&format!("empty {field} digest")));
    }
    Ok(digest)
}

pub(crate) fn run_start_binding(identity: &AgentdIdentity, profile_digest: Digest32) -> Digest32 {
    let mut bytes = b"hepta:agentd:objective-run-start-owner:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    bytes.extend_from_slice(profile_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn open_run_start_journal(
    identity: &AgentdIdentity,
    profile_digest: Digest32,
) -> Result<DurableRunStartJournal, AgentdError> {
    #[cfg(unix)]
    let files = run_start_files::open(&identity.home_root)?;
    #[cfg(unix)]
    let file = files.journal;
    #[cfg(not(unix))]
    let root = identity.home_root.join(RUN_START_DIRECTORY);
    #[cfg(not(unix))]
    let file = {
        prepare_private_directory(&root)?;
        let path = root.join(RUN_START_FILE);
        if path.exists() {
            let metadata = std::fs::symlink_metadata(&path)?;
            if !metadata.is_file() || metadata.file_type().is_symlink() {
                return Err(invalid(
                    "objective run-start journal must be a regular file",
                ));
            }
        }
        let mut options = OpenOptions::new();
        options.read(true).write(true).create(true);
        options.open(path)?
    };
    if file.metadata()?.len() == 0 {
        let journal = DurableRunStartJournal::create(
            file,
            run_start_binding(identity, profile_digest),
            MAX_RUN_START_RECORDS,
        )
        .map_err(store_error)?;
        #[cfg(unix)]
        files.directory.sync_all()?;
        #[cfg(not(unix))]
        sync_run_start_directory(&root)?;
        Ok(journal)
    } else {
        DurableRunStartJournal::recover(
            file,
            run_start_binding(identity, profile_digest),
            MAX_RUN_START_RECORDS,
            RunStartRecovery::Unacknowledged,
        )
        .map_err(store_error)
    }
}

#[cfg(not(unix))]
fn sync_run_start_directory(_path: &Path) -> Result<(), AgentdError> {
    // The selected non-Unix host profile must independently qualify directory-entry
    // durability. The journal file itself is synchronized before this boundary.
    Ok(())
}

#[cfg(not(unix))]
fn prepare_private_directory(path: &Path) -> Result<(), AgentdError> {
    std::fs::create_dir_all(path)?;
    let metadata = std::fs::symlink_metadata(path)?;
    if !metadata.is_dir() || metadata.file_type().is_symlink() {
        return Err(invalid("objective run-start root must be a real directory"));
    }
    Ok(())
}

fn replay_frontier(
    journal: &DurableRunStartJournal,
) -> Result<BTreeMap<(String, u64), u64>, AgentdError> {
    let mut highest: BTreeMap<(String, u64), u64> = BTreeMap::new();
    for (authentication, _) in journal.authentication_records().map_err(store_error)? {
        let key = (
            authentication.issuer_id.to_string(),
            authentication.key_epoch,
        );
        highest
            .entry(key)
            .and_modify(|value| *value = (*value).max(authentication.sequence))
            .or_insert(authentication.sequence);
    }
    Ok(highest)
}

fn require_replay_admission(
    state: &ObjectiveHostState,
    authentication: &RunStartAuthenticationV1,
    run_id: &StableId,
) -> Result<(), AgentdError> {
    let key = (
        authentication.issuer_id.to_string(),
        authentication.key_epoch,
    );
    let Some(highest) = state.highest_sequences.get(&key) else {
        return Ok(());
    };
    if authentication.sequence > *highest {
        return Ok(());
    }
    let exact = state
        .journal
        .authentication_records()
        .map_err(store_error)?
        .into_iter()
        .any(|(record_authentication, record_run_id)| {
            record_authentication == authentication && record_run_id == run_id
        });
    if exact {
        Ok(())
    } else {
        Err(invalid("objective signed sequence was already consumed"))
    }
}

pub(crate) fn authentication_is_current(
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

fn store_error(error: codex_hepta_learning_ledger::RunStartStoreError) -> AgentdError {
    invalid(&format!("objective run-start journal: {error}"))
}

#[cfg(all(test, unix))]
pub(crate) use tests::current_host_with as test_current_host_with;
#[cfg(test)]
pub(crate) use tests::record as test_run_start_record;

#[cfg(test)]
#[path = "objective_runtime_tests.rs"]
mod tests;
