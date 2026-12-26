use super::*;

use std::os::unix::fs::PermissionsExt;

use ed25519_dalek::SigningKey;
use tokio::net::UnixListener;

#[path = "final_use_issuer_test_support.rs"]
mod issuer_fixture;

fn binding(label: u8) -> FinalUseBinding {
    FinalUseBinding {
        subject_id: "00000000-0000-4000-8000-000000000001".to_string(),
        destination_id: "provider:codex-app-server".to_string(),
        request_sha256: [label; 32],
        scope_sha256: [label.saturating_add(1); 32],
        payload_sha256: [label.saturating_add(2); 32],
    }
}

fn revocations(revision: u64, revoked: &[&str]) -> FinalUseRevocations {
    FinalUseRevocations {
        authority_epoch: 9,
        revision,
        revoked_grant_ids: revoked.iter().map(|value| (*value).to_string()).collect(),
    }
}

fn config(root: &Path, socket: PathBuf, verifying_key: [u8; 32]) -> FinalUseAuthorizerConfig {
    FinalUseAuthorizerConfig {
        issuer_socket: socket,
        issuer_uid: rustix::process::geteuid().as_raw(),
        signer_id: "authority-owner".to_string(),
        verifying_key,
        authority_state_dir: root.join("authority-state"),
        authority_epoch: 9,
        revocation_revision: 1,
        revoked_grant_ids: BTreeSet::new(),
        issuer_timeout_ms: 2_000,
        issuer_process_identity: None,
    }
}

async fn listener(root: &Path, name: &str) -> Result<(UnixListener, PathBuf)> {
    std::fs::set_permissions(root, std::fs::Permissions::from_mode(0o700))?;
    let socket = root.join(name);
    let listener = UnixListener::bind(&socket)?;
    std::fs::set_permissions(&socket, std::fs::Permissions::from_mode(0o660))?;
    Ok((listener, socket))
}

async fn serve_once(
    listener: &UnixListener,
    signer: Option<&SigningKey>,
    head: FinalUseRevocations,
    nonce: u8,
    denial_reason: Option<&str>,
) -> Result<()> {
    let (stream, _) = listener.accept().await?;
    let (reader, writer) = stream.into_split();
    issuer_fixture::serve_connection(reader, writer, signer, head, nonce, denial_reason).await?;
    Ok(())
}

#[tokio::test]
async fn exact_signed_grant_becomes_one_entry_verified_token() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let (listener, socket) = listener(directory.path(), "authority.sock").await?;
    let signer = SigningKey::from_bytes(&[41; 32]);
    let authorizer = UnixFinalUseAuthorizer::from_config(config(
        directory.path(),
        socket,
        signer.verifying_key().to_bytes(),
    ))?;
    let expected = binding(11);
    let server_signer = signer.clone();
    let server = tokio::spawn(async move {
        serve_once(
            &listener,
            Some(&server_signer),
            revocations(1, &[]),
            7,
            None,
        )
        .await
    });

    let token = authorizer.claim(expected.clone()).await?;
    if token.witness_sha256() == [0; 32] {
        return Err("verified token witness was empty".into());
    }
    let entered = token.enter(&expected)?;
    if !entered.matches(&expected) {
        return Err("entered token lost its exact binding".into());
    }
    server.await??;
    Ok(())
}

#[tokio::test]
async fn forged_grant_never_reaches_effect_entry() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let (listener, socket) = listener(directory.path(), "forged.sock").await?;
    let trusted = SigningKey::from_bytes(&[42; 32]);
    let forged = SigningKey::from_bytes(&[43; 32]);
    let authorizer = UnixFinalUseAuthorizer::from_config(config(
        directory.path(),
        socket,
        trusted.verifying_key().to_bytes(),
    ))?;
    let server = tokio::spawn(async move {
        serve_once(&listener, Some(&forged), revocations(1, &[]), 8, None).await
    });

    if authorizer.claim(binding(21)).await.is_ok() {
        return Err("forged final-use grant was accepted".into());
    }
    server.await??;
    Ok(())
}

#[tokio::test]
async fn endpoint_denial_updates_head_and_old_head_cannot_roll_back() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let (listener, socket) = listener(directory.path(), "revocation.sock").await?;
    let signer = SigningKey::from_bytes(&[44; 32]);
    let authorizer = UnixFinalUseAuthorizer::from_config(config(
        directory.path(),
        socket,
        signer.verifying_key().to_bytes(),
    ))?;
    let server_signer = signer.clone();
    let server = tokio::spawn(async move {
        serve_once(
            &listener,
            None,
            revocations(2, &["revoked-before-entry"]),
            9,
            Some("policy denied"),
        )
        .await?;
        serve_once(
            &listener,
            Some(&server_signer),
            revocations(1, &[]),
            10,
            None,
        )
        .await
    });

    if authorizer.claim(binding(31)).await.is_ok() {
        return Err("authority denial was ignored".into());
    }
    if authorizer.claim(binding(32)).await.is_ok() {
        return Err("older revocation head rolled authority state back".into());
    }
    server.await??;
    Ok(())
}

