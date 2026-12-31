//! Explicit process bootstrap for the production cognitive owner.
//!
//! The supervisor owns the signing key and independently retains each accepted
//! recovery cut. Agentd verifies a signed, owner- and spawn-bound descriptor.
//! It never reconstructs a witness from the database being recovered. The same
//! external private file is checked at every production final-use gate.

use std::fmt;
#[cfg(unix)]
use std::path::Path;
use std::path::PathBuf;
#[cfg(unix)]
use std::sync::Arc;
#[cfg(unix)]
use std::sync::Mutex;
#[cfg(unix)]
use std::time::SystemTime;
#[cfg(unix)]
use std::time::UNIX_EPOCH;

use codex_hepta_cognitive_store::CognitiveRecoveryAnchor;
#[cfg(unix)]
use codex_hepta_cognitive_store::CognitiveRecoveryRequirement;
#[cfg(unix)]
use codex_hepta_cognitive_store::ProductionAuthorityLease;
#[cfg(unix)]
use codex_hepta_cognitive_store::ProductionAuthorityToken;
#[cfg(unix)]
use codex_hepta_cognitive_store::ProductionAuthorityVerifier;
use codex_hepta_contracts::AgentId;
#[cfg(unix)]
use codex_hepta_contracts::Sha256Digest;
#[cfg(unix)]
use ed25519_dalek::Signature;
#[cfg(unix)]
use ed25519_dalek::VerifyingKey;
use serde::Deserialize;
use serde::Serialize;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdProductionWriterHost;
use crate::ProductionWriterRecoverySnapshotV1;

const BOOTSTRAP_DOMAIN: &str = "hepta.agentd.production-writer-bootstrap.v1";
#[cfg(unix)]
const MAX_BOOTSTRAP_BYTES: u64 = 64 * 1024;

/// Supervisor-signed inputs for one exact Agentd spawn. The signing key is
/// absent, and the opaque token is never included in Debug output.
#[derive(Clone, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ProductionWriterBootstrapV1 {
    pub schema_version: u32,
    pub signer_id: String,
    pub owner_agent_id: AgentId,
    pub spawn_generation: u64,
    pub cognitive_root: PathBuf,
    pub workspace: PathBuf,
    pub lease_id: String,
    /// Consecutive durable lease sequence, independent of Fleet spawn generation.
    pub lease_generation: u64,
    pub authority_epoch: u64,
    pub owner_epoch: u64,
    pub lease_expires_at_unix_seconds: u64,
    pub opaque_token: Vec<u8>,
    pub expected_cut: CognitiveRecoveryAnchor,
    pub revoked: bool,
}

impl fmt::Debug for ProductionWriterBootstrapV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("ProductionWriterBootstrapV1")
            .field("schema_version", &self.schema_version)
            .field("signer_id", &self.signer_id)
            .field("owner_agent_id", &self.owner_agent_id)
            .field("spawn_generation", &self.spawn_generation)
            .field("lease_id", &self.lease_id)
            .field("lease_generation", &self.lease_generation)
            .field("authority_epoch", &self.authority_epoch)
            .field("owner_epoch", &self.owner_epoch)
            .field(
                "lease_expires_at_unix_seconds",
                &self.lease_expires_at_unix_seconds,
            )
            .field("expected_cut", &self.expected_cut)
            .field("revoked", &self.revoked)
            .field("opaque_token", &"<redacted>")
            .finish()
    }
}

#[derive(Clone, Debug, Deserialize, Eq, PartialEq, Serialize)]
#[serde(deny_unknown_fields)]
pub struct SignedProductionWriterBootstrapV1 {
    pub claims: ProductionWriterBootstrapV1,
    pub signature: Vec<u8>,
}

/// Trust is supplied by the launcher, independently of the descriptor file.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ProductionWriterBootstrapVerifierV1 {
    pub signer_id: String,
    pub verifying_key: [u8; 32],
}

/// Canonical, domain-separated bytes for an external supervisor to sign.
pub fn production_writer_bootstrap_payload_v1(
    claims: &ProductionWriterBootstrapV1,
) -> Result<Vec<u8>, serde_json::Error> {
    serde_json::to_vec(&(BOOTSTRAP_DOMAIN, claims))
}

