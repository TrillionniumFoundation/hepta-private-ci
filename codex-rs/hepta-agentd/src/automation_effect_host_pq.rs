//! Ordinary effect composition. Public keys and signed feeds come from the
//! operator; this host creates neither a root nor an external frontier.
use super::pon_adapter::PonLocalProviderEffectAdapter;
use super::pon_config::verify_pinned_binary;
use super::pon_observation::lower_hex_64;
use super::*;
use crate::pq_final_use::PqDispatchLease;
use crate::pq_final_use::PqFinalUseConfig;
use crate::pq_final_use::PqFinalUseGate;
use codex_hepta_contracts::FinalUseAuthenticationProfile;
use codex_hepta_contracts::FinalUseBinding;
#[cfg(test)]
use codex_hepta_contracts::FinalUseFrontier;
use codex_hepta_contracts::PqAuthorityTrustKey;
#[cfg(test)]
use codex_hepta_contracts::SignedFinalUseRevocationUpdate;
use codex_hepta_contracts::authority_trust_unix::UnixPqTrustEndpointConfig;
use codex_hepta_contracts::pq_auth::PqNativeVerifier;
use serde::Serialize;
use serde_json::Value;
use std::collections::BTreeSet;

#[path = "automation_effect_host_pq_policy.rs"]
mod policy;
use policy::authenticate_recovery_policies;

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct HostV4 {
    schema_version: u32,
    authentication_profile: FinalUseAuthenticationProfile,
    agent_id: String,
    spawn_generation: u64,
    provider_scope: String,
    destination_id: String,
    final_use_scope_sha256: String,
    contract_id: String,
    contract_authority_epoch: u64,
    contract_root: PqAuthorityTrustKey,
    contract_signature: Vec<u8>,
    provider: ProviderV4,
    authority: AuthorityV4,
    #[serde(default)]
    recovery_provider_policies: Vec<RecoveryPolicyRef>,
}

