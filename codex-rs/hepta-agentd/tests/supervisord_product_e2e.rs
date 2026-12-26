#![cfg(unix)]

use std::collections::BTreeMap;
use std::collections::BTreeSet;
use std::fs::OpenOptions;
#[cfg(target_os = "linux")]
use std::io::Read;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Child;
use std::process::Command;
use std::process::Stdio;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use app_test_support::MockResponsesConfig;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaAgentLayout;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::SupervisordAgentStatus;
use codex_hepta_supervisor::SupervisordClient;
use codex_hepta_supervisor::SupervisordControlFence;
use codex_hepta_supervisor::SupervisordMutation;
use codex_hepta_supervisor::SupervisordMutationAccepted;
use core_test_support::responses;

#[path = "support/supervisord_health_diagnostics.rs"]
mod health_diagnostics;

const CHILD_MODE_ENV: &str = "HEPTA_TEST_SUPERVISORD_CHILD";
const CHILD_FLEET_ROOT_ENV: &str = "HEPTA_TEST_SUPERVISORD_FLEET_ROOT";
const READY_TIMEOUT: Duration = Duration::from_secs(120);
const DAEMON_TIMEOUT: Duration = Duration::from_secs(15);

fn observe_supervisord_phase(started: Instant, phase: &'static str) {
    eprintln!(
        "SUPERVISORD_PHASE phase={phase} elapsed_us={}",
        started.elapsed().as_micros()
    );
}
const AGENT_IDS: [&str; 5] = [
    "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
    "019153a4-3088-7e03-a56a-9b1964f75dd3",
    "019153a4-3088-7e03-a56a-9b1964f75dd4",
    "019153a4-3088-7e03-a56a-9b1964f75dd5",
    "019153a4-3088-7e03-a56a-9b1964f75dd6",
];

/// The parent test spawns this integration-test executable as an isolated
/// process so the exact product daemon implementation can itself own and
/// survive independently from the test coordinator.
#[test]
fn supervisord_child_entry() -> Result<()> {
    if std::env::var_os(CHILD_MODE_ENV).is_none() {
        return Ok(());
    }
    let fleet_root = std::env::var_os(CHILD_FLEET_ROOT_ENV)
        .map(PathBuf::from)
        .context("child fleet root is missing")?;
    let runtime = tokio::runtime::Builder::new_multi_thread()
        .worker_threads(2)
        .enable_all()
        .build()?;
    runtime.block_on(codex_hepta_supervisor::run_supervisord(
        HeptaFleetRoot::parse(fleet_root)?,
        tokio_util::sync::CancellationToken::new(),
    ))?;
    Ok(())
}

