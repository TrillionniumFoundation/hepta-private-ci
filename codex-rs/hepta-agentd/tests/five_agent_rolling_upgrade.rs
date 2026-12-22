#![cfg(unix)]

use std::collections::BTreeSet;
use std::os::unix::fs::PermissionsExt;
use std::path::Path;
use std::path::PathBuf;
use std::process::Command;
use std::time::Duration;
use std::time::Instant;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use anyhow::Context;
use anyhow::Result;
use anyhow::bail;
use anyhow::ensure;
use app_test_support::MockResponsesConfig;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadStartParams;
use codex_app_server_protocol::ThreadStartResponse;
use codex_hepta_agentd::AgentdClient;
use codex_hepta_agentd::AgentdRequest;
use codex_hepta_automation::AutomationCalendarScheduleV2;
use codex_hepta_automation::AutomationDstGapPolicy;
use codex_hepta_automation::AutomationDstOverlapPolicy;
use codex_hepta_automation::AutomationMissedRunPolicy;
use codex_hepta_automation::AutomationOverlapPolicy;
use codex_hepta_automation::AutomationSchedule;
use codex_hepta_automation::AutomationTaskDraft;
use codex_hepta_automation::AutomationTimeZoneProfileV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_supervisor::AgentRelease;
use codex_hepta_supervisor::SupervisorEventKind;
use codex_uds::UnixStream;
use core_test_support::responses;
use tokio::io::AsyncBufReadExt;
use tokio::io::AsyncWriteExt;
use tokio::io::BufReader;
use tokio::sync::Semaphore;
use tokio::time::timeout;

mod support;

use support::fleet::AgentFixture;
use support::fleet::FleetHarness;
use support::fleet::agentd_binary;
use support::fleet::connect_app_server;

const AGENT_IDS: [&str; 5] = [
    "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
    "019153a4-3088-7e03-a56a-9b1964f75dd3",
    "019153a4-3088-7e03-a56a-9b1964f75dd4",
    "019153a4-3088-7e03-a56a-9b1964f75dd5",
    "019153a4-3088-7e03-a56a-9b1964f75dd6",
];
const SIX_AGENT_IDS: [&str; 6] = [
    "019153a4-3088-7e03-a56a-9b1964f75dd7",
    "019153a4-3088-7e03-a56a-9b1964f75dd8",
    "019153a4-3088-7e03-a56a-9b1964f75dd9",
    "019153a4-3088-7e03-a56a-9b1964f75dda",
    "019153a4-3088-7e03-a56a-9b1964f75ddb",
    "019153a4-3088-7e03-a56a-9b1964f75ddc",
];
const RELEASE_WAIT: Duration = Duration::from_secs(90);

fn observe_fleet_phase(started: Instant, phase: &'static str) {
    eprintln!(
        "FLEET_PHASE phase={phase} elapsed_us={}",
        started.elapsed().as_micros()
    );
}

// Each scenario starts a real fleet. Keep the two independent fixtures from
// competing for the host's Unix socket buffers, while keeping all peers in
// each fleet alive concurrently.
static FLEET_FIXTURE: Semaphore = Semaphore::const_new(1);

