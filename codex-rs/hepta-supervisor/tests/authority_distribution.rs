use std::path::Path;
use std::process::Command;

use anyhow::Result;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::FleetRegistryError;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_memory::H7ArtifactSigner;
use codex_hepta_memory::H7QualificationRuntime;
use codex_hepta_memory::H7SignedArtifactEnvelope;
use codex_hepta_memory::H7SignedArtifactTransition;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::H7H89ProductionGrantSigner;
use codex_hepta_supervisor::H7H89ProductionTransition;
use codex_hepta_supervisor::ProductionAuthorityBundle;
use codex_hepta_supervisor::ProductionAuthorityError;
use codex_utils_cargo_bin::cargo_bin;
use pretty_assertions::assert_eq;

const AGENT_ID: &str = "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12";

#[test]
fn pinned_bundle_rotation_rejects_predecessor_and_accepts_current_signer() {
    let envelope = h7_envelope();
    let agent = AgentId::parse(AGENT_ID).expect("fixed AgentId");
    let old_signer =
        H7H89ProductionGrantSigner::from_seed("release-policy", 3, [3; 32]).expect("old signer");
    let current_signer = H7H89ProductionGrantSigner::from_seed("release-policy", 4, [4; 32])
        .expect("current signer");
    let h7_signer = H7ArtifactSigner::from_seed("h7-policy", 9, [7; 32]).expect("H7 signer");
    let bundle = ProductionAuthorityBundle::new(
        current_signer.signer_id(),
        current_signer.signer_epoch(),
        current_signer.verifying_key(),
        "h7-policy",
        9,
        h7_signer.verifying_key(),
    )
    .expect("bundle");
    let dir = tempfile::tempdir().expect("temporary directory");
    let path = dir.path().join("authority-bundle.json");
    std::fs::write(&path, bundle.to_json_bytes().expect("bundle JSON")).expect("write bundle");
    let (_, verifier) = ProductionAuthorityBundle::load_pinned(&path, &bundle.bundle_sha256)
        .expect("load pinned bundle");

    let old_grant = grant(&old_signer, &envelope, &agent, 11);
    assert_eq!(
        verifier.verify(
            &old_grant,
            &envelope,
            &agent,
            "release-v1",
            "release-v2",
            5,
            7,
            11,
            150,
        ),
        Err(ProductionAuthorityError::SignerEpochMismatch)
    );

    let current_grant = grant(&current_signer, &envelope, &agent, 11);
    verifier
        .verify(
            &current_grant,
            &envelope,
            &agent,
            "release-v1",
            "release-v2",
            5,
            7,
            11,
            150,
        )
        .expect("current signer grant");
}

#[test]
fn wrong_signer_stale_grant_and_authority_epoch_rollover_fail_closed() {
    let envelope = h7_envelope();
    let agent = AgentId::parse(AGENT_ID).expect("fixed AgentId");
    let current_signer = H7H89ProductionGrantSigner::from_seed("release-policy", 4, [4; 32])
        .expect("current signer");
    let wrong_signer =
        H7H89ProductionGrantSigner::from_seed("other-policy", 4, [8; 32]).expect("wrong signer");
    let h7_signer = H7ArtifactSigner::from_seed("h7-policy", 9, [7; 32]).expect("H7 signer");
    let bundle = ProductionAuthorityBundle::new(
        current_signer.signer_id(),
        current_signer.signer_epoch(),
        current_signer.verifying_key(),
        "h7-policy",
        9,
        h7_signer.verifying_key(),
    )
    .expect("bundle");
    let verifier = bundle.verifier().expect("bundle verifier");

    let wrong_grant = grant(&wrong_signer, &envelope, &agent, 11);
    assert_eq!(
        verifier.verify(
            &wrong_grant,
            &envelope,
            &agent,
            "release-v1",
            "release-v2",
            5,
            7,
            11,
            150,
        ),
        Err(ProductionAuthorityError::SignerMismatch)
    );

    let stale_epoch = grant(&current_signer, &envelope, &agent, 10);
    assert_eq!(
        verifier.verify(
            &stale_epoch,
            &envelope,
            &agent,
            "release-v1",
            "release-v2",
            5,
            7,
            11,
            150,
        ),
        Err(ProductionAuthorityError::AuthorityEpochFence {
            expected: 11,
            actual: 10,
        })
    );

    let expired = current_signer
        .sign(
            &agent,
            "release-v1",
            "release-v2",
            H7H89ProductionTransition::Upgrade,
            &envelope,
            5,
            7,
            11,
            100,
            120,
        )
        .expect("expired grant shape");
    assert_eq!(
        verifier.verify(
            &expired,
            &envelope,
            &agent,
            "release-v1",
            "release-v2",
            5,
            7,
            11,
            150,
        ),
        Err(ProductionAuthorityError::Expired)
    );
}

