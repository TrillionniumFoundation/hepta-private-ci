//! Concrete client for the separate dev owner. Descriptor bytes only pin the
//! operator identity; every current cut and grant comes from a fresh signed RPC.

use std::fs::File;
use std::io::Read;
use std::os::unix::fs::MetadataExt;
use std::path::Path;
use std::path::PathBuf;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;

use anyhow::Context;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_memory::CognitiveRecoveryAnchor;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionAuthorityVerifier;
use ed25519_dalek::Signature;
use ed25519_dalek::VerifyingKey;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;

use super::DevMemoryOwnerStatusV1;
use super::dev_memory_owner_protocol::*;
use super::dev_memory_owner_store::now;
use super::dev_memory_owner_store::protected_ancestry;
use super::dev_memory_owner_store::random_nonce;

enum LocalState {
    Idle,
    Pending(Box<Head>),
    Unknown,
}

/// No generic writer capability, signing key or caller-asserted permission is
/// exposed. Unknown mutation replies fence this client for its remaining life.
pub(crate) struct DevMemoryOwnerClientV1 {
    pin: DevMemoryOwnerStatusV1,
    descriptor: File,
    path: PathBuf,
    descriptor_sha256: Sha256Digest,
    local: Mutex<LocalState>,
}

/// A private, operation-specific Pending witness. It is never deserialized.
pub(crate) struct DevMemoryOwnerTicketV1 {
    client: Arc<DevMemoryOwnerClientV1>,
    head: Head,
    pending: Pending,
    authority: ProductionAuthorityLease,
}

impl DevMemoryOwnerClientV1 {
    pub(crate) fn load(path: &Path, identity: &crate::AgentdIdentity) -> anyhow::Result<Arc<Self>> {
        anyhow::ensure!(
            path.is_absolute() && path.canonicalize()? == path,
            "dev owner descriptor must be canonical"
        );
        let mut file: File = rustix::fs::open(
            path,
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )?
        .into();
        let meta = file.metadata()?;
        anyhow::ensure!(
            meta.is_file() && meta.nlink() == 1 && meta.mode() & 0o7777 == 0o640,
            "dev owner descriptor requires one operator-owned 0640 file"
        );
        let mut raw = Vec::new();
        (&mut file)
            .take(u64::try_from(MAX_FRAME)? + 1)
            .read_to_end(&mut raw)?;
        anyhow::ensure!(raw.len() <= MAX_FRAME, "dev owner descriptor exceeds bound");
        let pin: DevMemoryOwnerStatusV1 = serde_json::from_slice(&raw)?;
        anyhow::ensure!(
            pin.domain == DOMAIN
                && pin.owner_uid == meta.uid()
                && pin.socket_gid == meta.gid()
                && pin.client_uid != 0
                && pin.client_uid != pin.owner_uid
                && rustix::process::getuid().as_raw() == pin.client_uid
                && rustix::process::geteuid().as_raw() == pin.client_uid
                && pin.lease.agent_id == identity.agent_id
                && pin.lease.generation == identity.spawn_generation
                && pin.lease.authority_epoch > 0
                && pin.lease.owner_epoch > 0
                && !pin.lease.lease_id.is_empty()
                && pin.lease.lease_id.len() <= 128,
            "dev owner descriptor does not match this independent client generation"
        );
        Sha256Digest::parse(pin.config_sha256.as_str()).map_err(anyhow::Error::msg)?;
        let parent = path
            .parent()
            .context("dev owner descriptor parent missing")?;
        protected_ancestry(parent, pin.owner_uid)?;
        let endpoint = pin
            .socket
            .parent()
            .context("dev owner endpoint parent missing")?;
        anyhow::ensure!(
            pin.socket.is_absolute()
                && pin.socket.file_name().is_some()
                && pin.socket.as_os_str().len() <= 90
                && endpoint.canonicalize()? == endpoint,
            "dev owner endpoint must be canonical and bounded"
        );
        protected_ancestry(endpoint, pin.owner_uid)?;
        let client = Arc::new(Self {
            pin,
            descriptor: file,
            path: path.to_path_buf(),
            descriptor_sha256: Sha256Digest::for_bytes(&raw),
            local: Mutex::new(LocalState::Idle),
        });
        client.check_descriptor()?;
        client.validate_cut(&client.pin.head.cut)?;
        Ok(client)
    }

