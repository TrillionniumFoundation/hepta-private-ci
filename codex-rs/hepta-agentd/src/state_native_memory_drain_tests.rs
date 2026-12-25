//! Real Agentd control state and native owner permits with controlled source
//! authority. No decoder is dispatched and no trained-model claim is made.

#[cfg(unix)]
use std::os::unix::fs::PermissionsExt;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::time::Duration;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_app_server::AppServerRuntimeOptions;
use codex_app_server::AppServerTransport;
use codex_app_server::AppServerWebsocketAuthSettings;
use codex_app_server::RemoteControlStartupMode;
use codex_arg0::Arg0DispatchPaths;
use codex_config::LoaderOverrides;
use codex_hepta_agent_protocol::DrainSnapshot;
use codex_hepta_automation::AutomationStore;
use codex_hepta_contracts::Sha256Digest;
use codex_hepta_fleet::AgentLifecycle;
use codex_hepta_fleet::FleetRegistry;
use codex_hepta_memory::CognitiveStore;
use codex_hepta_memory::ProductionAuthorityLease;
use codex_hepta_memory::ProductionAuthorityToken;
use codex_hepta_memory::ProductionDurableWriter;
use codex_hepta_types::Digest32;
use codex_protocol::protocol::SessionSource;
use codex_utils_cli::CliConfigOverrides;
use tokio::sync::oneshot;
use tokio::time::timeout;
use tokio_util::sync::CancellationToken;

use super::AgentdState;
use crate::AgentdMethod;
use crate::AgentdNativeMemoryCell;
use crate::AgentdPayload;
use crate::NativeMemorySourceConfigV1;
use crate::RuntimeTasks;
use crate::native_memory_test_support::Fixture;
use crate::native_memory_test_support::Verifier;
use crate::native_memory_test_support::fixture_with_writer;

struct NativeCellFixture {
    state: AgentdState,
    registry: FleetRegistry,
    cell: Arc<AgentdNativeMemoryCell>,
    tasks: RuntimeTasks,
    _source: Fixture,
}

async fn native_cell_fixture() -> NativeCellFixture {
    let (temp, registry, state) = super::isolation_tests::fixture().unwrap();
    let store = CognitiveStore::open(&state.identity.layout).await.unwrap();
    let now = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .unwrap()
        .as_secs();
    let authority = ProductionAuthorityLease::from_verified_parts(
        state.identity.agent_id.clone(),
        Sha256Digest::for_bytes(b"controlled-drain-grant"),
        /*authority_epoch*/ 1,
        /*owner_epoch*/ 1,
        now + 3600,
        ProductionAuthorityToken::from_verified_bytes(b"controlled-drain-token".to_vec()).unwrap(),
    )
    .unwrap();
    let verifier = Arc::new(Verifier(AtomicBool::new(/*v*/ false)));
    let writer = Arc::new(
        ProductionDurableWriter::open_with_live_verifier(
            store,
            authority,
            verifier.clone(),
            "native-drain-test",
            /*generation*/ 1,
        )
        .await
        .unwrap(),
    );
    let mut source = fixture_with_writer(temp, writer, verifier).await;
    std::fs::create_dir_all(&source.config.checkpoint).unwrap();
    let manifest = serde_json::to_vec(&serde_json::json!({
        "roots": [source.claim.production.source_content_sha256.as_str()],
        "scope": source.config.scope,
    }))
    .unwrap();
    std::fs::write(source.config.checkpoint.join("lineage.json"), &manifest).unwrap();
    source.config.pins.manifest_sha256 = Digest32::of_bytes(&manifest).to_string();
    let cell = AgentdNativeMemoryCell::from_registered_source(
        Arc::clone(&source.writer),
        NativeMemorySourceConfigV1 {
            access: source.access.clone(),
            key: source.admission.query().key.clone(),
            claim: source.claim.clone(),
            model: source.config.clone(),
        },
        source.admission.query(),
        CancellationToken::new(),
    )
    .await
    .unwrap();
    assert!(state.native_memory_cell.set(Arc::clone(&cell)).is_ok());
    assert!(state.native_memory_factory.get().is_none());
    let host = CancellationToken::new();
    let mut tasks = RuntimeTasks::new(host.clone(), Duration::from_secs(/*secs*/ 1)).unwrap();
    tasks
        .spawn_required(
            "native-memory-owner",
            cell.lifecycle.prepare_worker(host).unwrap(),
        )
        .unwrap();
    NativeCellFixture {
        state,
        registry,
        cell,
        tasks,
        _source: source,
    }
}

