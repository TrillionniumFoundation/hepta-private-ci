#![cfg(unix)]

#[path = "paired_process_product/connection_tests.rs"]
mod connection_tests;

use std::io::BufRead;
use std::io::BufReader;
use std::io::Write;
use std::os::unix::net::UnixStream;
use std::path::PathBuf;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use anyhow::Context;
use anyhow::Result;
use codex_hepta_agent_protocol::AGENTD_CONTROL_SCHEMA_VERSION;
use codex_hepta_agent_protocol::AgentdPayload;
use codex_hepta_agent_protocol::AgentdResponse;
use codex_hepta_agent_protocol::HealthSnapshot;
use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ReleaseId;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::AgentRelease;
use codex_hepta_supervisor::AgentSupervisorSnapshot;
use codex_hepta_supervisor::Supervisor;
use codex_hepta_supervisor::SupervisorConfig;
use codex_hepta_supervisor::UnixProcessDriver;

#[path = "../src/bin/paired_fixture_support/mod.rs"]
mod paired_fixture_support;

use paired_fixture_support::read_fixture_request;
use paired_fixture_support::write_fixture_response;

const IDS: [&str; 5] = [
    "018f4f72-5f8f-7cc1-8f55-df9fb3aa2c12",
    "019153a4-3088-7e03-a56a-9b1964f75dd3",
    "019153a4-3088-7e03-a56a-9b1964f75dd4",
    "019153a4-3088-7e03-a56a-9b1964f75dd5",
    "019153a4-3088-7e03-a56a-9b1964f75dd6",
];

// Both lifecycle tests spawn native child pairs with controlled Agentd/Matrixd
// protocols. Running them in parallel
// can make one test's bounded shutdown compete with the other's ten-child
// adoption workload, which turns a lifecycle assertion into host-load timing.
// Keep the product scenarios isolated while leaving their child processes and
// all supervisor behavior unchanged.
static PAIR_PRODUCT_TEST_LOCK: Mutex<()> = Mutex::new(());

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
struct PairRuntimeFence {
    agent_pid: u64,
    matrix_pid: u64,
    spawn_generation: u64,
    runtime_generation: u64,
    matrix_attached_agent_generation: u64,
}

impl PairRuntimeFence {
    fn from_ready_snapshot(snapshot: &AgentSupervisorSnapshot) -> Option<Self> {
        if !snapshot.active
            || !snapshot.healthy
            || !snapshot.matrix.active
            || !snapshot.matrix.healthy
        {
            return None;
        }
        let fence = Self {
            agent_pid: snapshot.process_system_id?,
            matrix_pid: snapshot.matrix.process_system_id?,
            spawn_generation: snapshot.spawn_generation?,
            runtime_generation: snapshot.runtime_generation?,
            matrix_attached_agent_generation: snapshot.matrix.attached_agent_generation?,
        };
        (fence.matrix_attached_agent_generation == fence.spawn_generation).then_some(fence)
    }
}

#[test]
fn two_real_pairs_restart_one_without_peer_pid_churn() -> Result<()> {
    let _pair_product_test_guard = PAIR_PRODUCT_TEST_LOCK
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let started = Instant::now();
    eprintln!("paired-stage scenario_start pairs=2");
    let mut fixture = PairFleet::new(/*count*/ 2)?;
    eprintln!(
        "paired-stage fixture_setup_complete pairs=2 elapsed={:?}",
        started.elapsed()
    );
    fixture.start_all()?;
    eprintln!(
        "paired-stage start_all_complete pairs=2 elapsed={:?}",
        started.elapsed()
    );
    fixture.wait_ready(Duration::from_secs(60))?;
    eprintln!(
        "paired-stage initial_health_ready pairs=2 elapsed={:?}",
        started.elapsed()
    );
    let target = fixture.agents[0].clone();
    let peer = fixture.agents[1].clone();
    let target_before = fixture.pair_runtime_fence(&target)?;
    let peer_before = fixture.pair_runtime_fence(&peer)?;
    let expected_spawn_generation = target_before
        .runtime_generation
        .checked_add(3)
        .context("expected restart spawn generation")?;
    let expected_runtime_generation = expected_spawn_generation
        .checked_add(1)
        .context("expected restart runtime generation")?;

    fixture
        .supervisor
        .as_mut()
        .context("supervisor")?
        .restart(&target, Instant::now())?;
    eprintln!(
        "paired-stage restart_requested elapsed={:?}",
        started.elapsed()
    );
    let target_after = fixture.wait_restarted(
        &target,
        target_before,
        expected_spawn_generation,
        expected_runtime_generation,
        Duration::from_secs(60),
    )?;
    eprintln!(
        "paired-stage restart_fence_complete elapsed={:?}",
        started.elapsed()
    );
    assert_ne!(target_after.agent_pid, target_before.agent_pid);
    assert_ne!(target_after.matrix_pid, target_before.matrix_pid);
    assert_eq!(
        target_after.matrix_attached_agent_generation, target_after.spawn_generation,
        "Matrix generation fence must bind to the replacement agentd spawn"
    );
    let peer_after = fixture.pair_runtime_fence(&peer)?;
    assert_eq!(peer_after, peer_before, "peer pair must not restart");
    fixture.shutdown()?;
    Ok(())
}

