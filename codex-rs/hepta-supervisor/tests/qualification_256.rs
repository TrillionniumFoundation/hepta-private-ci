#![cfg(all(feature = "qualification", unix))]

use std::path::Path;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_contracts::AgentId;
use codex_hepta_fleet::AgentManifest;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_fleet::ResourceBudget;
use codex_hepta_fleet::WorkspaceBinding;
use codex_hepta_paths::HeptaFleetRoot;
use codex_hepta_supervisor::SupervisorLockMetricsSnapshot;
use codex_hepta_supervisor::SupervisordClient;
use codex_hepta_supervisor::run_supervisord_qualification;
use pretty_assertions::assert_eq;
use tokio::task::JoinSet;
use tokio_util::sync::CancellationToken;

#[tokio::test(flavor = "multi_thread", worker_threads = 4)]
async fn two_hundred_fifty_six_agent_control_plane_records_lock_latency() -> anyhow::Result<()> {
    let fixture_started = Instant::now();
    let mut temporary = tempfile::Builder::new();
    temporary.prefix("hsup-metrics-");
    let temp = if let Some(socket_tmp) = std::env::var_os("HEPTA_TEST_SOCKET_TMPDIR") {
        let socket_tmp = std::path::PathBuf::from(socket_tmp);
        anyhow::ensure!(
            socket_tmp.is_absolute(),
            "HEPTA_TEST_SOCKET_TMPDIR must be an absolute short writable directory"
        );
        temporary.tempdir_in(socket_tmp.canonicalize()?)?
    } else {
        temporary.tempdir_in("/tmp")?
    };
    let root = HeptaFleetRoot::parse(temp.path().join("fleet"))?;
    let registry = FleetRegistry::initialize(root.clone())?;
    let mut agents = Vec::new();
    for index in 0..256_u16 {
        let agent_id = AgentId::parse(qualification_agent_id(index))?;
        let workspace = temp.path().join(format!("workspace-{index:03}"));
        std::fs::create_dir_all(&workspace)?;
        registry.register(AgentManifest::new(
            agent_id.clone(),
            WorkspaceBinding::new(workspace.canonicalize()?, &root)?,
            ResourceBudget::local_default(),
        )?)?;
        agents.push(agent_id);
    }

    eprintln!(
        "registered 256 fixture agents in {:?}",
        fixture_started.elapsed()
    );
    let socket = registry.layout().supervisor_socket().to_path_buf();
    anyhow::ensure!(
        socket.as_os_str().len() < 104,
        "test socket exceeds portable Unix limit; select a shorter HEPTA_TEST_SOCKET_TMPDIR: {}",
        socket.display()
    );
    let metrics = temp.path().join("supervisor-lock-metrics.json");
    let cancellation = CancellationToken::new();
    let _cancel_on_exit = cancellation.clone().drop_guard();
    let daemon_cancellation = cancellation.clone();
    let daemon_root = root.clone();
    let metrics_for_daemon = metrics.clone();
    let startup_started = Instant::now();
    let mut daemon = tokio::spawn(async move {
        let result = run_supervisord_qualification(
            daemon_root,
            daemon_cancellation,
            /*production_grant_verifier*/ None,
            metrics_for_daemon,
        )
        .await;
        eprintln!(
            "fixture daemon returned after {:?}: {:?}",
            startup_started.elapsed(),
            result
        );
        result
    });
    tokio::select! {
        result = &mut daemon => {
            result??;
            anyhow::bail!("supervisord exited before its socket was ready");
        }
        ready = wait_for_path(&socket) => ready?,
    }
    eprintln!(
        "fixture daemon socket ready after {:?}",
        startup_started.elapsed()
    );

    let client = SupervisordClient::new(socket.clone())?;
    assert_eq!(client.health().await?.registered_agents, 256);
    assert_eq!(client.roster(/*limit*/ 256).await?.len(), 256);

    for chunk in agents.chunks(32) {
        let mut reads = JoinSet::new();
        for agent_id in chunk {
            let socket = socket.clone();
            let agent_id = agent_id.clone();
            reads.spawn(async move {
                SupervisordClient::new(socket)?
                    .snapshot(agent_id)
                    .await
                    .map(|_| ())
            });
        }
        while let Some(result) = reads.join_next().await {
            result??;
        }
    }

    let mut rejection_classes = std::collections::BTreeMap::new();
    for chunk in agents[..64].chunks(16) {
        let mut mutations = JoinSet::new();
        for agent_id in chunk {
            let socket = socket.clone();
            let agent_id = agent_id.clone();
            mutations.spawn(async move {
                let client = SupervisordClient::new(socket)?;
                let fence = client.snapshot(agent_id).await?.control_fence;
                let outcome = client.restart(fence).await;
                assert!(outcome.is_err());
                let classification = match outcome {
                    Err(error) => rejection_class(&error),
                    Ok(_) => "unexpected:accepted".to_string(),
                };
                Ok::<String, codex_hepta_supervisor::SupervisorError>(classification)
            });
        }
        while let Some(result) = mutations.join_next().await {
            *rejection_classes.entry(result??).or_insert(0_u64) += 1;
        }
    }
    eprintln!("64 normal restart outcomes by category: {rejection_classes:?}");

    tokio::time::sleep(Duration::from_millis(100)).await;
    cancellation.cancel();
    daemon.await??;
    let snapshot: SupervisorLockMetricsSnapshot = serde_json::from_slice(&std::fs::read(metrics)?)?;
    eprintln!(
        "final lock counts: tick wait={} hold={}, read wait={} hold={}, mutation wait={} hold={}",
        snapshot.tick.wait.count,
        snapshot.tick.hold.count,
        snapshot.read.wait.count,
        snapshot.read.hold.count,
        snapshot.mutation.wait.count,
        snapshot.mutation.hold.count,
    );
    assert!(snapshot.tick.hold.count > 0);
    assert!(snapshot.read.hold.count >= 258);
    assert!(snapshot.mutation.hold.count >= 64);
    assert!(snapshot.read.wait.max_nanos > 0);
    assert_eq!(
        rejection_classes,
        std::collections::BTreeMap::from([("daemon:no_previous_command".to_string(), 64_u64)])
    );
    Ok(())
}