#[tokio::test(flavor = "multi_thread", worker_threads = 8)]
async fn five_real_agentd_processes_roll_one_agent_without_stopping_peers() -> Result<()> {
    let scenario_started = Instant::now();
    let _fixture = FLEET_FIXTURE
        .acquire()
        .await
        .context("fleet fixture closed")?;
    eprintln!(
        "FLEET_TIMING fixture-acquired elapsed={:?}",
        scenario_started.elapsed()
    );
    let mut fleet = FleetHarness::new()?;
    let mut agents = Vec::new();
    for (index, agent_id) in AGENT_IDS.iter().enumerate() {
        agents.push(fleet.register(agent_id, &format!("workspace-{index}"))?);
    }
    assert_distinct_agent_roots(&agents)?;
    observe_fleet_phase(scenario_started, "registration-done");

    let model = responses::start_mock_server().await;
    for agent in &agents {
        MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    }

    let release_root = agents[0]
        .workspace
        .parent()
        .context("workspace has no fixture root")?
        .join("immutable-releases");
    std::fs::create_dir(&release_root)?;
    let agentd_binary = agentd_binary()?;
    let v1 = actual_agentd_wrapper(&release_root, "agentd-v1", &agentd_binary)?;
    let v2 = actual_agentd_wrapper(&release_root, "agentd-v2", &agentd_binary)?;
    let failing = failing_wrapper(&release_root, "agentd-failing")?;
    std::fs::set_permissions(&release_root, std::fs::Permissions::from_mode(0o555))?;
    let _release_root_guard = ImmutableReleaseRoot(release_root.clone());
    observe_fleet_phase(scenario_started, "immutable-wrappers-ready");

    // Install the immutable fixture launcher for every agent. Each launcher
    // starts the same real Agentd executable; this lifecycle test must not copy
    // and repeatedly hash a gigabyte debug binary once per isolated peer.
    for (index, agent) in agents.iter().enumerate() {
        observe_fleet_phase(scenario_started, "release-install-begin");
        eprintln!("FLEET_STAGE install agent={index}");
        let initial = release(&fleet.registry, agent, &format!("initial-{index}"), &v1)?;
        observe_fleet_phase(scenario_started, "release-install-done");
        eprintln!("FLEET_STAGE start agent={index}");
        fleet.start_release(agent, initial)?;
        observe_fleet_phase(scenario_started, "start-release-return");
        let (control, health) = fleet.wait_ready(agent, /*generation*/ 1).await?;
        eprintln!("FLEET_STAGE ready agent={index}");
        eprintln!(
            "FLEET_TIMING ready agent={index} elapsed={:?}",
            scenario_started.elapsed()
        );
        ensure!(health.ready, "agent {index} did not become ready");
        ensure!(control.session_ingress().await?.socket_path == agent.layout.app_server_socket());
        ensure!(
            agent
                .layout
                .cognitive_root()
                .join("cognitive_1.sqlite3")
                .is_file(),
            "agent {index} cognitive store was not materialized"
        );
        ensure!(
            agent
                .layout
                .automation_root()
                .join("automation_1.sqlite3")
                .is_file(),
            "agent {index} automation store was not materialized"
        );
    }

    let peer_ids: Vec<_> = agents[1..]
        .iter()
        .map(|agent| agent.agent_id.clone())
        .collect();
    eprintln!(
        "FLEET_TIMING baseline-start elapsed={:?}",
        scenario_started.elapsed()
    );
    let peer_baseline = peer_snapshots(&fleet, &peer_ids)?;
    eprintln!(
        "FLEET_TIMING baseline-done elapsed={:?}",
        scenario_started.elapsed()
    );
    let a_initial_pid = process_id(&fleet, &agents[0].agent_id)?;

    eprintln!(
        "FLEET_TIMING before-stop elapsed={:?}",
        scenario_started.elapsed()
    );
    signal_process(a_initial_pid, "STOP")?;
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    eprintln!(
        "FLEET_TIMING threads-start elapsed={:?}",
        scenario_started.elapsed()
    );
    let thread_ids = create_peer_threads(&fleet, &agents[1..]).await?;
    eprintln!(
        "FLEET_TIMING threads-done elapsed={:?}",
        scenario_started.elapsed()
    );
    let response_mock = responses::mount_sse_sequence(
        &model,
        (0..4)
            .map(|index| final_sse(&format!("peer-automation-{index}")))
            .collect(),
    )
    .await;
    let now_ms = unix_time_ms()?;
    let mut peer_tasks = Vec::new();
    for ((agent, thread_id), index) in agents[1..].iter().zip(thread_ids.iter()).zip(1_u64..) {
        let control = fleet.control_client(agent, /*generation*/ 1)?;
        let draft = AutomationTaskDraft::new(
            thread_id,
            format!("peer {index} automation continues while Agent A is stopped"),
            AutomationSchedule::Once,
            now_ms,
            now_ms,
        );
        eprintln!(
            "FLEET_TIMING automation-create agent={index} elapsed={:?}",
            scenario_started.elapsed()
        );
        let task = if index == 1 {
            let tzdb_digest = Sha256Digest::for_bytes(b"five-agent-calendar-v2-utc-profile");
            let schedule = AutomationCalendarScheduleV2 {
                timezone_id: "Etc/UTC".to_string(),
                tzdb_digest: tzdb_digest.clone(),
                start_at_utc_ms: now_ms,
                end_at_utc_ms: Some(now_ms),
                every_days: 1,
                local_time_ms: u32::try_from(now_ms % 86_400_000)
                    .context("UTC local time fits u32")?,
                dst_gap_policy: AutomationDstGapPolicy::Skip,
                dst_overlap_policy: AutomationDstOverlapPolicy::First,
                clock_profile: AutomationTimeZoneProfileV1 {
                    timezone_id: "Etc/UTC".to_string(),
                    tzdb_digest,
                    valid_from_utc_ms: now_ms.saturating_sub(86_400_000),
                    valid_until_utc_ms: now_ms
                        .checked_add(172_800_000)
                        .context("Calendar V2 fixture horizon overflow")?,
                    initial_offset_seconds: 0,
                    transitions: Vec::new(),
                },
            };
            control
                .automation_create_calendar_v2(
                    draft,
                    schedule,
                    AutomationMissedRunPolicy::Coalesce,
                    AutomationOverlapPolicy::Forbid,
                )
                .await
                .context("Calendar V2 product control creation")?
        } else {
            control.automation_create(draft).await?
        };
        eprintln!(
            "FLEET_TIMING automation-created agent={index} elapsed={:?}",
            scenario_started.elapsed()
        );
        peer_tasks.push((control, task.task_id));
    }
    eprintln!(
        "FLEET_TIMING materialization-start elapsed={:?}",
        scenario_started.elapsed()
    );
    wait_peer_automation_materialized(&peer_tasks).await?;
    eprintln!(
        "FLEET_TIMING materialization-done elapsed={:?}",
        scenario_started.elapsed()
    );
    timeout(Duration::from_secs(20), async {
        while response_mock.requests().len() != 4 {
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await
    .context("peer automation turns were queued but not dispatched")?;
    ensure!(
        response_mock.requests().len() == 4,
        "all four peer automation turns must enter their owning App Servers"
    );
    eprintln!(
        "FLEET_TIMING responses-done elapsed={:?}",
        scenario_started.elapsed()
    );
    signal_process(a_initial_pid, "CONT")?;
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    eprintln!(
        "FLEET_TIMING kill-start elapsed={:?}",
        scenario_started.elapsed()
    );
    fleet.supervisor.kill(&agents[0].agent_id)?;
    wait_inactive(&mut fleet, &agents[0].agent_id).await?;
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    fleet
        .supervisor
        .restart(&agents[0].agent_id, Instant::now())?;
    let (_, restarted_health) = wait_release(&mut fleet, &agents[0], "initial-0").await?;
    ensure!(
        restarted_health.process_id != a_initial_pid,
        "Agent A restart reused its old process"
    );
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    fleet.supervisor.upgrade(
        &agents[0].agent_id,
        release(&fleet.registry, &agents[0], "agent-a-v2", &v2)?,
        Instant::now(),
    )?;
    eprintln!(
        "FLEET_TIMING normal-upgrade-requested elapsed={:?}",
        scenario_started.elapsed()
    );
    let (_, v2_health) = wait_release(&mut fleet, &agents[0], "agent-a-v2").await?;
    ensure!(
        v2_health.process_id != restarted_health.process_id,
        "successful upgrade did not replace Agent A"
    );
    let upgraded = fleet
        .supervisor
        .snapshot(&agents[0].agent_id)
        .context("upgraded snapshot")?;
    let last_exit = upgraded
        .events
        .iter()
        .rev()
        .find_map(|event| match &event.kind {
            codex_hepta_supervisor::SupervisorEventKind::Exited(exit) => Some(exit),
            _ => None,
        });
    ensure!(
        last_exit.is_some_and(|exit| exit.success && exit.code == Some(0)),
        "normal drain must keep control alive and exit successfully, not force recovery: {last_exit:?}; completed_upgrade={upgraded:?}"
    );
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    fleet.supervisor.upgrade(
        &agents[0].agent_id,
        release(&fleet.registry, &agents[0], "agent-a-failing", &failing)?,
        Instant::now(),
    )?;
    let (_, auto_rollback_health) = wait_release(&mut fleet, &agents[0], "agent-a-v2").await?;
    ensure!(
        auto_rollback_health.process_id != v2_health.process_id,
        "failed target did not start a fresh rollback process"
    );
    let after_failed = fleet
        .supervisor
        .snapshot(&agents[0].agent_id)
        .context("Agent A snapshot missing after failed upgrade")?;
    ensure!(
        after_failed.events.iter().any(|event| matches!(
            &event.kind,
            SupervisorEventKind::AutomaticRollbackCommitted { failed, restored }
                if failed == "agent-a-failing" && restored == "agent-a-v2"
        )),
        "failed release did not produce a single committed automatic rollback"
    );
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    fleet
        .supervisor
        .rollback(&agents[0].agent_id, Instant::now())?;
    let (_, explicit_rollback_health) = wait_release(&mut fleet, &agents[0], "initial-0").await?;
    ensure!(
        explicit_rollback_health.process_id != auto_rollback_health.process_id,
        "explicit rollback did not replace Agent A"
    );
    let final_a = fleet
        .supervisor
        .snapshot(&agents[0].agent_id)
        .context("final Agent A snapshot missing")?;
    ensure!(final_a.previous_release.as_deref() == Some("agent-a-v2"));
    ensure!(!final_a.release_change_pending);
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;
    for (control, task_id) in &peer_tasks {
        let tasks = control.automation_list(/*limit*/ 32).await?;
        ensure!(
            tasks
                .iter()
                .any(|task| task.task_id == *task_id && task.next_run_at_ms.is_none()),
            "peer automation occurrence frontier was lost across Agent A release changes"
        );
    }
    Ok(())
}

/// Qualification-only expansion beyond the five-agent minimum gate.
///
/// This exercises a six-agent roster through registration/start, target stop
/// and restart, target upgrade and explicit rollback. While each target is
/// being changed, the other five agents keep their process identities,
/// generations, readiness, and real automation turns. The slice is bounded;
/// it does not grant fleet-wide release or promotion authority.
#[tokio::test(flavor = "multi_thread", worker_threads = 8)]
async fn six_agent_fleet_lifecycle_keeps_peers_fair_and_isolated() -> Result<()> {
    let _fixture = FLEET_FIXTURE
        .acquire()
        .await
        .context("fleet fixture closed")?;
    let mut fleet = FleetHarness::new()?;
    let mut agents = Vec::new();
    for (index, agent_id) in SIX_AGENT_IDS.iter().enumerate() {
        agents.push(fleet.register(agent_id, &format!("six-workspace-{index}"))?);
    }
    assert_distinct_agent_roots_count(&agents, SIX_AGENT_IDS.len())?;

    let model = responses::start_mock_server().await;
    for agent in &agents {
        MockResponsesConfig::new(&model.uri()).write(agent.layout.home_root())?;
    }

    let release_root = agents[0]
        .workspace
        .parent()
        .context("workspace has no fixture root")?
        .join("six-immutable-releases");
    std::fs::create_dir(&release_root)?;
    let agentd_binary = agentd_binary()?;
    let v1 = actual_agentd_wrapper(&release_root, "agentd-six-v1", &agentd_binary)?;
    let v2 = actual_agentd_wrapper(&release_root, "agentd-six-v2", &agentd_binary)?;
    std::fs::set_permissions(&release_root, std::fs::Permissions::from_mode(0o555))?;
    let _release_root_guard = ImmutableReleaseRoot(release_root);

    // Install the immutable fixture launcher for every agent. Each launcher
    // starts the same real Agentd executable; this lifecycle test must not copy
    // and repeatedly hash a gigabyte debug binary once per isolated peer.
    for (index, agent) in agents.iter().enumerate() {
        eprintln!("FLEET_STAGE install agent={index}");
        let initial = release(&fleet.registry, agent, &format!("six-initial-{index}"), &v1)?;
        eprintln!("FLEET_STAGE start agent={index}");
        fleet.start_release(agent, initial)?;
        let (control, health) = fleet
            .wait_ready(agent, /*generation*/ 1)
            .await
            .with_context(|| format!("six-agent {index} readiness/control handshake"))?;
        eprintln!("FLEET_STAGE ready six-agent={index}");
        ensure!(health.ready, "six-agent {index} did not become ready");
        let ingress = control
            .session_ingress()
            .await
            .with_context(|| format!("six-agent {index} session ingress"))?;
        ensure!(
            ingress.socket_path == agent.layout.app_server_socket(),
            "six-agent {index} ingress drifted"
        );
    }

    // Stop only Agent 0, then prove the other five continue real turns.
    let peer_ids: Vec<_> = agents[1..]
        .iter()
        .map(|agent| agent.agent_id.clone())
        .collect();
    let peer_baseline = peer_snapshots(&fleet, &peer_ids)?;
    let target_zero_pid = process_id(&fleet, &agents[0].agent_id)?;
    fleet.supervisor.stop(&agents[0].agent_id, Instant::now())?;
    wait_inactive(&mut fleet, &agents[0].agent_id).await?;
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    let thread_ids = create_peer_threads(&fleet, &agents[1..])
        .await
        .context("six-agent peer thread creation")?;
    let response_mock = responses::mount_sse_sequence(
        &model,
        (0..5)
            .map(|index| final_sse(&format!("six-peer-automation-{index}")))
            .collect(),
    )
    .await;
    let now_ms = unix_time_ms()?;
    let mut peer_tasks = Vec::new();
    for ((agent, thread_id), index) in agents[1..].iter().zip(thread_ids.iter()).zip(1_u64..) {
        let control = fleet.control_client(agent, /*generation*/ 1)?;
        let task = control
            .automation_create(AutomationTaskDraft::new(
                thread_id,
                format!("six-agent peer {index} turn while Agent 0 is stopped"),
                AutomationSchedule::Once,
                now_ms,
                now_ms,
            ))
            .await
            .with_context(|| format!("six-agent peer {index} automation create"))?;
        peer_tasks.push((control, task.task_id));
    }
    wait_peer_automation_materialized(&peer_tasks).await?;
    timeout(Duration::from_secs(20), async {
        while response_mock.requests().len() != 5 {
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await
    .context("six-agent peer automation did not reach all peer App Servers")?;
    ensure!(
        response_mock.requests().len() == 5,
        "all five peers must receive a turn while Agent 0 is stopped"
    );

    fleet
        .supervisor
        .restart(&agents[0].agent_id, Instant::now())?;
    let (_, restarted_zero) = wait_release(&mut fleet, &agents[0], "six-initial-0")
        .await
        .context("six-agent Agent 0 restart readiness")?;
    ensure!(
        restarted_zero.process_id != target_zero_pid,
        "Agent 0 restart reused its stopped process"
    );
    assert_peers_healthy_and_unchanged(&fleet, &agents[1..], &peer_baseline).await?;

    // Upgrade and explicitly roll back Agent 5 while every other agent stays live.
    let target_peers = &agents[..5];
    let target_peer_ids: Vec<_> = target_peers
        .iter()
        .map(|agent| agent.agent_id.clone())
        .collect();
    let target_peer_baseline = peer_snapshots(&fleet, &target_peer_ids)?;
    // The peer turn advanced this owner's evidence image. Checkpoint it only
    // after an explicit stop, then exercise the original live upgrade/rollback.
    fleet.supervisor.stop(&agents[5].agent_id, Instant::now())?;
    wait_inactive(&mut fleet, &agents[5].agent_id).await?;
    assert_peers_healthy_and_unchanged(&fleet, target_peers, &target_peer_baseline).await?;
    fleet.checkpoint_stopped(&agents[5])?;
    fleet
        .supervisor
        .restart(&agents[5].agent_id, Instant::now())?;
    wait_release(&mut fleet, &agents[5], "six-initial-5")
        .await
        .context("six-agent Agent 5 stopped checkpoint restart readiness")?;
    assert_peers_healthy_and_unchanged(&fleet, target_peers, &target_peer_baseline).await?;
    fleet.supervisor.upgrade(
        &agents[5].agent_id,
        release(&fleet.registry, &agents[5], "six-agent-5-v2", &v2)?,
        Instant::now(),
    )?;
    let (_, upgraded) = wait_release(&mut fleet, &agents[5], "six-agent-5-v2")
        .await
        .context("six-agent Agent 5 upgrade readiness")?;
    fleet
        .supervisor
        .rollback(&agents[5].agent_id, Instant::now())?;
    let (_, rolled_back) = wait_release(&mut fleet, &agents[5], "six-initial-5")
        .await
        .context("six-agent Agent 5 rollback readiness")?;
    ensure!(
        rolled_back.process_id != upgraded.process_id,
        "Agent 5 explicit rollback did not replace the upgraded process"
    );
    let final_target = fleet
        .supervisor
        .snapshot(&agents[5].agent_id)
        .context("Agent 5 snapshot missing after explicit rollback")?;
    ensure!(!final_target.release_change_pending);
    assert_peers_healthy_and_unchanged(&fleet, target_peers, &target_peer_baseline).await?;

    for agent in &agents {
        let snapshot = fleet
            .supervisor
            .snapshot(&agent.agent_id)
            .context("six-agent snapshot missing at lifecycle boundary")?;
        ensure!(
            snapshot.active,
            "{} is not active at final boundary",
            agent.agent_id
        );
        ensure!(
            snapshot.healthy,
            "{} is not healthy at final boundary",
            agent.agent_id
        );
    }

    // All original final healthy assertions above must pass first. This extra
    // observation cannot rescue an unhealthy snapshot: it adds one no-wait
    // Supervisor tick and rejects any fault, peer restart or generation change.
    let final_agent_ids: Vec<_> = agents.iter().map(|agent| agent.agent_id.clone()).collect();
    let final_identities = peer_snapshots(&fleet, &final_agent_ids)?;
    let cached_health_before: Vec<_> = final_agent_ids
        .iter()
        .map(|agent_id| {
            fleet
                .supervisor
                .snapshot(agent_id)
                .map(|snapshot| snapshot.healthy)
        })
        .collect();
    let report = fleet.supervisor.tick(Instant::now());
    ensure!(
        report.faults.is_empty(),
        "Supervisor fault at final fleet health boundary: {:?}",
        report.faults
    );
    let observed_identities = peer_snapshots(&fleet, &final_agent_ids)?;
    ensure!(
        observed_identities == final_identities,
        "final health observation changed a fleet process or generation: before={final_identities:?}; after={observed_identities:?}"
    );
    let cached_health_after: Vec<_> = final_agent_ids
        .iter()
        .map(|agent_id| {
            fleet
                .supervisor
                .snapshot(agent_id)
                .map(|snapshot| snapshot.healthy)
        })
        .collect();
    eprintln!(
        "FLEET_FINAL_PROBE_REFRESH cached_health_before={cached_health_before:?}; cached_health_after={cached_health_after:?}"
    );

    Ok(())
}

fn assert_distinct_agent_roots(agents: &[AgentFixture]) -> Result<()> {
    let homes = agents
        .iter()
        .map(|agent| agent.layout.home_root().to_path_buf())
        .collect::<BTreeSet<_>>();
    let workspaces = agents
        .iter()
        .map(|agent| agent.workspace.clone())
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
            workspaces.len(),
            controls.len(),
            cognitive.len(),
            automation.len()
        ] == [5; 5],
        "five Agent identities do not own five independent path sets"
    );
    Ok(())
}

fn assert_distinct_agent_roots_count(agents: &[AgentFixture], expected: usize) -> Result<()> {
    let homes = agents
        .iter()
        .map(|agent| agent.layout.home_root().to_path_buf())
        .collect::<BTreeSet<_>>();
    let workspaces = agents
        .iter()
        .map(|agent| agent.workspace.clone())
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
            workspaces.len(),
            controls.len(),
            cognitive.len(),
            automation.len()
        ] == [expected; 5],
        "fleet identities do not own {expected} independent path sets"
    );
    Ok(())
}

fn release(
    registry: &FleetRegistry,
    agent: &AgentFixture,
    identity: &str,
    program: &Path,
) -> Result<AgentRelease> {
    let release_id = ReleaseId::parse(identity)?;
    let args = agent
        .recovery_args()
        .into_iter()
        .map(|argument| {
            argument
                .into_string()
                .map_err(|_| anyhow::anyhow!("release recovery argument is not UTF-8"))
        })
        .collect::<Result<Vec<_>>>()?;
    let installed = registry.install_release(release_id.clone(), program, args)?;
    registry.allow_release(&agent.agent_id, &release_id)?;
    Ok(AgentRelease::try_from(installed)?)
}

fn actual_agentd_wrapper(root: &Path, name: &str, agentd: &Path) -> Result<PathBuf> {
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
                "#!/bin/sh\nset -C\nexport HEPTA_SQLITE_STARTUP_PHASES=1\nexec '{}' \"$@\" >'{}/rolling-{name}-'$$'.stdout'\n",
                agentd.display(),
                diagnostics.display()
            )
        }
        None => format!("#!/bin/sh\nexec '{}' \"$@\"\n", agentd.display()),
    };
    std::fs::write(&wrapper, script)?;
    std::fs::set_permissions(&wrapper, std::fs::Permissions::from_mode(0o555))?;
    Ok(wrapper)
}