#[derive(Clone, Debug, Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
struct RecoveryPolicyRef {
    path: PathBuf,
    sha256: Sha256Digest,
}

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
struct AuthorityV4 {
    signer_id: String,
    issuer_keys: Vec<PqAuthorityTrustKey>,
    head: FinalUseRevocations,
    revocation_distributor_id: String,
    revocation_keys: Vec<PqAuthorityTrustKey>,
    signed_revocations_file: PathBuf,
    external_clock: UnixPqTrustEndpointConfig,
    external_frontier: UnixPqTrustEndpointConfig,
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
enum ProviderV4 {
    Http {
        dispatch_url: String,
        lookup_url_template: String,
        headers: BTreeMap<String, String>,
        timeout_ms: u64,
    },
    Pon {
        chain_binary: PathBuf,
        chain_binary_sha256: String,
        chain_store: PathBuf,
        chain_state_backend: String,
        chain_genesis_time: u64,
        chain_evaluation_policy: String,
        chain_task_profile: String,
        chain_model_profile: String,
        chain_workers: u64,
        chain_min_confirmation_depth: u64,
        chain_min_confirmation_work_depth_hex: String,
        timeout_ms: u64,
    },
}

pub(super) struct PqEffectRuntime {
    gate: Arc<PqFinalUseGate>,
    pub(super) spawn_generation: u64,
    recovery_scopes: Vec<Sha256Digest>,
    refresh: Arc<Mutex<()>>,
}

fn invalid(message: impl ToString) -> AgentdError {
    AgentdError::Invalid(format!("PQ automation effect: {}", message.to_string()))
}

fn endpoint_policy(value: &UnixPqTrustEndpointConfig) -> Value {
    serde_json::json!({
        "socket_path":value.socket_path,"peer_uid":value.peer_uid,
        "service_id":value.service_id,"key_generation":value.key_generation,
        "public_key_id":value.public_key_id,"public_key_spki":value.public_key_spki,
        "timeout_ms":value.timeout_ms,
    })
}

pub(super) fn open(
    identity: &AgentdIdentity,
    bytes: &[u8],
) -> Result<AgentdAutomationEffectHost, AgentdError> {
    if bytes.is_empty() || bytes.len() > 256 * 1024 {
        return Err(invalid("host policy is empty or too large"));
    }
    let value: Value = serde_json::from_slice(bytes)?;
    if value.get("schema_version").and_then(Value::as_u64) != Some(4) {
        return Err(invalid("explicit PQ host schema 4 required"));
    }
    let config: HostV4 = serde_json::from_slice(bytes)?;
    let scope = config.validate(identity)?;
    let adapter = match &config.provider {
        ProviderV4::Http {
            dispatch_url,
            lookup_url_template,
            headers,
            timeout_ms,
        } => {
            if headers.len() > MAX_PROVIDER_HEADERS || !(1..=30_000).contains(timeout_ms) {
                return Err(invalid("original HTTP header and timeout limits required"));
            }
            let mut values = HeaderMap::new();
            for (name, value) in headers {
                values.append(
                    HeaderName::from_bytes(name.as_bytes()).map_err(invalid)?,
                    HeaderValue::from_str(value).map_err(invalid)?,
                );
            }
            let mut http = HttpProviderEffectConfig {
                dispatch_url: dispatch_url.clone(),
                lookup_url_template: lookup_url_template.clone(),
                headers: values,
                timeout: Duration::from_millis(*timeout_ms),
                contract_id: config.contract_id.clone(),
                attestation: None,
            };
            let digest = http.contract_sha256().map_err(invalid)?;
            http.attestation = Some(attestation(&config, &digest, &scope)?);
            AgentdProviderEffectAdapter::Http(
                HttpProviderEffectAdapter::new(http).map_err(invalid)?,
            )
        }
        ProviderV4::Pon {
            chain_binary,
            chain_binary_sha256,
            chain_store,
            chain_state_backend,
            chain_genesis_time,
            chain_evaluation_policy,
            chain_task_profile,
            chain_model_profile,
            chain_workers,
            chain_min_confirmation_depth,
            chain_min_confirmation_work_depth_hex,
            timeout_ms,
        } => {
            for (label, value) in [
                ("evaluation policy", chain_evaluation_policy),
                ("task profile", chain_task_profile),
                ("model profile", chain_model_profile),
            ] {
                validate_host_identifier(label, value)?;
            }
            if !matches!(
                chain_state_backend.as_str(),
                "legacy-v2" | "authenticated-v1"
            ) || *chain_genesis_time == 0
                || !(1..=64).contains(chain_workers)
                || !(1..=4096).contains(chain_min_confirmation_depth)
                || !lower_hex_64(chain_min_confirmation_work_depth_hex)
                || chain_min_confirmation_work_depth_hex
                    .bytes()
                    .all(|b| b == b'0')
                || !(1..=30_000).contains(timeout_ms)
            {
                return Err(invalid("original PoN limits required"));
            }
            let binary_digest =
                Sha256Digest::parse(chain_binary_sha256.clone()).map_err(invalid)?;
            verify_pinned_binary(chain_binary, &binary_digest)?;
            let pon = PonLocalProviderEffectAdapter {
                binary: chain_binary.clone(),
                binary_sha256: binary_digest,
                store: chain_store.clone(),
                state_backend: chain_state_backend.clone(),
                genesis_time: *chain_genesis_time,
                evaluation_policy: chain_evaluation_policy.clone(),
                task_profile: chain_task_profile.clone(),
                model_profile: chain_model_profile.clone(),
                workers: *chain_workers,
                min_confirmation_depth: *chain_min_confirmation_depth,
                min_confirmation_work_depth_hex: chain_min_confirmation_work_depth_hex.clone(),
                timeout: Duration::from_millis(*timeout_ms),
            };
            pon.validate_paths()
                .map_err(|()| invalid("canonical existing PoN store required"))?;
            let mut raw = b"hepta.agentd.pon-provider-contract.pq.v3\0".to_vec();
            raw.extend(serde_json::to_vec(&config.provider)?);
            let digest = Sha256Digest::for_bytes(&raw);
            attestation(&config, &digest, &scope)?;
            AgentdProviderEffectAdapter::Pon(pon)
        }
    };
    let recovery_scopes = authenticate_recovery_policies(&config)?;
    let a = config.authority;
    let root = identity
        .layout
        .automation_root()
        .join("final-use-authority-pq-v2");
    let feed_path = a.signed_revocations_file.clone();
    let (authority, gate) = PqFinalUseConfig {
        signer_id: a.signer_id,
        issuer_keys: a.issuer_keys,
        head: a.head,
        revocation_distributor_id: a.revocation_distributor_id,
        revocation_keys: a.revocation_keys,
        signed_revocations_file: a.signed_revocations_file,
        external_clock: a.external_clock,
        external_frontier: a.external_frontier,
    }
    .open_ordinary(&root, &[&config.contract_root])
    .map_err(invalid)?;
    let gate = Arc::new(gate);
    let refresh = Arc::new(Mutex::new(()));
    let runtime = Arc::new(PqEffectRuntime {
        gate: Arc::clone(&gate),
        spawn_generation: config.spawn_generation,
        recovery_scopes,
        refresh: Arc::clone(&refresh),
    });
    gate.refresh(&authority, &feed_path).map_err(invalid)?;
    Ok(AgentdAutomationEffectHost {
        agent_id: identity.agent_id.clone(),
        provider_scope: config.provider_scope,
        destination_id: config.destination_id,
        final_use_scope_digest: scope,
        authority,
        revocations_file: feed_path,
        revocation_refresh: refresh,
        pq_gate: Some(gate),
        #[cfg(all(test, unix))]
        retain_predispatch_fixture: false,
        adapter: EffectProvider::Adapter(adapter),
        pq: Some(runtime),
    })
}

fn attestation(
    config: &HostV4,
    digest: &Sha256Digest,
    scope: &Sha256Digest,
) -> Result<HttpProviderEffectContractAttestation, AgentdError> {
    let proof = HttpProviderEffectContractAttestation::verify_pq_signed(
        &config.contract_id,
        digest.clone(),
        config.contract_authority_epoch,
        scope,
        &config.contract_signature,
        &config.contract_root,
    )
    .map_err(invalid)?;
    if proof.authentication_profile() != FinalUseAuthenticationProfile::MlDsa65V2 {
        return Err(invalid("classical contract cannot enter PQ host"));
    }
    Ok(proof)
}

impl PqEffectRuntime {
    #[cfg(test)]
    pub(super) fn refresh(
        &self,
        authority: &FinalUseAuthority,
        path: &Path,
    ) -> Result<(), AgentdError> {
        let _refresh = self
            .refresh
            .lock()
            .map_err(|_| invalid("revocation refresh lock poisoned"))?;
        self.gate.refresh(authority, path).map_err(invalid)
    }

