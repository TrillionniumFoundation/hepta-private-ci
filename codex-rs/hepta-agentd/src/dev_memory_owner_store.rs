//! Descriptor-relative owner state; one root lock is not protection against
//! an operator cloning or rolling back the entire private owner root.

use std::fs::File;
use std::io::Read;
use std::io::Write;
use std::os::unix::fs::MetadataExt;
use std::path::Path;

use anyhow::Context;
use codex_hepta_contracts::Sha256Digest;
use ed25519_dalek::Signature;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use rustix::fs::Mode;
use rustix::fs::OFlags;

use super::dev_memory_owner_protocol::*;
use super::dev_memory_owner_state::State;

pub(super) struct Store {
    pub root: File,
    pub config: Config,
    pub key: SigningKey,
    pub state: State,
    pub interrupted: bool,
    pub failed: bool,
    _lock: File,
}

#[derive(Clone, Copy)]
pub(super) enum OpenMode {
    Initialize,
    Reopen,
}

impl Store {
    pub fn open(path: &Path, mode: OpenMode) -> anyhow::Result<Self> {
        anyhow::ensure!(
            path.is_absolute() && path.canonicalize()? == path,
            "dev owner root must be canonical"
        );
        let root: File = rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
            Mode::empty(),
        )?
        .into();
        let owner = root.metadata()?.uid();
        anyhow::ensure!(
            rustix::process::geteuid().as_raw() == owner,
            "dev owner must run as the private root owner UID"
        );
        anyhow::ensure!(
            root.metadata()?.mode() & 0o7777 == 0o700,
            "dev owner root requires mode 0700"
        );
        protected_ancestry(path, owner)?;
        let raw = read_private(&root, "owner.json", owner, MAX_FRAME)?;
        let config: Config =
            serde_json::from_slice(&raw).context("invalid dev owner configuration")?;
        let mut secret: [u8; 32] = read_private(&root, "signing.key", owner, /*limit*/ 32)?
            .try_into()
            .map_err(|_| anyhow::anyhow!("dev owner key length"))?;
        let key = SigningKey::from_bytes(&secret);
        secret.fill(0);
        anyhow::ensure!(
            config.domain == DOMAIN
                && config.owner_uid == owner
                && config.client_uid != owner
                && config.client_uid != 0,
            "dev owner requires a separate non-root client UID"
        );
        anyhow::ensure!(
            key.verifying_key().to_bytes() == config.verifying_key,
            "dev owner public key differs"
        );
        anyhow::ensure!(
            config.lease.authority_epoch > 0
                && config.lease.owner_epoch > 0
                && config.lease.generation > 0
                && !config.lease.lease_id.is_empty()
                && config.lease.lease_id.len() <= 128
                && config.lease.expires_at_unix_seconds > 0,
            "invalid dev owner lease"
        );
        if matches!(mode, OpenMode::Initialize) {
            anyhow::ensure!(
                config.lease.expires_at_unix_seconds > now()?,
                "cannot initialize an expired dev owner lease"
            );
        }
        validate_cut(&config, &config.initial_cut)?;
        let endpoint = config
            .socket
            .parent()
            .ok_or_else(|| anyhow::anyhow!("dev owner endpoint parent missing"))?;
        anyhow::ensure!(
            config.socket.is_absolute()
                && config.socket.file_name().is_some()
                && config.socket.as_os_str().len() <= 90
                && endpoint.canonicalize()? == endpoint
                && !endpoint.starts_with(path),
            "dev owner endpoint must be canonical, bounded and outside the private root"
        );
        protected_ancestry(endpoint, owner)?;
        let endpoint_metadata = std::fs::symlink_metadata(endpoint)?;
        anyhow::ensure!(
            endpoint_metadata.uid() == owner
                && endpoint_metadata.gid() == config.socket_gid
                && endpoint_metadata.mode() & 0o7777 == 0o2710,
            "dev owner endpoint directory requires owner-held mode 02710 and the configured group"
        );
        let flags = match mode {
            OpenMode::Initialize => OFlags::RDWR | OFlags::CREATE | OFlags::EXCL,
            OpenMode::Reopen => OFlags::RDWR,
        };
        let lock = private_file(&root, "owner.lock", owner, flags)?;
        lock.try_lock()
            .context("dev owner root is already locked")?;
        anyhow::ensure!(
            matches!(
                rustix::fs::statat(&root, "current.next", rustix::fs::AtFlags::SYMLINK_NOFOLLOW),
                Err(rustix::io::Errno::NOENT)
            ),
            "dev owner has an unresolved state publication"
        );
        let config_sha256 = Sha256Digest::for_bytes(&raw);
        let state = match mode {
            OpenMode::Initialize => {
                anyhow::ensure!(
                    matches!(
                        rustix::fs::statat(
                            &root,
                            "current.json",
                            rustix::fs::AtFlags::SYMLINK_NOFOLLOW
                        ),
                        Err(rustix::io::Errno::NOENT)
                    ),
                    "dev owner state already exists"
                );
                State {
                    config_sha256,
                    token: Sha256Digest::for_bytes(&random_nonce()?)
                        .as_str()
                        .to_string(),
                    head: Head {
                        revision: 1,
                        cut: config.initial_cut.clone(),
                        phase: Phase::Ready,
                        last_ack: None,
                    },
                }
            }
            OpenMode::Reopen => {
                let signed: Signed<State> = serde_json::from_slice(&read_private(
                    &root,
                    "current.json",
                    owner,
                    MAX_FRAME,
                )?)?;
                key.verifying_key().verify_strict(
                    &signing_bytes("state", &signed.body)?,
                    &Signature::from_slice(&signed.signature)?,
                )?;
                anyhow::ensure!(
                    signed.body.config_sha256 == config_sha256
                        && signed.body.head.revision > 0
                        && signed.body.token.len() == 64
                        && signed.body.token.bytes().all(|b| b.is_ascii_hexdigit()),
                    "dev owner stored identity differs"
                );
                validate_cut(&config, &signed.body.head.cut)?;
                signed.body
            }
        };
        let interrupted = matches!(state.head.phase, Phase::Pending(_));
        let mut store = Self {
            root,
            config,
            key,
            state,
            interrupted,
            failed: false,
            _lock: lock,
        };
        if matches!(mode, OpenMode::Initialize) {
            store.persist(store.state.clone())?;
        }
        Ok(store)
    }

    pub fn persist(&mut self, state: State) -> anyhow::Result<()> {
        anyhow::ensure!(
            !self.failed,
            "dev owner is fenced after uncertain persistence"
        );
        let signed = Signed {
            signature: self
                .key
                .sign(&signing_bytes("state", &state)?)
                .to_bytes()
                .to_vec(),
            body: state.clone(),
        };
        let bytes = serde_json::to_vec(&signed)?;
        anyhow::ensure!(bytes.len() <= MAX_FRAME, "dev owner state exceeds bound");
        self.failed = true;
        let mut next = private_file(
            &self.root,
            "current.next",
            self.config.owner_uid,
            OFlags::WRONLY | OFlags::CREATE | OFlags::EXCL,
        )?;
        next.write_all(&bytes)?;
        next.sync_all()?;
        rustix::fs::renameat(&self.root, "current.next", &self.root, "current.json")?;
        self.root.sync_all()?;
        self.state = state;
        self.failed = false;
        Ok(())
    }
}

