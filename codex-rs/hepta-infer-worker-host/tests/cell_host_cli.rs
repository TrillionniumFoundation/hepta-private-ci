//! Actual supported argv reaches the explicit host-v2 decoder. No model is
//! admitted by these negative filesystem/dispatch controls.
#![cfg(target_os = "linux")]

use std::fs::File;
use std::fs::OpenOptions;
use std::io::Write;
use std::os::fd::AsRawFd;
use std::os::fd::FromRawFd;
use std::os::unix::fs::OpenOptionsExt;
use std::os::unix::fs::PermissionsExt;
use std::os::unix::process::CommandExt;
use std::process::Child;
use std::process::Command;
use std::process::Output;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;

type TestResult<T> = Result<T, Box<dyn std::error::Error + Send + Sync>>;

struct OwnedChild(Option<Child>);
impl Drop for OwnedChild {
    fn drop(&mut self) {
        if let Some(child) = &mut self.0 {
            let _ = child.kill();
            let _ = child.wait();
        }
    }
}

fn cli(args: &[String]) -> TestResult<Output> {
    use codex_hepta_agentd::EvidenceRecoveryFrontierV4;
    use codex_hepta_agentd::EvidenceRecoveryImageMode;
    use codex_hepta_agentd::evidence_recovery_frontier_v4_signing_bytes;
    use codex_hepta_agentd::prepare_evidence_recovery_image;
    use codex_hepta_contracts::AgentId;
    use codex_hepta_contracts::pq_auth::ML_DSA_65_SIGNATURE_BYTES;
    use codex_hepta_contracts::pq_auth::PqNativeSigningKey;
    use codex_hepta_contracts::pq_auth::ml_dsa_65_key_id_from_spki;
    use codex_hepta_fleet::AgentLifecycle;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use std::os::unix::fs::DirBuilderExt;
    use std::time::SystemTime;
    use std::time::UNIX_EPOCH;

    // Host decoding follows the original registered, independently signed
    // recovery preflight. Prepare those real prerequisites in a separate fixture.
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let fleet = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet.clone())?;
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace)?;
    let agent =
        AgentId::parse("00000000-0000-4000-8000-000000000001").map_err(std::io::Error::other)?;
    let record = registry.register(AgentManifest::new(
        agent.clone(),
        WorkspaceBinding::new(&workspace, &fleet)?,
        ResourceBudget::local_default(),
    )?)?;
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?;
    let prepared = runtime.block_on(prepare_evidence_recovery_image(
        fleet.as_path(),
        &agent,
        record.lifecycle.generation,
        EvidenceRecoveryImageMode::Initialize,
    ))?;
    assert_eq!(
        (
            prepared.schema_version,
            prepared.agent_id,
            prepared.registry_generation,
            prepared.mode,
            prepared.bound_store_id,
        ),
        (
            1,
            agent.clone(),
            record.lifecycle.generation,
            EvidenceRecoveryImageMode::Initialize,
            None,
        )
    );
    let seed = [62; 32].into();
    let spki = PqNativeSigningKey::public_spki_from_seed(&seed);
    let key = PqNativeSigningKey::from_owned_seed(seed, ml_dsa_65_key_id_from_spki(&spki)?)?;
    let mut frontier = EvidenceRecoveryFrontierV4 {
        schema_version: 4,
        authentication_profile: "ml_dsa65_v2".into(),
        store_id: format!("store:fixture:{agent}"),
        frontier_generation: 1,
        snapshot: prepared.snapshot,
        source_commit: "e".repeat(/*n*/ 40),
        source_tree: "f".repeat(/*n*/ 40),
        created_at_unix_ms: u64::try_from(
            SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
        )?,
        signer_principal_id: "issuer:fixture-recovery".into(),
        signer_key_epoch: 1,
        signer_public_key_id_hex: hex(&key.public_key_id()),
        signature_hex: "00".repeat(ML_DSA_65_SIGNATURE_BYTES),
    };
    frontier.signature_hex =
        hex(&key.sign_exact_message(&evidence_recovery_frontier_v4_signing_bytes(&frontier)?)?);
    let recovery = root.join("recovery");
    std::fs::DirBuilder::new()
        .mode(/*mode*/ 0o700)
        .create(&recovery)?;
    let frontier_file = recovery.join("frontier.json");
    let trust_file = recovery.join("trust.json");
    for (path, value) in [
        (&frontier_file, serde_json::to_value(&frontier)?),
        (
            &trust_file,
            serde_json::json!({
                "schemaVersion": 2, "authenticationProfile": "ml_dsa65_v2",
                "storeId": frontier.store_id, "minimumFrontierGeneration": 1,
                "signerPrincipalId": frontier.signer_principal_id, "signerKeyEpoch": 1,
                "publicSpkiHex": hex(key.public_spki()), "publicKeyIdHex": hex(&key.public_key_id()),
                "revoked": false
            }),
        ),
    ] {
        let mut file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .mode(/*mode*/ 0o600)
            .open(path)?;
        file.write_all(&serde_json::to_vec(&value)?)?;
        file.sync_all()?;
    }
    registry.compare_and_transition(
        &agent,
        record.lifecycle.generation,
        AgentLifecycle::Starting,
    )?;
    let mut command = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-neural-agentd")?);
    command
        .current_dir(&workspace)
        .env(codex_hepta_paths::HEPTA_FLEET_ROOT_ENV, fleet.as_path())
        .env("HEPTA_AGENT_ID", agent.as_str())
        .env(
            "HEPTA_AGENT_GENERATION",
            (record.lifecycle.generation + 1).to_string(),
        )
        .env("HEPTA_AGENT_HOME", record.layout.home_root())
        .env("HEPTA_AGENT_RUN_ROOT", record.layout.run_root())
        .env("CODEX_HOME", record.layout.home_root())
        .args(args)
        .arg("--evidence-recovery-frontier-file")
        .arg(frontier_file)
        .arg("--evidence-recovery-frontier-trust-file")
        .arg(trust_file);
    let output = run_command(command)?;
    assert!(!record.layout.agentd_control_socket().exists());
    assert!(!record.layout.app_server_socket().exists());
    Ok(output)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

