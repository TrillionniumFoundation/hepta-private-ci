//! Explicit Unix service for the separate dev owner. One private root lock
//! remains held throughout serving. The socket is outside the key directory.

use std::fs::File;
use std::os::unix::fs::FileTypeExt;
use std::os::unix::fs::MetadataExt;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::time::Duration;

use anyhow::Context;
use rustix::fs::Mode;
use rustix::fs::OFlags;
use tokio::io::AsyncReadExt;
use tokio::io::AsyncWriteExt;
use tokio::net::UnixListener;
use tokio::signal::unix::SignalKind;

use super::dev_memory_owner_protocol::MAX_FRAME;
use super::dev_memory_owner_protocol::Request;
use super::dev_memory_owner_store::OpenMode;
use super::dev_memory_owner_store::Store;

struct OwnedEndpoint {
    directory: File,
    path: PathBuf,
    device: u64,
    inode: u64,
    owner: u32,
}

impl OwnedEndpoint {
    fn cleanup(&self) -> anyhow::Result<()> {
        let parent = self
            .path
            .parent()
            .context("dev owner endpoint parent missing")?;
        let parent_now = std::fs::symlink_metadata(parent)?;
        let pinned = self.directory.metadata()?;
        let socket = std::fs::symlink_metadata(&self.path)?;
        anyhow::ensure!(
            parent_now.is_dir()
                && parent_now.dev() == pinned.dev()
                && parent_now.ino() == pinned.ino()
                && socket.file_type().is_socket()
                && socket.uid() == self.owner
                && socket.dev() == self.device
                && socket.ino() == self.inode,
            "dev owner endpoint identity changed; refusing cleanup"
        );
        rustix::fs::unlinkat(
            &self.directory,
            self.path
                .file_name()
                .context("dev owner endpoint name missing")?,
            rustix::fs::AtFlags::empty(),
        )?;
        self.directory.sync_all()?;
        Ok(())
    }
}

/// Run only after explicit operator initialization. No daemon factory attaches
/// a Memory capability. Current and Ack report owner state, not teacher truth.
pub async fn serve(root: &Path) -> anyhow::Result<()> {
    anyhow::ensure!(
        cfg!(any(target_os = "linux", target_os = "macos")),
        "dev owner RPC requires Linux or macOS peer credentials"
    );
    let mut store = Store::open(root, OpenMode::Reopen)?;
    let path = store.config.socket.clone();
    let parent = path.parent().context("dev owner endpoint parent missing")?;
    let directory: File = rustix::fs::open(
        parent,
        OFlags::RDONLY | OFlags::DIRECTORY | OFlags::NOFOLLOW | OFlags::CLOEXEC,
        Mode::empty(),
    )?
    .into();
    let original_parent = directory.metadata()?;
    anyhow::ensure!(
        original_parent.uid() == store.config.owner_uid
            && original_parent.gid() == store.config.socket_gid
            && original_parent.mode() & 0o7777 == 0o2710,
        "dev owner endpoint directory identity changed"
    );
    // Bind never removes an existing socket. An unknown leftover is operator work.
    let listener = UnixListener::bind(&path)?;
    let bound = std::fs::symlink_metadata(&path)?;
    anyhow::ensure!(
        bound.file_type().is_socket() && bound.uid() == store.config.owner_uid,
        "dev owner bound socket identity is unknown; refusing automatic cleanup"
    );
    let endpoint = OwnedEndpoint {
        directory,
        path: path.clone(),
        device: bound.dev(),
        inode: bound.ino(),
        owner: store.config.owner_uid,
    };
    let result = async {
        std::fs::set_permissions(&path, std::fs::Permissions::from_mode(0o660))?;
        let current_parent = std::fs::symlink_metadata(parent)?;
        let current_socket = std::fs::symlink_metadata(&path)?;
        anyhow::ensure!(
            current_parent.dev() == original_parent.dev()
                && current_parent.ino() == original_parent.ino()
                && current_socket.dev() == endpoint.device
                && current_socket.ino() == endpoint.inode
                && current_socket.gid() == store.config.socket_gid
                && current_socket.mode() & 0o7777 == 0o660,
            "dev owner socket scope changed"
        );
        endpoint.directory.sync_all()?;
        let shutdown = tokio::signal::ctrl_c();
        tokio::pin!(shutdown);
        let mut termination = tokio::signal::unix::signal(SignalKind::terminate())?;
        println!("{{\"status\":\"listening\",\"scope\":\"dev-memory-owner-v1\"}}");
        loop {
            let (mut stream, _) = tokio::select! {
                status = &mut shutdown => { status?; break; }
                _ = termination.recv() => { break; }
                connection = listener.accept() => connection?,
            };
            let peer = stream.peer_cred()?;
            if peer.uid() != store.config.client_uid && peer.uid() != store.config.owner_uid {
                continue;
            }
            // No request body, key, grant token, or parse error is logged. A failed
            // Begin reply loss retains Pending. A durable Ack may already leave
            // Ready after reply loss; last_ack permits exact read-only reconciliation.
            // The timeout bounds network awaits, not synchronous filesystem sync.
            let exchange = async {
                let size = usize::try_from(stream.read_u32().await?)?;
                anyhow::ensure!(size > 0 && size <= MAX_FRAME, "dev owner request bound");
                let mut bytes = vec![0; size];
                stream.read_exact(&mut bytes).await?;
                let request: Request = serde_json::from_slice(&bytes)?;
                let reply = store.respond(peer.uid(), request)?;
                let wire = serde_json::to_vec(&reply)?;
                anyhow::ensure!(wire.len() <= MAX_FRAME, "dev owner reply bound");
                stream.write_u32(u32::try_from(wire.len())?).await?;
                stream.write_all(&wire).await?;
                stream.shutdown().await?;
                Ok::<(), anyhow::Error>(())
            };
            // Shutdown can abandon network I/O, but not the synchronous
            // persistence step. A lost reply follows the existing recovery path.
            let result = tokio::select! {
                biased;
                status = &mut shutdown => { status?; break; }
                _ = termination.recv() => break,
                result = tokio::time::timeout(Duration::from_secs(3), exchange) => result,
            };
            match result {
                Ok(Ok(())) => {}
                Ok(Err(_)) | Err(_) => {
                    eprintln!("dev owner request rejected or reply incomplete");
                }
            }
            anyhow::ensure!(!store.failed, "dev owner persistence became uncertain");
        }
        Ok::<(), anyhow::Error>(())
    }
    .await;
    drop(listener);
    let cleanup = endpoint.cleanup();
    match (result, cleanup) {
        (Ok(()), Ok(())) => Ok(()),
        (Err(error), Ok(())) | (Ok(()), Err(error)) => Err(error),
        (Err(error), Err(cleanup)) => {
            Err(error.context(format!("endpoint cleanup also failed: {cleanup}")))
        }
    }
}