#[test]
fn fleet_revocation_is_observed_from_the_current_policy_owner() {
    let temp = tempfile::tempdir().expect("temporary directory");
    let root = HeptaFleetRoot::parse(temp.path().join("fleet")).expect("fleet root");
    let registry = FleetRegistry::initialize(root.clone()).expect("registry");
    let agent = AgentId::parse(AGENT_ID).expect("fixed AgentId");
    let workspace = temp.path().join("workspace");
    std::fs::create_dir(&workspace).expect("workspace");
    registry
        .register(
            AgentManifest::new(
                agent.clone(),
                WorkspaceBinding::new(
                    workspace.canonicalize().expect("canonical workspace"),
                    &root,
                )
                .expect("workspace binding"),
                ResourceBudget::local_default(),
            )
            .expect("manifest"),
        )
        .expect("register Agent");
    let source = temp.path().join("agentd");
    std::fs::write(&source, b"#!/bin/sh\nexit 0\n").expect("program bytes");
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        std::fs::set_permissions(&source, std::fs::Permissions::from_mode(0o700))
            .expect("program permissions");
    }
    let release = ReleaseId::parse("release-v2").expect("release id");
    registry
        .install_release(release.clone(), &source, Vec::new())
        .expect("install release");
    registry
        .allow_release(&agent, &release)
        .expect("allow release");
    registry
        .resolve_release(&agent, &release)
        .expect("resolve allowed release");
    registry
        .revoke_release(&agent, &release)
        .expect("revoke release");
    assert!(matches!(
        registry.resolve_release(&agent, &release),
        Err(FleetRegistryError::ReleaseRevoked { .. })
    ));
}

fn grant(
    signer: &H7H89ProductionGrantSigner,
    envelope: &H7SignedArtifactEnvelope,
    agent: &AgentId,
    authority_epoch: u64,
) -> codex_hepta_supervisor::H7H89ProductionGrant {
    signer
        .sign(
            agent,
            "release-v1",
            "release-v2",
            H7H89ProductionTransition::Upgrade,
            envelope,
            5,
            7,
            authority_epoch,
            110,
            190,
        )
        .expect("grant")
}

fn h7_envelope() -> H7SignedArtifactEnvelope {
    let mut runtime = H7QualificationRuntime::new();
    let event = codex_hepta_memory::H7TrajectoryEvent::new(
        "authority-distribution-trajectory",
        1,
        "reload",
        100,
        true,
        1,
        1,
        1,
        Sha256Digest::for_bytes(b"authority-distribution-fence"),
    )
    .expect("trajectory event");
    runtime
        .append_trajectory_event(event)
        .expect("append event");
    runtime
        .evaluate_trajectory("authority-distribution-trajectory")
        .expect("evaluate trajectory");
    let artifact = runtime
        .propose_artifact(
            "authority-distribution-artifact",
            "authority-distribution-trajectory",
            1,
        )
        .expect("artifact");
    H7ArtifactSigner::from_seed("h7-policy", 9, [7; 32])
        .expect("H7 signer")
        .sign(
            &artifact,
            None,
            H7SignedArtifactTransition::Reload,
            0,
            None,
            100,
            200,
        )
        .expect("H7 envelope")
}

fn public_key_files() -> Result<(tempfile::TempDir, ProductionAuthorityBundle)> {
    let dir = tempfile::tempdir()?;
    let grant =
        H7H89ProductionGrantSigner::from_seed("release-policy", /*signer_epoch*/ 4, [3; 32])?;
    let h7 = H7ArtifactSigner::from_seed("h7-policy", /*signer_epoch*/ 9, [7; 32])?;
    let bundle = ProductionAuthorityBundle::new(
        grant.signer_id(),
        grant.signer_epoch(),
        grant.verifying_key(),
        "h7-policy",
        /*h7_signer_epoch*/ 9,
        h7.verifying_key(),
    )?;
    std::fs::write(
        dir.path().join("grant.raw"),
        grant.verifying_key().as_bytes(),
    )?;
    let mut hex = format!("\t{}\r\n", bundle.h7_public_key_hex.to_uppercase()).into_bytes();
    // The existing trim contract accepts surrounding whitespace, up to the
    // new bounded public input size, without changing the decoded key.
    hex.resize(/*new_len*/ 8_192, b' ');
    std::fs::write(dir.path().join("h7.hex"), hex)?;
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        for name in ["grant.raw", "h7.hex"] {
            std::fs::set_permissions(
                dir.path().join(name),
                std::fs::Permissions::from_mode(/*mode*/ 0o644),
            )?;
        }
    }
    Ok((dir, bundle))
}

fn public_key_commands(root: &Path, grant: &Path, h7: &Path) -> Result<[Command; 2]> {
    let mut bundle = Command::new(cargo_bin("hepta-supervisor-authority-bundle")?);
    bundle
        .current_dir(root)
        .arg("--grant-verifier-key")
        .arg(root.join(grant))
        .args([
            "--grant-signer-id",
            "release-policy",
            "--grant-signer-epoch",
            "4",
        ])
        .arg("--h7-verifier-key")
        .arg(root.join(h7))
        .args(["--h7-signer-id", "h7-policy", "--h7-signer-epoch", "9"])
        .arg("--output")
        .arg(root.join("authority-output.json"));

    let mut legacy = Command::new(cargo_bin("hepta-supervisord")?);
    legacy
        .current_dir(root)
        .arg("--fleet-root")
        .arg(root.join("fleet"))
        // Keep these paths relative in the positive case: legacy arguments
        // deliberately have a different path contract from the bundle tool.
        .arg("--grant-verifier-key")
        .arg(grant)
        .args([
            "--grant-signer-id",
            "release-policy",
            "--grant-signer-epoch",
            "4",
        ])
        .arg("--h7-verifier-key")
        .arg(h7)
        .args(["--h7-signer-id", "h7-policy", "--h7-signer-epoch", "9"]);
    Ok([bundle, legacy])
}

