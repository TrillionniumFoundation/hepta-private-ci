//! Protected, signed provider selection. V1 HTTP decoding keeps its original shape.
use super::AUTOMATION_EFFECT_HOST_SCHEMA_VERSION;
use super::AgentdAutomationEffectHost;
use super::AutomationEffectHostFileV1;
use super::decode_hex_array;
use super::pon_chain::lower_hex_64;
use super::pon_executable;
use super::pon_provider::AgentdProviderEffectAdapter;
use super::pon_provider::PonLocalProviderEffectAdapter;
use super::read_revocations_file;
use super::validate_host_identifier;
use crate::AgentdError;
use crate::AgentdIdentity;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::Sha256Digest;
use codex_model_provider::HttpProviderEffectContractAttestation;
use serde::Deserialize;
use std::fs;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

const AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION: u32 = 3;
const PON_PROVIDER_KIND: &str = "trillionnium-pon-local-v1";

#[derive(Clone, Debug, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct AutomationEffectHostFileV3 {
    schema_version: u32,
    provider_kind: String,
    provider_scope: String,
    destination_id: String,
    final_use_scope_sha256: String,
    chain_binary: PathBuf,
    chain_binary_sha256: String,
    chain_store: PathBuf,
    #[serde(default)]
    pon_packet_root: Option<PathBuf>,
    chain_state_backend: String,
    chain_genesis_time: u64,
    chain_evaluation_policy: String,
    chain_task_profile: String,
    chain_model_profile: String,
    chain_workers: u64,
    chain_min_confirmation_depth: u64,
    chain_min_confirmation_work_depth_hex: String,
    timeout_ms: u64,
    contract_id: String,
    contract_sha256: String,
    contract_authority_epoch: u64,
    contract_signature_hex: String,
    contract_verifying_key_hex: String,
    final_use_signer_id: String,
    final_use_verifying_key_hex: String,
    final_use_revocations_file: PathBuf,
}

pub(super) enum AutomationEffectHostFile {
    #[cfg(test)]
    Hcsn(super::hcsn::HcsnHostFileV2),
    Http(AutomationEffectHostFileV1),
    Pon(AutomationEffectHostFileV3),
}

pub(super) fn decode(bytes: &[u8]) -> Result<AutomationEffectHostFile, AgentdError> {
    #[derive(Deserialize)]
    struct Version {
        schema_version: u32,
    }
    // Decode the original bytes again, rather than a Value that would discard
    // duplicate fields before the strict per-version decoder sees them.
    let version: Version = serde_json::from_slice(bytes)?;
    match version.schema_version {
        #[cfg(test)]
        2 => Ok(AutomationEffectHostFile::Hcsn(serde_json::from_slice(
            bytes,
        )?)),
        AUTOMATION_EFFECT_HOST_SCHEMA_VERSION => Ok(AutomationEffectHostFile::Http(
            serde_json::from_slice(bytes)?,
        )),
        AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION => Ok(AutomationEffectHostFile::Pon(
            serde_json::from_slice(bytes)?,
        )),
        _ => Err(AgentdError::Invalid(
            "unsupported automation effect host schema".to_string(),
        )),
    }
}

