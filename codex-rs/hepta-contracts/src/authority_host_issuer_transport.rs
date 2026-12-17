//! Peer-pinned transport primitives for original protected authority clients.
//! This module creates no issuer, lease, signer or administrative owner.

use std::io;

#[path = "authority_host_channel.rs"]
pub(crate) mod channel;
#[path = "authority_host_peer.rs"]
mod peer;
pub use peer::HostAuthorityPeerChannel;
pub use peer::HostAuthorityPeerPolicy;

/// Identity supplied by the root launcher, verified against SO_PEERCRED.
/// Request fields never select the authorized process or lease.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct HostIssuerPeer {
    pub uid: u32,
    pub pid: u32,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum HostIssuerTransportError {
    InvalidConfiguration,
    PeerDenied,
    Closed,
    InvalidRequest,
    DeadlineElapsed,
    Unavailable,
}

impl std::fmt::Display for HostIssuerTransportError {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for HostIssuerTransportError {}

fn io_error(error: impl Into<io::Error>) -> HostIssuerTransportError {
    match error.into().kind() {
        io::ErrorKind::TimedOut | io::ErrorKind::WouldBlock => {
            HostIssuerTransportError::DeadlineElapsed
        }
        _ => HostIssuerTransportError::Unavailable,
    }
}
