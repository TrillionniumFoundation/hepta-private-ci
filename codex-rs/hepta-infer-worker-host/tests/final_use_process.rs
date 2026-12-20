#![cfg(target_os = "linux")]

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::io::Write;
use std::os::unix::ffi::OsStrExt;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::path::PathBuf;
use std::process::Stdio;
use std::time::Duration;

use codex_hepta_contracts::FinalUseBinding;
use codex_hepta_contracts::FinalUseRevocations;
use codex_hepta_infer_worker_host::final_use_authorizer::FinalUseAuthorizerConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::IssuerProcessIdentityConfig;
use codex_hepta_infer_worker_host::final_use_authorizer::UnixFinalUseAuthorizer;
use codex_hepta_infer_worker_host::native_app_server::TurnStartAuthorizer;
use ed25519_dalek::SigningKey;
use sha2::Digest;
use sha2::Sha256;
use tokio::io::AsyncReadExt;
use tokio::process::Command;
use tokio::time::timeout;

#[path = "../src/final_use_issuer_test_support.rs"]
mod issuer_fixture;

type Result<T> = std::result::Result<T, Box<dyn StdError + Send + Sync>>;

#[tokio::test]
async fn linux_connected_peer_is_bound_before_and_after_grant_exchange() -> Result<()> {
    // Bazel's scratch ancestors are not necessarily trusted by the issuer.
    // An explicit private disk root retains the same production ancestry checks.
    let socket_tmp = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR")
        .or_else(|| std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR"))
        .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
        .map(PathBuf::from)
        .unwrap_or_else(|| PathBuf::from("/tmp"));
    if !socket_tmp.is_absolute() {
        return Err("HEPTA_TEST_SOCKET_TMPDIR must be an absolute existing directory".into());
    }
    let socket_tmp = socket_tmp.canonicalize()?;
    if !socket_tmp.is_dir() {
        return Err("HEPTA_TEST_SOCKET_TMPDIR must be a directory".into());
    }
    let directory = tempfile::tempdir_in(socket_tmp)?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let socket = directory.path().join("process-bound.sock");
    if socket.as_os_str().as_bytes().len() >= 104 {
        return Err(format!(
            "fixture socket exceeds portable Unix limit: {}",
            socket.display()
        )
        .into());
    }
    std::os::unix::net::SocketAddr::from_pathname(&socket)?;
    let signer = SigningKey::from_bytes(&[45; 32]);
    let issuer = codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?;
    let mut peer = Command::new(&issuer)
        .arg(&socket)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::inherit())
        .kill_on_drop(true)
        .spawn()?;
    let mut reader = peer
        .stdout
        .take()
        .ok_or("test issuer stdout was not piped")?;
    let writer = peer.stdin.take().ok_or("test issuer stdin was not piped")?;
    // Preserve the original maximum production issuer budget; only the peer
    // fixture changes, so both real process-identity hashes remain required.
    let issuer_timeout = Duration::from_secs(30);
    let mut ready = [0_u8; 6];
    timeout(issuer_timeout, reader.read_exact(&mut ready)).await??;
    if ready != *b"ready\n" {
        return Err("unexpected test issuer readiness message".into());
    }
    let peer_pid = peer
        .id()
        .ok_or("test issuer exited before identity capture")?;
    let peer_proc = PathBuf::from(format!("/proc/{peer_pid}"));
    let executable = std::fs::read(peer_proc.join("exe"))?;
    let cgroup = std::fs::read(peer_proc.join("cgroup"))?;
    let boot_id = std::fs::read("/proc/sys/kernel/random/boot_id")?;
    // This test owns the child it just started. Its expected identity is
    // provisioned into protected configuration before the production connect;
    // production code never learns a pin from a connected, untrusted peer.
    let config = FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".to_string(),
        verifying_key: signer.verifying_key().to_bytes(),
        authority_state_dir: directory.path().join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: u64::try_from(issuer_timeout.as_millis())?,
        issuer_process_identity: Some(IssuerProcessIdentityConfig {
            executable_sha256: format!("{:x}", Sha256::digest(executable)),
            cgroup_sha256: format!("{:x}", Sha256::digest(cgroup.trim_ascii_end())),
            boot_id_sha256: format!("{:x}", Sha256::digest(boot_id.trim_ascii_end())),
        }),
    };
    let config_path = directory.path().join("final-use-authorizer.json");
    let mut config_file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&config_path)?;
    config_file.write_all(&serde_json::to_vec(&config)?)?;
    drop(config_file);
    let authorizer = UnixFinalUseAuthorizer::open_production(&config_path)?;
    let server_signer = signer.clone();
    let server = tokio::spawn(async move {
        issuer_fixture::serve_connection(
            reader,
            writer,
            Some(&server_signer),
            FinalUseRevocations {
                authority_epoch: 9,
                revision: 1,
                revoked_grant_ids: BTreeSet::new(),
            },
            /*nonce*/ 11,
            /*denial_reason*/ None,
        )
        .await
    });
    let expected = FinalUseBinding {
        subject_id: "00000000-0000-4000-8000-000000000001".to_string(),
        destination_id: "provider:codex-app-server".to_string(),
        request_sha256: [41; 32],
        scope_sha256: [42; 32],
        payload_sha256: [43; 32],
    };
    let token = authorizer.claim(expected.clone()).await?;
    if !token.enter(&expected)?.matches(&expected) {
        return Err("process-bound token lost its exact binding".into());
    }
    // The returned pipe keeps the peer alive through both identity captures.
    drop(server.await??);
    if !timeout(issuer_timeout, peer.wait()).await??.success() {
        return Err("test issuer process failed".into());
    }
    Ok(())
}
