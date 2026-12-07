//! One explicitly installed owner key and bounded thread allowlist.

use std::collections::BTreeMap;
#[cfg(unix)]
use std::fs::File;
#[cfg(unix)]
use std::io::Read;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::Weak;

use codex_hepta_authbus::AuthBusAuthorityError;
use codex_hepta_authbus::AuthBusAuthorityHost;
use codex_hepta_authbus::IssuerLifecycleState;
use codex_hepta_authbus::IssuerPurpose;
use codex_hepta_authbus::IssuerRegistration;
use codex_hepta_authbus::IssuerSpec;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use tokio::sync::Mutex;

use crate::AgentdError;
use crate::AgentdIdentity;

static AUTHORITY_HOSTS: OnceLock<Mutex<BTreeMap<PathBuf, Weak<AuthBusAuthorityHost>>>> =
    OnceLock::new();

/// Compose exactly one in-process AuthBus authority owner per Agent home. The
/// cross-process owner lock inside `AuthBusAuthorityHost` remains the source of
/// truth if two Agentd processes race this path.
pub(crate) async fn shared_authority(
    identity: &AgentdIdentity,
) -> Result<Arc<AuthBusAuthorityHost>, AgentdError> {
    let hosts = AUTHORITY_HOSTS.get_or_init(|| Mutex::new(BTreeMap::new()));
    let mut hosts = hosts.lock().await;
    if let Some(existing) = hosts
        .get(&identity.home_root)
        .and_then(std::sync::Weak::upgrade)
    {
        return Ok(existing);
    }
    let database_path = identity
        .home_root
        .join("authbus-authority")
        .join("authority.sqlite");
    let checkpoint_path = identity
        .home_root
        .join("authbus-authority-witness")
        .join("checkpoint.json");
    let owner_id = format!("agentd:{}:authbus-authority", identity.agent_id.as_str());
    let authority = Arc::new(
        AuthBusAuthorityHost::open_or_bootstrap(&database_path, checkpoint_path, &owner_id)
            .await
            .map_err(|error| invalid(&format!("authority owner open failed: {error}")))?,
    );
    hosts.insert(identity.home_root.clone(), Arc::downgrade(&authority));
    Ok(authority)
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct TextTrust {
    schema_version: u32,
    agent_id: String,
    issuer_id: String,
    key_epoch: u64,
    public_key_hex: String,
    revoked: bool,
    thread_ids: Vec<String>,
}

impl TextTrust {
    /// Reload the owner-controlled file for each admission and dispatch stage.
    /// The file declares expected identity and routing policy; durable issuer
    /// authority always comes from `AuthBusAuthorityHost`.
    pub fn load(path: &Path, identity: &AgentdIdentity) -> Result<Self, AgentdError> {
        let bytes = read_private_owner_file(path, identity, 16_384)?;
        let trust: Self = serde_json::from_slice(&bytes)?;
        if trust.schema_version != 1
            || trust.agent_id != identity.agent_id.as_str()
            || trust.thread_ids.len() > 16
            || trust
                .thread_ids
                .iter()
                .any(|id| id.is_empty() || id.len() > 128)
        {
            return Err(invalid(
                "trust registry owner, schema or thread bound is invalid",
            ));
        }
        trust.identity()?;
        trust.verifying_key()?;
        Ok(trust)
    }

    /// Bootstrap a previously empty Message registry or validate the exact
    /// durable epoch. Key changes and epoch rotation are never inferred from a
    /// mutable file; they require the explicit authority rotation operation.
    pub async fn reconcile(
        &self,
        authority: &AuthBusAuthorityHost,
    ) -> Result<IssuerRegistration, AgentdError> {
        let issuer_id = self.identity()?;
        let key_epoch = self.epoch()?;
        let verifying_key = self.verifying_key()?;
        let expected_key_digest = Digest32::of_bytes(verifying_key.as_bytes());
        let mut record = match authority
            .issuer_record(IssuerPurpose::Message, &issuer_id, key_epoch)
            .await
        {
            Ok(record) => record,
            Err(AuthBusAuthorityError::IssuerMissing) => authority
                .enroll_issuer(
                    IssuerPurpose::Message,
                    IssuerSpec {
                        issuer_id: issuer_id.clone(),
                        key_epoch,
                        verifying_key,
                    },
                )
                .await
                .map_err(|error| {
                    invalid(&format!(
                        "durable issuer enrollment failed; explicit rotation may be required: {error}"
                    ))
                })?,
            Err(error) => {
                return Err(invalid(&format!(
                    "durable issuer lookup failed: {error}"
                )));
            }
        };
        if record.purpose() != IssuerPurpose::Message
            || record.issuer_id() != &issuer_id
            || record.key_epoch() != key_epoch
            || record.verifying_key_digest() != expected_key_digest
        {
            return Err(invalid(
                "trust file identity or key differs from the durable issuer registry",
            ));
        }
        if self.revoked && record.state() == IssuerLifecycleState::Active {
            record = authority
                .revoke_issuer(
                    IssuerPurpose::Message,
                    &issuer_id,
                    key_epoch,
                    record.revision(),
                )
                .await
                .map_err(|error| invalid(&format!("durable issuer revocation failed: {error}")))?;
        }
        if !self.revoked && record.state() != IssuerLifecycleState::Active {
            return Err(invalid(
                "trust file attempts to reactivate a revoked or retired durable issuer",
            ));
        }
        let issuer = authority
            .verify_message_issuer(&issuer_id, key_epoch)
            .await
            .map_err(|error| invalid(&format!("issuer handle resolution failed: {error}")))?;
        if !self.matches_issuer(&issuer)? {
            return Err(invalid("trust file differs from the fenced durable issuer"));
        }
        Ok(issuer)
    }

    /// Compare a newly read owner file with an already fenced registry handle.
    /// This observation cannot enroll an issuer or mint a verification handle.
    pub(crate) fn matches_issuer(&self, issuer: &IssuerRegistration) -> Result<bool, AgentdError> {
        Ok(issuer.purpose() == IssuerPurpose::Message
            && issuer.issuer_id() == &self.identity()?
            && issuer.key_epoch() == self.epoch()?
            && issuer.verifying_key_digest()
                == Digest32::of_bytes(self.verifying_key()?.as_bytes())
            && issuer.revoked == self.revoked)
    }

    pub fn permits(&self, thread_id: &str) -> bool {
        !self.revoked && self.thread_ids.iter().any(|id| id == thread_id)
    }

    fn identity(&self) -> Result<StableId, AgentdError> {
        StableId::new(&self.issuer_id).map_err(|error| invalid(&error.to_string()))
    }

    fn epoch(&self) -> Result<Generation, AgentdError> {
        Generation::new(self.key_epoch).map_err(|error| invalid(&error.to_string()))
    }

    fn verifying_key(&self) -> Result<VerifyingKey, AgentdError> {
        VerifyingKey::from_bytes(&hex_bytes(&self.public_key_hex)?)
            .map_err(|_| invalid("invalid registered Ed25519 public key"))
    }
}

pub(crate) async fn current_issuer(
    state: &crate::AgentdState,
) -> Result<IssuerRegistration, AgentdError> {
    let host = crate::authbus_ingress::attached(state)?;
    host.trust(state)?.reconcile(&host.authority).await
}

pub(crate) fn hex_bytes<const N: usize>(value: &str) -> Result<[u8; N], AgentdError> {
    if value.len() != N * 2 || !value.bytes().all(|byte| byte.is_ascii_hexdigit()) {
        return Err(invalid("invalid fixed-width hexadecimal value"));
    }
    let mut bytes = [0; N];
    for (index, byte) in bytes.iter_mut().enumerate() {
        *byte = u8::from_str_radix(&value[index * 2..index * 2 + 2], 16)
            .map_err(|_| invalid("invalid hexadecimal value"))?;
    }
    Ok(bytes)
}

// This profile uses the already-private owner home. Refuse links, foreign
// ownership, writable-by-others files, oversized files and replacement/drift
// during the read. Do not create a file, key or registration on this path.
#[cfg(unix)]
pub(crate) fn read_private_owner_file(
    path: &Path,
    identity: &AgentdIdentity,
    maximum_bytes: u64,
) -> Result<Vec<u8>, AgentdError> {
    let before = validate_private_owner_file(path, &identity.home_root, maximum_bytes)?;
    read_validated_private_owner_file(path, &before, maximum_bytes)
}

#[cfg(unix)]
fn validate_private_owner_file(
    path: &Path,
    home_root: &Path,
    maximum_bytes: u64,
) -> Result<std::fs::Metadata, AgentdError> {
    use std::os::unix::fs::MetadataExt;

    if !path.is_absolute()
        || path.parent() != Some(home_root)
        || home_root.canonicalize()? != home_root
    {
        return Err(invalid(
            "trust file must be a direct child of the canonical Agent home",
        ));
    }
    let home = std::fs::metadata(home_root)?;
    let before = std::fs::symlink_metadata(path)?;
    if !home.is_dir()
        || home.mode() & 0o077 != 0
        || !before.is_file()
        || before.nlink() != 1
        || before.uid() != home.uid()
        || before.mode() & 0o077 != 0
        || before.len() > maximum_bytes
    {
        return Err(invalid(
            "trust file must be a private owner-controlled regular file",
        ));
    }
    Ok(before)
}

#[cfg(unix)]
fn read_validated_private_owner_file(
    path: &Path,
    before: &std::fs::Metadata,
    maximum_bytes: u64,
) -> Result<Vec<u8>, AgentdError> {
    use std::os::unix::fs::MetadataExt;

    let owned = rustix::fs::open(
        path,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::NONBLOCK
            | rustix::fs::OFlags::CLOEXEC,
        rustix::fs::Mode::empty(),
    )
    .map_err(std::io::Error::from)?;
    let mut file = File::from(owned);
    let opened = file.metadata()?;
    let identity = |metadata: &std::fs::Metadata| {
        (
            metadata.dev(),
            metadata.ino(),
            metadata.len(),
            metadata.mtime(),
            metadata.mtime_nsec(),
            metadata.ctime(),
            metadata.ctime_nsec(),
            metadata.uid(),
            metadata.mode(),
            metadata.nlink(),
        )
    };
    if !opened.is_file()
        || opened.nlink() != 1
        || opened.uid() != before.uid()
        || opened.mode() & 0o077 != 0
        || opened.len() > maximum_bytes
        || identity(&opened) != identity(before)
    {
        return Err(invalid("trust file changed while opening"));
    }
    let mut bytes = Vec::new();
    file.by_ref()
        .take(maximum_bytes.saturating_add(1))
        .read_to_end(&mut bytes)?;
    let after = std::fs::symlink_metadata(path)?;
    if u64::try_from(bytes.len()).unwrap_or(u64::MAX) > maximum_bytes
        || !after.is_file()
        || identity(&after) != identity(before)
        || identity(&file.metadata()?) != identity(before)
    {
        return Err(invalid("trust file changed while reading"));
    }
    Ok(bytes)
}

#[cfg(not(unix))]
pub(crate) fn read_private_owner_file(
    _path: &Path,
    _identity: &AgentdIdentity,
    _maximum_bytes: u64,
) -> Result<Vec<u8>, AgentdError> {
    Err(invalid(
        "private owner configuration currently requires Unix ownership checks",
    ))
}

pub(crate) fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("AuthBus text: {message}"))
}

#[cfg(all(test, unix))]
#[path = "authbus_trust_private_read_tests.rs"]
mod private_read_tests;