fn run_command(mut command: Command) -> TestResult<Output> {
    if !command
        .get_envs()
        .any(|(name, value)| name == codex_hepta_paths::HEPTA_FLEET_ROOT_ENV && value.is_some())
    {
        command.env_remove(codex_hepta_paths::HEPTA_FLEET_ROOT_ENV);
    }
    let child = command
        .stdin(Stdio::null())
        .stdout(Stdio::piped())
        .stderr(Stdio::piped())
        .spawn()?;
    let mut owner = OwnedChild(Some(child));
    let deadline = Instant::now() + Duration::from_secs(/*secs*/ 10);
    loop {
        if owner
            .0
            .as_mut()
            .ok_or("CLI child owner missing")?
            .try_wait()?
            .is_some()
        {
            return Ok(owner
                .0
                .take()
                .ok_or("CLI child owner missing")?
                .wait_with_output()?);
        }
        assert!(Instant::now() < deadline, "neural CLI child deadline");
        std::thread::sleep(Duration::from_millis(/*millis*/ 5));
    }
}

#[test]
fn actual_cell_daemon_rejects_anonymous_image_before_aliases_but_keeps_old_dispatch()
-> TestResult<()> {
    let directory = tempfile::tempdir().unwrap();
    let original = codex_utils_cargo_bin::cargo_bin("hepta-neural-agentd").unwrap();
    // SAFETY: a static NUL-terminated name and valid Linux flags create a new FD.
    let fd = unsafe {
        libc::memfd_create(
            c"hepta-cell-cli-fixture".as_ptr(),
            libc::MFD_CLOEXEC | libc::MFD_ALLOW_SEALING,
        )
    };
    assert!(fd >= 0, "native sealed-image fixture creation failed");
    // SAFETY: fd is a new successful memfd, transferred exactly once to File.
    let mut sealed = unsafe { File::from_raw_fd(fd) };
    std::io::copy(&mut File::open(&original).unwrap(), &mut sealed).unwrap();
    sealed
        .set_permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
        .unwrap();
    let seals = libc::F_SEAL_SEAL | libc::F_SEAL_WRITE | libc::F_SEAL_GROW | libc::F_SEAL_SHRINK;
    // SAFETY: the live FD is owned above, and F_ADD_SEALS takes the integer mask.
    assert_eq!(
        unsafe { libc::fcntl(sealed.as_raw_fd(), libc::F_ADD_SEALS, seals) },
        0
    );
    let fd_path = format!("/proc/self/fd/{}", sealed.as_raw_fd());
    let message = "Cell-v2 requires a reopenable native image";
    for (name, args) in [
        ("help", vec!["--host-format", "cell-v2", "--help"]),
        (
            "cold",
            vec![
                "--host-format",
                "cell-v2",
                "--host-config",
                "/absent-controlled-host",
                "--host-config-sha256",
                "0101010101010101010101010101010101010101010101010101010101010101",
            ],
        ),
    ] {
        let home = directory.path().join(name);
        let mut command = Command::new(&fd_path);
        command.args(args).env("CODEX_HOME", &home);
        let rejected = run_command(command)?;
        assert!(!rejected.status.success());
        assert!(String::from_utf8_lossy(&rejected.stderr).contains(message));
        assert!(rejected.stdout.is_empty());
        assert!(!home.exists(), "Cell image rejection must precede aliases");
    }
    let mut named = Command::new(original);
    named
        .args(["--host-format", "cell-v2", "--help"])
        .env("CODEX_HOME", directory.path().join("named"));
    let named = run_command(named)?;
    assert!(named.status.success());
    assert!(
        String::from_utf8_lossy(&named.stdout).contains("--host-format owner-v1|owner-v2|cell-v2")
    );

    let mut legacy = Command::new(&fd_path);
    legacy
        .args(["--host-format", "owner-v1", "--help"])
        .env("CODEX_HOME", directory.path().join("legacy"));
    assert!(
        run_command(legacy)?.status.success(),
        "the explicit Cell gate must not redefine owner-v1"
    );

    let mut owner_v2 = Command::new(&fd_path);
    owner_v2
        .args(["--host-format", "owner-v2", "--help"])
        .env("CODEX_HOME", directory.path().join("owner-v2"));
    assert!(
        run_command(owner_v2)?.status.success(),
        "the explicit Cell gate must not redefine owner-v2"
    );

    let helper_home = directory.path().join("helper");
    let mut helper = Command::new(&fd_path);
    helper
        .arg0("apply_patch")
        .args(["--host-format", "cell-v2"])
        .env("CODEX_HOME", &helper_home);
    let helper = run_command(helper)?;
    assert_eq!(helper.status.code(), Some(2));
    assert!(
        String::from_utf8_lossy(&helper.stderr)
            .contains("apply_patch accepts exactly one argument")
    );
    assert!(!String::from_utf8_lossy(&helper.stderr).contains(message));
    assert!(
        !helper_home.exists(),
        "original helper dispatch must precede daemon preflight"
    );
    Ok(())
}