/// Recover only the independently authenticated exact cut and attach the live
/// verifier to the existing production writer. Missing/invalid input never
/// falls back to an ordinary writable open or a new recovery witness.
pub async fn load_production_writer_bootstrap_v1(
    config: &AgentdConfig,
    path: PathBuf,
    verifier: ProductionWriterBootstrapVerifierV1,
) -> Result<AgentdProductionWriterHost, AgentdError> {
    if !cfg!(feature = "production-cognitive-write") {
        return Err(invalid(
            "this build does not enable production cognitive writes",
        ));
    }
    #[cfg(unix)]
    {
        let identity = config.identity();
        if path.starts_with(&identity.home_root)
            || path.starts_with(&identity.run_root)
            || path.starts_with(&identity.workspace)
            || path.starts_with(identity.layout.cognitive_root())
        {
            return Err(invalid(
                "bootstrap must be published outside Agent-owned state and workspace",
            ));
        }
        let source = Arc::new(FileProductionAuthority::new(
            path,
            verifier,
            OwnerBinding::from_identity(identity),
        )?);
        let verified = source.read_current()?;
        let live: Arc<dyn ProductionAuthorityVerifier> = source;
        AgentdProductionWriterHost::open_with_recovery(
            config,
            CognitiveRecoveryRequirement::ExactCurrentCut(&verified.claims.expected_cut),
            verified.authority,
            live,
            verified.claims.lease_id,
            verified.claims.lease_generation,
        )
        .await
    }
    #[cfg(not(unix))]
    {
        let _ = (config, path, verifier);
        Err(invalid(
            "production process bootstrap requires retained-descriptor Unix recovery",
        ))
    }
}

/// Read through the already verified owner. This does not release a lease,
/// append a durable record, publish a frontier, or manufacture a write grant.
/// A supervisor must retain/authenticate the cut before replacing an interrupted
/// process; a later candidate that differs remains inadmissible.
pub(crate) async fn production_writer_recovery_snapshot_v1(
    host: &AgentdProductionWriterHost,
    identity: &AgentdIdentity,
) -> Result<ProductionWriterRecoverySnapshotV1, AgentdError> {
    let writer = host.writer();
    if writer.owner_agent_id() != &identity.agent_id
        || host.spawn_generation() != identity.spawn_generation
        || host.production_mutation().is_none()
    {
        return Err(invalid("recovery snapshot owner or generation mismatch"));
    }
    writer.verify_current_authority().await?;
    let database_path = writer.database_path().to_path_buf();
    let root = identity.layout.cognitive_root().canonicalize()?;
    if database_path.parent() != Some(root.as_path())
        || database_path.canonicalize()? != database_path
    {
        return Err(invalid(
            "recovery snapshot database is outside the verified owner",
        ));
    }
    let anchor = writer.recovery_anchor().await.map_err(|error| {
        AgentdError::Protocol(format!("capture production recovery cut: {error}"))
    })?;
    writer.verify_current_authority().await?;
    let authority = writer.authority();
    Ok(ProductionWriterRecoverySnapshotV1 {
        owner_agent_id: anchor.owner_agent_id,
        spawn_generation: host.spawn_generation(),
        lease_generation: writer.generation(),
        database_path,
        lease_id: writer.lease_id().to_string(),
        authority_grant_digest: authority.grant_digest.clone(),
        authority_epoch: authority.authority_epoch,
        owner_epoch: authority.owner_epoch,
        lease_expires_at_unix_seconds: authority.lease_expires_at_unix_seconds,
        profile: anchor.profile,
        schema_digest: anchor.schema_digest,
        state_digest: anchor.state_digest,
    })
}

fn invalid(message: &str) -> AgentdError {
    AgentdError::Invalid(format!("production writer bootstrap: {message}"))
}

#[cfg(unix)]
#[derive(Clone)]
struct OwnerBinding {
    agent_id: AgentId,
    spawn_generation: u64,
    cognitive_root: PathBuf,
    workspace: PathBuf,
}

#[cfg(unix)]
impl OwnerBinding {
    fn from_identity(identity: &AgentdIdentity) -> Self {
        Self {
            agent_id: identity.agent_id.clone(),
            spawn_generation: identity.spawn_generation,
            cognitive_root: identity.layout.cognitive_root().to_path_buf(),
            workspace: identity.workspace.clone(),
        }
    }
}