    #[cfg(test)]
    pub(super) fn validate_grant(
        &self,
        authority: &FinalUseAuthority,
        path: &Path,
        grant: &SignedFinalUseGrant,
    ) -> Result<(), AgentdError> {
        self.authenticate_grant(authority, path, grant).map(|_| ())
    }

    pub(super) fn authenticate_grant(
        &self,
        authority: &FinalUseAuthority,
        path: &Path,
        grant: &SignedFinalUseGrant,
    ) -> Result<PqDispatchLease, AgentdError> {
        let _refresh = self
            .refresh
            .lock()
            .map_err(|_| invalid("revocation refresh lock poisoned"))?;
        let lease = self
            .gate
            .authenticate(authority, path, grant)
            .map_err(invalid)?;
        lease.check().map_err(invalid)?;
        Ok(lease)
    }
}

pub(super) fn verify_pending_binding(
    host: &AgentdAutomationEffectHost,
    pending: &AuthorizedEffectPending,
) -> Result<(), AgentdError> {
    let runtime = host
        .pq
        .as_ref()
        .ok_or_else(|| invalid("PQ recovery owner required"))?;
    for scope in std::iter::once(&host.final_use_scope_digest).chain(&runtime.recovery_scopes) {
        let binding = FinalUseBinding {
            subject_id: host.agent_id.to_string(),
            destination_id: host.destination_id.clone(),
            request_sha256: decode_hex_array(
                pending.intent_digest.as_str(),
                "pending intent digest",
            )?,
            scope_sha256: decode_hex_array(scope.as_str(), "PQ owner scope")?,
            payload_sha256: decode_hex_array(
                pending.payload_digest.as_str(),
                "pending payload digest",
            )?,
        };
        if Sha256Digest::for_bytes(&serde_json::to_vec(&binding)?) == pending.binding_digest {
            return Ok(());
        }
    }
    Err(invalid(
        "pending effect requires its original signed provider policy",
    ))
}

#[cfg(all(test, target_os = "linux"))]
#[path = "automation_effect_host_pq_tests.rs"]
#[allow(
    clippy::expect_used,
    clippy::unwrap_used,
    reason = "retained native composition fixtures fail immediately on invalid setup"
)]
mod tests;
