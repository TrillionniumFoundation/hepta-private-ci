//! Native process controls. No model, Root grant or production owner is fabricated.
#![cfg(target_os = "linux")]

use codex_hepta_types::Digest32;
use pretty_assertions::assert_eq;
use std::process::Command;

fn receiver() -> Result<Command, codex_utils_cargo_bin::CargoBinError> {
    let mut command = Command::new(codex_utils_cargo_bin::cargo_bin("hepta-neural-agentd")?);
    command.env_clear();
    Ok(command)
}

fn cell_host_arguments() -> Vec<String> {
    vec![
        "--host-format".into(),
        "cell-v2".into(),
        "--host-config".into(),
        "/missing/cell.json".into(),
        "--host-config-sha256".into(),
        Digest32::from_array([1; 32]).to_string(),
    ]
}

#[test]
fn chain_three_host_arguments_cannot_create_recovery_authority()
-> Result<(), Box<dyn std::error::Error>> {
    let output = receiver()?.args(cell_host_arguments()).output()?;
    assert!(!output.status.success());
    assert!(
        String::from_utf8_lossy(&output.stderr)
            .contains("both evidence recovery frontier and signer trust are required")
    );
    assert!(output.stdout.is_empty());
    Ok(())
}

#[test]
fn explicit_recovery_inputs_reach_the_original_registry_environment_gate()
-> Result<(), Box<dyn std::error::Error>> {
    let output = receiver()?
        .args(cell_host_arguments())
        .args([
            "--evidence-recovery-frontier-file",
            "/trusted/frontier.json",
            "--evidence-recovery-frontier-trust-file",
            "/trusted/trust.json",
        ])
        .output()?;
    assert!(!output.status.success());
    assert!(
        String::from_utf8_lossy(&output.stderr).contains(codex_hepta_paths::HEPTA_FLEET_ROOT_ENV)
    );
    assert!(output.stdout.is_empty());
    Ok(())
}

#[test]
fn original_apply_patch_helper_precedes_every_daemon_requirement()
-> Result<(), Box<dyn std::error::Error>> {
    let directory = tempfile::tempdir().unwrap();
    let output = receiver()?.current_dir(directory.path()).args([
        "--codex-run-as-apply-patch",
        "*** Begin Patch\n*** Add File: helper_result.txt\n+original helper ran\n*** End Patch\n",
    ]).output()?;
    assert!(
        output.status.success(),
        "{}",
        String::from_utf8_lossy(&output.stderr)
    );
    assert_eq!(
        std::fs::read_to_string(directory.path().join("helper_result.txt")).unwrap(),
        "original helper ran\n"
    );
    Ok(())
}

