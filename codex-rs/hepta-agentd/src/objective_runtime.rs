//! Signed production objective admission and durable immutable run publication.
//!
//! This path compiles no free text. A registered AuthBus issuer signs one
//! structured objective envelope; Agentd selects a frozen owner-local profile,
//! authenticates the issuer, derives its own generation/fence, atomically
//! persists the publication, and only then exposes the run snapshot to the
//! ephemeral runtime coordinator. No effect authority is granted here.

use std::collections::BTreeMap;
use std::fs::OpenOptions;
use std::path::Path;
use std::str::FromStr;
use std::sync::Mutex;

use codex_hepta_authbus::Error as AuthBusError;
use codex_hepta_authbus::SignedMessage;
use codex_hepta_authbus::SignedMessageClaims;
use codex_hepta_learning_ledger::DurableRunStartJournal;
use codex_hepta_learning_ledger::RunStartAppendDisposition;
use codex_hepta_learning_ledger::RunStartAuthenticationV1;
use codex_hepta_learning_ledger::RunStartObjectiveDispositionV1;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_learning_ledger::RunStartRecovery;
use codex_hepta_objective::ObjectiveAdmissionProfileV1;
use codex_hepta_objective::decode_admission_profile_json_v1;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdState;
use crate::AuthBusObjectiveBody;
use crate::AuthBusObjectiveIngress;
use crate::ObjectiveRunAdmission;
use crate::authbus_ingress;
use crate::authbus_trust::TextTrust;
use crate::authbus_trust::invalid;
use crate::authbus_trust::read_private_owner_file;

const PRODUCT_SOURCE_JSON_BYTES: usize = 32 * 1024;
const PRODUCT_BODY_JSON_BYTES: usize = 48 * 1024;
const MAX_RUN_START_RECORDS: usize = 4_096;
const RUN_START_DIRECTORY: &str = "objective-run-start-v1";
const RUN_START_FILE: &str = "journal.bin";

#[path = "objective_input.rs"]
mod input;
pub use input::AgentdObjectiveInputOwnerV1;
pub use input::AgentdObservedCanonicalHandoffV1;
pub use input::AgentdObservedObjectiveInputV1;
pub use input::ObjectiveInputCapacityV1;

#[path = "objective_canonical_input.rs"]
mod canonical_input;
pub use canonical_input::AgentdPublishedObjectiveInputV1;
pub(crate) use canonical_input::AgentdPublishedObjectiveWorkV1;

#[path = "objective_publication.rs"]
mod publication;
pub(crate) use publication::ObjectivePublicationResult;

#[path = "objective_output_publication.rs"]
mod output_publication;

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
}

struct ObjectiveHostState {
    journal: DurableRunStartJournal,
    highest_sequences: BTreeMap<(String, u64), u64>,
}

