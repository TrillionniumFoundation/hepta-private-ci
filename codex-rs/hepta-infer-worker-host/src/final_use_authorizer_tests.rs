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
    let expected = binding(/*label*/ 11);
    let server_signer = signer.clone();
    let server = tokio::spawn(async move {
        serve_once(
            &listener,
            Some(&server_signer),
            revocations(/*revision*/ 1, &[]),
            /*nonce*/ 7,
            /*denial_reason*/ None,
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
        serve_once(
            &listener,
            Some(&forged),
            revocations(/*revision*/ 1, &[]),
            /*nonce*/ 8,
            /*denial_reason*/ None,
        )
        .await
    });

    if authorizer.claim(binding(/*label*/ 21)).await.is_ok() {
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
            /*signer*/ None,
            revocations(/*revision*/ 2, &["revoked-before-entry"]),
            /*nonce*/ 9,
            Some("policy denied"),
        )
        .await?;
        serve_once(
            &listener,
            Some(&server_signer),
            revocations(/*revision*/ 1, &[]),
            /*nonce*/ 10,
            /*denial_reason*/ None,
        )
        .await
    });

    if authorizer.claim(binding(/*label*/ 31)).await.is_ok() {
        return Err("authority denial was ignored".into());
    }
    if authorizer.claim(binding(/*label*/ 32)).await.is_ok() {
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
    assert!(validate_connected_issuer_process(/*pid*/ None, Some(&wrong_boot)).is_err());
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
                serve_once(
                    &listener,
                    Some(&signer),
                    revocations(/*revision*/ 1, &[]),
                    nonce,
                    /*denial_reason*/ None,
                ),
            )
            .await
            .map_err(|_| "test issuer did not receive the expected claim")??;
        }
        Ok(())
    });
    Ok((authorizer, issuer))
}

#[cfg(target_os = "linux")]
fn current_process_identity() -> Result<IssuerProcessIdentityConfig> {
    let snapshot = capture_issuer_process_identity(std::process::id())?;
    Ok(IssuerProcessIdentityConfig {
        executable_sha256: snapshot.executable_sha256,
        cgroup_sha256: snapshot.cgroup_sha256,
        boot_id_sha256: snapshot.boot_id_sha256,
    })
}

#[cfg(target_os = "linux")]
#[test]
fn linux_issuer_process_identity_rejects_same_uid_substitution() -> Result<()> {
    let expected = current_process_identity()?;
    let guard = validate_connected_issuer_process(Some(std::process::id()), Some(&expected))?
        .ok_or("expected a process identity guard")?;
    guard.revalidate()?;

    let mut wrong_executable = expected.clone();
    wrong_executable.executable_sha256 = "1".repeat(64);
    assert!(
        validate_connected_issuer_process(Some(std::process::id()), Some(&wrong_executable),)
            .is_err()
    );

    let mut wrong_cgroup = expected.clone();
    wrong_cgroup.cgroup_sha256 = "2".repeat(64);
    assert!(
        validate_connected_issuer_process(Some(std::process::id()), Some(&wrong_cgroup)).is_err()
    );

    let mut wrong_boot = expected;
    wrong_boot.boot_id_sha256 = "3".repeat(64);
    assert!(
        validate_connected_issuer_process(Some(std::process::id()), Some(&wrong_boot)).is_err()
    );
    assert!(validate_connected_issuer_process(None, Some(&wrong_boot)).is_err());
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn linux_production_open_requires_process_identity() -> Result<()> {
    let directory = tempfile::tempdir()?;
    std::fs::set_permissions(directory.path(), std::fs::Permissions::from_mode(0o700))?;
    let signer = SigningKey::from_bytes(&[46; 32]);
    let config_path = directory.path().join("authority.json");
    let value = config(
        directory.path(),
        directory.path().join("unused.sock"),
        signer.verifying_key().to_bytes(),
    );
    std::fs::write(&config_path, serde_json::to_vec(&value)?)?;
    std::fs::set_permissions(&config_path, std::fs::Permissions::from_mode(0o600))?;
    assert!(UnixFinalUseAuthorizer::open_production(&config_path).is_err());
    Ok(())
}

#[cfg(target_os = "linux")]
#[test]
fn linux_pinned_process_revalidation_rejects_changed_instance_identity() -> Result<()> {
    let expected = current_process_identity()?;
    let mut guard = validate_connected_issuer_process(Some(std::process::id()), Some(&expected))?
        .ok_or("expected a process identity guard")?;
    guard.revalidate()?;
    guard.initial.start_time_ticks = guard
        .initial
        .start_time_ticks
        .checked_add(1)
        .ok_or("test process identity overflow")?;
    assert!(guard.revalidate().is_err());
    Ok(())
}