#[test]
fn five_real_pairs_adopt_all_ten_children_and_isolate_one_matrix_crash() -> Result<()> {
    let _pair_product_test_guard = PAIR_PRODUCT_TEST_LOCK
        .lock()
        .unwrap_or_else(std::sync::PoisonError::into_inner);
    let started = Instant::now();
    eprintln!("paired-stage scenario_start pairs=5");
    let mut fixture = PairFleet::new(/*count*/ 5)?;
    eprintln!(
        "paired-stage fixture_setup_complete pairs=5 elapsed={:?}",
        started.elapsed()
    );
    fixture.warm_first_pair()?;
    eprintln!(
        "paired-stage warm_pair_complete elapsed={:?}",
        started.elapsed()
    );
    fixture.start_all()?;
    fixture.wait_ready(Duration::from_secs(60))?;
    eprintln!(
        "paired-stage ten_children_ready elapsed={:?}",
        started.elapsed()
    );
    let before: Vec<_> = fixture
        .agents
        .iter()
        .map(|agent_id| fixture.pids(agent_id))
        .collect::<Result<_>>()?;

    // A disconnected probe is a property of one connection, not a signal
    // to exit either child before the new supervisor verifies its identity.
    let sockets = fixture.registry.layout().agent(&fixture.agents[3]);
    drop(UnixStream::connect(sockets.agentd_control_socket())?);
    drop(UnixStream::connect(sockets.matrixd_control_socket())?);

    let old = fixture.supervisor.take().context("supervisor")?;
    drop(old);
    let (recovered, report) = Supervisor::recover(
        fixture.registry.clone(),
        UnixProcessDriver::new(/*log_channel_capacity*/ 64).map_err(anyhow::Error::msg)?,
        test_config(),
        Instant::now(),
    )?;
    assert!(report.faults.is_empty(), "recovery faults: {report:?}");
    eprintln!(
        "paired-stage ten_children_adopted elapsed={:?}",
        started.elapsed()
    );
    fixture.supervisor = Some(recovered);
    fixture.wait_ready(Duration::from_secs(60))?;
    eprintln!(
        "paired-stage adopted_health_ready elapsed={:?}",
        started.elapsed()
    );
    let adopted: Vec<_> = fixture
        .agents
        .iter()
        .map(|agent_id| fixture.pids(agent_id))
        .collect::<Result<_>>()?;
    assert_eq!(
        adopted, before,
        "all five exact process pairs must be adopted"
    );

    let failed_agent = fixture.agents[0].clone();
    let failed_before = fixture.pair_runtime_fence(&failed_agent)?;
    assert_eq!(
        (failed_before.agent_pid, failed_before.matrix_pid),
        adopted[0],
        "victim pair must retain its adopted process identities before the crash"
    );
    let failed_matrix_pid = adopted[0].1;
    send_kill(failed_matrix_pid)?;
    fixture.wait_matrix_replaced(&failed_agent, failed_matrix_pid, Duration::from_secs(60))?;
    eprintln!(
        "paired-stage isolated_matrix_replaced elapsed={:?}",
        started.elapsed()
    );
    let failed_after = fixture.pair_runtime_fence(&failed_agent)?;
    assert_eq!(
        failed_after.agent_pid, failed_before.agent_pid,
        "Matrix-only restart must preserve the victim Agent fence: agent_pid"
    );
    assert_eq!(
        failed_after.spawn_generation, failed_before.spawn_generation,
        "Matrix-only restart must preserve the victim Agent fence: spawn_generation"
    );
    assert_eq!(
        failed_after.runtime_generation, failed_before.runtime_generation,
        "Matrix-only restart must preserve the victim Agent fence: runtime_generation"
    );
    assert_eq!(
        failed_after.matrix_attached_agent_generation,
        failed_before.matrix_attached_agent_generation,
        "Matrix-only restart must preserve the victim Agent fence: matrix_attached_agent_generation"
    );
    for (agent_id, expected) in fixture.agents.iter().skip(1).zip(before.iter().skip(1)) {
        assert_eq!(fixture.pids(agent_id)?, *expected, "peer pair changed");
    }
    #[cfg(target_os = "macos")]
    let after: Vec<_> = fixture
        .agents
        .iter()
        .map(|agent_id| fixture.pids(agent_id))
        .collect::<Result<_>>()?;
    fixture.shutdown()?;
    #[cfg(target_os = "macos")]
    {
        // All fixture children have exited and no more fixture process is
        // spawned. Probe every original/replacement child, collecting all
        // results before asserting so the old failing baseline is also reaped.
        // This is a test-only wait observation, never a production PID fallback.
        let mut pids: Vec<_> = before
            .into_iter()
            .chain(after)
            .flat_map(|(agent, matrix)| [agent, matrix])
            .collect();
        pids.sort_unstable();
        pids.dedup();
        let observed: Vec<_> = pids
            .iter()
            .map(|pid| {
                let pid = i32::try_from(*pid).expect("fixture PID fits pid_t");
                let mut status = 0;
                // SAFETY: this isolated test parent spawned these completed
                // fixture lifetimes; WNOHANG cannot block or deliver a signal.
                let waited = unsafe { libc::waitpid(pid, &mut status, libc::WNOHANG) };
                let errno = (waited < 0)
                    .then(|| std::io::Error::last_os_error().raw_os_error())
                    .flatten();
                (pid, waited, errno)
            })
            .collect();
        let expected: Vec<_> = pids
            .into_iter()
            .map(|pid| {
                (
                    i32::try_from(pid).expect("fixture PID"),
                    -1,
                    Some(libc::ECHILD),
                )
            })
            .collect();
        pretty_assertions::assert_eq!(
            observed,
            expected,
            "same-parent adoption must retain the original Child and reap every exited pair"
        );
    }
    Ok(())
}