#[tokio::test(flavor = "multi_thread", worker_threads = 8)]
async fn five_real_agents_survive_daemon_restart_and_isolate_one_agent_release_changes()
-> Result<()> {
    let scenario_started = Instant::now();
    observe_supervisord_phase(scenario_started, "case-entered");
    // Keep real Darwin control socket names within the kernel limit.
    #[cfg(target_os = "macos")]
    let temp = tempfile::Builder::new()
        .prefix("agentd-")
        .tempdir_in("/tmp")?;
    #[cfg(not(target_os = "macos"))]
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let fleet_root = HeptaFleetRoot::parse(root.join("fleet"))?;
    let registry = FleetRegistry::initialize(fleet_root.clone())?;
    observe_supervisord_phase(scenario_started, "registry-initialized");
    let agents = register_agents(&registry, &fleet_root, &root)?;
    assert_distinct_roots(&agents)?;
    observe_supervisord_phase(scenario_started, "five-registered");

    let model = responses::start_mock_server().await;
    for agent in &agents {
        MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    }

    observe_supervisord_phase(scenario_started, "mock-configs-written");
    let sources = root.join("release-sources");
    std::fs::create_dir(&sources)?;
    // The installed wrapper starts from an Agent workspace. Resolve Bazel's
    // runfile identifier before embedding the original executable path.
    let agentd = codex_utils_cargo_bin::cargo_bin("codex-hepta-agentd")?.canonicalize()?;
    let source_v1 = agentd_wrapper(&sources, "agentd-v1", &agentd)?;
    let source_v2 = agentd_wrapper(&sources, "agentd-v2", &agentd)?;
    let release_v1 = ReleaseId::parse("agentd-v1")?;
    let release_v2 = ReleaseId::parse("agentd-v2")?;
    registry.install_release(release_v1.clone(), &source_v1, Vec::new())?;
    registry.install_release(release_v2.clone(), &source_v2, Vec::new())?;
    observe_supervisord_phase(scenario_started, "two-releases-installed");
    for agent in &agents {
        registry.allow_release(&agent.agent_id, &release_v1)?;
    }
    registry.allow_release(&agents[0].agent_id, &release_v2)?;
    observe_supervisord_phase(scenario_started, "release-authorizations-ready");

    let log_path = root.join("supervisord-child.log");
    let mut process_guard = AgentProcessGuard::default();
    let mut daemon = DaemonChild::spawn(&fleet_root, &log_path)?;
    observe_supervisord_phase(scenario_started, "daemon-spawn-return");
    let client = wait_for_daemon(&registry, &mut daemon, &log_path).await?;
    observe_supervisord_phase(scenario_started, "daemon-ready");
    let first_supervisor_epoch = client.health().await
        .with_context(|| format!("client.health RPC failed at {}:{}", file!(), line!()))?.supervisor_epoch;

    for agent in &agents[..2] {
        observe_supervisord_phase(scenario_started, "initial-two-agent-start-begin");
        let before = client.snapshot(agent.agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
        let accepted = client
            .start(before.control_fence.clone(), release_v1.clone())
            .await
            .with_context(|| format!("client.start RPC failed at {}:{}", file!(), line!()))
            .inspect_err(|error| {
                eprintln!(
                    "supervisord fixture start failed for {}: {error:#}; daemon_log_tail={:?}",
                    agent.agent_id,
                    health_diagnostics::log_tail(&log_path),
                );
            })?;
        assert_mutation_accepted(SupervisordMutation::Start, &before.control_fence, &accepted)?;
        observe_supervisord_phase(scenario_started, "agent-start-return");
        wait_for_release(
            &client,
            agent,
            &release_v1,
            /*previous*/ None,
            &mut process_guard,
        )
        .await?;
        observe_supervisord_phase(scenario_started, "agent-ready");
    }
    let dual = client.roster(/*limit*/ 16).await
        .with_context(|| format!("client.roster RPC failed at {}:{}", file!(), line!()))?;
    ensure!(
        dual.iter().filter(|status| status.healthy).count() == 2,
        "the initial two independent agents did not become healthy: {dual:?}"
    );

    let peer_b_before_rejected_upgrade = client.snapshot(agents[1].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    ensure!(
        client
            .upgrade(
                peer_b_before_rejected_upgrade.control_fence.clone(),
                release_v2.clone(),
            )
            .await
            .is_err(),
        "Agent B used a release allowed only for Agent A"
    );
    assert_exact_status(
        &peer_b_before_rejected_upgrade,
        &client.snapshot(agents[1].agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?,
        "Agent B changed after a rejected release",
    )?;
    ensure!(
        client
            .upgrade(
                peer_b_before_rejected_upgrade.control_fence.clone(),
                ReleaseId::parse("missing-release")?,
            )
            .await
            .is_err(),
        "an uninstalled release entered the mutation path"
    );
    assert_exact_status(
        &peer_b_before_rejected_upgrade,
        &client.snapshot(agents[1].agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?,
        "Agent B changed after an uninstalled release rejection",
    )?;

    for agent in &agents[2..] {
        observe_supervisord_phase(scenario_started, "remaining-three-agent-start-begin");
        let before = client.snapshot(agent.agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
        let accepted = client
            .start(before.control_fence.clone(), release_v1.clone())
            .await
            .with_context(|| format!("client.start RPC failed at {}:{}", file!(), line!()))
            .inspect_err(|error| {
                eprintln!(
                    "supervisord fixture start failed for {}: {error:#}; daemon_log_tail={:?}",
                    agent.agent_id,
                    health_diagnostics::log_tail(&log_path),
                );
            })?;
        assert_mutation_accepted(SupervisordMutation::Start, &before.control_fence, &accepted)?;
        observe_supervisord_phase(scenario_started, "agent-start-return");
        wait_for_release(
            &client,
            agent,
            &release_v1,
            /*previous*/ None,
            &mut process_guard,
        )
        .await?;
        observe_supervisord_phase(scenario_started, "agent-ready");
    }
    let five = client.roster(/*limit*/ 16).await
        .with_context(|| format!("client.roster RPC failed at {}:{}", file!(), line!()))?;
    ensure!(
        five.len() == 5 && five.iter().all(|status| status.healthy),
        "the five-Agent fleet did not become independently healthy: {five:?}"
    );
    for status in &five {
        // Roster and point queries acquire independent read locks. A health
        // probe may complete between them without replacing this Agent.
        assert_observed_identity_stable(
            status,
            &client.snapshot(status.agent_id.clone()).await
                .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?,
            "roster and point snapshot observed different runtime identity",
        )?;
    }

    observe_supervisord_phase(scenario_started, "all-five-ready-and-fenced");
    let before_drain = client.snapshot(agents[4].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let accepted = client.drain(before_drain.control_fence.clone()).await
        .with_context(|| format!("client.drain RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Drain,
        &before_drain.control_fence,
        &accepted,
    )?;
    wait_for_stopped(&client, &agents[4], &mut process_guard).await?;
    observe_supervisord_phase(scenario_started, "peer-drain-stopped");
    let stopped = client.snapshot(agents[4].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let accepted = client.restart(stopped.control_fence.clone()).await
        .with_context(|| format!("client.restart RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Restart,
        &stopped.control_fence,
        &accepted,
    )?;
    wait_for_release(
        &client,
        &agents[4],
        &release_v1,
        /*previous*/ None,
        &mut process_guard,
    )
    .await?;
    observe_supervisord_phase(scenario_started, "drained-peer-restarted");

    let before_stop = client.snapshot(agents[3].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let accepted = client.stop(before_stop.control_fence.clone()).await
        .with_context(|| format!("client.stop RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Stop,
        &before_stop.control_fence,
        &accepted,
    )?;
    wait_for_stopped(&client, &agents[3], &mut process_guard).await?;
    observe_supervisord_phase(scenario_started, "peer-stop-completed");
    let stopped = client.snapshot(agents[3].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let accepted = client.restart(stopped.control_fence.clone()).await
        .with_context(|| format!("client.restart RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Restart,
        &stopped.control_fence,
        &accepted,
    )?;
    wait_for_release(
        &client,
        &agents[3],
        &release_v1,
        /*previous*/ None,
        &mut process_guard,
    )
    .await?;
    observe_supervisord_phase(scenario_started, "stopped-peer-restarted");

    let mut peer_status_baseline =
        peer_baseline(&client, &agents[1..], "after peer stop/restart", &log_path).await?;
    let initial_a = client.snapshot(agents[0].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let initial_a_pid = require_pid(&initial_a)?;
    observe_supervisord_phase(scenario_started, "target-kill-begin");

    let accepted = client.kill(initial_a.control_fence.clone()).await
        .with_context(|| format!("client.kill RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Kill,
        &initial_a.control_fence,
        &accepted,
    )?;
    wait_for_stopped(&client, &agents[0], &mut process_guard).await?;
    observe_supervisord_phase(scenario_started, "target-kill-stopped");
    assert_peers_unchanged(
        &client,
        &agents[1..],
        &peer_status_baseline,
        "after_agent_a_kill",
    )
    .await?;

    let stopped_a = client.snapshot(agents[0].agent_id.clone()).await
        .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    ensure!(
        client.drain(stopped_a.control_fence.clone()).await.is_err(),
        "a stopped Agent entered an invalid drain transition"
    );
    assert_exact_status(
        &stopped_a,
        &client.snapshot(agents[0].agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?,
        "invalid drain changed Agent A control state",
    )?;
    let accepted = client.restart(stopped_a.control_fence.clone()).await
        .with_context(|| format!("client.restart RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Restart,
        &stopped_a.control_fence,
        &accepted,
    )?;
    let mut restarted_a = wait_for_release(
        &client,
        &agents[0],
        &release_v1,
        /*previous*/ None,
        &mut process_guard,
    )
    .await?;
    ensure!(
        require_pid(&restarted_a)? != initial_a_pid,
        "Agent A restart reused its killed process"
    );
    assert_peers_unchanged(
        &client,
        &agents[1..],
        &peer_status_baseline,
        "after_agent_a_restart",
    )
    .await?;

    observe_supervisord_phase(
        scenario_started,
        "target-restarted-concurrent-restart-begin",
    );
    let concurrent_fence = restarted_a.control_fence.clone();
    let (left, right) = tokio::join!(
        client.restart(concurrent_fence.clone()),
        client.restart(concurrent_fence.clone())
    );
    ensure!(
        usize::from(left.is_ok()) + usize::from(right.is_ok()) == 1,
        "two clients using one fence did not produce exactly one winner: left={left:?} right={right:?}"
    );
    let (concurrent_accepted, concurrent_rejected) = match (left, right) {
        (Ok(accepted), Err(rejected)) | (Err(rejected), Ok(accepted)) => (accepted, rejected),
        _ => bail!("same-fence winner cardinality changed after validation"),
    };
    ensure!(
        concurrent_rejected
            .to_string()
            .contains("(stale_control_fence)"),
        "the losing same-fence client did not receive stale_control_fence: {concurrent_rejected}"
    );
    assert_mutation_accepted(
        SupervisordMutation::Restart,
        &concurrent_fence,
        &concurrent_accepted,
    )?;
    restarted_a = wait_for_release(
        &client,
        &agents[0],
        &release_v1,
        /*previous*/ None,
        &mut process_guard,
    )
    .await?;
    assert_peers_unchanged(
        &client,
        &agents[1..],
        &peer_status_baseline,
        "after_same_fence_restart",
    )
    .await?;

    observe_supervisord_phase(scenario_started, "concurrent-restart-ready-upgrade-begin");
    let accepted = client
        .upgrade(restarted_a.control_fence.clone(), release_v2.clone())
        .await
        .with_context(|| format!("client.upgrade RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Upgrade,
        &restarted_a.control_fence,
        &accepted,
    )?;
    let upgraded_a = wait_for_release(
        &client,
        &agents[0],
        &release_v2,
        Some(&release_v1),
        &mut process_guard,
    )
    .await?;
    ensure!(
        require_pid(&upgraded_a)? != require_pid(&restarted_a)?,
        "Agent A upgrade did not replace its process"
    );
    assert_peers_unchanged(
        &client,
        &agents[1..],
        &peer_status_baseline,
        "after_agent_a_upgrade",
    )
    .await?;

    observe_supervisord_phase(scenario_started, "upgrade-ready");
    let before_daemon_restart = snapshot_all(&client, &agents).await?;
    assert_agentd_endpoints(&agents, &before_daemon_restart).await?;
    daemon.kill()?;
    observe_supervisord_phase(scenario_started, "old-daemon-killed");
    assert_agentd_endpoints(&agents, &before_daemon_restart).await?;

    let mut restarted_daemon = DaemonChild::spawn(&fleet_root, &log_path)?;
    let restarted_client = wait_for_daemon(&registry, &mut restarted_daemon, &log_path).await?;
    observe_supervisord_phase(scenario_started, "new-daemon-ready");
    let restarted_supervisor_epoch = restarted_client.health().await
        .with_context(|| format!("restarted_client.health RPC failed at {}:{}", file!(), line!()))?.supervisor_epoch;
    ensure!(
        restarted_supervisor_epoch != first_supervisor_epoch,
        "supervisord reused its daemon epoch after process restart"
    );
    for (agent, before) in agents.iter().zip(&before_daemon_restart) {
        let expected_release = before
            .current_release
            .as_ref()
            .context("healthy agent has no current release")?;
        let adopted = wait_for_release(
            &restarted_client,
            agent,
            expected_release,
            before.previous_release.as_ref(),
            &mut process_guard,
        )
        .await?;
        assert_runtime_status(before, &adopted, "daemon restart replaced an agent")?;
        observe_supervisord_phase(scenario_started, "agent-adopted");
        ensure!(
            adopted.control_fence.supervisor_epoch == restarted_supervisor_epoch,
            "adopted Agent did not receive the restarted daemon epoch"
        );
    }
    assert_agentd_endpoints(&agents, &before_daemon_restart).await?;
    peer_status_baseline = peer_baseline(
        &restarted_client,
        &agents[1..],
        "after daemon restart/adoption",
        &log_path,
    )
    .await?;

    observe_supervisord_phase(scenario_started, "all-adopted-rollback-begin");
    let before_rollback = restarted_client
        .snapshot(agents[0].agent_id.clone())
        .await
        .with_context(|| format!("restarted_client.snapshot RPC failed at {}:{}", file!(), line!()))?;
    let accepted = restarted_client
        .rollback(before_rollback.control_fence.clone())
        .await
        .with_context(|| format!("restarted_client.rollback RPC failed at {}:{}", file!(), line!()))?;
    assert_mutation_accepted(
        SupervisordMutation::Rollback,
        &before_rollback.control_fence,
        &accepted,
    )?;
    let rolled_back_a = wait_for_release(
        &restarted_client,
        &agents[0],
        &release_v1,
        Some(&release_v2),
        &mut process_guard,
    )
    .await?;
    ensure!(
        require_pid(&rolled_back_a)? != require_pid(&upgraded_a)?,
        "Agent A rollback did not replace its process"
    );
    assert_peers_unchanged(
        &restarted_client,
        &agents[1..],
        &peer_status_baseline,
        "after_agent_a_rollback",
    )
    .await?;

    observe_supervisord_phase(scenario_started, "rollback-ready-final-stop-begin");
    for agent in &agents {
        let before = restarted_client.snapshot(agent.agent_id.clone()).await
            .with_context(|| format!("restarted_client.snapshot RPC failed at {}:{}", file!(), line!()))?;
        let accepted = restarted_client.kill(before.control_fence.clone()).await
            .with_context(|| format!("restarted_client.kill RPC failed at {}:{}", file!(), line!()))?;
        assert_mutation_accepted(SupervisordMutation::Kill, &before.control_fence, &accepted)?;
    }
    for agent in &agents {
        wait_for_stopped(&restarted_client, agent, &mut process_guard).await?;
    }
    restarted_daemon.kill()?;
    observe_supervisord_phase(scenario_started, "case-completed");
    Ok(())
}

#[derive(Clone)]
struct AgentFixture {
    agent_id: AgentId,
    layout: HeptaAgentLayout,
}

fn register_agents(
    registry: &FleetRegistry,
    fleet_root: &HeptaFleetRoot,
    root: &Path,
) -> Result<Vec<AgentFixture>> {
    AGENT_IDS
        .iter()
        .enumerate()
        .map(|(index, raw_agent_id)| {
            let workspace = root.join(format!("workspace-{index}"));
            std::fs::create_dir(&workspace)?;
            let workspace = workspace.canonicalize()?;
            let agent_id = AgentId::parse(*raw_agent_id).map_err(anyhow::Error::msg)?;
            let record = registry.register(AgentManifest::new(
                agent_id.clone(),
                WorkspaceBinding::new(workspace, fleet_root)?,
                ResourceBudget::local_default(),
            )?)?;
            Ok(AgentFixture {
                agent_id,
                layout: record.layout,
            })
        })
        .collect()
}

fn assert_distinct_roots(agents: &[AgentFixture]) -> Result<()> {
    let homes = agents
        .iter()
        .map(|agent| agent.layout.home_root().to_path_buf())
        .collect::<BTreeSet<_>>();
    let controls = agents
        .iter()
        .map(|agent| agent.layout.agentd_control_socket().to_path_buf())
        .collect::<BTreeSet<_>>();
    let cognitive = agents
        .iter()
        .map(|agent| agent.layout.cognitive_root().to_path_buf())
        .collect::<BTreeSet<_>>();
    let automation = agents
        .iter()
        .map(|agent| agent.layout.automation_root().to_path_buf())
        .collect::<BTreeSet<_>>();
    ensure!(
        [
            homes.len(),
            controls.len(),
            cognitive.len(),
            automation.len()
        ] == [5; 4],
        "five Agent identities do not own independent path sets"
    );
    Ok(())
}

fn agentd_wrapper(root: &Path, name: &str, agentd: &Path) -> Result<PathBuf> {
    ensure!(
        !agentd.to_string_lossy().contains('\''),
        "fixture binary path cannot contain a shell quote"
    );
    let wrapper = root.join(name);
    let script = match std::env::var_os("HEPTA_AGENTD_STARTUP_DIAGNOSTIC_ROOT") {
        Some(value) => {
            let diagnostics = PathBuf::from(value);
            ensure!(
                diagnostics.is_absolute()
                    && diagnostics.canonicalize()? == diagnostics
                    && diagnostics.metadata()?.permissions().mode() & 0o777 == 0o700
                    && diagnostics.is_dir(),
                "startup diagnostics require the pre-created private canonical directory"
            );
            ensure!(
                !diagnostics.to_string_lossy().contains('\'') && !name.contains('\''),
                "fixture diagnostic path cannot contain a shell quote"
            );
            format!(
                "#!/bin/sh\n# immutable test release: {name}\nset -C\nexport HEPTA_SQLITE_STARTUP_PHASES=1\nexec '{}' \"$@\" >'{}/supervisord-{name}-'$$'.stdout'\n",
                agentd.display(),
                diagnostics.display()
            )
        }
        None => format!(
            "#!/bin/sh\n# immutable test release: {name}\nexec '{}' \"$@\"\n",
            agentd.display()
        ),
    };
    std::fs::write(&wrapper, script)?;
    std::fs::set_permissions(&wrapper, std::fs::Permissions::from_mode(0o555))?;
    Ok(wrapper)
}

async fn wait_for_daemon(
    registry: &FleetRegistry,
    daemon: &mut DaemonChild,
    log_path: &Path,
) -> Result<SupervisordClient> {
    let deadline = Instant::now() + DAEMON_TIMEOUT;
    let client = SupervisordClient::new(registry.layout().supervisor_socket().to_path_buf())?;
    loop {
        if client.health().await.is_ok() {
            return Ok(client);
        }
        if let Some(status) = daemon.try_wait()? {
            let log = std::fs::read_to_string(log_path).unwrap_or_default();
            bail!("supervisord exited during startup with {status}; log={log}");
        }
        if Instant::now() >= deadline {
            let log = std::fs::read_to_string(log_path).unwrap_or_default();
            bail!("supervisord did not become ready; log={log}");
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

async fn wait_for_release(
    client: &SupervisordClient,
    agent: &AgentFixture,
    current: &ReleaseId,
    previous: Option<&ReleaseId>,
    process_guard: &mut AgentProcessGuard,
) -> Result<SupervisordAgentStatus> {
    let deadline = Instant::now() + READY_TIMEOUT;
    let mut last = None;
    loop {
        if let Ok(status) = client.snapshot(agent.agent_id.clone()).await {
            process_guard.observe(&status)?;
            if status.lifecycle == AgentLifecycle::Running
                && status.active
                && status.healthy
                && status.current_release.as_ref() == Some(current)
                && status.previous_release.as_ref() == previous
                && !status.release_change_pending
            {
                let agentd = AgentdClient::new(
                    agent.layout.agentd_control_socket().to_path_buf(),
                    agent.agent_id.clone(),
                    status
                        .spawn_generation
                        .context("healthy agent has no spawn generation")?,
                )?;
                let health = agentd.health().await.with_context(|| {
                    format!("agentd.health RPC failed at {}:{}", file!(), line!())
                })?;
                ensure!(
                    health.ready && u64::from(health.process_id) == require_pid(&status)?,
                    "supervisord status did not match the real agentd endpoint"
                );
                return Ok(status);
            }
            last = Some(status);
        }
        if Instant::now() >= deadline {
            bail!(
                "timed out waiting for agent {} release {current}; last={last:?}",
                agent.agent_id
            );
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

async fn wait_for_stopped(
    client: &SupervisordClient,
    agent: &AgentFixture,
    process_guard: &mut AgentProcessGuard,
) -> Result<()> {
    let deadline = Instant::now() + READY_TIMEOUT;
    let mut last = None;
    loop {
        if let Ok(status) = client.snapshot(agent.agent_id.clone()).await {
            process_guard.observe(&status)?;
            if status.lifecycle == AgentLifecycle::Stopped
                && !status.active
                && status.process_id.is_none()
            {
                return Ok(());
            }
            last = Some(status);
        }
        if Instant::now() >= deadline {
            bail!(
                "timed out waiting for agent {} to stop; last={last:?}",
                agent.agent_id
            );
        }
        tokio::time::sleep(Duration::from_millis(25)).await;
    }
}

async fn peer_baseline(
    client: &SupervisordClient,
    peers: &[AgentFixture],
    stage: &str,
    log_path: &Path,
) -> Result<Vec<SupervisordAgentStatus>> {
    let mut baseline = Vec::new();
    for peer in peers {
        let status = client.snapshot(peer.agent_id.clone()).await
            .with_context(|| format!("client.snapshot RPC failed at {}:{}", file!(), line!()))?;
        if !status.healthy {
            bail!(health_diagnostics::unhealthy_peer(peer, &status, stage, log_path).await);
        }
        baseline.push(status);
    }
    Ok(baseline)
}

async fn assert_peers_unchanged(
    client: &SupervisordClient,
    peers: &[AgentFixture],
    baseline: &[SupervisordAgentStatus],
    phase: &'static str,
) -> Result<()> {
    ensure!(
        peers.len() == baseline.len(),
        "peer baseline length drifted"
    );
    for (peer, expected) in peers.iter().zip(baseline) {
        let started = Instant::now();
        let snapshot = client.snapshot(peer.agent_id.clone()).await;
        let elapsed_ms = started.elapsed().as_millis();
        let outcome = if snapshot.is_ok() { "ok" } else { "error" };
        eprintln!(
            "SUPERVISORD_PEER_SNAPSHOT phase={phase} peer={} elapsed_ms={elapsed_ms} outcome={outcome}",
            peer.agent_id
        );
        let actual = snapshot.with_context(|| {
            format!(
                "client.snapshot RPC failed phase={phase} peer={} elapsed_ms={elapsed_ms} at {}:{}",
                peer.agent_id,
                file!(),
                line!()
            )
        })?;
        assert_exact_status(expected, &actual, "an isolated peer changed")?;
        assert_agentd_endpoint(peer, expected).await?;
    }
    Ok(())
}

async fn snapshot_all(
    client: &SupervisordClient,
    agents: &[AgentFixture],
) -> Result<Vec<SupervisordAgentStatus>> {
    let mut statuses = Vec::new();
    for agent in agents {
        statuses.push(
            client
                .snapshot(agent.agent_id.clone())
                .await
                .with_context(|| {
                    format!("client.snapshot RPC failed at {}:{}", file!(), line!())
                })?,
        );
    }
    Ok(statuses)
}

async fn assert_agentd_endpoints(
    agents: &[AgentFixture],
    statuses: &[SupervisordAgentStatus],
) -> Result<()> {
    ensure!(
        agents.len() == statuses.len(),
        "agent status length drifted"
    );
    for (agent, status) in agents.iter().zip(statuses) {
        assert_agentd_endpoint(agent, status).await?;
    }
    Ok(())
}

async fn assert_agentd_endpoint(
    agent: &AgentFixture,
    status: &SupervisordAgentStatus,
) -> Result<()> {
    let client = AgentdClient::new(
        agent.layout.agentd_control_socket().to_path_buf(),
        agent.agent_id.clone(),
        status
            .spawn_generation
            .context("running agent has no spawn generation")?,
    )?;
    let health = client
        .health()
        .await
        .with_context(|| format!("client.health RPC failed at {}:{}", file!(), line!()))?;
    ensure!(
        health.ready,
        "agent {} endpoint is not ready",
        agent.agent_id
    );
    ensure!(
        u64::from(health.process_id) == require_pid(status)?,
        "agent {} endpoint PID changed",
        agent.agent_id
    );
    Ok(())
}

fn assert_exact_status(
    expected: &SupervisordAgentStatus,
    actual: &SupervisordAgentStatus,
    message: &str,
) -> Result<()> {
    ensure!(
        actual == expected,
        "{message}: expected={expected:?} actual={actual:?}"
    );
    Ok(())
}

fn assert_runtime_status(
    expected: &SupervisordAgentStatus,
    actual: &SupervisordAgentStatus,
    message: &str,
) -> Result<()> {
    let mut actual = actual.clone();
    actual.control_fence = expected.control_fence.clone();
    assert_exact_status(expected, &actual, message)
}

fn assert_mutation_accepted(
    operation: SupervisordMutation,
    request_fence: &SupervisordControlFence,
    accepted: &SupervisordMutationAccepted,
) -> Result<()> {
    ensure!(
        accepted.operation == operation,
        "mutation response operation changed: expected={operation:?} actual={:?}",
        accepted.operation
    );
    ensure!(
        accepted.accepted_state_digest == request_fence.state_digest,
        "mutation response did not bind the accepted pre-state digest"
    );
    ensure!(
        accepted.agent.control_fence.state_digest != request_fence.state_digest,
        "accepted mutation did not issue a distinct post-state fence"
    );
    Ok(())
}

fn assert_status_fence_coherent(status: &SupervisordAgentStatus) -> Result<()> {
    let fence = &status.control_fence;
    ensure!(
        fence.agent_id == status.agent_id
            && fence.lifecycle == status.lifecycle
            && fence.lifecycle_generation == status.lifecycle_generation
            && fence.spawn_generation == status.spawn_generation
            && fence.runtime_generation == status.runtime_generation
            && fence.current_release == status.current_release
            && fence.previous_release == status.previous_release
            && fence.release_change_pending == status.release_change_pending,
        "status and its authority fence were assembled from different snapshots: {status:?}"
    );
    Ok(())
}

fn require_pid(status: &SupervisordAgentStatus) -> Result<u64> {
    status
        .process_id
        .context("active agent has no process identity")
}

struct DaemonChild {
    child: Child,
    log_path: PathBuf,
}

impl DaemonChild {
    fn spawn(fleet_root: &HeptaFleetRoot, log_path: &Path) -> Result<Self> {
        let log = OpenOptions::new()
            .create(true)
            .append(true)
            .open(log_path)?;
        let child = Command::new(std::env::current_exe()?)
            .arg("--exact")
            .arg("supervisord_child_entry")
            .arg("--nocapture")
            .arg("--test-threads=1")
            .env(CHILD_MODE_ENV, "1")
            .env(CHILD_FLEET_ROOT_ENV, fleet_root.as_path())
            .stdin(Stdio::null())
            .stdout(Stdio::from(log.try_clone()?))
            .stderr(Stdio::from(log))
            .spawn()?;
        Ok(Self {
            child,
            log_path: log_path.to_path_buf(),
        })
    }

    fn try_wait(&mut self) -> Result<Option<std::process::ExitStatus>> {
        Ok(self.child.try_wait()?)
    }

    fn kill(&mut self) -> Result<()> {
        if self.child.try_wait()?.is_none() {
            self.child.kill()?;
        }
        self.child.wait()?;
        Ok(())
    }
}

impl Drop for DaemonChild {
    fn drop(&mut self) {
        let observed_exit = self.child.try_wait();
        #[cfg(target_os = "linux")]
        if matches!(&observed_exit, Ok(None)) {
            // The unreaped Child still owns this PID, so observe only its tasks
            // before the original cleanup removes the diagnostic state.
            report_owned_daemon_tasks(self.child.id());
        }
        if observed_exit.ok().flatten().is_none() {
            let _ = self.child.kill();
            let _ = self.child.wait();
        }
        // Reuse the existing 32-KiB tail limit. This observes only the
        // test-owned log and never changes a failed snapshot into readiness.
        eprintln!(
            "SUPERVISORD_OWNED_LOG tail={:?}",
            health_diagnostics::log_tail(&self.log_path)
        );
    }
}

#[cfg(target_os = "linux")]
fn read_owned_proc_text(path: &Path, max_bytes: u64) -> std::io::Result<String> {
    let mut bytes = Vec::new();
    std::fs::File::open(path)?
        .take(max_bytes)
        .read_to_end(&mut bytes)?;
    Ok(String::from_utf8_lossy(&bytes).into_owned())
}

#[cfg(target_os = "linux")]
fn report_owned_daemon_tasks(process_id: u32) {
    const MAX_TASKS: usize = 64;
    const FIELDS: [&str; 10] = [
        "Name",
        "State",
        "Tgid",
        "Pid",
        "PPid",
        "Threads",
        "VmRSS",
        "VmSwap",
        "voluntary_ctxt_switches",
        "nonvoluntary_ctxt_switches",
    ];
    let task_root = PathBuf::from(format!("/proc/{process_id}/task"));
    let entries = match std::fs::read_dir(&task_root) {
        Ok(entries) => entries,
        Err(error) => {
            eprintln!(
                "SUPERVISORD_OWNED_TASKS pid={process_id} read_error={:?} os_error={:?}",
                error.kind(),
                error.raw_os_error()
            );
            return;
        }
    };
    let mut task_ids = Vec::new();
    for entry in entries.take(MAX_TASKS + 1) {
        match entry {
            Ok(entry) => {
                if let Some(task_id) = entry
                    .file_name()
                    .to_str()
                    .and_then(|name| name.parse::<u32>().ok())
                {
                    task_ids.push(task_id);
                }
            }
            Err(error) => eprintln!(
                "SUPERVISORD_OWNED_TASKS pid={process_id} entry_error={:?} os_error={:?}",
                error.kind(),
                error.raw_os_error()
            ),
        }
    }
    let truncated = task_ids.len() > MAX_TASKS;
    task_ids.sort_unstable();
    task_ids.truncate(MAX_TASKS);
    eprintln!(
        "SUPERVISORD_OWNED_TASKS pid={process_id} sampled_tasks={} truncated={truncated}",
        task_ids.len()
    );
    for task_id in task_ids {
        let task = task_root.join(task_id.to_string());
        let status = match read_owned_proc_text(&task.join("status"), 8 * 1024) {
            Ok(text) => text
                .lines()
                .filter_map(|line| line.split_once(':'))
                .filter(|(field, _)| FIELDS.contains(field))
                .map(|(field, value)| {
                    let value = value.trim().chars().take(128).collect::<String>();
                    format!("{field}={value}")
                })
                .collect::<Vec<_>>()
                .join("; "),
            Err(error) => format!(
                "read_error={:?} os_error={:?}",
                error.kind(),
                error.raw_os_error()
            ),
        };
        let wait_channel = match read_owned_proc_text(&task.join("wchan"), 128) {
            Ok(text) => text.trim().to_string(),
            Err(error) => format!(
                "read_error={:?} os_error={:?}",
                error.kind(),
                error.raw_os_error()
            ),
        };
        eprintln!(
            "SUPERVISORD_OWNED_TASK pid={process_id} tid={task_id} status={status:?} wchan={wait_channel:?}"
        );
    }
}

#[derive(Default)]
struct AgentProcessGuard {
    process_ids: BTreeMap<AgentId, u32>,
}

impl AgentProcessGuard {
    fn observe(&mut self, status: &SupervisordAgentStatus) -> Result<()> {
        if let Some(process_id) = status.process_id {
            self.process_ids.insert(
                status.agent_id.clone(),
                u32::try_from(process_id).context("agent PID does not fit pid_t")?,
            );
        } else {
            self.process_ids.remove(&status.agent_id);
        }
        Ok(())
    }
}

impl Drop for AgentProcessGuard {
    fn drop(&mut self) {
        for process_id in self.process_ids.values() {
            let _ = Command::new("/bin/kill")
                .arg("-KILL")
                .arg(process_id.to_string())
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status();
        }
    }
}

fn assert_observed_identity_stable(
    expected: &SupervisordAgentStatus,
    actual: &SupervisordAgentStatus,
    message: &str,
) -> Result<()> {
    ensure!(
        expected.control_fence.validate().is_ok(),
        "expected status has an invalid control fence: {expected:?}"
    );
    ensure!(
        actual.control_fence.validate().is_ok(),
        "actual status has an invalid control fence: {actual:?}"
    );
    assert_status_fence_coherent(expected)?;
    assert_status_fence_coherent(actual)?;

    // Compare every public field other than the sampled health and its
    // opaque digest. Keep the original observations intact: these are not
    // replacement fences and neither may be reused as mutation authority.
    ensure!(
        observed_identity(expected) == observed_identity(actual),
        "{message}: expected={expected:?} actual={actual:?}"
    );
    if expected.healthy == actual.healthy {
        // With no observed health transition, retain the original complete
        // equality check, including any otherwise hidden state digest drift.
        assert_exact_status(expected, actual, message)?;
    } else {
        ensure!(
            expected.control_fence.state_digest != actual.control_fence.state_digest,
            "health changed without a fresh control-state digest: expected={expected:?} actual={actual:?}"
        );
    }
    Ok(())
}

fn observed_identity(status: &SupervisordAgentStatus) -> impl Eq + std::fmt::Debug + '_ {
    let SupervisordAgentStatus {
        agent_id,
        lifecycle,
        lifecycle_generation,
        active,
        healthy: _,
        process_id,
        spawn_generation,
        runtime_generation,
        current_release,
        previous_release,
        release_change_pending,
        control_fence,
        matrix,
    } = status;
    // Repeated identity fields are checked by assert_status_fence_coherent.
    // Exhaustive destructuring makes a future wire field require a decision.
    let SupervisordControlFence {
        agent_id: _,
        supervisor_epoch,
        lifecycle: _,
        lifecycle_generation: _,
        spawn_generation: _,
        runtime_generation: _,
        current_release: _,
        previous_release: _,
        release_change_pending: _,
        state_digest: _,
    } = control_fence;
    (
        agent_id,
        lifecycle,
        lifecycle_generation,
        active,
        process_id,
        spawn_generation,
        runtime_generation,
        current_release,
        previous_release,
        release_change_pending,
        supervisor_epoch,
        matrix,
    )
}

#[test]
fn separate_status_observations_accept_health_change_only_with_new_digest() -> Result<()> {
    let healthy = observed_status_fixture()?;
    assert_observed_identity_stable(&healthy, &healthy, "unchanged")?;
    let mut unhealthy = healthy.clone();
    unhealthy.healthy = false;
    unhealthy.control_fence.state_digest =
        codex_hepta_supervisor::ControlStateDigest::parse("b".repeat(64))
            .map_err(anyhow::Error::msg)?;
    assert_observed_identity_stable(&healthy, &unhealthy, "became unhealthy")?;
    assert_observed_identity_stable(&unhealthy, &healthy, "became healthy")?;
    ensure!(
        healthy.healthy && !unhealthy.healthy,
        "observations were rewritten"
    );
    Ok(())
}

#[test]
fn separate_status_observations_reject_unexplained_or_missing_digest_change() -> Result<()> {
    let before = observed_status_fixture()?;
    let mut changed = before.clone();
    changed.healthy = false;
    ensure!(assert_observed_identity_stable(&before, &changed, "missing digest change").is_err());
    changed.healthy = true;
    changed.control_fence.state_digest =
        codex_hepta_supervisor::ControlStateDigest::parse("b".repeat(64))
            .map_err(anyhow::Error::msg)?;
    ensure!(
        assert_observed_identity_stable(&before, &changed, "unexplained digest change").is_err()
    );
    changed.healthy = false;
    changed.control_fence.lifecycle_generation += 1;
    ensure!(assert_observed_identity_stable(&before, &changed, "incoherent new fence").is_err());
    let mut incoherent_before = before.clone();
    incoherent_before.control_fence.spawn_generation = None;
    ensure!(
        assert_observed_identity_stable(&incoherent_before, &before, "invalid old fence").is_err()
    );
    Ok(())
}

#[test]
fn separate_status_observations_reject_every_stable_field_during_health_change() -> Result<()> {
    let before = observed_status_fixture()?;
    let mut health_only = before.clone();
    health_only.healthy = false;
    health_only.control_fence.state_digest =
        codex_hepta_supervisor::ControlStateDigest::parse("b".repeat(64))
            .map_err(anyhow::Error::msg)?;
    let mut variants = Vec::new();

    let mut changed = health_only.clone();
    changed.agent_id = AgentId::parse(AGENT_IDS[1])?;
    changed.control_fence.agent_id = changed.agent_id.clone();
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.lifecycle = AgentLifecycle::Draining;
    changed.control_fence.lifecycle = changed.lifecycle;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.lifecycle_generation += 1;
    changed.control_fence.lifecycle_generation = changed.lifecycle_generation;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.active = false;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.process_id = Some(4322);
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.spawn_generation = Some(2);
    changed.control_fence.spawn_generation = changed.spawn_generation;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.runtime_generation = Some(3);
    changed.control_fence.runtime_generation = changed.runtime_generation;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.current_release = Some(ReleaseId::parse("agentd-v2")?);
    changed.control_fence.current_release = changed.current_release.clone();
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.previous_release = Some(ReleaseId::parse("agentd-v0")?);
    changed.control_fence.previous_release = changed.previous_release.clone();
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.release_change_pending = true;
    changed.control_fence.release_change_pending = true;
    variants.push(changed);
    let mut changed = health_only.clone();
    changed.control_fence.supervisor_epoch =
        codex_hepta_supervisor::SupervisorEpoch::parse("019153a4-3088-4e03-a56a-9b1964f75dd3")
            .map_err(anyhow::Error::msg)?;
    variants.push(changed);

    let matrix_updates: [fn(&mut codex_hepta_supervisor::SupervisordMatrixStatus); 9] = [
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.configured = true,
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.active = true,
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.healthy = true,
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.degraded = true,
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.process_id = Some(99),
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| {
            matrix.attached_agent_generation = Some(2)
        },
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| {
            matrix.binding_revision = Some(1)
        },
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| matrix.restart_attempt = 1,
        |matrix: &mut codex_hepta_supervisor::SupervisordMatrixStatus| {
            matrix.last_error = Some("bounded fault".to_owned())
        },
    ];
    for update in matrix_updates {
        let mut changed = health_only.clone();
        update(&mut changed.matrix);
        variants.push(changed);
    }
    ensure!(
        variants.len() == 20,
        "stable-field mutation coverage changed"
    );
    for changed in variants {
        ensure!(
            assert_observed_identity_stable(&before, &changed, "stable field changed").is_err(),
            "accepted a concurrent stable-field change: {changed:?}"
        );
    }
    Ok(())
}

fn observed_status_fixture() -> Result<SupervisordAgentStatus> {
    let agent_id = AgentId::parse(AGENT_IDS[0])?;
    let current_release = Some(ReleaseId::parse("agentd-v1")?);
    Ok(SupervisordAgentStatus {
        agent_id: agent_id.clone(),
        lifecycle: AgentLifecycle::Running,
        lifecycle_generation: 2,
        active: true,
        healthy: true,
        process_id: Some(4321),
        spawn_generation: Some(1),
        runtime_generation: Some(2),
        current_release: current_release.clone(),
        previous_release: None,
        release_change_pending: false,
        control_fence: SupervisordControlFence {
            agent_id,
            supervisor_epoch: codex_hepta_supervisor::SupervisorEpoch::parse(
                "018f4f72-5f8f-4cc1-8f55-df9fb3aa2c12",
            )
            .map_err(anyhow::Error::msg)?,
            lifecycle: AgentLifecycle::Running,
            lifecycle_generation: 2,
            spawn_generation: Some(1),
            runtime_generation: Some(2),
            current_release,
            previous_release: None,
            release_change_pending: false,
            state_digest: codex_hepta_supervisor::ControlStateDigest::parse("a".repeat(64))
                .map_err(anyhow::Error::msg)?,
        },
        matrix: codex_hepta_supervisor::SupervisordMatrixStatus {
            configured: false,
            active: false,
            healthy: false,
            degraded: false,
            process_id: None,
            attached_agent_generation: None,
            binding_revision: None,
            restart_attempt: 0,
            last_error: None,
        },
    })
}