    fn check_descriptor(&self) -> anyhow::Result<()> {
        let held = self.descriptor.metadata()?;
        let current = std::fs::symlink_metadata(&self.path)?;
        anyhow::ensure!(
            current.is_file()
                && current.dev() == held.dev()
                && current.ino() == held.ino()
                && current.nlink() == 1
                && current.uid() == self.pin.owner_uid
                && current.gid() == self.pin.socket_gid
                && current.mode() & 0o7777 == 0o640,
            "dev owner descriptor identity changed"
        );
        let mut raw = Vec::new();
        let file: File = rustix::fs::open(
            &self.path,
            OFlags::RDONLY | OFlags::NOFOLLOW | OFlags::NONBLOCK | OFlags::CLOEXEC,
            Mode::empty(),
        )?
        .into();
        let opened = file.metadata()?;
        anyhow::ensure!(
            opened.dev() == held.dev() && opened.ino() == held.ino(),
            "dev owner descriptor changed while reopening"
        );
        file.take(u64::try_from(MAX_FRAME)? + 1)
            .read_to_end(&mut raw)?;
        anyhow::ensure!(
            raw.len() <= MAX_FRAME && Sha256Digest::for_bytes(&raw) == self.descriptor_sha256,
            "dev owner descriptor bytes changed"
        );
        anyhow::ensure!(
            now()? < self.pin.lease.expires_at_unix_seconds,
            "dev owner lease expired"
        );
        Ok(())
    }

    fn validate_cut(&self, cut: &CognitiveRecoveryAnchor) -> anyhow::Result<()> {
        Sha256Digest::parse(cut.schema_digest.as_str()).map_err(anyhow::Error::msg)?;
        Sha256Digest::parse(cut.state_digest.as_str()).map_err(anyhow::Error::msg)?;
        anyhow::ensure!(
            cut.profile == "hepta:cognitive:exact-current-cut:v1"
                && cut.owner_agent_id == self.pin.lease.agent_id
                && cut.schema_digest == self.pin.head.cut.schema_digest,
            "dev owner cut scope differs"
        );
        Ok(())
    }

    fn exchange(self: &Arc<Self>, action: Action, expected: Option<Head>) -> anyhow::Result<Reply> {
        self.check_descriptor()?;
        let request = Request {
            domain: DOMAIN.to_string(),
            config_sha256: self.pin.config_sha256.clone(),
            lease: self.pin.lease.clone(),
            nonce: random_nonce()?,
            expected,
            action,
        };
        let request_bytes = signing_bytes("request", &request)?;
        let request_digest = Sha256Digest::for_bytes(&request_bytes);
        let wire = serde_json::to_vec(&request)?;
        anyhow::ensure!(wire.len() <= MAX_FRAME, "dev owner request exceeds bound");
        let client = Arc::clone(self);
        // The writer's retained verifier is synchronous. A separate I/O runtime
        // avoids nesting block_on in the daemon runtime. Network awaits have a
        // bound; thread creation/scheduling are not a hard end-to-end deadline.
        let handle = std::thread::Builder::new()
            .name("dev-owner-rpc".to_string())
            .spawn(move || {
                tokio::runtime::Builder::new_current_thread()
                    .enable_io()
                    .enable_time()
                    .build()?
                    .block_on(async {
                        tokio::time::timeout(Duration::from_secs(3), async {
                            let mut stream =
                                tokio::net::UnixStream::connect(&client.pin.socket).await?;
                            anyhow::ensure!(
                                stream.peer_cred()?.uid() == client.pin.owner_uid,
                                "dev owner server peer UID differs"
                            );
                            stream.write_u32(u32::try_from(wire.len())?).await?;
                            stream.write_all(&wire).await?;
                            let size = usize::try_from(stream.read_u32().await?)?;
                            anyhow::ensure!(
                                size > 0 && size <= MAX_FRAME,
                                "dev owner response bound"
                            );
                            let mut raw = vec![0; size];
                            stream.read_exact(&mut raw).await?;
                            let signed: Signed<Reply> = serde_json::from_slice(&raw)?;
                            VerifyingKey::from_bytes(&client.pin.verifying_key)?.verify_strict(
                                &signing_bytes("reply", &signed.body)?,
                                &Signature::from_slice(&signed.signature)?,
                            )?;
                            let reply = signed.body;
                            anyhow::ensure!(
                                reply.request_digest == request_digest
                                    && signing_bytes("request", &reply.request)? == request_bytes
                                    && reply.peer_uid == client.pin.client_uid
                                    && reply.server_nonce != [0; 32]
                                    && reply.head.revision > 0
                                    && !reply.interrupted,
                                "dev owner signed response binding differs"
                            );
                            client.validate_cut(&reply.head.cut)?;
                            Ok::<_, anyhow::Error>(reply)
                        })
                        .await
                        .context("dev owner network wait expired")?
                    })
            })?;
        handle
            .join()
            .map_err(|_| anyhow::anyhow!("dev owner RPC thread failed"))?
    }

