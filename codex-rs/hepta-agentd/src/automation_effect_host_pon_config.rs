//! Host-owned PoN configuration and signed provider binding.
use super::AgentdAutomationEffectHost;
use super::decode_hex_array;
use super::open_protected_file;
use super::pon_adapter::PonLocalProviderEffectAdapter;
use super::pon_observation::lower_hex_64;
use super::provider_adapter::AgentdProviderEffectAdapter;
use super::read_revocations_file;
use super::validate_host_identifier;
use crate::AgentdError;
use crate::AgentdIdentity;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::Sha256Digest;
use codex_model_provider::HttpProviderEffectContractAttestation;
use serde::Deserialize;
use sha2::Digest;
use sha2::Sha256;
use std::fs;
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
pub(super) const AUTOMATION_EFFECT_HOST_PON_SCHEMA_VERSION: u32 = 3;
const PON_PROVIDER_KIND: &str = "trillionnium-pon-local-v1";
const MAX_PON_BINARY_BYTES: u64 = 256 * 1024 * 1024;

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

pub(super) fn verify_pinned_binary(
    path: &Path,
    expected: &Sha256Digest,
) -> Result<(), AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(AgentdError::Invalid(
            "PoN binary must be absolute, canonical and symlink-free".to_string(),
        ));
    }
    // Use the same non-following, non-blocking descriptor for metadata and bytes.
    // Executable mode permits reads, but never group/world writes.
    let mut file = open_protected_file(path)?;
    let metadata = file.metadata()?;
    if !metadata.is_file() || metadata.len() == 0 || metadata.len() > MAX_PON_BINARY_BYTES {
        return Err(AgentdError::Invalid(
            "PoN binary identity is invalid".to_string(),
        ));
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        if metadata.permissions().mode() & 0o022 != 0 || metadata.permissions().mode() & 0o111 == 0
        {
            return Err(AgentdError::Invalid(
                "PoN binary permissions are unsafe".to_string(),
            ));
        }
    }
    let mut hasher = Sha256::new();
    let mut buffer = [0_u8; 64 * 1024];
    let mut observed_size = 0_u64;
    let mut bounded = (&mut file).take(MAX_PON_BINARY_BYTES + 1);
    loop {
        let read = bounded.read(&mut buffer)?;
        if read == 0 {
            break;
        }
        observed_size =
            observed_size
                .checked_add(u64::try_from(read).map_err(|_| {
                    AgentdError::Invalid("PoN binary length is invalid".to_string())
                })?)
                .ok_or_else(|| AgentdError::Invalid("PoN binary length overflow".to_string()))?;
        hasher.update(&buffer[..read]);
    }
    let final_metadata = file.metadata()?;
    let named_metadata = fs::symlink_metadata(path)?;
    let unchanged = observed_size > 0
        && observed_size <= MAX_PON_BINARY_BYTES
        && observed_size == metadata.len()
        && final_metadata.len() == observed_size
        && final_metadata.modified()? == metadata.modified()?
        && named_metadata.is_file();
    #[cfg(unix)]
    let unchanged = {
        use std::os::unix::fs::MetadataExt;
        unchanged
            && named_metadata.dev() == metadata.dev()
            && named_metadata.ino() == metadata.ino()
            && final_metadata.mode() == metadata.mode()
            && final_metadata.ctime() == metadata.ctime()
            && final_metadata.ctime_nsec() == metadata.ctime_nsec()
    };
    #[cfg(windows)]
    let unchanged = {
        let named = open_protected_file(path)?;
        let named = winapi_util::file::information(&named)?;
        let opened = winapi_util::file::information(&file)?;
        unchanged
            && named.volume_serial_number() == opened.volume_serial_number()
            && named.file_index() == opened.file_index()
    };
    if !unchanged {
        return Err(AgentdError::Invalid(
            "PoN binary changed during its bounded read".to_string(),
        ));
    }
    let observed =
        Sha256Digest::parse(format!("{:x}", hasher.finalize())).map_err(AgentdError::Invalid)?;
    if &observed != expected {
        return Err(AgentdError::GenerationFenced(
            "PoN binary digest changed".to_string(),
        ));
    }
    Ok(())
}

fn pon_contract_digest(config: &AutomationEffectHostFileV3) -> Result<Sha256Digest, AgentdError> {
    let value = serde_json::json!({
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
    let mut bytes = b"hepta.agentd.pon-provider-contract.v2\0".to_vec();
    bytes.extend_from_slice(&serde_json::to_vec(&value)?);
    Ok(Sha256Digest::for_bytes(&bytes))
}

impl AgentdAutomationEffectHost {
    pub(super) fn open_pon(
        identity: &AgentdIdentity,
        config: AutomationEffectHostFileV3,
    ) -> Result<Self, AgentdError> {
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
        let final_use_scope_digest = Sha256Digest::parse(config.final_use_scope_sha256.clone())
            .map_err(AgentdError::Invalid)?;
        let binary_digest = Sha256Digest::parse(config.chain_binary_sha256.clone())
            .map_err(AgentdError::Invalid)?;
        verify_pinned_binary(&config.chain_binary, &binary_digest)?;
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
        Ok(Self {
            agent_id: identity.agent_id.clone(),
            provider_scope: config.provider_scope,
            destination_id: config.destination_id,
            final_use_scope_digest,
            authority,
            revocations_file: config.final_use_revocations_file,
            revocation_refresh: Arc::new(Mutex::new(())),
            #[cfg(target_os = "linux")]
            pq_gate: None,
            #[cfg(target_os = "linux")]
            pq: None,
            #[cfg(all(test, unix))]
            retain_predispatch_fixture: false,
            adapter: super::EffectProvider::Adapter(AgentdProviderEffectAdapter::Pon(adapter)),
        })
    }
}

#[cfg(all(test, unix))]
#[path = "automation_effect_host_pon_config_tests.rs"]
mod tests;