#[cfg(unix)]
struct VerifiedBootstrap {
    claims: ProductionWriterBootstrapV1,
    authority: ProductionAuthorityLease,
}

#[cfg(unix)]
struct FileProductionAuthority {
    path: PathBuf,
    trust: ProductionWriterBootstrapVerifierV1,
    owner: OwnerBinding,
    observation: Mutex<FileObservation>,
}

#[cfg(unix)]
#[derive(Default)]
struct FileObservation {
    stamp: Option<PrivateFileStamp>,
    last_observed_unix_seconds: u64,
    failed: bool,
}

#[cfg(unix)]
impl FileProductionAuthority {
    fn new(
        path: PathBuf,
        trust: ProductionWriterBootstrapVerifierV1,
        owner: OwnerBinding,
    ) -> Result<Self, AgentdError> {
        if trust.signer_id.is_empty() || trust.signer_id.len() > 128 {
            return Err(invalid("invalid pinned signer"));
        }
        VerifyingKey::from_bytes(&trust.verifying_key)
            .map_err(|_| invalid("invalid pinned verifying key"))?;
        Ok(Self {
            path,
            trust,
            owner,
            observation: Mutex::new(FileObservation::default()),
        })
    }

    fn read_current(&self) -> Result<VerifiedBootstrap, AgentdError> {
        let mut observation = self
            .observation
            .lock()
            .map_err(|_| invalid("authority reader poisoned"))?;
        if observation.failed {
            return Err(invalid(
                "authority reader is permanently fenced after rejection",
            ));
        }
        let result = (|| {
            let now = SystemTime::now()
                .duration_since(UNIX_EPOCH)
                .map_err(|_| invalid("authority clock is before epoch"))?
                .as_secs();
            if now < observation.last_observed_unix_seconds {
                return Err(invalid("authority clock moved backwards"));
            }
            let (signed, stamp) = read_private_bootstrap(&self.path, observation.stamp)?;
            let verified = verify_signed_bootstrap(signed, &self.trust, &self.owner, now)?;
            // A new publication is accepted only after all signature and owner
            // checks. Failed refreshes cannot revive a previously accepted grant.
            observation.stamp = Some(stamp);
            observation.last_observed_unix_seconds = now;
            Ok(verified)
        })();
        if result.is_err() {
            observation.failed = true;
        }
        result
    }
}

#[cfg(unix)]
impl ProductionAuthorityVerifier for FileProductionAuthority {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        expected_agent: &AgentId,
    ) -> Result<(), String> {
        let verified = self.read_current().map_err(|error| error.to_string())?;
        if expected_agent != &self.owner.agent_id || verified.authority != *authority {
            if let Ok(mut observation) = self.observation.lock() {
                observation.failed = true;
            }
            return Err(
                "production authority no longer matches the current signed publication".to_string(),
            );
        }
        Ok(())
    }
}

#[cfg(unix)]
fn verify_signed_bootstrap(
    signed: SignedProductionWriterBootstrapV1,
    trust: &ProductionWriterBootstrapVerifierV1,
    owner: &OwnerBinding,
    now: u64,
) -> Result<VerifiedBootstrap, AgentdError> {
    let claims = signed.claims;
    if claims.signer_id != trust.signer_id || signed.signature.len() != 64 {
        return Err(invalid("foreign authority signer or malformed signature"));
    }
    let payload = production_writer_bootstrap_payload_v1(&claims)?;
    let key = VerifyingKey::from_bytes(&trust.verifying_key)
        .map_err(|_| invalid("invalid pinned verifying key"))?;
    let signature = Signature::from_slice(&signed.signature)
        .map_err(|_| invalid("malformed authority signature"))?;
    key.verify_strict(&payload, &signature)
        .map_err(|_| invalid("authority signature verification failed"))?;
    if claims.schema_version != 1
        || claims.revoked
        || claims.owner_agent_id != owner.agent_id
        || claims.expected_cut.owner_agent_id != owner.agent_id
        || claims.spawn_generation != owner.spawn_generation
        || claims.spawn_generation == 0
        || claims.lease_generation == 0
        || claims.cognitive_root != owner.cognitive_root
        || claims.workspace != owner.workspace
        || claims.lease_id.trim().is_empty()
        || claims.lease_id.len() > 512
        || now >= claims.lease_expires_at_unix_seconds
    {
        return Err(invalid(
            "revoked, stale, expired, or foreign production bootstrap",
        ));
    }
    // Only this post-signature boundary converts the external opaque bytes
    // into a lease; the descriptor contains neither a trust key nor local seed.
    let authority = ProductionAuthorityLease::from_verified_parts(
        claims.owner_agent_id.clone(),
        Sha256Digest::for_bytes(&payload),
        claims.authority_epoch,
        claims.owner_epoch,
        claims.lease_expires_at_unix_seconds,
        ProductionAuthorityToken::from_verified_bytes(claims.opaque_token.clone())?,
    )?;
    Ok(VerifiedBootstrap { claims, authority })
}