fn paired_product_tempdir() -> Result<tempfile::TempDir> {
    let mut builder = tempfile::Builder::new();
    builder.prefix("hsup-pairs-");

    if let Some(socket_tmp) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
        let socket_tmp = PathBuf::from(socket_tmp);
        anyhow::ensure!(
            socket_tmp.is_absolute(),
            "HEPTA_TEST_SOCKET_TMPDIR must be an absolute short writable directory"
        );
        let candidate = builder.tempdir_in(socket_tmp.canonicalize()?)?;
        let fleet = HeptaFleetRoot::parse(candidate.path().canonicalize()?.join("fleet"))?;
        let first = AgentId::parse(IDS[0])?;
        let layout = fleet.layout().agent(&first);
        for socket in [
            layout.agentd_control_socket(),
            layout.matrixd_control_socket(),
        ] {
            std::os::unix::net::SocketAddr::from_pathname(socket)
                .context("select a shorter HEPTA_TEST_SOCKET_TMPDIR for the paired sockets")?;
        }
        return Ok(candidate);
    }

    // Preserve Darwin's established short root. On other Unix platforms,
    // prefer the caller's temporary filesystem for the executable copies
    // when the production control socket still fits.
    #[cfg(not(target_os = "macos"))]
    {
        let first = AgentId::parse(IDS[0])?;
        if let Ok(candidate) = builder.tempdir()
            && let Ok(root) = HeptaFleetRoot::parse(candidate.path().join("fleet"))
            && std::os::unix::net::SocketAddr::from_pathname(
                root.layout().agent(&first).agentd_control_socket(),
            )
            .is_ok()
        {
            return Ok(candidate);
        }
    }

    Ok(builder.tempdir_in("/tmp")?)
}

struct PairFleet {
    _temp: Option<tempfile::TempDir>,
    registry: FleetRegistry,
    agents: Vec<AgentId>,
    release_id: ReleaseId,
    supervisor: Option<Supervisor<UnixProcessDriver>>,
}

