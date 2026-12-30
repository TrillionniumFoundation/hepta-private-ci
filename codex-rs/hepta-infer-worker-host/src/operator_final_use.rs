//! Same-user local issuer; not an independent Observer or third-party authority.
//! Original Pending is durable before signing, Issued before nonce claim/reply.
//! An existing request is never re-signed, even after an unknown effect.

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Mutex;

use codex_app_server_protocol::TurnStartParams;
use codex_app_server_protocol::UserInput;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityFrontierStore;
use codex_hepta_contracts::FileAuthorityFrontierStoreV1;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use codex_hepta_contracts::VerifiedUseToken;
use codex_hepta_infer_worker_host::native_app_server::NativeTurnStartAuthorizationRequestV1;
use codex_hepta_infer_worker_host::native_app_server::TurnStartAuthorityFuture;
use codex_hepta_infer_worker_host::native_app_server::TurnStartAuthorizer;
use codex_hepta_types::Digest32;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use serde::Deserialize;
use serde::Serialize;

use super::operator_action_sample::OperatorResult;
use super::operator_action_sample::PreparedCalibratedTaskV1;
use super::operator_private_storage::PrivateOperatorDirectoryV1;
use super::operator_private_storage::operator_random_32;
use super::operator_runtime_config::OperatorConfigV1;

#[derive(Clone, Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct IssuanceFrontier {
    schema: String,
    verifying_key: [u8; 32],
    control_id: String,
    run_id: String,
    prepared: BTreeMap<String, [u8; 32]>,
    attempts: BTreeMap<String, IssuanceAttempt>,
}

#[derive(Clone, Debug, Eq, PartialEq, Deserialize, Serialize)]
#[serde(tag = "state", rename_all = "snake_case", deny_unknown_fields)]
enum IssuanceAttempt {
    Pending {
        binding: FinalUseBinding,
        nonce: [u8; 32],
    },
    Issued {
        signed: SignedFinalUseGrant,
    },
}

struct IssuerState {
    current: IssuanceFrontier,
    unavailable: bool,
}

/// Only this operator-owned object holds a signing key. The model driver gets
/// a trait port and cannot obtain a key, sign an arbitrary binding, or retry.
pub(crate) struct OperatorFinalUseIssuerV1 {
    signer_id: String,
    signing_key: SigningKey,
    agent_id: String,
    generation: u64,
    model: String,
    provider: String,
    home_digest: Digest32,
    prompts: BTreeMap<String, String>,
    clock: Arc<dyn AuthorityClock>,
    frontier: FileAuthorityFrontierStoreV1<IssuanceFrontier>,
    state: Mutex<IssuerState>,
    authority: FinalUseAuthority,
}