#[test]
fn public_key_binaries_accept_raw_and_trimmed_public_keys() -> Result<()> {
    let (dir, expected_bundle) = public_key_files()?;
    let root = dir.path();
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet_root)?;
    // A valid-key daemon must reach a distinct post-parse boundary without
    // becoming a resident owner, including with production authority enabled.
    std::fs::create_dir(registry.layout().agents_root().join("invalid-agent-id"))?;
    let [mut bundle, mut legacy] =
        public_key_commands(root, Path::new("grant.raw"), Path::new("h7.hex"))?;
    let output = bundle.output()?;
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    let stored: ProductionAuthorityBundle =
        serde_json::from_slice(&std::fs::read(root.join("authority-output.json"))?)?;
    assert_eq!(stored, expected_bundle);
    assert_eq!(
        String::from_utf8(output.stdout)?.trim(),
        stored.bundle_sha256.as_str()
    );

    let output = legacy.output()?;
    assert!(!output.status.success());
    let error = String::from_utf8(output.stderr)?;
    let expected_boundary = if !codex_hepta_supervisor::PRODUCTION_AUTHORITY_FEATURE_ENABLED {
        "signed production authority feature is disabled in this build"
    } else if cfg!(unix) {
        "corrupt fleet control state:"
    } else {
        "supervisord process hosting is supported only on Unix hosts"
    };
    assert!(
        error.contains(expected_boundary),
        "unexpected post-key boundary: {error}"
    );
    #[cfg(unix)]
    {
        use std::os::unix::fs::PermissionsExt;
        for name in ["grant.raw", "h7.hex"] {
            assert_eq!(
                std::fs::metadata(root.join(name))?.permissions().mode() & 0o7777,
                0o644
            );
        }
    }
    Ok(())
}

fn reject_public_key_input(root: &Path, bad: &Path, expected_error: &str) -> Result<()> {
    for (grant, h7) in [(bad, Path::new("h7.hex")), (Path::new("grant.raw"), bad)] {
        for mut command in public_key_commands(root, grant, h7)? {
            let output = command.output()?;
            assert!(!output.status.success());
            let error = String::from_utf8(output.stderr)?;
            assert!(
                error.contains(expected_error),
                "unexpected key rejection: {error}"
            );
        }
    }
    assert!(!root.join("authority-output.json").exists());
    assert!(!root.join("fleet").exists());
    Ok(())
}

#[test]
fn public_key_binaries_reject_oversized_inputs() -> Result<()> {
    let (dir, bundle) = public_key_files()?;
    // This is otherwise valid hex followed only by allowed whitespace. The
    // old unbounded readers accepted it after trim, so the limit is observed.
    let mut bytes = bundle.grant_public_key_hex.into_bytes();
    bytes.resize(/*new_len*/ 8_193, b' ');
    let path = dir.path().join("oversized.pub");
    std::fs::write(&path, bytes)?;
    reject_public_key_input(dir.path(), &path, "exceeds 8192 bytes")
}

#[test]
fn public_key_binaries_reject_directory_inputs() -> Result<()> {
    let (dir, _) = public_key_files()?;
    let path = dir.path().join("key-directory");
    std::fs::create_dir(&path)?;
    reject_public_key_input(
        dir.path(),
        &path,
        "must be a bounded regular non-symlink file",
    )
}

#[cfg(unix)]
#[test]
fn public_key_binaries_reject_symlink_and_fifo_inputs() -> Result<()> {
    use std::os::unix::ffi::OsStrExt;

    let (dir, _) = public_key_files()?;
    let link = dir.path().join("key-symlink");
    std::os::unix::fs::symlink(dir.path().join("grant.raw"), &link)?;
    reject_public_key_input(
        dir.path(),
        &link,
        "must be a bounded regular non-symlink file",
    )?;

    let fifo = dir.path().join("key-fifo");
    let name = std::ffi::CString::new(fifo.as_os_str().as_bytes())?;
    let mode = 0o600;
    // SAFETY: name is a NUL-terminated path within the owned temporary
    // directory and remains alive for the duration of this call.
    let result = unsafe { libc::mkfifo(name.as_ptr(), mode) };
    assert_eq!(
        result,
        0,
        "create FIFO: {}",
        std::io::Error::last_os_error()
    );
    reject_public_key_input(
        dir.path(),
        &fifo,
        "must be a bounded regular non-symlink file",
    )
}