impl PairFleet {
    fn new(count: usize) -> Result<Self> {
        let temp = paired_product_tempdir()?;
        let temp_root = temp.path().canonicalize()?;
        let temp = if std::env::var_os("HEPTA_KEEP_SUPERVISOR_FIXTURE_ROOTS").is_some() {
            eprintln!("SUPERVISOR_PAIRED_FIXTURE_ROOT={}", temp.keep().display());
            None
        } else {
            Some(temp)
        };
        let root = HeptaFleetRoot::parse(temp_root.join("fleet"))?;
        let registry = FleetRegistry::initialize(root.clone())?;
        let mut agents = Vec::new();
        for (index, value) in IDS.iter().take(count).enumerate() {
            let workspace = temp_root.join(format!("workspace-{index}"));
            std::fs::create_dir(&workspace)?;
            let agent_id = AgentId::parse(*value)?;
            let record = registry.register(AgentManifest::new(
                agent_id.clone(),
                WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
                ResourceBudget::local_default(),
            )?)?;
            // Bound the real paths, including the longest App Server suffix,
            // before any pair starts. Darwin's 104-byte limit is the smaller one.
            for socket in [
                record.layout.agentd_control_socket(),
                record.layout.matrixd_control_socket(),
                record.layout.app_server_socket(),
            ] {
                anyhow::ensure!(
                    socket.as_os_str().len() < 104,
                    "test socket exceeds portable Unix limit; select a shorter HEPTA_TEST_SOCKET_TMPDIR: {}",
                    socket.display()
                );
            }
            agents.push(agent_id);
        }
        let release_id = ReleaseId::parse("paired-process-fixture-v1")?;
        // Register the small child fixture, not this parent test executable.
        // Both installed programs still pass the production full-file hash,
        // allowance and immutable-release checks at every existing boundary.
        let fixture_binary =
            codex_utils_cargo_bin::cargo_bin("hepta-supervisor-paired-fixture")?.canonicalize()?;
        let child_args = vec!["--paired-process-fixture".to_string()];
        registry.install_release_bundle(
            release_id.clone(),
            &fixture_binary,
            child_args.clone(),
            Some(&fixture_binary),
            child_args,
        )?;
        for agent_id in &agents {
            registry.allow_release(agent_id, &release_id)?;
            write_binding(&registry, agent_id)?;
        }
        let (supervisor, report) = Supervisor::recover(
            registry.clone(),
            UnixProcessDriver::new(/*log_channel_capacity*/ 64).map_err(anyhow::Error::msg)?,
            test_config(),
            Instant::now(),
        )?;
        assert!(report.faults.is_empty());
        Ok(Self {
            _temp: temp,
            registry,
            agents,
            release_id,
            supervisor: Some(supervisor),
        })
    }

    fn start_all(&mut self) -> Result<()> {
        let started = Instant::now();
        eprintln!("paired-stage start_all_begin pairs={}", self.agents.len());
        for (index, agent_id) in self.agents.iter().enumerate() {
            let release =
                AgentRelease::try_from(self.registry.resolve_release(agent_id, &self.release_id)?)?;
            eprintln!(
                "paired-stage start_release_resolved pair={} elapsed={:?}",
                index + 1,
                started.elapsed()
            );
            self.supervisor
                .as_mut()
                .context("supervisor")?
                .start_release(agent_id, release, Instant::now())?;
            eprintln!(
                "paired-stage start_release_returned pair={} elapsed={:?}",
                index + 1,
                started.elapsed()
            );
        }
        Ok(())
    }

    fn warm_first_pair(&mut self) -> Result<()> {
        let started = Instant::now();
        eprintln!("paired-stage warm_begin");
        let agent_id = self.agents[0].clone();
        let release =
            AgentRelease::try_from(self.registry.resolve_release(&agent_id, &self.release_id)?)?;
        eprintln!(
            "paired-stage warm_release_resolved elapsed={:?}",
            started.elapsed()
        );
        self.supervisor
            .as_mut()
            .context("supervisor")?
            .start_release(&agent_id, release, Instant::now())?;
        eprintln!(
            "paired-stage warm_start_returned elapsed={:?}",
            started.elapsed()
        );
        self.wait_agents_ready(std::slice::from_ref(&agent_id), Duration::from_secs(60))?;
        eprintln!(
            "paired-stage warm_health_ready elapsed={:?}",
            started.elapsed()
        );
        self.supervisor
            .as_mut()
            .context("supervisor")?
            .kill(&agent_id)?;
        eprintln!(
            "paired-stage warm_kill_requested elapsed={:?}",
            started.elapsed()
        );
        let result =
            self.wait_agents_inactive(std::slice::from_ref(&agent_id), Duration::from_secs(10));
        eprintln!(
            "paired-stage warm_inactive_returned elapsed={:?}",
            started.elapsed()
        );
        result
    }