impl OperatorFinalUseIssuerV1 {
    pub(crate) fn initialize(
        config: &OperatorConfigV1,
        tasks: &[PreparedCalibratedTaskV1],
        data: &PrivateOperatorDirectoryV1,
        custody: &PrivateOperatorDirectoryV1,
        clock: Arc<dyn AuthorityClock>,
    ) -> OperatorResult<Self> {
        Self::validate_batch_capacity(config, tasks)?;
        let secret = operator_random_32()?;
        let signing_key = SigningKey::from_bytes(&secret);
        custody.write_new("issuer-secret.key", &secret)?;
        let verifying_key = signing_key.verifying_key().to_bytes();
        let signer_id = format!("local-operator:{}", Digest32::of_bytes(&verifying_key));
        let current = IssuanceFrontier {
            schema: "hepta.operator.final-use-issuance.v1".into(),
            verifying_key,
            control_id: config.control_id.clone(),
            run_id: config.run_id.clone(),
            prepared: tasks
                .iter()
                .map(|task| {
                    (
                        task.request_id().to_string(),
                        Digest32::of_bytes(task.prepared_record_bytes()).into_array(),
                    )
                })
                .collect(),
            attempts: BTreeMap::new(),
        };
        if current.prepared.len() != tasks.len() || !(2..=16).contains(&tasks.len()) {
            return Err("issuer requires the exact finite unique frozen task set".into());
        }
        let frontier = FileAuthorityFrontierStoreV1::create(
            custody.child("issuer-floor")?.descriptor()?,
            signer_id.clone(),
            current.clone(),
        )?;
        let head = FinalUseRevocations {
            authority_epoch: 1,
            revision: 1,
            revoked_grant_ids: BTreeSet::new(),
        };
        let use_frontier = Arc::new(FileAuthorityFrontierStoreV1::create(
            custody.child("final-use-floor")?.descriptor()?,
            signer_id.clone(),
            FinalUseFrontier::for_initial_head(&head)?,
        )?);
        let authority_directory = data.child("final-use-state")?;
        let authority = FinalUseAuthority::open_state_dir_with_trust(
            authority_directory.path(),
            signer_id.clone(),
            verifying_key,
            head,
            clock.clone(),
            use_frontier,
        )?;
        let home = config.expected_runtime_home.canonicalize()?;
        if home != config.expected_runtime_home {
            return Err("expected runtime home is not canonical".into());
        }
        Ok(Self {
            signer_id,
            signing_key,
            agent_id: config.agent_id.clone(),
            generation: config.generation,
            model: config.model.clone(),
            provider: config.model_provider.clone(),
            home_digest: Digest32::of_bytes(
                home.to_str().ok_or("runtime home is not UTF-8")?.as_bytes(),
            ),
            prompts: tasks
                .iter()
                .map(|task| (task.request_id().to_string(), task.prompt().into()))
                .collect(),
            clock,
            frontier,
            state: Mutex::new(IssuerState {
                current,
                unavailable: false,
            }),
            authority,
        })
    }

    pub(crate) fn validate_batch_capacity(
        config: &OperatorConfigV1,
        tasks: &[PreparedCalibratedTaskV1],
    ) -> OperatorResult<()> {
        // Serialization-only upper bounds, never persisted or verified as a
        // real grant. All fixed-width bytes take their longest JSON form.
        let signer_id = format!("local-operator:{}", "f".repeat(64));
        let attempts = tasks
            .iter()
            .map(|task| {
                let grant = FinalUseGrant {
                    schema_version: 1,
                    signer_id: signer_id.clone(),
                    authority_epoch: 1,
                    grant_id: format!("local-grant:{}", "f".repeat(64)),
                    nonce: [u8::MAX; 32],
                    binding: FinalUseBinding {
                        subject_id: config.agent_id.clone(),
                        destination_id: format!("codex-app-server:{}", u64::MAX),
                        request_sha256: [u8::MAX; 32],
                        scope_sha256: [u8::MAX; 32],
                        payload_sha256: [u8::MAX; 32],
                    },
                    not_before_unix_ms: u64::MAX - 30_000,
                    expires_at_unix_ms: u64::MAX,
                };
                (
                    task.request_id().to_string(),
                    IssuanceAttempt::Issued {
                        signed: SignedFinalUseGrant {
                            grant,
                            signature: vec![u8::MAX; 64],
                        },
                    },
                )
            })
            .collect();
        let bound = IssuanceFrontier {
            schema: "hepta.operator.final-use-issuance.v1".into(),
            verifying_key: [u8::MAX; 32],
            control_id: config.control_id.clone(),
            run_id: config.run_id.clone(),
            prepared: tasks
                .iter()
                .map(|task| (task.request_id().to_string(), [u8::MAX; 32]))
                .collect(),
            attempts,
        };
        FileAuthorityFrontierStoreV1::validate_record_capacity(&signer_id, &bound).map_err(|_| {
            "entire frozen issuance batch exceeds the original frontier record capacity".into()
        })
    }