#[tokio::test]
async fn supervisor_generation_closes_direct_native_memory_admission() {
    let mut fixture = native_cell_fixture().await;
    drop(fixture.cell.lifecycle.acquire().unwrap());
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity.agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .unwrap();
    fixture.state.refresh_generation().unwrap();
    assert!(fixture.cell.lifecycle.acquire().is_err());
    assert!(fixture.cell.lifecycle.is_drained());
    assert!(!fixture.cell.cancellation.is_cancelled());
    fixture.tasks.run_until(async { Ok(()) }).await.unwrap();
    fixture.cell.confirm_shutdown().unwrap();
}

#[tokio::test]
async fn local_drain_closes_direct_native_memory_admission() {
    let mut fixture = native_cell_fixture().await;
    drop(fixture.cell.lifecycle.acquire().unwrap());
    fixture.state.mark_draining().unwrap();
    assert!(fixture.cell.lifecycle.acquire().is_err());
    assert!(fixture.cell.lifecycle.is_drained());
    assert!(!fixture.cell.cancellation.is_cancelled());
    fixture.tasks.run_until(async { Ok(()) }).await.unwrap();
    fixture.cell.confirm_shutdown().unwrap();
}

#[tokio::test]
async fn direct_native_memory_snapshot_waits_for_work_completion() {
    const CHILD_ENV: &str = "HEPTA_NATIVE_MEMORY_DRAIN_TEST_CHILD";
    const CHILD_TEST: &str =
        "state::native_memory_drain_tests::direct_native_memory_snapshot_waits_for_work_completion";
    const COMPLETED: &str = "direct native memory drain regression completed";
    if std::env::var_os(CHILD_ENV).is_none() {
        // App Server discovers CODEX_HOME at startup. Isolate that lookup in a
        // child process; never mutate the test runner's global environment.
        #[cfg(unix)]
        let home = tempfile::Builder::new()
            .permissions(std::fs::Permissions::from_mode(/*mode*/ 0o700))
            .tempdir()
            .unwrap();
        #[cfg(not(unix))]
        let home = tempfile::tempdir().unwrap();
        let mut command = tokio::process::Command::new(std::env::current_exe().unwrap());
        command
            .arg("--exact")
            .arg(CHILD_TEST)
            .arg("--nocapture")
            .arg("--test-threads=1")
            .env(CHILD_ENV, "1")
            .env("CODEX_HOME", home.path())
            .env(codex_state::SQLITE_HOME_ENV, home.path())
            .env_remove("CODEX_APP_SERVER_TEST_USER_CONFIG_FILE")
            // Keep this local fixture independent of remote exec configuration.
            .env_remove("CODEX_EXEC_SERVER_URL")
            .env_remove("CODEX_EXEC_SERVER_NOISE_REGISTRY_URL")
            .env_remove("CODEX_EXEC_SERVER_NOISE_ENVIRONMENT_ID")
            .env_remove("CODEX_EXEC_SERVER_NOISE_AUTH_TOKEN")
            .env_remove("CODEX_EXEC_SERVER_NOISE_CHATGPT_ACCOUNT_ID")
            .current_dir(home.path())
            .kill_on_drop(true);
        let output = timeout(Duration::from_secs(/*secs*/ 30), command.output())
            .await
            .expect("isolated drain regression must finish")
            .unwrap();
        assert!(
            output.status.success(),
            "isolated drain regression failed:\n{}\n{}",
            String::from_utf8_lossy(&output.stdout),
            String::from_utf8_lossy(&output.stderr),
        );
        assert!(String::from_utf8_lossy(&output.stdout).contains(COMPLETED));
        return;
    }

    let mut fixture = native_cell_fixture().await;
    fixture
        .state
        .attach_automation_store(
            AutomationStore::open(&fixture.state.identity.layout)
                .await
                .unwrap(),
        )
        .unwrap();
    let (started, observed) = oneshot::channel();
    let (release, released) = oneshot::channel();
    let mut permit = fixture.cell.lifecycle.acquire().unwrap();
    permit.begin_admission();
    fixture
        .cell
        .lifecycle
        .submit(permit, async move {
            started.send(()).unwrap();
            released.await.unwrap();
            Ok(())
        })
        .unwrap();
    observed.await.unwrap();
    fixture
        .registry
        .compare_and_transition(
            &fixture.state.identity.agent_id,
            /*expected_generation*/ 2,
            AgentLifecycle::Draining,
        )
        .unwrap();
    fixture
        .state
        .response(
            /*request_id*/ 1,
            /*spawn_generation*/ 1,
            AgentdMethod::Drain,
        )
        .await
        .unwrap();

    let app_drain = fixture.state.app_server_drain_handle();
    // Let the actual App Server shutdown state machine acknowledge its empty
    // workload. Otherwise its false gate would hide the native-owner bug.
    codex_app_server::run_main_with_transport_options(
        Arg0DispatchPaths {
            codex_self_exe: Some(
                codex_utils_cargo_bin::cargo_bin("codex")
                    .expect("the App Server drain fixture requires the real Codex binary"),
            ),
            ..Default::default()
        },
        CliConfigOverrides::default(),
        LoaderOverrides {
            ignore_user_config: true,
            ignore_project_config: true,
            ..LoaderOverrides::without_managed_config_for_tests()
        },
        /*strict_config*/ true,
        /*default_analytics_enabled*/ false,
        AppServerTransport::WebSocket {
            bind_address: "127.0.0.1:0".parse().unwrap(),
        },
        SessionSource::Custom("native-memory-drain-test".to_string()),
        AppServerWebsocketAuthSettings::default(),
        AppServerRuntimeOptions {
            remote_control_startup_mode: RemoteControlStartupMode::DisabledEphemeral,
            install_shutdown_signal_handler: false,
            graceful_drain: Some(app_drain.clone()),
            ..Default::default()
        },
    )
    .await
    .unwrap();
    assert!(app_drain.drained());
    assert_eq!(app_drain.running_turns(), 0);
    let response = fixture
        .state
        .response(
            /*request_id*/ 2,
            /*spawn_generation*/ 1,
            AgentdMethod::Drain,
        )
        .await
        .unwrap();
    let mut expected = DrainSnapshot {
        admission_closed: true,
        running_turns: 0,
        drained: false,
        lifecycle: AgentLifecycle::Draining,
        fenced: false,
    };
    assert_eq!(response.payload, AgentdPayload::Drain(expected.clone()));
    assert!(!fixture.cell.cancellation.is_cancelled());
    assert_eq!(fixture.cell.backend_dispatch_attempts(), 0);

    release.send(()).unwrap();
    timeout(Duration::from_secs(/*secs*/ 1), async {
        while !fixture.cell.lifecycle.is_drained() {
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    let response = fixture
        .state
        .response(
            /*request_id*/ 3,
            /*spawn_generation*/ 1,
            AgentdMethod::Drain,
        )
        .await
        .unwrap();
    expected.drained = true;
    assert_eq!(response.payload, AgentdPayload::Drain(expected));
    fixture.tasks.run_until(async { Ok(()) }).await.unwrap();
    fixture.cell.confirm_shutdown().unwrap();
    println!("{COMPLETED}");
}