    fn wait_ready(&mut self, timeout: Duration) -> Result<()> {
        let agents = self.agents.clone();
        self.wait_agents_ready(&agents, timeout)
    }

    fn wait_agents_ready(&mut self, agents: &[AgentId], timeout: Duration) -> Result<()> {
        let deadline = Instant::now() + timeout;
        loop {
            let supervisor = self.supervisor.as_mut().context("supervisor")?;
            let report = supervisor.tick(Instant::now());
            anyhow::ensure!(report.faults.is_empty(), "tick faults: {:?}", report.faults);
            if agents.iter().all(|agent_id| {
                supervisor.snapshot(agent_id).is_some_and(|snapshot| {
                    snapshot.active
                        && snapshot.healthy
                        && snapshot.matrix.active
                        && snapshot.matrix.healthy
                })
            }) {
                return Ok(());
            }
            if Instant::now() >= deadline {
                let snapshots: Vec<_> = agents
                    .iter()
                    .map(|agent_id| (agent_id.clone(), supervisor.snapshot(agent_id)))
                    .collect();
                anyhow::bail!("pair fleet did not become ready: {snapshots:?}");
            }
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn wait_agents_inactive(&mut self, agents: &[AgentId], timeout: Duration) -> Result<()> {
        let deadline = Instant::now() + timeout;
        loop {
            let supervisor = self.supervisor.as_mut().context("supervisor")?;
            let report = supervisor.tick(Instant::now());
            anyhow::ensure!(report.faults.is_empty(), "tick faults: {:?}", report.faults);
            if agents.iter().all(|agent_id| {
                supervisor
                    .snapshot(agent_id)
                    .is_some_and(|snapshot| !snapshot.active && !snapshot.matrix.active)
            }) {
                return Ok(());
            }
            anyhow::ensure!(Instant::now() < deadline, "pair fleet did not stop");
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn wait_matrix_replaced(
        &mut self,
        agent_id: &AgentId,
        old_pid: u64,
        timeout: Duration,
    ) -> Result<()> {
        let deadline = Instant::now() + timeout;
        loop {
            let supervisor = self.supervisor.as_mut().context("supervisor")?;
            let report = supervisor.tick(Instant::now());
            anyhow::ensure!(report.faults.is_empty(), "tick faults: {:?}", report.faults);
            if supervisor.snapshot(agent_id).is_some_and(|snapshot| {
                snapshot.healthy
                    && snapshot.matrix.healthy
                    && snapshot
                        .matrix
                        .process_system_id
                        .is_some_and(|pid| pid != old_pid)
            }) {
                return Ok(());
            }
            anyhow::ensure!(
                Instant::now() < deadline,
                "Matrix companion was not replaced"
            );
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn wait_restarted(
        &mut self,
        agent_id: &AgentId,
        previous: PairRuntimeFence,
        expected_spawn_generation: u64,
        expected_runtime_generation: u64,
        timeout: Duration,
    ) -> Result<PairRuntimeFence> {
        let deadline = Instant::now() + timeout;
        loop {
            let supervisor = self.supervisor.as_mut().context("supervisor")?;
            let report = supervisor.tick(Instant::now());
            anyhow::ensure!(report.faults.is_empty(), "tick faults: {:?}", report.faults);
            if let Some(restarted) = supervisor
                .snapshot(agent_id)
                .as_ref()
                .and_then(PairRuntimeFence::from_ready_snapshot)
                .filter(|fence| {
                    fence.agent_pid != previous.agent_pid
                        && fence.matrix_pid != previous.matrix_pid
                        && fence.spawn_generation == expected_spawn_generation
                        && fence.runtime_generation == expected_runtime_generation
                })
            {
                return Ok(restarted);
            }
            if Instant::now() >= deadline {
                anyhow::bail!(
                    "pair did not complete the expected restart fence: {:?}",
                    supervisor.snapshot(agent_id)
                );
            }
            std::thread::sleep(Duration::from_millis(20));
        }
    }

    fn pair_runtime_fence(&self, agent_id: &AgentId) -> Result<PairRuntimeFence> {
        let snapshot = self
            .supervisor
            .as_ref()
            .context("supervisor")?
            .snapshot(agent_id)
            .context("agent snapshot")?;
        PairRuntimeFence::from_ready_snapshot(&snapshot)
            .context("pair is not ready or its Matrix generation fence is stale")
    }

    fn pids(&self, agent_id: &AgentId) -> Result<(u64, u64)> {
        let snapshot = self
            .supervisor
            .as_ref()
            .context("supervisor")?
            .snapshot(agent_id)
            .context("agent snapshot")?;
        Ok((
            snapshot.process_system_id.context("agentd pid")?,
            snapshot.matrix.process_system_id.context("matrixd pid")?,
        ))
    }

    fn shutdown(&mut self) -> Result<()> {
        let supervisor = self.supervisor.as_mut().context("supervisor")?;
        for agent_id in &self.agents {
            supervisor.kill(agent_id)?;
        }
        let deadline = Instant::now() + Duration::from_secs(5);
        loop {
            let active = self.agents.iter().any(|agent_id| {
                supervisor
                    .snapshot(agent_id)
                    .is_some_and(|snapshot| snapshot.active || snapshot.matrix.active)
            });
            if !active {
                return Ok(());
            }
            let report = supervisor.tick(Instant::now());
            anyhow::ensure!(
                report.faults.is_empty(),
                "shutdown tick faults: {:?}",
                report.faults
            );
            if Instant::now() >= deadline {
                let snapshots: Vec<_> = self
                    .agents
                    .iter()
                    .map(|agent_id| (agent_id.clone(), supervisor.snapshot(agent_id)))
                    .collect();
                anyhow::bail!("fixture children did not exit: {snapshots:?}");
            }
            std::thread::sleep(Duration::from_millis(10));
        }
    }
}

fn test_config() -> SupervisorConfig {
    SupervisorConfig {
        health_timeout: Duration::from_secs(60),
        drain_timeout: Duration::from_secs(2),
        stop_grace: Duration::from_secs(1),
        event_capacity: 128,
        log_capacity: 128,
        max_log_bytes: 4_096,
        driver_poll_batch: 64,
        restart_max_attempts: 3,
        restart_window: Duration::from_secs(60),
        restart_backoff_base: Duration::from_millis(10),
    }
}

fn write_binding(registry: &FleetRegistry, agent_id: &AgentId) -> Result<()> {
    let record = registry
        .load()?
        .agent(agent_id)
        .cloned()
        .context("agent record")?;
    let binding = serde_json::json!({
        "schema_version": 1,
        "agent_id": agent_id,
        "revision": 1,
        "homeserver": "https://matrix.example.test",
        "expected_mxid": format!("@{}:example.test", &agent_id.as_str()[..8]),
        "expected_device_id": "HEPTA1",
        "allowed_rooms": ["!room:example.test"],
        "allowed_senders": ["@operator:example.test"],
        "require_explicit_mention": true
    });
    std::fs::write(
        record.layout.matrix_public_binding(),
        serde_json::to_vec(&binding)?,
    )?;
    Ok(())
}

fn send_kill(pid: u64) -> Result<()> {
    let pid = i32::try_from(pid).context("pid fits pid_t")?;
    // SAFETY: test-owned PID was read from the exact adopted Matrix process snapshot.
    let result = unsafe { libc::kill(pid, libc::SIGKILL) };
    if result == -1 {
        return Err(std::io::Error::last_os_error().into());
    }
    Ok(())
}

#[test]
#[ignore = "spawned only as a controlled process fixture"]
fn paired_child_process() {
    let result = paired_fixture_support::run();
    if let Err(error) = result {
        panic!("paired child failed: {error:#}");
    }
}

#[test]
fn paired_fixture_survives_a_closed_probe() -> Result<()> {
    for frame in [b"".as_slice(), b"{\"partial\"".as_slice()] {
        let (stream, mut client) = UnixStream::pair()?;
        client.write_all(frame)?;
        drop(client);
        assert!(read_fixture_request::<serde_json::Value>(stream)?.is_none());
    }
    let response = serde_json::json!({"ready": true});
    let (stream, client) = UnixStream::pair()?;
    drop(client);
    write_fixture_response(stream, &response)?;

    let (stream, client) = UnixStream::pair()?;
    write_fixture_response(stream, &response)?;
    let mut reply = String::new();
    BufReader::new(client).read_line(&mut reply)?;
    assert_eq!(reply, "{\"ready\":true}\n");
    Ok(())
}