    fn claim_original(
        &self,
        request: NativeTurnStartAuthorizationRequestV1<'_>,
    ) -> OperatorResult<VerifiedUseToken> {
        let original = request
            .intent()
            .app_server_binding
            .as_ref()
            .ok_or("native endpoint binding missing")?;
        let id = original.client_user_message_id.as_str();
        let prompt = self
            .prompts
            .get(id)
            .ok_or("task was not frozen before dispatch")?;
        let expected_params = TurnStartParams {
            thread_id: request.params().thread_id.clone(),
            client_user_message_id: Some(id.into()),
            input: vec![UserInput::Text {
                text: prompt.clone(),
                text_elements: Vec::new(),
            }],
            environments: Some(Vec::new()),
            ..Default::default()
        };
        if request.agent_id().as_str() != self.agent_id
            || original.agent_generation.get() != self.generation
            || request.model() != self.model
            || request.model_provider() != self.provider
            || original.codex_home_digest != self.home_digest
            || serde_json::to_vec(request.params())? != serde_json::to_vec(&expected_params)?
        {
            return Err("actual native payload or endpoint differs from the frozen task".into());
        }
        let mut state = self
            .state
            .lock()
            .map_err(|_| "operator issuer mutex unavailable")?;
        if state.unavailable || state.current.attempts.contains_key(id) {
            return Err("original issuance is unavailable or already attempted; query only".into());
        }
        let now = self.clock.now_unix_ms()?;
        let expires = now
            .checked_add(30_000)
            .ok_or("FinalUse time overflow")?
            .min(request.intent().deadline_ms);
        if expires <= now {
            return Err("original native deadline already elapsed".into());
        }
        let nonce = operator_random_32()?;
        let mut pending = state.current.clone();
        pending.attempts.insert(
            id.into(),
            IssuanceAttempt::Pending {
                binding: request.binding().clone(),
                nonce,
            },
        );
        // Unknown CAS or subsequent claim permanently fences this live owner.
        state.unavailable = true;
        self.frontier
            .compare_and_set(&self.signer_id, &state.current, &pending)?;
        state.current = pending;
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: self.signer_id.clone(),
            authority_epoch: 1,
            grant_id: format!("local-grant:{}", Digest32::of_bytes(id.as_bytes())),
            nonce,
            binding: request.binding().clone(),
            not_before_unix_ms: now,
            expires_at_unix_ms: expires,
        };
        let signed = SignedFinalUseGrant {
            signature: self
                .signing_key
                .sign(&grant.signing_bytes()?)
                .to_bytes()
                .to_vec(),
            grant,
        };
        let mut issued = state.current.clone();
        issued.attempts.insert(
            id.into(),
            IssuanceAttempt::Issued {
                signed: signed.clone(),
            },
        );
        self.frontier
            .compare_and_set(&self.signer_id, &state.current, &issued)?;
        state.current = issued;
        let token = self.authority.claim(&signed, request.binding())?;
        state.unavailable = false;
        Ok(token)
    }

    pub(crate) fn receipt_bytes(&self) -> OperatorResult<Vec<u8>> {
        let state = self
            .state
            .lock()
            .map_err(|_| "operator issuer mutex unavailable")?;
        let frontier = self.authority.frontier();
        Ok(serde_json::to_vec(&serde_json::json!({
            "original_issuance":state.current,
            "issuer_unavailable":state.unavailable,
            "final_use_frontier":frontier.as_ref().ok(),
            "final_use_frontier_error":frontier.err().map(|error| error.to_string()),
        }))?)
    }
}

impl TurnStartAuthorizer for OperatorFinalUseIssuerV1 {
    fn claim<'a>(&'a self, _binding: FinalUseBinding) -> TurnStartAuthorityFuture<'a> {
        Box::pin(async {
            Err(
                "local operator requires the original typed native task, not a digest-only claim"
                    .into(),
            )
        })
    }

    fn claim_native_turn_start<'a>(
        &'a self,
        request: NativeTurnStartAuthorizationRequestV1<'a>,
    ) -> TurnStartAuthorityFuture<'a> {
        Box::pin(async move { self.claim_original(request) })
    }
}