    pub(crate) fn begin_bootstrap(
        self: &Arc<Self>,
        operation: Sha256Digest,
    ) -> anyhow::Result<Arc<DevMemoryOwnerTicketV1>> {
        self.begin(Mutation::Bootstrap, operation)
    }

    pub(crate) fn begin_record(
        self: &Arc<Self>,
        operation: Sha256Digest,
    ) -> anyhow::Result<Arc<DevMemoryOwnerTicketV1>> {
        self.begin(Mutation::RememberNativeRecord, operation)
    }

    fn begin(
        self: &Arc<Self>,
        kind: Mutation,
        operation: Sha256Digest,
    ) -> anyhow::Result<Arc<DevMemoryOwnerTicketV1>> {
        Sha256Digest::parse(operation.as_str()).map_err(anyhow::Error::msg)?;
        let mut local = self
            .local
            .lock()
            .map_err(|_| anyhow::anyhow!("dev owner client state poisoned"))?;
        anyhow::ensure!(
            matches!(*local, LocalState::Idle),
            "dev owner client has an unresolved operation"
        );
        let current = self.exchange(Action::Current, /*expected*/ None)?;
        anyhow::ensure!(
            current.grant.is_none() && current.head.phase == Phase::Ready,
            "dev owner is not ready"
        );
        let before = current.head;
        // Set before sending the mutating request. No failure path resets this
        // fence or retries Begin, including failure before a reply is decoded.
        *local = LocalState::Unknown;
        let reply = self.exchange(
            Action::Begin {
                kind,
                operation_digest: operation.clone(),
            },
            Some(before.clone()),
        )?;
        anyhow::ensure!(
            reply.head.revision
                == before
                    .revision
                    .checked_add(1)
                    .context("dev owner revision exhausted")?
                && reply.head.cut == before.cut
                && reply.head.last_ack == before.last_ack,
            "dev owner Begin changed an unrelated cut"
        );
        let pending = match &reply.head.phase {
            Phase::Pending(pending)
                if pending.kind == kind
                    && pending.operation_digest == operation
                    && pending.begin_nonce != [0; 32] =>
            {
                pending.clone()
            }
            _ => anyhow::bail!("dev owner did not retain the exact pending operation"),
        };
        let grant = reply.grant.context("dev owner Begin grant missing")?;
        let binding = &grant.statement.body;
        let grant_bytes = signing_bytes("grant", binding)?;
        VerifyingKey::from_bytes(&self.pin.verifying_key)?.verify_strict(
            &grant_bytes,
            &Signature::from_slice(&grant.statement.signature)?,
        )?;
        anyhow::ensure!(
            binding.config_sha256 == self.pin.config_sha256
                && binding.owner_uid == self.pin.owner_uid
                && binding.client_uid == self.pin.client_uid
                && binding.lease == self.pin.lease
                && binding.token_sha256 == Sha256Digest::for_bytes(grant.token.as_bytes()),
            "dev owner signed grant differs"
        );
        let authority = ProductionAuthorityLease::from_verified_parts(
            self.pin.lease.agent_id.clone(),
            Sha256Digest::for_bytes(&grant_bytes),
            self.pin.lease.authority_epoch,
            self.pin.lease.owner_epoch,
            self.pin.lease.expires_at_unix_seconds,
            ProductionAuthorityToken::from_verified_bytes(grant.token.into_bytes())?,
        )?;
        *local = LocalState::Pending(Box::new(reply.head.clone()));
        Ok(Arc::new(DevMemoryOwnerTicketV1 {
            client: Arc::clone(self),
            head: reply.head,
            pending,
            authority,
        }))
    }