#[test]
fn real_registry_identity_reaches_recovery_preflight_before_host_decoding()
-> Result<(), Box<dyn std::error::Error>> {
    use codex_hepta_contracts::AgentId;
    use codex_hepta_fleet::AgentLifecycle;
    use codex_hepta_fleet::AgentManifest;
    use codex_hepta_fleet::FleetRegistry;
    use codex_hepta_fleet::ResourceBudget;
    use codex_hepta_fleet::WorkspaceBinding;
    use codex_hepta_paths::HeptaFleetRoot;
    use std::os::unix::fs::PermissionsExt;

    let directory = tempfile::tempdir().unwrap();
    let root = directory.path().canonicalize().unwrap();
    let fleet = HeptaFleetRoot::parse(root.join("fleet")).unwrap();
    let registry = FleetRegistry::initialize(fleet.clone()).unwrap();
    let workspace = root.join("workspace");
    std::fs::create_dir(&workspace).unwrap();
    let agent = AgentId::parse("00000000-0000-4000-8000-000000000001").unwrap();
    let record = registry
        .register(
            AgentManifest::new(
                agent.clone(),
                WorkspaceBinding::new(&workspace, &fleet).unwrap(),
                ResourceBudget::local_default(),
            )
            .unwrap(),
        )
        .unwrap();
    registry
        .compare_and_transition(
            &agent,
            /*expected_generation*/ 0,
            AgentLifecycle::Starting,
        )
        .unwrap();
    let frontier = root.join("recovery-frontier.json");
    let trust = root.join("recovery-trust.json");
    let host = root.join("host.json");
    // Deliberately invalid data, not recovery authority or a selected model.
    for path in [&frontier, &trust, &host] {
        std::fs::write(path, b"{}").unwrap();
        std::fs::set_permissions(path, std::fs::Permissions::from_mode(0o600)).unwrap();
    }
    let output = receiver()?
        .current_dir(&workspace)
        .env(codex_hepta_paths::HEPTA_FLEET_ROOT_ENV, fleet.as_path())
        .env("HEPTA_AGENT_ID", agent.as_str())
        .env("HEPTA_AGENT_GENERATION", "1")
        .env("HEPTA_AGENT_HOME", record.layout.home_root())
        .env("HEPTA_AGENT_RUN_ROOT", record.layout.run_root())
        .env("CODEX_HOME", record.layout.home_root())
        .args(["--host-format", "cell-v2", "--host-config"])
        .arg(host)
        .arg("--host-config-sha256")
        .arg(Digest32::of_bytes(b"{}").to_string())
        .arg("--evidence-recovery-frontier-file")
        .arg(frontier)
        .arg("--evidence-recovery-frontier-trust-file")
        .arg(trust)
        .output()?;
    assert!(!output.status.success());
    let stderr = String::from_utf8_lossy(&output.stderr);
    assert!(
        stderr.contains("checkpoint covering provider effects and invocations"),
        "{stderr}"
    );
    assert!(
        !stderr.contains("unsupported Cell neural cognitive host schema"),
        "{stderr}"
    );
    assert!(!record.layout.agentd_control_socket().exists());
    assert!(!record.layout.app_server_socket().exists());
    Ok(())
}

#[test]
fn explicit_help_is_a_metadata_exit_before_every_owner_requirement()
-> Result<(), Box<dyn std::error::Error>> {
    for arguments in [
        vec!["--help"],
        vec!["--host-format", "owner-v1", "--help"],
        vec!["--host-format", "owner-v2", "--help"],
        vec!["--host-format", "cell-v2", "--help"],
    ] {
        let output = receiver()?.args(arguments).output()?;
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        let stdout = String::from_utf8_lossy(&output.stdout);
        assert!(
            stdout.contains("--host-format owner-v1|owner-v2|cell-v2"),
            "{stdout}"
        );
        assert!(
            stdout.contains("--evidence-recovery-frontier-file"),
            "{stdout}"
        );
        assert!(
            stdout.contains("--evidence-recovery-frontier-trust-file"),
            "{stdout}"
        );
        assert!(output.stderr.is_empty());
    }
    for arguments in [
        vec!["--host-format", "cell-v1", "--help"],
        vec!["--help", "--help"],
        vec!["--root-production-profile", "notes-organ-v1", "--help"],
    ] {
        let output = receiver()?.args(arguments).output()?;
        assert!(!output.status.success());
        assert!(output.stdout.is_empty());
    }
    Ok(())
}

#[test]
fn original_apply_patch_alias_rejects_extra_arguments_before_daemon_parsing()
-> Result<(), Box<dyn std::error::Error>> {
    use std::os::unix::process::CommandExt;

    let output = receiver()?
        .arg0("apply_patch")
        .args(["--host-format", "cell-v2"])
        .output()?;
    assert_eq!(output.status.code(), Some(2));
    let diagnostic = format!(
        "{}{}",
        String::from_utf8_lossy(&output.stdout),
        String::from_utf8_lossy(&output.stderr)
    );
    assert!(
        diagnostic.contains("apply_patch accepts exactly one argument"),
        "{diagnostic}"
    );
    assert!(
        !diagnostic.contains("requires a reopenable native image"),
        "{diagnostic}"
    );
    Ok(())
}