impl ObjectiveRuntimeHost {
    pub(crate) fn open(
        identity: &AgentdIdentity,
        profile_file: &Path,
    ) -> Result<Self, AgentdError> {
        let bytes = read_private_owner_file(profile_file, identity, 262_144)?;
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
            }),
        })
    }

    pub(crate) async fn reconcile(
        &self,
        agentd: &AgentdState,
        current_generation: u64,
        now_ms: u64,
    ) -> Result<(), AgentdError> {
        // Historical possible dispatch is projected before live admission or
        // new-generation checks. This read-only recovery never queues a turn.
        let historical = {
            let state = self.state.lock().map_err(|_| {
                AgentdError::Protocol("objective runtime mutex is poisoned".to_string())
            })?;
            agentd.canonical_prompt_recovery_candidates(&state.journal)?
        };
        agentd.recover_canonical_prompt_runs(historical).await?;
        // Startup attaches the durable service before App Server readiness.
        // Runtime projection is deferred until the daemon owner admits runs.
        if !agentd.automation_admission_ready()? {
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
                // A missing composition must not bypass Production through
                // startup replay. Admission and recovery use the same profile.
                agentd.require_intuition_host_configuration()?;
                if agentd.canonical_intelligence_enabled()
                    || agentd.intuition_policy.get().is_some()
                    || agentd.intelligence_product.get().is_some()
                    || agentd.intelligence_invocation.get().is_some()
                {
                    // A RunStart publication predates the seven-owner handoff.
                    // Canonical durable dispatches were observed above. A
                    // publication alone still cannot authorize another turn or
                    // silently enter the compatibility path.
                    continue;
                }
                agentd.start_current_run_start(&state.journal, &record.snapshot.run_id)?;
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
        let publication = match self.publish(agentd, request, current_generation)? {
            ObjectivePublicationResult::Published(publication) => publication,
            ObjectivePublicationResult::Conflict {
                run_id,
                conflict_digest,
            } => {
                return Ok(ObjectiveStartResult::Conflict {
                    run_id,
                    conflict_digest,
                });
            }
        };

        // The durable RunStart writer is the sole first-publication boundary.
        // Replaying it cannot prove that an earlier Core turn was never queued
        // or sent. Refuse a second physical turn before repeating any canonical
        // policy work; preserve the real immutable publication in the response.
        if agentd.objective_memory_turn_route.get().is_some()
            && publication.record.disposition == RunStartObjectiveDispositionV1::Compiled
            && publication.published.publication.disposition != RunStartAppendDisposition::Appended
        {
            return Ok(ObjectiveStartResult::Admitted(
                publication.into_admission("canonical_memory_replay_refused"),
            ));
        }

        let disposition = match publication.record.disposition {
            RunStartObjectiveDispositionV1::Compiled => {
                match agentd
                    .start_canonical_intelligence(&AgentdPublishedObjectiveInputV1 {
                        record: &publication.record,
                        source: &publication.source,
                        profile: &self.profile,
                        context: &publication.context,
                        publication: &publication.published.publication,
                        compiled: &publication.published.objective,
                        prompt_owner: &agentd.prompt_pipeline,
                        memory_owner: agentd.objective_candidate_state.get(),
                    })
                    .await?
                {
                    Some(admission) => {
                        // The same owner joins the original publication to the
                        // actual admitted snapshot/context. Optional observation
                        // failure cannot erase an already-committed policy receipt.
                        if let Some(owner) = agentd.objective_input_owner.get()
                            && let Err(error) = owner.observe_canonical_handoff(
                                agentd.identity(),
                                &publication.record,
                                &publication.published.publication,
                                &admission,
                            )
                        {
                            tracing::warn!(
                                run_id = %publication.record.snapshot.run_id, %error,
                                "optional canonical handoff observation refused"
                            );
                        }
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
                        agentd.start_current_run_start_record(&publication.record)?;
                        "compiled"
                    }
                }
            }
            RunStartObjectiveDispositionV1::ExplicitAbstain => "explicit_abstain",
        };

        Ok(ObjectiveStartResult::Admitted(
            publication.into_admission(disposition),
        ))
    }
}

/// The final canonical decision can abstain or defer an already compiled objective.
fn permits_frozen_credit_preview(disposition: &str) -> bool {
    matches!(
        disposition,
        "compiled" | "canonical_ready" | "canonical_memory_turn_admitted"
    )
}

fn objective_payload(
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

fn objective_scope(identity: &AgentdIdentity) -> Digest32 {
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

fn parse_digest(value: &str, field: &'static str) -> Result<Digest32, AgentdError> {
    let digest =
        Digest32::from_str(value).map_err(|_| invalid(&format!("invalid {field} digest")))?;
    if digest.is_zero() {
        return Err(invalid(&format!("empty {field} digest")));
    }
    Ok(digest)
}

fn run_start_binding(identity: &AgentdIdentity, profile_digest: Digest32) -> Digest32 {
    let mut bytes = b"hepta:agentd:objective-run-start-owner:v1\0".to_vec();
    bytes.extend_from_slice(identity.agent_id.as_str().as_bytes());
    bytes.extend_from_slice(profile_digest.as_array());
    Digest32::of_bytes(&bytes)
}

fn open_run_start_journal(
    identity: &AgentdIdentity,
    profile_digest: Digest32,
) -> Result<DurableRunStartJournal, AgentdError> {
    let root = identity.home_root.join(RUN_START_DIRECTORY);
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
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    let file = options.open(path)?;
    if file.metadata()?.len() == 0 {
        let journal = DurableRunStartJournal::create(
            file,
            run_start_binding(identity, profile_digest),
            MAX_RUN_START_RECORDS,
        )
        .map_err(store_error)?;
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

#[cfg(unix)]
fn sync_run_start_directory(path: &Path) -> Result<(), AgentdError> {
    std::fs::File::open(path)?.sync_all()?;
    Ok(())
}

#[cfg(not(unix))]
fn sync_run_start_directory(_path: &Path) -> Result<(), AgentdError> {
    // The selected non-Unix host profile must independently qualify directory-entry
    // durability. The journal file itself is synchronized before this boundary.
    Ok(())
}

fn prepare_private_directory(path: &Path) -> Result<(), AgentdError> {
    std::fs::create_dir_all(path)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o700))?;
    }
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
        signature: auth.signature,
    };
    match message.authenticate(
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

#[cfg(test)]
pub(crate) use tests::record as test_run_start_record;

#[cfg(test)]
#[path = "objective_runtime_tests.rs"]
mod tests;