    pub(crate) fn lease_id(&self) -> &str {
        &self.pin.lease.lease_id
    }
}

impl DevMemoryOwnerTicketV1 {
    pub(crate) fn cut(&self) -> &CognitiveRecoveryAnchor {
        &self.head.cut
    }
    pub(crate) fn authority(&self) -> ProductionAuthorityLease {
        self.authority.clone()
    }

    pub(crate) fn acknowledge(
        &self,
        cut: CognitiveRecoveryAnchor,
        receipt: Option<Sha256Digest>,
    ) -> anyhow::Result<()> {
        self.client.validate_cut(&cut)?;
        anyhow::ensure!(
            matches!(
                (self.pending.kind, &receipt),
                (Mutation::Bootstrap, None) | (Mutation::RememberNativeRecord, Some(_))
            ),
            "dev owner acknowledgement scope differs"
        );
        let mut local = self
            .client
            .local
            .lock()
            .map_err(|_| anyhow::anyhow!("dev owner client state poisoned"))?;
        anyhow::ensure!(
            matches!(&*local, LocalState::Pending(head) if head.as_ref() == &self.head),
            "dev owner pending client state differs"
        );
        *local = LocalState::Unknown;
        let reply = self.client.exchange(
            Action::Ack {
                pending: self.pending.clone(),
                cut: cut.clone(),
                mutation_receipt_digest: receipt.clone(),
            },
            Some(self.head.clone()),
        )?;
        let ack = reply
            .head
            .last_ack
            .as_ref()
            .context("dev owner acknowledgement missing")?;
        anyhow::ensure!(
            reply.grant.is_none()
                && reply.head.phase == Phase::Ready
                && reply.head.revision
                    == self
                        .head
                        .revision
                        .checked_add(1)
                        .context("dev owner revision exhausted")?
                && reply.head.cut == cut
                && ack.pending == self.pending
                && ack.cut == cut
                && ack.mutation_receipt_digest == receipt
                && ack.request_nonce == reply.request.nonce
                && ack.request_digest == reply.request_digest,
            "dev owner acknowledgement does not match this operation"
        );
        *local = LocalState::Idle;
        Ok(())
    }
}

impl ProductionAuthorityVerifier for DevMemoryOwnerTicketV1 {
    fn verify(
        &self,
        authority: &ProductionAuthorityLease,
        agent: &codex_hepta_contracts::AgentId,
    ) -> Result<(), String> {
        let result = (|| -> anyhow::Result<()> {
            anyhow::ensure!(
                authority == &self.authority && agent == &self.authority.agent_id,
                "dev owner retained authority differs"
            );
            let mut local = self
                .client
                .local
                .lock()
                .map_err(|_| anyhow::anyhow!("dev owner client state poisoned"))?;
            anyhow::ensure!(
                matches!(&*local, LocalState::Pending(head) if head.as_ref() == &self.head),
                "dev owner retained operation is not active"
            );
            let reply = self.client.exchange(
                Action::Check {
                    pending: self.pending.clone(),
                },
                Some(self.head.clone()),
            );
            match reply {
                Ok(reply) if reply.grant.is_none() && reply.head == self.head => Ok(()),
                _ => {
                    *local = LocalState::Unknown;
                    anyhow::bail!("dev owner current operation check failed")
                }
            }
        })();
        result.map_err(|_| "dev owner current authority rejected".to_string())
    }
}