#[cfg(unix)]
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct PrivateFileStamp {
    device: u64,
    inode: u64,
    length: u64,
    modified_seconds: i64,
    modified_nanoseconds: i64,
    changed_seconds: i64,
    changed_nanoseconds: i64,
}

#[cfg(unix)]
impl PrivateFileStamp {
    fn checked(metadata: &std::fs::Metadata) -> Result<Self, AgentdError> {
        use std::os::unix::fs::MetadataExt;

        if !metadata.is_file()
            || metadata.mode() & 0o077 != 0
            || metadata.nlink() != 1
            || metadata.uid() != rustix::process::geteuid().as_raw()
            || metadata.len() == 0
            || metadata.len() > MAX_BOOTSTRAP_BYTES
        {
            return Err(invalid(
                "authority file is not a bounded private regular file",
            ));
        }
        Ok(Self {
            device: metadata.dev(),
            inode: metadata.ino(),
            length: metadata.len(),
            modified_seconds: metadata.mtime(),
            modified_nanoseconds: metadata.mtime_nsec(),
            changed_seconds: metadata.ctime(),
            changed_nanoseconds: metadata.ctime_nsec(),
        })
    }

    fn same_file(self, other: Self) -> bool {
        self.device == other.device && self.inode == other.inode
    }
}

#[cfg(unix)]
fn private_path_stamp(path: &Path) -> Result<PrivateFileStamp, AgentdError> {
    if !path.is_absolute() || path.canonicalize()? != path {
        return Err(invalid("authority path is redirected or not absolute"));
    }
    PrivateFileStamp::checked(&std::fs::symlink_metadata(path)?)
}

#[cfg(unix)]
fn read_private_bootstrap(
    path: &Path,
    accepted: Option<PrivateFileStamp>,
) -> Result<(SignedProductionWriterBootstrapV1, PrivateFileStamp), AgentdError> {
    use std::fs::File;
    use std::io::Read;

    let before = private_path_stamp(path)?;
    if accepted.is_some_and(|stamp| stamp.same_file(before) && stamp != before) {
        return Err(invalid(
            "authority updates must use atomic file replacement",
        ));
    }
    let mut file: File = rustix::fs::open(
        path,
        rustix::fs::OFlags::RDONLY
            | rustix::fs::OFlags::NOFOLLOW
            | rustix::fs::OFlags::CLOEXEC
            | rustix::fs::OFlags::NONBLOCK,
        rustix::fs::Mode::empty(),
    )
    .map_err(|_| invalid("cannot open nonredirected authority file"))?
    .into();
    if PrivateFileStamp::checked(&file.metadata()?)? != before {
        return Err(invalid("authority pathname and descriptor differ"));
    }
    let mut bytes = Vec::new();
    file.by_ref()
        .take(MAX_BOOTSTRAP_BYTES + 1)
        .read_to_end(&mut bytes)?;
    if bytes.len() as u64 != before.length
        || PrivateFileStamp::checked(&file.metadata()?)? != before
        || private_path_stamp(path)? != before
    {
        return Err(invalid("authority file changed while being read"));
    }
    Ok((serde_json::from_slice(&bytes)?, before))
}

#[cfg(all(test, unix))]
#[path = "production_writer_bootstrap_tests.rs"]
mod tests;

#[cfg(all(test, unix))]
#[path = "production_writer_snapshot_tests.rs"]
mod snapshot_tests;
