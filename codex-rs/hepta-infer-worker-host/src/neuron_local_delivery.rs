//! Explicit same-host research delivery. Each invocation accepts one plan and
//! one publication. The two processes exchange strictly local bytes and emit
//! descriptive identities. They leave the numerical claim to its existing owner.

use std::fs;
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Component;

use tokio::net::UnixListener;

use super::*;

#[path = "neuron_local_task.rs"]
mod task;
pub use task::receive_local_research_task;

const PROFILE: &str = "hepta.neuron.local-preapproved-research.v1";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct LocalServiceConfig {
    profile: String,
    socket: PathBuf,
    accept_timeout_ms: u64,
    close_timeout_ms: u64,
    delivery: NeuronEnvelopeDeliveryConfigV2,
}

/// The PIDs and executable identity come from the verified connected process.
/// A flushed response, final client close and numerical effect are distinct events.
#[derive(Serialize)]
pub struct LocalResearchTransfer {
    pub profile: &'static str,
    pub state: &'static str,
    pub process_id: u32,
    pub peer_process_id: u32,
    pub peer_start_time_ticks: u64,
    pub peer_executable_sha256: String,
    pub peer_cgroup_sha256: String,
    pub peer_boot_id_sha256: String,
    pub publication_sha256: [u8; 32],
    pub binding: FinalUseBinding,
    pub grant_id: String,
}

impl LocalResearchTransfer {
    fn observed(
        state: &'static str,
        peer: IssuerProcessSnapshot,
        digest: [u8; 32],
        binding: FinalUseBinding,
        grant_id: String,
    ) -> Self {
        Self {
            profile: PROFILE,
            state,
            process_id: std::process::id(),
            peer_process_id: peer.pid,
            peer_start_time_ticks: peer.start_time_ticks,
            peer_executable_sha256: peer.executable_sha256,
            peer_cgroup_sha256: peer.cgroup_sha256,
            peer_boot_id_sha256: peer.boot_id_sha256,
            publication_sha256: digest,
            binding,
            grant_id,
        }
    }
}

fn check_private_parent(path: &Path) -> Result<&Path> {
    if !path.is_absolute()
        || path.file_name().is_none()
        || path
            .components()
            .any(|c| !matches!(c, Component::RootDir | Component::Normal(_)))
    {
        return Err("expected an absolute owner-selected local research path".into());
    }
    let parent = path.parent().ok_or("missing research directory")?;
    let uid = rustix::process::geteuid().as_raw();
    validate_pinned_issuer_ancestors(parent, uid)?;
    let meta = fs::symlink_metadata(parent)?;
    if !meta.is_dir() || meta.uid() != uid || meta.mode() & 0o7777 != 0o700 {
        return Err("local research directory must be owned by this user with mode 0700".into());
    }
    Ok(parent)
}

fn checked_interval(ms: u64) -> Result<Duration> {
    let interval = Duration::from_millis(ms);
    if interval.is_zero() || interval > MAX_ISSUER_TIMEOUT {
        return Err("local research timeout must be 1..=30000 ms".into());
    }
    Ok(interval)
}

struct OwnedSocket {
    path: PathBuf,
    device: u64,
    inode: u64,
}

impl OwnedSocket {
    fn bind(path: &Path) -> Result<(Self, UnixListener)> {
        check_private_parent(path)?;
        // Linux's sockaddr_un.sun_path is 108 bytes including the terminating NUL.
        if path.as_os_str().as_bytes().len() >= 108 {
            return Err("local research socket path is too long".into());
        }
        // Binding, without removal, refuses an occupied name including a stale endpoint.
        let listener = UnixListener::bind(path)?;
        let meta = fs::symlink_metadata(path)?;
        if !meta.file_type().is_socket() || meta.uid() != rustix::process::geteuid().as_raw() {
            return Err("unexpected local socket identity".into());
        }
        let guard = Self {
            path: path.to_owned(),
            device: meta.dev(),
            inode: meta.ino(),
        };
        fs::set_permissions(path, fs::Permissions::from_mode(0o600))?;
        let after = fs::symlink_metadata(path)?;
        if after.dev() != guard.device
            || after.ino() != guard.inode
            || after.mode() & 0o777 != 0o600
        {
            return Err("local research socket changed during binding".into());
        }
        Ok((guard, listener))
    }
}

impl Drop for OwnedSocket {
    fn drop(&mut self) {
        if let Ok(m) = fs::symlink_metadata(&self.path)
            && m.file_type().is_socket()
            && m.dev() == self.device
            && m.ino() == self.inode
        {
            let _ = fs::remove_file(&self.path);
        }
    }
}

/// Serve exactly one previously selected publication from this process's own
/// private listener. The worker's final peer check needs this process to remain
/// alive until the client closes the connection or the bounded close wait ends.
pub async fn serve_local_research_once(config_path: &Path) -> Result<LocalResearchTransfer> {
    let uid = rustix::process::geteuid().as_raw();
    check_private_parent(config_path)?;
    let config: LocalServiceConfig =
        serde_json::from_slice(&read_selected_private_file(config_path, uid)?)?;
    if config.profile != PROFILE
        || config.delivery.caller_uid != uid
        || config.delivery.publication_owner_uid != uid
    {
        return Err("local research requires this user's publication and direct caller".into());
    }
    let accept = checked_interval(config.accept_timeout_ms)?;
    let close = checked_interval(config.close_timeout_ms)?;
    let digest = config.delivery.publication_sha256;
    let service = PreapprovedNeuronDeliveryV2::open(config.delivery)?;
    let binding = service.binding.clone();
    let grant_id = service.grant_id.clone();
    let (_socket, listener) = OwnedSocket::bind(&config.socket)?;
    let (stream, _) = timeout(accept, listener.accept())
        .await
        .map_err(|_| "local research accept timed out")??;
    drop(listener);
    let connected = stream.into_std()?;
    let mut lifetime = UnixStream::from_std(connected.try_clone()?)?;
    let peer = service
        .serve_observed(UnixStream::from_std(connected)?)
        .await?;
    let mut trailing = [0u8; 1];
    let state = match timeout(close, lifetime.read(&mut trailing)).await {
        Ok(Ok(0)) => "response_flushed_peer_closed",
        Ok(Ok(_)) => "response_flushed_trailing_input",
        Ok(Err(_)) => "response_flushed_close_error",
        Err(_) => "response_flushed_close_unconfirmed",
    };
    Ok(LocalResearchTransfer::observed(
        state, peer, digest, binding, grant_id,
    ))
}
