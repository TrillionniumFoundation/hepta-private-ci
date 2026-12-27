//! Fixed qualification issuer for the Agentd integration path only.
//! This fixture is not production key custody or an external trust source.

use std::collections::BTreeSet;
use std::error::Error;
use std::fs;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_agentd::AgentdError;
use codex_hepta_agentd::AgentdFinalUseGrantProvider;
use codex_hepta_contracts::FinalUseAuthority;
use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseGrant;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_contracts::SignedFinalUseGrant;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;

pub(super) struct PublicationFixture {
    pub(super) owner: FinalUseAuthority,
    issuer: SigningKey,
    rejected: AtomicBool,
}

impl PublicationFixture {
    pub(super) fn new(root: &Path) -> Result<Self, Box<dyn Error>> {
        fs::create_dir(root)?;
        fs::set_permissions(root, fs::Permissions::from_mode(0o700))?;
        let issuer = SigningKey::from_bytes(&[83; 32]);
        let owner = FinalUseAuthority::open_state_dir(
            root,
            "agentd-recovery-qualification".to_string(),
            issuer.verifying_key().to_bytes(),
            FinalUseRevocations {
                authority_epoch: 13,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
        )?;
        Ok(Self {
            owner,
            issuer,
            rejected: AtomicBool::new(false),
        })
    }

    pub(super) fn reject(&self) {
        self.rejected.store(true, Ordering::SeqCst);
    }

    pub(super) fn allow(&self) {
        self.rejected.store(false, Ordering::SeqCst);
    }
}

impl AgentdFinalUseGrantProvider for PublicationFixture {
    fn signed_grant(&self, binding: &FinalUseBinding) -> Result<SignedFinalUseGrant, AgentdError> {
        if self.rejected.load(Ordering::SeqCst) {
            return Err(AgentdError::Protocol(
                "qualification publication issuer refused".to_string(),
            ));
        }
        let now = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map_err(|error| AgentdError::Protocol(error.to_string()))?
            .as_secs()
            .saturating_mul(1000);
        let grant = FinalUseGrant {
            schema_version: 1,
            signer_id: "agentd-recovery-qualification".to_string(),
            authority_epoch: 13,
            grant_id: "agentd-recovery-publication".to_string(),
            nonce: [91; 32],
            binding: binding.clone(),
            not_before_unix_ms: now.saturating_sub(5000),
            expires_at_unix_ms: now.saturating_add(60_000),
        };
        let bytes = grant
            .signing_bytes()
            .map_err(|error| AgentdError::Protocol(error.to_string()))?;
        let signature = self.issuer.sign(&bytes).to_bytes().to_vec();
        Ok(SignedFinalUseGrant { grant, signature })
    }
}
