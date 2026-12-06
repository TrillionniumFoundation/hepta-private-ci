use super::*;
use codex_hepta_fleet::AgentLifecycle;
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::PermissionsExt;

struct Fixture {
    _temp: tempfile::TempDir,
    root: PathBuf,
}

impl Fixture {
    fn new() -> Result<Self> {
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(0o700))?;
        std::fs::DirBuilder::new()
            .mode(0o700)
            .create(root.join("provider"))?;
        write_private_new(&root.join("config.toml"), b"model = \"gpt-6.1-sol\"\n")?;
        write_private_new(
            &root.join("provider/auth.json"),
            b"synthetic credential sentinel",
        )?;
        write_private_new(
            &root.join("agentd"),
            b"#!/bin/sh\nprintf startup >> \"$CODEX_HOME/start-count\"\nexit 7\n",
        )?;
        std::fs::set_permissions(root.join("agentd"), std::fs::Permissions::from_mode(0o700))?;
        Ok(Self { _temp: temp, root })
    }

    fn options(&self) -> Result<Options> {
        Ok(Options {
            task_root: self.root.join("task"),
            agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
            agentd_bin: self.root.join("agentd"),
            provider_home: self.root.join("provider"),
            agent_config: self.root.join("config.toml"),
            lifetime: Duration::from_secs(5),
        })
    }

    fn arguments(&self) -> Vec<OsString> {
        vec![
            "--task-root".into(),
            self.root.join("task").into_os_string(),
            "--agent-id".into(),
            "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12".into(),
            "--agentd-bin".into(),
            self.root.join("agentd").into_os_string(),
            "--borrowed-provider-auth-store".into(),
            self.root.join("provider").into_os_string(),
            "--agent-config".into(),
            self.root.join("config.toml").into_os_string(),
            "--lifetime-seconds".into(),
            "5".into(),
        ]
    }
}

#[test]
fn isolated_launcher_registers_real_fleet_and_keeps_provider_store_separate() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    let snapshot = prepared.registry.load()?;
    let record = snapshot
        .agent(&prepared.options.agent_id)
        .context("registered agent missing")?;
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Stopped);
    assert_eq!(record.lifecycle.generation, 0);
    assert_eq!(
        record.manifest.workspace.as_path(),
        fixture.root.join("task/workspace")
    );
    assert_eq!(
        std::fs::read(record.layout.home_root().join("config.toml"))?,
        std::fs::read(fixture.root.join("config.toml"))?
    );
    assert!(!record.layout.home_root().join("auth.json").exists());
    assert_eq!(
        std::fs::read(fixture.root.join("provider/auth.json"))?,
        b"synthetic credential sentinel"
    );
    assert_eq!(
        std::fs::metadata(&prepared.options.task_root)?.mode() & 0o777,
        0o700
    );
    assert_ne!(
        record.layout.agentd_control_socket(),
        record.layout.app_server_socket()
    );
    assert!(
        !prepared
            .options
            .task_root
            .join("launch-ready.json")
            .exists()
    );
    assert!(prepare(fixture.options()?).is_err());
    assert_eq!(prepared.registry.load()?.agents.len(), 1);
    Ok(())
}

#[test]
fn isolated_launcher_rejects_aliases_public_config_and_shared_parent_before_creation() -> Result<()>
{
    let fixture = Fixture::new()?;
    let mut options = fixture.options()?;
    std::os::unix::fs::symlink(&options.agent_config, fixture.root.join("config-link"))?;
    options.agent_config = fixture.root.join("config-link");
    assert!(prepare(options).is_err());
    assert!(!fixture.root.join("task").exists());
    std::fs::hard_link(
        fixture.root.join("config.toml"),
        fixture.root.join("config-hardlink"),
    )?;
    assert!(prepare(fixture.options()?).is_err());
    std::fs::remove_file(fixture.root.join("config-hardlink"))?;
    std::fs::set_permissions(
        fixture.root.join("config.toml"),
        std::fs::Permissions::from_mode(0o644),
    )?;
    assert!(prepare(fixture.options()?).is_err());
    std::fs::set_permissions(
        fixture.root.join("config.toml"),
        std::fs::Permissions::from_mode(0o600),
    )?;
    std::fs::set_permissions(&fixture.root, std::fs::Permissions::from_mode(0o777))?;
    assert!(prepare(fixture.options()?).is_err());
    std::fs::set_permissions(&fixture.root, std::fs::Permissions::from_mode(0o700))?;
    assert!(!fixture.root.join("task").exists());
    Ok(())
}

#[test]
fn isolated_launcher_holds_normal_supervisord_lock_until_owner_drop() -> Result<()> {
    let fixture = Fixture::new()?;
    let prepared = prepare(fixture.options()?)?;
    let path = prepared.registry.layout().supervisor_lock().to_path_buf();
    assert!(matches!(
        SingleInstanceLock::acquire(&path),
        Err(crate::SupervisorError::Io(error)) if error.kind() == std::io::ErrorKind::AddrInUse
    ));
    drop(prepared);
    let _new_owner = SingleInstanceLock::acquire(&path)?;
    Ok(())
}

#[test]
fn isolated_launcher_rejects_platform_socket_overflow_before_creating_task() -> Result<()> {
    let fixture = Fixture::new()?;
    let mut options = fixture.options()?;
    options.task_root = fixture.root.join("oversized-task-".repeat(12));
    let task = options.task_root.clone();
    assert!(prepare(options).is_err());
    assert!(!task.exists());
    Ok(())
}

#[test]
fn isolated_launcher_rejects_ambiguous_or_unbounded_cli_invocations() -> Result<()> {
    let fixture = Fixture::new()?;
    let valid = fixture.arguments();
    assert!(parse_options(valid.clone().into_iter()).is_ok());
    for tail in [
        vec![
            "--agent-id".into(),
            "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12".into(),
        ],
        vec!["--unknown".into(), "value".into()],
        vec![OsString::from_vec(vec![0xff])],
    ] {
        let mut args = valid.clone();
        args.extend(tail);
        assert!(parse_options(args.into_iter()).is_err());
    }
    for seconds in ["0", "86401", "-1"] {
        let mut args = valid.clone();
        *args.last_mut().context("lifetime disappeared")? = seconds.into();
        assert!(parse_options(args.into_iter()).is_err());
    }
    Ok(())
}

#[tokio::test]
async fn isolated_launcher_observes_actual_child_failure_without_restart_or_ready_receipt()
-> Result<()> {
    let fixture = Fixture::new()?;
    assert!(
        run_isolated_agent_launcher(fixture.arguments().into_iter())
            .await
            .is_err()
    );
    let registry =
        FleetRegistry::open_existing(HeptaFleetRoot::parse(fixture.root.join("task/fleet"))?)?;
    let snapshot = registry.load()?;
    let record = snapshot
        .agent(&fixture.options()?.agent_id)
        .context("agent disappeared")?;
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Failed);
    assert_eq!(
        std::fs::read(record.layout.home_root().join("start-count"))?,
        b"startup"
    );
    assert!(!fixture.root.join("task/launch-ready.json").exists());
    let exit: Value =
        serde_json::from_slice(&std::fs::read(fixture.root.join("task/launch-exit.json"))?)?;
    assert_eq!(exit["run_succeeded"], false);
    assert_eq!(exit["owned_child_stopped"], true);
    assert!(
        run_isolated_agent_launcher(fixture.arguments().into_iter())
            .await
            .is_err()
    );
    assert_eq!(
        std::fs::read(record.layout.home_root().join("start-count"))?,
        b"startup"
    );
    Ok(())
}
