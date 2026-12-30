use super::*;
use codex_hepta_fleet::AgentLifecycle;
use pretty_assertions::assert_eq;
use std::os::unix::ffi::OsStringExt;
use std::os::unix::fs::PermissionsExt;

pub(super) struct Fixture {
    _temp: tempfile::TempDir,
    pub(super) root: PathBuf,
}

impl Fixture {
    pub(super) fn new() -> Result<Self> {
        // Darwin's default temporary path can exceed the Unix socket limit.
        #[cfg(target_os = "macos")]
        let temp = tempfile::Builder::new().prefix("hl").tempdir_in("/tmp")?;
        #[cfg(not(target_os = "macos"))]
        let temp = tempfile::tempdir()?;
        let root = temp.path().canonicalize()?;
        std::fs::set_permissions(&root, std::fs::Permissions::from_mode(/*mode*/ 0o700))?;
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
        std::fs::set_permissions(
            root.join("agentd"),
            std::fs::Permissions::from_mode(/*mode*/ 0o700),
        )?;
        Ok(Self { _temp: temp, root })
    }

    pub(super) fn options(&self) -> Result<Options> {
        Ok(Options {
            task_root: self.root.join("task"),
            agent_id: AgentId::parse("018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12")?,
            agentd_bin: self.root.join("agentd"),
            provider: ProviderMode::Borrowed {
                provider_home: self.root.join("provider"),
                agent_config: self.root.join("config.toml"),
            },
            recovery: RecoveryInputs {
                frontier: self.root.join("frontier.json"),
                trust: self.root.join("frontier-trust.json"),
            },
            lifetime: Duration::from_secs(/*secs*/ 5),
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
            "--evidence-recovery-frontier-file".into(),
            self.root.join("frontier.json").into_os_string(),
            "--evidence-recovery-frontier-trust-file".into(),
            self.root.join("frontier-trust.json").into_os_string(),
            "--lifetime-seconds".into(),
            "5".into(),
        ]
    }

    fn local_arguments(&self) -> Vec<OsString> {
        let mut arguments = self.arguments();
        arguments.drain(6..10);
        arguments.extend([
            "--local-ollama-model".into(),
            "hepta-task-local:q4".into(),
            "--local-context-tokens".into(),
            "4096".into(),
            "--local-idle-timeout-ms".into(),
            "120000".into(),
        ]);
        arguments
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
    assert_eq!(
        std::fs::metadata(prepared.registry.layout().fleet_root().as_path())?.mode() & 0o777,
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
    std::os::unix::fs::symlink(
        fixture.root.join("config.toml"),
        fixture.root.join("config-link"),
    )?;
    options.provider = ProviderMode::Borrowed {
        provider_home: fixture.root.join("provider"),
        agent_config: fixture.root.join("config-link"),
    };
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
        std::fs::Permissions::from_mode(/*mode*/ 0o644),
    )?;
    assert!(prepare(fixture.options()?).is_err());
    std::fs::set_permissions(
        fixture.root.join("config.toml"),
        std::fs::Permissions::from_mode(/*mode*/ 0o600),
    )?;
    std::fs::set_permissions(
        &fixture.root,
        std::fs::Permissions::from_mode(/*mode*/ 0o777),
    )?;
    assert!(prepare(fixture.options()?).is_err());
    std::fs::set_permissions(
        &fixture.root,
        std::fs::Permissions::from_mode(/*mode*/ 0o700),
    )?;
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
    options.task_root = fixture.root.join("oversized-task-".repeat(/*n*/ 12));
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
    let publication = publish_lifecycle_fixture_inputs(&fixture);
    assert!(
        run_isolated_agent_launcher(fixture.arguments().into_iter())
            .await
            .is_err()
    );
    publication.await??;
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

#[test]
fn isolated_launcher_local_mode_needs_no_account_and_freezes_loopback_config() -> Result<()> {
    let fixture = Fixture::new()?;
    // Local selection must work without ever reading the former account/config paths.
    std::fs::remove_dir_all(fixture.root.join("provider"))?;
    std::fs::remove_file(fixture.root.join("config.toml"))?;
    let options = parse_options(fixture.local_arguments().into_iter())?;
    assert!(options.provider.agentd_arguments().is_empty());
    let prepared = prepare(options)?;
    let snapshot = prepared.registry.load()?;
    let record = snapshot
        .agent(&prepared.options.agent_id)
        .context("missing local agent")?;
    let config = std::fs::read_to_string(record.layout.home_root().join("config.toml"))?;
    assert_eq!(
        config,
        concat!(
            "model = \"hepta-task-local:q4\"\n",
            "model_provider = \"hepta_local_ollama\"\n",
            "model_context_window = 4096\n",
            "model_auto_compact_token_limit = 3072\n",
            "approval_policy = \"never\"\n",
            "sandbox_mode = \"read-only\"\n",
            "cli_auth_credentials_store = \"file\"\n\n",
            "[model_providers.hepta_local_ollama]\n",
            "name = \"Isolated local Ollama\"\n",
            "base_url = \"http://127.0.0.1:11434/v1\"\n",
            "wire_api = \"responses\"\n",
            "requires_openai_auth = false\n",
            "supports_websockets = false\n",
            "request_max_retries = 0\n",
            "stream_max_retries = 0\n",
            "stream_idle_timeout_ms = 120000\n",
        )
    );
    assert!(!record.layout.home_root().join("auth.json").exists());
    assert!(!fixture.root.join("provider").exists());
    assert_eq!(prepared.receipt["borrowed_provider_home"], Value::Null);
    assert_eq!(
        prepared.receipt["provider_profile"]["model_identity_verified"],
        false
    );
    assert_eq!(
        prepared.receipt["provider_profile"]["final_answer_phase_verified"],
        false
    );
    assert_eq!(
        prepared.receipt["provider_profile"]["server_context_or_output_limit_enforced"],
        false
    );
    assert_eq!(record.lifecycle.lifecycle, AgentLifecycle::Stopped);
    assert_eq!(record.lifecycle.generation, 0);
    Ok(())
}

#[test]
fn isolated_launcher_local_mode_rejects_mixing_injection_and_unbounded_limits() -> Result<()> {
    let fixture = Fixture::new()?;
    let valid = fixture.local_arguments();
    for tail in [
        vec![
            "--borrowed-provider-auth-store".into(),
            fixture.root.join("provider").into_os_string(),
        ],
        vec![
            "--agent-config".into(),
            fixture.root.join("config.toml").into_os_string(),
        ],
    ] {
        let mut arguments = valid.clone();
        arguments.extend(tail);
        assert!(parse_options(arguments.into_iter()).is_err());
    }
    for (flag, value) in [
        ("--local-ollama-model", ""),
        ("--local-ollama-model", "../model"),
        ("--local-ollama-model", "https://other.example/model"),
        ("--local-ollama-model", "model\"\nrequires_openai_auth=true"),
        ("--local-ollama-model", "model:"),
        ("--local-ollama-model", "model:tag:extra"),
        ("--local-context-tokens", "1023"),
        ("--local-context-tokens", "32769"),
        ("--local-idle-timeout-ms", "999"),
        ("--local-idle-timeout-ms", "300001"),
    ] {
        let mut arguments = valid.clone();
        let index = arguments
            .iter()
            .position(|argument| argument == flag)
            .context("flag missing")?;
        arguments[index + 1] = value.into();
        assert!(parse_options(arguments.into_iter()).is_err(), "{flag}");
    }
    for flag in [
        "--local-ollama-model",
        "--local-context-tokens",
        "--local-idle-timeout-ms",
    ] {
        let mut arguments = valid.clone();
        let index = arguments
            .iter()
            .position(|argument| argument == flag)
            .context("flag missing")?;
        arguments.drain(index..index + 2);
        assert!(parse_options(arguments.into_iter()).is_err());
    }
    assert!(!fixture.root.join("task").exists());
    Ok(())
}

#[tokio::test]
async fn isolated_launcher_local_child_receives_no_borrowed_auth_and_is_not_restarted() -> Result<()>
{
    let fixture = Fixture::new()?;
    std::fs::write(
        fixture.root.join("agentd"),
        b"#!/bin/sh\n[ \"$#\" -eq 4 ] && [ \"$1\" = --evidence-recovery-frontier-file ] && [ \"$3\" = --evidence-recovery-frontier-trust-file ] || exit 9\nprintf local >> \"$CODEX_HOME/start-count\"\nexit 7\n",
    )?;
    let publication = publish_lifecycle_fixture_inputs(&fixture);
    assert!(
        run_isolated_agent_launcher(fixture.local_arguments().into_iter())
            .await
            .is_err()
    );
    publication.await??;
    let registry =
        FleetRegistry::open_existing(HeptaFleetRoot::parse(fixture.root.join("task/fleet"))?)?;
    let snapshot = registry.load()?;
    let record = snapshot
        .agent(&fixture.options()?.agent_id)
        .context("missing local agent")?;
    assert_eq!(
        std::fs::read(record.layout.home_root().join("start-count"))?,
        b"local"
    );
    assert!(!record.layout.home_root().join("auth.json").exists());
    assert_eq!(
        std::fs::read(fixture.root.join("provider/auth.json"))?,
        b"synthetic credential sentinel"
    );
    let exit: Value =
        serde_json::from_slice(&std::fs::read(fixture.root.join("task/launch-exit.json"))?)?;
    assert_eq!(exit["owned_child_stopped"], true);
    assert_eq!(exit["run_succeeded"], false);
    assert!(
        run_isolated_agent_launcher(fixture.local_arguments().into_iter())
            .await
            .is_err()
    );
    assert_eq!(
        std::fs::read(record.layout.home_root().join("start-count"))?,
        b"local"
    );
    Ok(())
}

// These shell children exercise only the original lifecycle/argument contract.
// The synthetic JSON is not a recovery grant; a real Agentd would reject it.
fn publish_lifecycle_fixture_inputs(fixture: &Fixture) -> tokio::task::JoinHandle<Result<()>> {
    let root = fixture.root.clone();
    tokio::spawn(async move {
        let deadline = Instant::now() + Duration::from_secs(/*secs*/ 5);
        loop {
            if root.join("task/launch-prepared.json").exists() {
                break;
            }
            ensure!(
                Instant::now() < deadline,
                "fixture did not observe fresh preparation"
            );
            tokio::time::sleep(TICK_INTERVAL).await;
        }
        write_private_new(&root.join("frontier.json"), b"{}")?;
        write_private_new(&root.join("frontier-trust.json"), b"{}")
    })
}