struct ImmutableReleaseRoot(PathBuf);

impl Drop for ImmutableReleaseRoot {
    fn drop(&mut self) {
        let _ = std::fs::set_permissions(&self.0, std::fs::Permissions::from_mode(0o755));
    }
}

fn failing_wrapper(root: &Path, name: &str) -> Result<PathBuf> {
    let wrapper = root.join(name);
    std::fs::write(&wrapper, "#!/bin/sh\nexit 42\n")?;
    std::fs::set_permissions(&wrapper, std::fs::Permissions::from_mode(0o555))?;
    Ok(wrapper)
}

fn signal_process(process_id: u32, signal: &str) -> Result<()> {
    let outcome = Command::new("/bin/kill")
        .arg(format!("-{signal}"))
        .arg(process_id.to_string())
        .status()?;
    ensure!(
        outcome.success(),
        "failed to send SIG{signal} to {process_id}"
    );
    Ok(())
}

fn process_id(fleet: &FleetHarness, agent_id: &AgentId) -> Result<u32> {
    let system_id = fleet
        .supervisor
        .snapshot(agent_id)
        .and_then(|snapshot| snapshot.process_system_id)
        .context("active process identity missing")?;
    u32::try_from(system_id).context("process identity does not fit pid_t")
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct PeerSnapshot {
    agent_id: AgentId,
    process_system_id: Option<u64>,
    spawn_generation: Option<u64>,
    runtime_generation: Option<u64>,
}

fn peer_snapshots(fleet: &FleetHarness, agent_ids: &[AgentId]) -> Result<Vec<PeerSnapshot>> {
    agent_ids
        .iter()
        .map(|agent_id| {
            let snapshot = fleet
                .supervisor
                .snapshot(agent_id)
                .context("peer supervisor snapshot missing")?;
            Ok(PeerSnapshot {
                agent_id: agent_id.clone(),
                process_system_id: snapshot.process_system_id,
                spawn_generation: snapshot.spawn_generation,
                runtime_generation: snapshot.runtime_generation,
            })
        })
        .collect()
}

async fn assert_peers_healthy_and_unchanged(
    fleet: &FleetHarness,
    peers: &[AgentFixture],
    baseline: &[PeerSnapshot],
) -> Result<()> {
    ensure!(
        peer_snapshots(
            fleet,
            &baseline
                .iter()
                .map(|item| item.agent_id.clone())
                .collect::<Vec<_>>()
        )? == baseline
    );
    for peer in peers {
        let supervisor_snapshot = fleet.supervisor.snapshot(&peer.agent_id);
        let expected_generation = supervisor_snapshot
            .as_ref()
            .and_then(|snapshot| snapshot.spawn_generation)
            .context("peer supervisor snapshot has no spawn generation")?;
        let control = fleet.control_client(peer, expected_generation)?;
        eprintln!(
            "FLEET_PEER health-request agent={} generation={expected_generation}",
            peer.agent_id
        );
        let health = match control.health().await {
            Ok(health) => health,
            Err(error) => {
                eprintln!(
                    "FLEET_PRIMARY_HEALTH_ERROR agent={} generation={expected_generation} error={error}; supervisor={supervisor_snapshot:?}; raw-diagnostic-not-yet-awaited",
                    peer.agent_id
                );
                let raw = raw_health_response(peer, expected_generation)
                    .await
                    .unwrap_or_else(|raw_error| format!("<raw health failed: {raw_error}>"));
                bail!(
                    "peer {} health failed (expected_generation={expected_generation}, error={error}); supervisor={supervisor_snapshot:?}; raw={raw}",
                    peer.agent_id
                );
            }
        };
        eprintln!(
            "FLEET_PEER health-response agent={} generation={expected_generation}",
            peer.agent_id
        );
        ensure!(health.ready, "peer {} is not ready", peer.agent_id);
        let ingress = control.session_ingress().await.with_context(|| {
            format!(
                "peer {} session ingress failed (expected_generation={expected_generation}, supervisor={supervisor_snapshot:?}, health={health:?})",
                peer.agent_id
            )
        })?;
        ensure!(
            ingress.socket_path == peer.layout.app_server_socket(),
            "peer {} session ingress drifted",
            peer.agent_id
        );
    }
    Ok(())
}

async fn raw_health_response(agent: &AgentFixture, generation: u64) -> Result<String> {
    let stream = UnixStream::connect(agent.layout.agentd_control_socket()).await?;
    let (reader, mut writer) = tokio::io::split(stream);
    let mut request =
        serde_json::to_vec(&AgentdRequest::health(/*request_id*/ 9001, generation))?;
    request.push(b'\n');
    writer.write_all(&request).await?;
    writer.shutdown().await?;
    let mut reader = BufReader::new(reader);
    let mut response = String::new();
    reader.read_line(&mut response).await?;
    Ok(response)
}

async fn create_peer_threads(fleet: &FleetHarness, peers: &[AgentFixture]) -> Result<Vec<String>> {
    let peer_threads_started = Instant::now();
    let mut thread_ids = Vec::new();
    for peer in peers {
        let control = fleet.control_client(peer, /*generation*/ 1)?;
        eprintln!("FLEET_THREAD ingress-request agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-ingress-begin");
        let ingress = control.session_ingress().await?;
        eprintln!("FLEET_THREAD app-connect agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-connect-begin");
        let client = connect_app_server(
            &ingress.socket_path,
            "hepta-five-agent-e2e",
            /*channel_capacity*/ 64,
        )
        .await?;
        eprintln!("FLEET_THREAD start-request agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-thread-start-begin");
        let response: ThreadStartResponse = client
            .request_typed(ClientRequest::ThreadStart {
                request_id: RequestId::Integer(1),
                params: ThreadStartParams {
                    cwd: Some(peer.workspace.to_string_lossy().into_owned()),
                    ephemeral: Some(false),
                    ..ThreadStartParams::default()
                },
            })
            .await?;
        eprintln!("FLEET_THREAD start-response agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-thread-start-return");
        thread_ids.push(response.thread.id);
        eprintln!("FLEET_THREAD client-shutdown agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-client-shutdown-begin");
        client.shutdown().await?;
        eprintln!("FLEET_THREAD client-stopped agent={}", peer.agent_id);
        observe_fleet_phase(peer_threads_started, "peer-client-shutdown-return");
    }
    Ok(thread_ids)
}

async fn wait_peer_automation_materialized(
    tasks: &[(AgentdClient, codex_hepta_automation::AutomationTaskId)],
) -> Result<()> {
    timeout(Duration::from_secs(20), async {
        loop {
            let mut materialized = true;
            for (control, task_id) in tasks {
                let tasks = control.automation_list(/*limit*/ 32).await?;
                // For a one-shot schedule, materialization consumes the future
                // schedule frontier. App Server queue admission and TaskFlow
                // terminality are intentionally separate from this condition.
                materialized &= tasks
                    .iter()
                    .any(|task| task.task_id == *task_id && task.next_run_at_ms.is_none());
            }
            if materialized {
                return Ok::<(), anyhow::Error>(());
            }
            tokio::time::sleep(Duration::from_millis(50)).await;
        }
    })
    .await
    .context("peer automation occurrence was not materialized while Agent A was blocked")??;
    Ok(())
}

async fn wait_inactive(fleet: &mut FleetHarness, agent_id: &AgentId) -> Result<()> {
    eprintln!("FLEET_STAGE await-inactive agent={agent_id}");
    timeout(RELEASE_WAIT, async {
        let mut report_after = Instant::now();
        loop {
            let report = fleet.supervisor.tick(Instant::now());
            if Instant::now() >= report_after {
                eprintln!("FLEET_STOP_STATE {:?}", fleet.supervisor.snapshot(agent_id));
                report_after = Instant::now() + Duration::from_secs(5);
            }
            ensure!(
                report.faults.is_empty(),
                "Supervisor fault while stopping {agent_id}: {:?}",
                report.faults
            );
            let inactive = fleet
                .supervisor
                .snapshot(agent_id)
                .is_some_and(|snapshot| !snapshot.active);
            let stopped = fleet
                .registry
                .load()?
                .agent(agent_id)
                .is_some_and(|record| record.lifecycle.lifecycle == AgentLifecycle::Stopped);
            if inactive && stopped {
                return Ok::<(), anyhow::Error>(());
            }
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await
    .context("Agent did not stop within its bounded deadline")??;
    Ok(())
}

async fn wait_release(
    fleet: &mut FleetHarness,
    agent: &AgentFixture,
    release_identity: &str,
) -> Result<(AgentdClient, codex_hepta_agentd::HealthSnapshot)> {
    eprintln!(
        "FLEET_STAGE await-release agent={} target={release_identity}",
        agent.agent_id
    );
    timeout(RELEASE_WAIT, async {
        let mut report_after = Instant::now();
        loop {
            let report = fleet.supervisor.tick(Instant::now());
            if Instant::now() >= report_after {
                eprintln!(
                    "FLEET_RELEASE_STATE {:?}",
                    fleet.supervisor.snapshot(&agent.agent_id)
                );
                report_after = Instant::now() + Duration::from_secs(5);
            }
            ensure!(
                report.faults.is_empty(),
                "Supervisor fault while waiting for {} release {release_identity}: {:?}",
                agent.agent_id,
                report.faults
            );
            // An already-responsive control socket can precede the supervisor's
            // observation of the new incarnation's healthy transition.
            if let Some(snapshot) = fleet.supervisor.snapshot(&agent.agent_id)
                && snapshot.active
                && snapshot.healthy
                && snapshot.active_release.as_deref() == Some(release_identity)
                && !snapshot.release_change_pending
                && let Some(spawn_generation) = snapshot.spawn_generation
            {
                let control = fleet.control_client(agent, spawn_generation)?;
                if let Ok(health) = control.health().await
                    && health.ready
                {
                    return Ok::<_, anyhow::Error>((control, health));
                }
            }
            tokio::time::sleep(Duration::from_millis(25)).await;
        }
    })
    .await
    .with_context(|| {
        format!(
            "Agent {} did not reach release {release_identity}",
            agent.agent_id
        )
    })?
}

fn unix_time_ms() -> Result<u64> {
    Ok(u64::try_from(
        SystemTime::now().duration_since(UNIX_EPOCH)?.as_millis(),
    )?)
}

fn final_sse(response_id: &str) -> String {
    responses::sse(vec![
        responses::ev_response_created(response_id),
        responses::ev_assistant_message(&format!("message-{response_id}"), "done"),
        responses::ev_completed(response_id),
    ])
}