#[test]
fn connected_issuer_peer_uid_must_match_configured_owner() {
    let owner = rustix::process::geteuid().as_raw();
    assert!(validate_issuer_peer_uid(owner, owner).is_ok());
    let other = owner
        .checked_add(1)
        .unwrap_or_else(|| owner.saturating_sub(1));
    assert!(validate_issuer_peer_uid(other, owner).is_err());
}

#[cfg(target_os = "linux")]
#[test]
fn linux_issuer_process_pin_checks_each_field() -> Result<()> {
    let snapshot = IssuerProcessSnapshot {
        pid: 1,
        start_time_ticks: 1,
        executable_sha256: "a".repeat(64),
        cgroup_sha256: "b".repeat(64),
        boot_id_sha256: "c".repeat(64),
    };
    let expected = IssuerProcessIdentityConfig {
        executable_sha256: snapshot.executable_sha256.clone(),
        cgroup_sha256: snapshot.cgroup_sha256.clone(),
        boot_id_sha256: snapshot.boot_id_sha256.clone(),
    };
    validate_issuer_process_snapshot(&snapshot, &expected)?;
    let mut wrong_executable = expected.clone();
    wrong_executable.executable_sha256 = "1".repeat(64);
    assert!(validate_issuer_process_snapshot(&snapshot, &wrong_executable).is_err());
    let mut wrong_cgroup = expected.clone();
    wrong_cgroup.cgroup_sha256 = "2".repeat(64);
    assert!(validate_issuer_process_snapshot(&snapshot, &wrong_cgroup).is_err());
    let mut wrong_boot = expected;
    wrong_boot.boot_id_sha256 = "3".repeat(64);
    assert!(validate_issuer_process_snapshot(&snapshot, &wrong_boot).is_err());
    assert!(validate_connected_issuer_process(None, Some(&wrong_boot)).is_err());
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn linux_production_open_keeps_legacy_config_and_rejects_an_invalid_pin() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let signer = SigningKey::from_bytes(&[46; 32]);
    let config_path = directory.path().join("authority.json");
    let mut value = config(
        directory.path(),
        directory.path().join("unused.sock"),
        signer.verifying_key().to_bytes(),
    );
    let legacy = serde_json::to_vec(&value)?;
    std::fs::write(&config_path, legacy)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
    drop(UnixFinalUseAuthorizer::open(&config_path)?);

    value.issuer_process_identity = Some(IssuerProcessIdentityConfig {
        executable_sha256: String::new(),
        cgroup_sha256: "1".repeat(64),
        boot_id_sha256: "2".repeat(64),
    });
    std::fs::write(&config_path, serde_json::to_vec(&value)?)?;
    assert!(UnixFinalUseAuthorizer::open(&config_path).is_err());
    Ok(())
}

/// Bounded test issuer over the production Unix protocol. Only this separate
/// test task holds the signing key; the worker receives the verifier-only port.
pub(crate) async fn independent_test_authorizer(
    root: &Path,
    expected_claims: u8,
) -> Result<(UnixFinalUseAuthorizer, tokio::task::JoinHandle<Result<()>>)> {
    let (listener, socket) = listener(root, "cognitive-authority.sock").await?;
    let signer = SigningKey::from_bytes(&[79; 32]);
    let authorizer = UnixFinalUseAuthorizer::from_config(config(
        root,
        socket,
        signer.verifying_key().to_bytes(),
    ))?;
    let issuer = tokio::spawn(async move {
        for nonce in 1..=expected_claims {
            timeout(
                Duration::from_secs(30),
                serve_once(&listener, Some(&signer), revocations(1, &[]), nonce, None),
            )
            .await
            .map_err(|_| "test issuer did not receive the expected claim")??;
        }
        Ok(())
    });
    Ok((authorizer, issuer))
}

#[cfg(target_os = "linux")]
struct IssuerProcessFixture(std::process::Child);

#[cfg(target_os = "linux")]
impl IssuerProcessFixture {
    fn start() -> Result<Self> {
        // Retaining stdin keeps this process alive without a timed sleep.
        let child = std::process::Command::new("/bin/cat")
            .stdin(std::process::Stdio::piped())
            .stdout(std::process::Stdio::null())
            .stderr(std::process::Stdio::null())
            .spawn()?;
        Ok(Self(child))
    }
}

#[cfg(target_os = "linux")]
impl Drop for IssuerProcessFixture {
    fn drop(&mut self) {
        let _ = self.0.kill();
        let _ = self.0.wait();
    }
}

#[cfg(target_os = "linux")]
fn process_identity(pid: u32) -> Result<IssuerProcessIdentityConfig> {
    let snapshot = capture_issuer_process_identity(pid)?;
    Ok(IssuerProcessIdentityConfig {
        executable_sha256: snapshot.executable_sha256,
        cgroup_sha256: snapshot.cgroup_sha256,
        boot_id_sha256: snapshot.boot_id_sha256,
    })
}