fn private_file(root: &File, name: &str, owner: u32, flags: OFlags) -> anyhow::Result<File> {
    let file: File = rustix::fs::openat(
        root,
        name,
        flags | OFlags::NOFOLLOW | OFlags::CLOEXEC | OFlags::NONBLOCK,
        Mode::RUSR | Mode::WUSR,
    )?
    .into();
    let meta = file.metadata()?;
    anyhow::ensure!(
        meta.is_file() && meta.uid() == owner && meta.nlink() == 1 && meta.mode() & 0o7777 == 0o600,
        "dev owner requires one private owner file"
    );
    Ok(file)
}

fn read_private(root: &File, name: &str, owner: u32, limit: usize) -> anyhow::Result<Vec<u8>> {
    let mut bytes = Vec::new();
    private_file(root, name, owner, OFlags::RDONLY)?
        .take(u64::try_from(limit)? + 1)
        .read_to_end(&mut bytes)?;
    anyhow::ensure!(bytes.len() <= limit, "dev owner file exceeds bound");
    Ok(bytes)
}

pub(super) fn protected_ancestry(path: &Path, owner: u32) -> anyhow::Result<()> {
    for ancestor in path.ancestors() {
        let meta = std::fs::symlink_metadata(ancestor)?;
        let protected = meta.mode() & 0o022 == 0;
        let root_sticky = meta.uid() == 0 && meta.mode() & 0o1000 != 0;
        anyhow::ensure!(
            meta.is_dir() && (meta.uid() == 0 || meta.uid() == owner) && (protected || root_sticky),
            "dev owner ancestry is writable by an untrusted principal"
        );
    }
    Ok(())
}

pub(super) fn validate_cut(
    config: &Config,
    cut: &codex_hepta_memory::CognitiveRecoveryAnchor,
) -> anyhow::Result<()> {
    // The shared digest wrapper's Deserialize implementation preserves strings;
    // this external operator boundary must also validate their canonical shape.
    Sha256Digest::parse(cut.schema_digest.as_str()).map_err(anyhow::Error::msg)?;
    Sha256Digest::parse(cut.state_digest.as_str()).map_err(anyhow::Error::msg)?;
    anyhow::ensure!(
        cut.profile == "hepta:cognitive:exact-current-cut:v1"
            && cut.owner_agent_id == config.lease.agent_id
            && cut.schema_digest == config.initial_cut.schema_digest,
        "dev owner current cut belongs to a different scope"
    );
    Ok(())
}

pub(super) fn random_nonce() -> anyhow::Result<[u8; 32]> {
    let mut nonce = [0; 32];
    File::open("/dev/urandom")?.read_exact(&mut nonce)?;
    anyhow::ensure!(nonce != [0; 32], "dev owner random nonce unavailable");
    Ok(nonce)
}

pub(super) fn now() -> anyhow::Result<u64> {
    Ok(std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)?
        .as_secs())
}
