//! One read-only session with the actual Root artifact owner.
//!
//! The embedding launcher supplies both exact process identities and an already
//! connected Unix stream. A request chooses no path, actor, clock or trust root.
//! Registry discovery and complete provenance remain on the live owner; only
//! O_RDONLY immutable registry/payload descriptors cross the peer channel.
//! Each acquisition is point-in-time. It is not a lock across model use.

use std::collections::BTreeSet;
use std::fmt;
use std::fs::File;
use std::os::fd::OwnedFd;
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::HostAuthorityPeerChannel;
use codex_hepta_contracts::HostAuthorityPeerPolicy;
use codex_hepta_contracts::HostIssuerPeer;
use codex_hepta_contracts::HostIssuerTransportError;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;

use super::ArtifactOwnerHostError;
use super::ArtifactOwnerVerifierV1;
use crate::LearningArtifactOwnerServiceError;
use crate::VerifiedCurrentRegistryViewV1;

#[path = "owner_read_channel_client.rs"]
mod client;
#[path = "owner_read_channel_files.rs"]
mod files;
#[path = "owner_read_channel_peer.rs"]
mod peer;
#[path = "owner_read_channel_wire.rs"]
pub(crate) mod wire;

pub(crate) use files::OwnerReadFile;
use peer::ProcessGuard;

pub(crate) const FRAME_BOUND: usize = 65_536;

/// A process instance selected by the trusted launcher, never a request body.
/// The live pidfd and kernel credentials enforce this read-only recipient role.
/// They do not prove that the remote process has never called exec.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactReadProcessV1 {
    pub pid: u32,
    pub uid: u32,
    pub gid: u32,
}

/// The local executable already qualified by the product's trusted profile.
/// Each endpoint checks its own image, without assuming cross-UID ptrace access.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactReadLocalProgramV1 {
    pub program: PathBuf,
    pub program_digest: Digest32,
    pub program_bytes: u64,
}

/// The same explicit policy is installed separately at both ends. It creates
/// no owner permission. The actual owner must already hold its writer fence,
/// current trust/lease and independently retained CURRENT floor.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct ArtifactReadSessionPolicyV1 {
    pub owner: ArtifactReadProcessV1,
    pub consumer: ArtifactReadProcessV1,
    pub storage_binding: Digest32,
    pub owner_trust_digest: Digest32,
    pub payload_allowlist: BTreeSet<StableId>,
    pub timeout: Duration,
    pub lifetime: Duration,
}

impl ArtifactReadSessionPolicyV1 {
    pub(crate) fn validate(&self) -> Result<(), ArtifactOwnerReadErrorV1> {
        if self.owner.uid != 0
            || self.owner.gid != 0
            || self.consumer.uid == 0
            || self.consumer.gid == 0
            || self.owner.pid == self.consumer.pid
            || self.storage_binding.is_zero()
            || self.owner_trust_digest.is_zero()
            || self.payload_allowlist.is_empty()
            || self.payload_allowlist.len() > crate::MAX_DURABLE_ARTIFACT_RECORDS
        {
            return Err(ArtifactOwnerReadErrorV1::PeerDenied);
        }
        Ok(())
    }
}

/// Both roles are checked against live kernel credentials. The local image is
/// checked against its installed qualification; remote exec stability is not
/// asserted. The channel's pidfd remains the process-instance authority.
pub(crate) struct ReadConnection {
    pub(crate) channel: HostAuthorityPeerChannel,
    local: ProcessGuard,
    remote: ProcessGuard,
    end: Instant,
}

impl ReadConnection {
    pub(crate) fn new(
        stream: UnixStream,
        peer_pidfd: OwnedFd,
        local: &ArtifactReadProcessV1,
        remote: &ArtifactReadProcessV1,
        program: &ArtifactReadLocalProgramV1,
        policy: &ArtifactReadSessionPolicyV1,
    ) -> Result<Self, ArtifactOwnerReadErrorV1> {
        policy.validate()?;
        if local.pid != std::process::id() {
            return Err(ArtifactOwnerReadErrorV1::PeerDenied);
        }
        let peer = rustix::net::sockopt::socket_peercred(&stream)
            .map_err(|_| ArtifactOwnerReadErrorV1::PeerDenied)?;
        if peer.uid.as_raw() != remote.uid
            || peer.gid.as_raw() != remote.gid
            || peer.pid.as_raw_nonzero().get() as u32 != remote.pid
        {
            return Err(ArtifactOwnerReadErrorV1::PeerDenied);
        }
        let guard_fd = peer_pidfd.try_clone()?;
        let end = Instant::now()
            .checked_add(policy.lifetime)
            .ok_or(ArtifactOwnerReadErrorV1::InvalidProtocol)?;
        let mut channel = HostAuthorityPeerChannel::from_stream(
            stream,
            HostAuthorityPeerPolicy {
                peer: HostIssuerPeer {
                    uid: remote.uid,
                    pid: remote.pid,
                },
                timeout: policy.timeout,
                lifetime: policy.lifetime,
                request_bound: FRAME_BOUND,
                response_bound: FRAME_BOUND,
            },
            peer_pidfd,
        )?;
        channel.limit_original_end(end)?;
        let local = ProcessGuard::local(local.clone(), program.clone())?;
        let remote = ProcessGuard::peer(remote.clone(), guard_fd)?;
        let value = Self {
            channel,
            local,
            remote,
            end,
        };
        value.check()?;
        Ok(value)
    }

