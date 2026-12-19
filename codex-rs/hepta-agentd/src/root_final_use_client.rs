//! Original grant-only Root lane, pinned to the launcher's pre-held process.
//! AuthBus/model signing operations remain separate protocols, not this API.

use super::*;
use codex_hepta_contracts::HostAuthorityPeerPolicy;
use codex_hepta_contracts::HostIssuerPeer;
use std::os::fd::OwnedFd;

#[path = "root_model_version_issuer.rs"]
mod model_version;
pub(crate) use model_version::OriginalRootModelVersionIssuerV1;

#[path = "root_retained_version_issuer.rs"]
mod retained_version;
pub(crate) use retained_version::OriginalRootRetainedVersionIssuerV1;

impl AgentdUnixFinalUseGrantProvider {
    /// Transfer an already connected UID-0 issuer lane and the launcher's
    /// pre-held pidfd for that exact Root process. There is no PID discovery,
    /// connect, renewal or retry. The absolute lifetime applies across both
    /// original operations; a Root death or uncertain reply closes both.
    pub fn from_root_stream(
        stream: UnixStream,
        root_pid: u32,
        root_pidfd: OwnedFd,
        timeout: Duration,
        lifetime: Duration,
    ) -> Result<Self, AgentdFinalUseIssuerError> {
        Self::protected_stream(stream, root_pid, root_pidfd, timeout, lifetime, 0)
    }

    fn protected_stream(
        stream: UnixStream,
        root_pid: u32,
        root_pidfd: OwnedFd,
        timeout: Duration,
        lifetime: Duration,
        uid: u32,
    ) -> Result<Self, AgentdFinalUseIssuerError> {
        let end = Instant::now()
            .checked_add(lifetime)
            .ok_or(AgentdFinalUseIssuerError::InvalidConfiguration)?;
        let channel = HostAuthorityPeerChannel::from_stream(
            stream.try_clone().map_err(io_error)?,
            HostAuthorityPeerPolicy {
                peer: HostIssuerPeer { uid, pid: root_pid },
                timeout,
                lifetime,
                request_bound: MAX_RESPONSE_BYTES,
                response_bound: MAX_RESPONSE_BYTES,
            },
            root_pidfd,
        )
        .map_err(|_| AgentdFinalUseIssuerError::PeerDenied)?;
        let mut provider = Self::from_stream(
            stream,
            AgentdFinalUseIssuerPeer { uid, pid: root_pid },
            timeout,
        )?;
        provider.protected_root = Some(ProtectedRootIssuer {
            channel,
            end,
            original_uid: uid,
        });
        Ok(provider)
    }
}
