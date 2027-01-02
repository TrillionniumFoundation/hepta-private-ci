#![cfg(target_os = "linux")]

use std::collections::BTreeSet;
use std::error::Error as StdError;
use std::os::unix::ffi::OsStrExt;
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
    let socket_tmpdir = std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")
        .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
        .or_else(|| std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR"))
        .map_or_else(|| PathBuf::from("/tmp"), PathBuf::from);
    if !socket_tmpdir.is_absolute() {
        return Err(
            "the configured socket temporary root must be an absolute existing directory".into(),
        );
    }
    let socket_tmpdir = socket_tmpdir.canonicalize()?;
    if !socket_tmpdir.is_dir() {
        return Err("the configured socket temporary root must be a directory".into());
    }
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir_in(socket_tmpdir)?;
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
    let config_path = directory.path().join("authority.json");
    std::fs::write(&config_path, serde_json::to_vec(&config)?)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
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

#[tokio::test]
async fn production_open_rejects_a_different_pinned_executable_before_request_write() -> Result<()>
{
    let socket_tmpdir = std::env::var_os("HEPTA_NATIVE_CAPTURE_TEST_TMPDIR")
        .or_else(|| std::env::var_os("CODEX_BAZEL_LINUX_SOCKET_TMPDIR"))
        .or_else(|| std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR"))
        .map_or_else(|| PathBuf::from("/tmp"), PathBuf::from);
    if !socket_tmpdir.is_absolute() {
        return Err("socket temporary root must be absolute".into());
    }
    let socket_tmpdir = socket_tmpdir.canonicalize()?;
    if !socket_tmpdir.is_dir() {
        return Err("socket temporary root must be an existing directory".into());
    }
    let directory = tempfile::Builder::new()
        .permissions(std::fs::Permissions::from_mode(0o700))
        .tempdir_in(socket_tmpdir)?;
    let socket = directory.path().join("wrong-pin.sock");
    if socket.as_os_str().as_bytes().len() >= 104 {
        return Err("fixture socket exceeds portable Unix limit".into());
    }
    std::os::unix::net::SocketAddr::from_pathname(&socket)?;
    let issuer = codex_utils_cargo_bin::cargo_bin("test_final_use_issuer")?;
    let mut peer = Command::new(&issuer)
        .arg(&socket)
        .stdin(Stdio::piped())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .kill_on_drop(true)
        .spawn()?;
    let mut reader = peer
        .stdout
        .take()
        .ok_or("test issuer stdout was not piped")?;
    let writer = peer.stdin.take().ok_or("test issuer stdin was not piped")?;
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
    let mut executable_sha256 = format!(
        "{:x}",
        Sha256::digest(std::fs::read(peer_proc.join("exe"))?)
    );
    let replacement = if executable_sha256.ends_with('0') {
        '1'
    } else {
        '0'
    };
    executable_sha256.pop();
    executable_sha256.push(replacement);
    let cgroup = std::fs::read(peer_proc.join("cgroup"))?;
    let boot_id = std::fs::read("/proc/sys/kernel/random/boot_id")?;
    let signer = SigningKey::from_bytes(&[46; 32]);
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
            executable_sha256,
            cgroup_sha256: format!("{:x}", Sha256::digest(cgroup.trim_ascii_end())),
            boot_id_sha256: format!("{:x}", Sha256::digest(boot_id.trim_ascii_end())),
        }),
    };
    let config_path = directory.path().join("authority.json");
    let raw = serde_json::to_vec(&config)?;
    std::fs::write(&config_path, &raw)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
    let authorizer = UnixFinalUseAuthorizer::open_production(&config_path)?;
    let expected = FinalUseBinding {
        subject_id: "00000000-0000-4000-8000-000000000001".to_string(),
        destination_id: "provider:codex-app-server".to_string(),
        request_sha256: [41; 32],
        scope_sha256: [42; 32],
        payload_sha256: [43; 32],
    };
    match authorizer.claim(expected).await {
        Ok(_) => return Err("a different process pin acquired a production token".into()),
        Err(error) => assert!(
            error
                .to_string()
                .contains("connected final-use authority process identity mismatch"),
            "{error}"
        ),
    }
    let mut transferred = Vec::new();
    timeout(issuer_timeout, reader.read_to_end(&mut transferred)).await??;
    assert!(
        transferred.is_empty(),
        "a request reached an unpinned issuer"
    );
    drop(writer);
    assert!(!timeout(issuer_timeout, peer.wait()).await??.success());
    assert_eq!(std::fs::read(config_path)?, raw);
    Ok(())
}
