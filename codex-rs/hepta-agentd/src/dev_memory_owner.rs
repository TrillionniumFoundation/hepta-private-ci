//! Explicit operator preparation for a separate development current-cut owner.
//! The explicit dev protocol never restores a live observation or grants ordinary
//! Agentd a general Memory capability.

use std::path::Path;
use std::path::PathBuf;

use codex_hepta_contracts::Sha256Digest;
use serde::Deserialize;
use serde::Serialize;

#[path = "dev_memory_owner_client.rs"]
mod client;
pub(crate) use client::DevMemoryOwnerClientV1;
pub(crate) use client::DevMemoryOwnerTicketV1;

#[path = "dev_memory_owner_protocol.rs"]
mod dev_memory_owner_protocol;
#[path = "dev_memory_owner_server.rs"]
mod dev_memory_owner_server;
#[path = "dev_memory_owner_state.rs"]
mod dev_memory_owner_state;
#[path = "dev_memory_owner_store.rs"]
mod dev_memory_owner_store;
#[path = "dev_memory_owner_transition.rs"]
mod dev_memory_owner_transition;
#[cfg(test)]
#[path = "dev_memory_owner_transition_tests.rs"]
mod transition_tests;

pub use dev_memory_owner_server::serve as serve_dev_memory_current_owner_v1;

use dev_memory_owner_protocol::Head;
use dev_memory_owner_protocol::Lease;
use dev_memory_owner_store::OpenMode;
use dev_memory_owner_store::Store;

/// Initialization is create-only. Reopening never repairs or clears a pending
/// publication or changes lease identity after process death.
pub enum DevMemoryOwnerStartupV1 {
    Initialize,
    Reopen,
}

/// Unsigned operator inspection metadata, not a write grant or live witness.
/// Sensitive lease material and the signing key cannot be serialized here.
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct DevMemoryOwnerStatusV1 {
    domain: String,
    owner_uid: u32,
    client_uid: u32,
    verifying_key: [u8; 32],
    config_sha256: Sha256Digest,
    socket: PathBuf,
    socket_gid: u32,
    lease: Lease,
    head: Head,
    pending_after_restart: bool,
}

/// Open the real private owner root and retain its exclusive lock until this
/// inspection completes. Ordinary Agentd startup does not call this function.
pub fn prepare_dev_memory_current_owner_v1(
    root: &Path,
    startup: DevMemoryOwnerStartupV1,
) -> anyhow::Result<DevMemoryOwnerStatusV1> {
    let mode = match startup {
        DevMemoryOwnerStartupV1::Initialize => OpenMode::Initialize,
        DevMemoryOwnerStartupV1::Reopen => OpenMode::Reopen,
    };
    let store = Store::open(root, mode)?;
    Ok(DevMemoryOwnerStatusV1 {
        domain: store.config.domain,
        owner_uid: store.config.owner_uid,
        client_uid: store.config.client_uid,
        verifying_key: store.config.verifying_key,
        config_sha256: store.state.config_sha256,
        socket: store.config.socket,
        socket_gid: store.config.socket_gid,
        lease: store.config.lease,
        head: store.state.head,
        pending_after_restart: store.interrupted,
    })
}