fn qualification_agent_id(index: u16) -> String {
    format!("018f4f72-{index:04x}-7{index:03x}-8{index:03x}-{index:012x}")
}

async fn wait_for_path(path: &Path) -> anyhow::Result<()> {
    for _ in 0..400 {
        if path.exists() {
            return Ok(());
        }
        tokio::time::sleep(Duration::from_millis(10)).await;
    }
    anyhow::bail!("supervisord socket did not appear at {}", path.display())
}

fn rejection_class(error: &codex_hepta_supervisor::SupervisorError) -> String {
    match error {
        codex_hepta_supervisor::SupervisorError::Invalid(message) => {
            if let Some((code, _)) = message
                .strip_prefix("supervisord rejected request (")
                .and_then(|value| value.split_once("): "))
            {
                if !code.is_empty()
                    && code.len() <= 64
                    && code.bytes().all(|byte| {
                        byte.is_ascii_lowercase() || byte.is_ascii_digit() || byte == b'_'
                    })
                {
                    format!("daemon:{code}")
                } else {
                    "daemon:noncanonical_code".to_string()
                }
            } else if message.contains("timed out") {
                "transport:timeout".to_string()
            } else if message.contains("invalid bounded response") {
                "transport:invalid_frame".to_string()
            } else {
                "invalid:other".to_string()
            }
        }
        codex_hepta_supervisor::SupervisorError::Io(error) => {
            format!("transport:io:{:?}", error.kind())
        }
        _ => "other:error".to_string(),
    }
}