pub(super) fn open(
    identity: &AgentdIdentity,
    config: AutomationEffectHostFileV3,
) -> Result<AgentdAutomationEffectHost, AgentdError> {
    if config.schema_version != AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION
        || config.provider_kind != PON_PROVIDER_KIND
    {
        return Err(AgentdError::Invalid(
            "unsupported PoN automation effect host schema".to_string(),
        ));
    }
    validate_host_identifier("provider_scope", &config.provider_scope)?;
    validate_host_identifier("destination_id", &config.destination_id)?;
    validate_host_identifier("chain_evaluation_policy", &config.chain_evaluation_policy)?;
    validate_host_identifier("chain_task_profile", &config.chain_task_profile)?;
    validate_host_identifier("chain_model_profile", &config.chain_model_profile)?;
    if !matches!(
        config.chain_state_backend.as_str(),
        "legacy-v2" | "authenticated-v1"
    ) || config.chain_genesis_time == 0
        || !(1..=64).contains(&config.chain_workers)
        || !(1..=4096).contains(&config.chain_min_confirmation_depth)
        || !lower_hex_64(&config.chain_min_confirmation_work_depth_hex)
        || config
            .chain_min_confirmation_work_depth_hex
            .bytes()
            .all(|byte| byte == b'0')
        || config.timeout_ms == 0
        || config.timeout_ms > 30_000
    {
        return Err(AgentdError::Invalid(
            "PoN automation effect host limits are invalid".to_string(),
        ));
    }
    let final_use_scope_digest =
        Sha256Digest::parse(config.final_use_scope_sha256.clone()).map_err(AgentdError::Invalid)?;
    let binary_digest =
        Sha256Digest::parse(config.chain_binary_sha256.clone()).map_err(AgentdError::Invalid)?;
    let deadline = Instant::now()
        .checked_add(Duration::from_millis(config.timeout_ms))
        .ok_or_else(|| AgentdError::Invalid("PoN verification deadline overflow".to_string()))?;
    pon_executable::PinnedExecutable::prepare(
        &config.chain_binary,
        binary_digest.as_str(),
        deadline,
    )
    .map_err(|_| {
        AgentdError::Invalid(
            "PoN binary cannot be pinned as a sealed native executable".to_string(),
        )
    })?;
    if !config.chain_store.is_absolute()
        || config.chain_store.canonicalize()? != config.chain_store
        || !config.chain_store.join("native.sqlite").is_file()
    {
        return Err(AgentdError::Invalid(
            "PoN store must be an existing canonical Node namespace".to_string(),
        ));
    }
    let declared_contract_digest =
        Sha256Digest::parse(config.contract_sha256.clone()).map_err(AgentdError::Invalid)?;
    if pon_contract_digest(&config)? != declared_contract_digest {
        return Err(AgentdError::Invalid(
            "PoN provider contract digest mismatch".to_string(),
        ));
    }
    let contract_signature =
        decode_hex_array::<64>(&config.contract_signature_hex, "contract_signature_hex")?;
    let contract_verifying_key = decode_hex_array::<32>(
        &config.contract_verifying_key_hex,
        "contract_verifying_key_hex",
    )?;
    HttpProviderEffectContractAttestation::verify_signed(
        config.contract_id.clone(),
        declared_contract_digest,
        config.contract_authority_epoch,
        &contract_signature,
        &contract_verifying_key,
    )
    .map_err(AgentdError::Invalid)?;

    // The descriptor and its filesystem identity are trusted only after the
    // optional root path has been covered by the verified provider contract.
    let pon_packet_root = config
        .pon_packet_root
        .as_deref()
        .map(|path| super::pon_packet_root::PonPacketRoot::open(path, identity))
        .transpose()?;
    let adapter = PonLocalProviderEffectAdapter {
        binary: config.chain_binary,
        binary_sha256: binary_digest,
        store: config.chain_store,
        state_backend: config.chain_state_backend,
        genesis_time: config.chain_genesis_time,
        evaluation_policy: config.chain_evaluation_policy,
        task_profile: config.chain_task_profile,
        model_profile: config.chain_model_profile,
        workers: config.chain_workers,
        min_confirmation_depth: config.chain_min_confirmation_depth,
        min_confirmation_work_depth_hex: config.chain_min_confirmation_work_depth_hex,
        timeout: Duration::from_millis(config.timeout_ms),
    };
    adapter.validate_paths().map_err(|_| {
        AgentdError::Invalid("PoN store must retain a canonical native database".to_string())
    })?;

    if !config.final_use_revocations_file.is_absolute() {
        return Err(AgentdError::Invalid(
            "final_use_revocations_file must be absolute".to_string(),
        ));
    }
    let initial_revocations = read_revocations_file(&config.final_use_revocations_file)?;
    let final_use_verifying_key = decode_hex_array::<32>(
        &config.final_use_verifying_key_hex,
        "final_use_verifying_key_hex",
    )?;
    let authority_root = identity
        .layout
        .automation_root()
        .join("final-use-authority");
    fs::create_dir_all(&authority_root)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&authority_root, fs::Permissions::from_mode(0o700))?;
    }
    let authority = FinalUseAuthority::open_state_dir(
        &authority_root,
        config.final_use_signer_id,
        final_use_verifying_key,
        initial_revocations,
    )
    .map_err(|error| {
        AgentdError::Protocol(format!(
            "open automation final-use authority state: {error}"
        ))
    })?;
    Ok(AgentdAutomationEffectHost {
        agent_id: identity.agent_id.clone(),
        provider_scope: config.provider_scope,
        destination_id: config.destination_id,
        final_use_scope_digest,
        authority,
        revocations_file: config.final_use_revocations_file,
        revocation_refresh: Arc::new(Mutex::new(())),
        adapter: AgentdProviderEffectAdapter::Pon(adapter),
        #[cfg(test)]
        observation_read_pause: None,
        pon_packet_root,
    })
}

pub(super) fn pon_contract_digest(
    config: &AutomationEffectHostFileV3,
) -> Result<Sha256Digest, AgentdError> {
    let mut value = serde_json::json!({
        "schema":"hepta-agentd-pon-provider-contract-v2",
        "provider_kind":config.provider_kind,
        "provider_scope":config.provider_scope,
        "destination_id":config.destination_id,
        "chain_binary":config.chain_binary,
        "chain_binary_sha256":config.chain_binary_sha256,
        "chain_store":config.chain_store,
        "chain_state_backend":config.chain_state_backend,
        "chain_genesis_time":config.chain_genesis_time,
        "chain_evaluation_policy":config.chain_evaluation_policy,
        "chain_task_profile":config.chain_task_profile,
        "chain_model_profile":config.chain_model_profile,
        "chain_workers":config.chain_workers,
        "chain_min_confirmation_depth":config.chain_min_confirmation_depth,
        "chain_min_confirmation_work_depth_hex":config.chain_min_confirmation_work_depth_hex,
        "timeout_ms":config.timeout_ms,
    });
    let domain = if let Some(root) = &config.pon_packet_root {
        value["schema"] = serde_json::json!("hepta-agentd-pon-provider-contract-v3");
        value["pon_packet_root"] = serde_json::json!(root);
        b"hepta.agentd.pon-provider-contract.v3\0"
    } else {
        // A legacy configuration signs the exact original fields and domain.
        b"hepta.agentd.pon-provider-contract.v2\0"
    };
    let mut bytes = domain.to_vec();
    bytes.extend_from_slice(&serde_json::to_vec(&value)?);
    Ok(Sha256Digest::for_bytes(&bytes))
}

#[cfg(test)]
#[path = "automation_effect_host_pon_config_tests.rs"]
mod tests;