#[cfg(target_os = "linux")]
#[test]
fn linux_issuer_process_identity_rejects_same_uid_substitution() -> Result<()> {
    use std::os::unix::fs::MetadataExt;

    // Exercise a live same-UID process within the production executable bound.
    // The instrumented test binary can be larger than that bound.
    let process = IssuerProcessFixture::start()?;
    let pid = process.0.id();
    assert_eq!(
        std::fs::metadata(format!("/proc/{pid}"))?.uid(),
        rustix::process::geteuid().as_raw()
    );
    let expected = process_identity(pid)?;
    let guard = validate_connected_issuer_process(Some(pid), Some(&expected))?
        .ok_or("expected a process identity guard")?;
    guard.revalidate()?;

    let mut wrong_executable = expected.clone();
    wrong_executable.executable_sha256 = "1".repeat(64);
    assert!(validate_connected_issuer_process(Some(pid), Some(&wrong_executable),).is_err());

    let mut wrong_cgroup = expected.clone();
    wrong_cgroup.cgroup_sha256 = "2".repeat(64);
    assert!(validate_connected_issuer_process(Some(pid), Some(&wrong_cgroup)).is_err());

    let mut wrong_boot = expected;
    wrong_boot.boot_id_sha256 = "3".repeat(64);
    assert!(validate_connected_issuer_process(Some(pid), Some(&wrong_boot)).is_err());
    assert!(validate_connected_issuer_process(None, Some(&wrong_boot)).is_err());
    Ok(())
}

fn write_production_config(path: &Path, value: &FinalUseAuthorizerConfig) -> Result<()> {
    use std::io::Write;
    use std::os::unix::fs::OpenOptionsExt;

    let mut file = std::fs::OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(path)?;
    file.write_all(&serde_json::to_vec(value)?)?;
    Ok(())
}

fn production_fixture_config(root: &Path, socket: PathBuf) -> FinalUseAuthorizerConfig {
    let signer = SigningKey::from_bytes(&[47; 32]);
    let value = config(root, socket, signer.verifying_key().to_bytes());
    // These structurally valid fixture values must never reach a peer in the
    // permission/ancestry rejection tests below.
    #[cfg(target_os = "linux")]
    let value = FinalUseAuthorizerConfig {
        issuer_process_identity: Some(IssuerProcessIdentityConfig {
            executable_sha256: "a".repeat(64),
            cgroup_sha256: "b".repeat(64),
            boot_id_sha256: "c".repeat(64),
        }),
        ..value
    };
    value
}

#[cfg(target_os = "linux")]
#[test]
fn production_open_requires_a_configured_linux_pin_before_state_creation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let signer = SigningKey::from_bytes(&[48; 32]);
    let value = config(
        directory.path(),
        directory.path().join("unused.sock"),
        signer.verifying_key().to_bytes(),
    );
    let config_path = directory.path().join("production.json");
    write_production_config(&config_path, &value)?;
    let Err(error) = UnixFinalUseAuthorizer::open_production(&config_path) else {
        return Err("production entry accepted a missing Linux process pin".into());
    };
    assert!(
        error
            .to_string()
            .contains("requires a configured Linux issuer process identity")
    );
    assert!(!value.authority_state_dir.exists());
    // The separate legacy interface keeps its original active compatibility test.
    drop(UnixFinalUseAuthorizer::open(&config_path)?);
    Ok(())
}

#[test]
fn production_open_requires_protected_configuration_before_state_creation() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let value = production_fixture_config(directory.path(), directory.path().join("unused.sock"));
    let config_path = directory.path().join("production.json");
    write_production_config(&config_path, &value)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o666))?;
    let Err(error) = UnixFinalUseAuthorizer::open_production(&config_path) else {
        return Err("production entry accepted writable authority configuration".into());
    };
    assert!(
        error
            .to_string()
            .contains("protected root/owner regular file")
    );
    assert!(!value.authority_state_dir.exists());
    Ok(())
}

#[tokio::test]
async fn production_exchange_rejects_writable_intermediate_socket_ancestor() -> Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))?;
    let intermediate = root.join("intermediate");
    let private_socket_root = intermediate.join("socket-owner");
    std::fs::create_dir_all(&private_socket_root)?;
    std::fs::set_permissions(&intermediate, std::fs::Permissions::from_mode(0o700))?;
    std::fs::set_permissions(&private_socket_root, std::fs::Permissions::from_mode(0o700))?;
    let (_listener, socket) = listener(&private_socket_root, "a.sock").await?;
    let value = production_fixture_config(&root, socket.clone());
    let config_path = root.join("production.json");
    write_production_config(&config_path, &value)?;
    let authorizer = UnixFinalUseAuthorizer::open_production(&config_path)?;
    // The safe immediate parent is insufficient when an earlier ancestor can
    // be rewritten. Both checks use the real owned temporary directories.
    validate_pinned_issuer_ancestors(&private_socket_root, value.issuer_uid)?;
    std::fs::set_permissions(&intermediate, std::fs::Permissions::from_mode(0o777))?;
    validate_issuer_socket(&socket, value.issuer_uid)?;
    let Err(error) = authorizer.request_grant(&binding(51)).await else {
        return Err("production exchange accepted unsafe socket ancestry".into());
    };
    assert!(
        error
            .to_string()
            .contains("final-use issuer socket ancestry is not protected")
    );
    Ok(())
}
