//! Startup-only selection of the closed-local provider. The ordinary HTTP
//! schema stays at v1; callers cannot select this provider in a control request.

use super::*;
use crate::automation_effect_pon::NativeProfile;
use crate::automation_effect_pon::PonHostFileV2;

impl AgentdAutomationEffectHost {
    pub(super) fn open_pon(identity: &AgentdIdentity, bytes: &[u8]) -> Result<Self, AgentdError> {
        let config: PonHostFileV2 = serde_json::from_slice(bytes)?;
        if config.schema_version != 2 || config.provider_kind != "trillionnium-pon-closed-local-v3"
        {
            return Err(AgentdError::Invalid(
                "unsupported PoN automation host schema/profile".to_string(),
            ));
        }
        let profile = NativeProfile::open(config.pon)?;
        if config.final_use_scope_sha256 != profile.contract_digest {
            return Err(AgentdError::Invalid(format!(
                "PoN final-use scope must equal pinned native contract {} (destination {})",
                profile.contract_digest.as_str(),
                profile.destination_id,
            )));
        }
        let verifying_key = decode_hex_array::<32>(
            &config.final_use_verifying_key_hex,
            "final_use_verifying_key_hex",
        )?;
        let initial_revocations = read_revocations_file(&config.final_use_revocations_file)?;
        let authority_root = identity
            .layout
            .automation_root()
            .join("final-use-authority");
        fs::create_dir_all(&authority_root)?;
        use std::os::unix::fs::PermissionsExt;
        fs::set_permissions(&authority_root, fs::Permissions::from_mode(0o700))?;
        let authority = FinalUseAuthority::open_state_dir(
            &authority_root,
            config.final_use_signer_id,
            verifying_key,
            initial_revocations,
        )
        .map_err(|error| {
            AgentdError::Protocol(format!("open PoN final-use authority state: {error}"))
        })?;
        Ok(Self {
            agent_id: identity.agent_id.clone(),
            provider_scope: profile.destination_id.clone(),
            destination_id: profile.destination_id.clone(),
            final_use_scope_digest: profile.contract_digest.clone(),
            authority,
            revocations_file: config.final_use_revocations_file,
            revocation_refresh: Arc::new(Mutex::new(())),
            backend: EffectBackend::Pon(profile),
        })
    }
}