#[test]
fn actual_argv_selects_v2_strict_decoder_before_any_fleet_or_model_owner() -> TestResult<()> {
    let directory = tempfile::tempdir().unwrap();
    let path = directory.path().canonicalize().unwrap().join("host.json");
    let raw = br#"{"schema":"hepta-smollm-cognitive-cell-host-v2"}"#;
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)
        .unwrap()
        .write_all(raw)
        .unwrap();
    let mut args = vec![
        "--host-config".to_owned(),
        path.display().to_string(),
        "--host-config-sha256".to_owned(),
        Digest32::of_bytes(raw).to_string(),
    ];
    let legacy = cli(&args)?;
    assert!(!legacy.status.success());
    assert!(String::from_utf8_lossy(&legacy.stderr).contains("missing field `descriptor`"));
    args.extend(["--host-format".to_owned(), "cell-v2".to_owned()]);
    let cell = cli(&args)?;
    assert!(!cell.status.success());
    assert!(String::from_utf8_lossy(&cell.stderr).contains("missing field `owner`"));
    assert_eq!(
        (legacy.stdout, cell.stdout),
        (Vec::<u8>::new(), Vec::<u8>::new())
    );
    assert_eq!(std::fs::read_dir(directory.path()).unwrap().count(), 1);
    Ok(())
}

#[test]
fn actual_argv_rejects_unknown_and_duplicate_formats_without_fallback() -> TestResult<()> {
    let base = vec![
        "--host-config".to_owned(),
        "/absent-controlled-host".to_owned(),
        "--host-config-sha256".to_owned(),
        Digest32::from_array([1; 32]).to_string(),
    ];
    let mut args = base.clone();
    args.extend(["--host-format".to_owned(), "cell-v999".to_owned()]);
    let unknown = cli(&args)?;
    assert!(!unknown.status.success());
    assert!(String::from_utf8_lossy(&unknown.stderr).contains("unsupported neural host format"));
    args = base;
    args.extend([
        "--host-format".to_owned(),
        "cell-v2".to_owned(),
        "--host-format".to_owned(),
        "owner-v1".to_owned(),
    ]);
    let duplicate = cli(&args)?;
    assert!(!duplicate.status.success());
    assert!(
        String::from_utf8_lossy(&duplicate.stderr)
            .contains("unknown or duplicate neural host flag")
    );
    assert_eq!(
        (unknown.stdout, duplicate.stdout),
        (Vec::<u8>::new(), Vec::<u8>::new())
    );
    Ok(())
}

#[test]
fn explicit_owner_v2_requires_its_runtime_snapshot_before_environment_or_model_owners()
-> TestResult<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let path = root.join("owner-v2.json");
    let digest = Digest32::from_array([1; 32]).to_string();
    // Every other worker field is present so the V2-specific snapshot is the
    // first missing field. No referenced file or runtime owner is opened.
    let pin = serde_json::json!({"path": root.join("absent"), "sha256": digest});
    let raw = serde_json::to_vec(&serde_json::json!({
        "schema": "hepta-smollm-cognitive-host-v2",
        "descriptor": pin,
        "worker": {
            "python": root.join("python"),
            "script": root.join("worker.py"),
            "materials": root.join("materials"),
            "run_directory": root.join("run"),
            "source_pins": {},
            "target_contract": pin,
            "wrapped_adapter": pin,
            "contract_digest": digest,
            "adapter_digest": digest,
            "backbone_digest": digest,
            "tokenizer_digest": digest,
            "action_completions": {},
        }
    }))?;
    OpenOptions::new()
        .write(true)
        .create_new(true)
        .mode(0o600)
        .open(&path)?
        .write_all(&raw)?;
    let output = cli(&[
        "--host-config".to_owned(),
        path.display().to_string(),
        "--host-config-sha256".to_owned(),
        Digest32::of_bytes(&raw).to_string(),
        "--host-format".to_owned(),
        "owner-v2".to_owned(),
    ])?;
    assert!(!output.status.success());
    assert!(String::from_utf8_lossy(&output.stderr).contains("missing field `runtime_snapshot`"));
    assert!(output.stdout.is_empty());
    assert_eq!(std::fs::read_dir(&root)?.count(), 1);
    Ok(())
}