    pub(crate) fn request(
        &mut self,
        request: &wire::ReadRequest,
    ) -> Result<Vec<u8>, ArtifactOwnerReadErrorV1> {
        self.check()?;
        let response = self.channel.request(&wire::encode(request)?)?;
        self.check()?;
        Ok(response)
    }

    pub(crate) fn exchange(
        &mut self,
        handle: impl FnOnce(wire::ReadRequest) -> Result<Vec<u8>, ArtifactOwnerReadErrorV1>,
    ) -> Result<(), ArtifactOwnerReadErrorV1> {
        self.check()?;
        let mut local_error = None;
        let result = self.channel.exchange(|request| {
            let result = wire::decode(request).and_then(handle);
            match result {
                Ok(response) => Ok(response),
                Err(error) => {
                    local_error = Some(error);
                    Err(HostIssuerTransportError::Unavailable)
                }
            }
        });
        if let Some(error) = local_error {
            return Err(error);
        }
        if !result? {
            return Err(ArtifactOwnerReadErrorV1::InvalidProtocol);
        }
        self.check()
    }

    pub(crate) fn check(&self) -> Result<(), ArtifactOwnerReadErrorV1> {
        self.channel.check_peer_lifetime()?;
        self.local.check()?;
        self.remote.check()?;
        require_unexpired(self.end)
    }

    pub(crate) fn receive_file<T>(
        self,
        verify: impl FnOnce(&mut File) -> Result<T, ArtifactOwnerReadErrorV1>,
    ) -> Result<(File, T), ArtifactOwnerReadErrorV1> {
        self.check()?;
        let mut file = File::from(self.channel.receive_one_descriptor()?);
        files::require_read_only(&file)?;
        let value = verify(&mut file)?;
        // Retain the duplicate pidfd through full file verification, so a
        // recycled PID cannot satisfy these checks after terminal channel I/O.
        files::require_read_only(&file)?;
        self.local.check()?;
        self.remote.check()?;
        require_unexpired(self.end)?;
        Ok((file, value))
    }

    pub(crate) fn send_file(self, file: File) -> Result<(), ArtifactOwnerReadErrorV1> {
        self.check()?;
        files::require_read_only(&file)?;
        self.channel.send_one_descriptor(file.into())?;
        self.local.check()?;
        self.remote.check()?;
        require_unexpired(self.end)
    }
}

fn require_unexpired(end: Instant) -> Result<(), ArtifactOwnerReadErrorV1> {
    if end
        .checked_duration_since(Instant::now())
        .is_none_or(|remaining| remaining.is_zero())
    {
        return Err(HostIssuerTransportError::DeadlineElapsed.into());
    }
    Ok(())
}

/// A single acquisition; errors consume the channel and close its descriptors.
/// There is no reconnect, cached-view fallback, key, lease, or writer method.
pub struct ArtifactRootReadClientV1 {
    connection: ReadConnection,
    policy: ArtifactReadSessionPolicyV1,
}

impl ArtifactRootReadClientV1 {
    pub fn from_stream(
        stream: UnixStream,
        owner_pidfd: OwnedFd,
        program: ArtifactReadLocalProgramV1,
        policy: ArtifactReadSessionPolicyV1,
    ) -> Result<Self, ArtifactOwnerReadErrorV1> {
        let connection = ReadConnection::new(
            stream,
            owner_pidfd,
            &policy.consumer,
            &policy.owner,
            &program,
            &policy,
        )?;
        Ok(Self { connection, policy })
    }
}

/// Opaque currentness plus the actual read-only registry descriptor. Passing
/// these to the existing File-consuming loaders grants no selection or effect.
pub struct RootArtifactCurrentReadV1 {
    file: File,
    view: VerifiedCurrentRegistryViewV1,
    policy: ArtifactReadSessionPolicyV1,
    header: wire::ReadHeader,
    // Retain the highest successful local clock observation across all sessions.
    last_observed_at: u64,
}

impl RootArtifactCurrentReadV1 {
    #[must_use]
    pub fn view(&self) -> &VerifiedCurrentRegistryViewV1 {
        &self.view
    }

    #[must_use]
    pub fn into_parts(self) -> (File, VerifiedCurrentRegistryViewV1) {
        (self.file, self.view)
    }
}

#[derive(Debug)]
pub enum ArtifactOwnerReadErrorV1 {
    Owner(ArtifactOwnerHostError),
    Service(LearningArtifactOwnerServiceError),
    Transport(HostIssuerTransportError),
    Io(std::io::ErrorKind),
    PeerDenied,
    InvalidProtocol,
    Capacity,
    ClockUnavailable,
    NonMonotonicTime,
}

impl fmt::Display for ArtifactOwnerReadErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}
impl std::error::Error for ArtifactOwnerReadErrorV1 {}
impl From<ArtifactOwnerHostError> for ArtifactOwnerReadErrorV1 {
    fn from(value: ArtifactOwnerHostError) -> Self {
        Self::Owner(value)
    }
}
impl From<LearningArtifactOwnerServiceError> for ArtifactOwnerReadErrorV1 {
    fn from(value: LearningArtifactOwnerServiceError) -> Self {
        Self::Service(value)
    }
}
impl From<HostIssuerTransportError> for ArtifactOwnerReadErrorV1 {
    fn from(value: HostIssuerTransportError) -> Self {
        Self::Transport(value)
    }
}
impl From<std::io::Error> for ArtifactOwnerReadErrorV1 {
    fn from(value: std::io::Error) -> Self {
        Self::Io(value.kind())
    }
}
