//! Real accepted handlers remain owned by the original control supervisor.
//! These tests do not create a Source-drain receipt or bypass owner readiness.

use super::tests::control_owner_test_state;
use super::*;
use pretty_assertions::assert_eq;

async fn await_accepted(connections: &Arc<Semaphore>) -> anyhow::Result<()> {
    timeout(Duration::from_secs(/*secs*/ 1), async {
        while connections.available_permits() == CONNECTION_CAPACITY {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY - 1);
    Ok(())
}

async fn finish_health(stream: &mut UnixStream) -> anyhow::Result<()> {
    let request = AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 91,
        spawn_generation: 1,
        method: crate::AgentdMethod::Health,
    };
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    stream.write_all(&bytes).await?;
    let mut bytes = Vec::new();
    timeout(
        Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut bytes),
    )
    .await??;
    let response: AgentdResponse = serde_json::from_slice(&bytes)?;
    assert_eq!(response.request_id, request.request_id);
    assert!(matches!(response.payload, AgentdPayload::Health(_)));
    Ok(())
}

#[tokio::test]
async fn control_shutdown_waits_for_its_actual_accepted_handler() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let connections = Arc::clone(&server.connections);
    let mut running = tokio::spawn(server.run());
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    await_accepted(&connections).await?;
    cancellation.cancel();
    assert!(
        timeout(Duration::from_millis(/*millis*/ 20), &mut running)
            .await
            .is_err(),
        "shutdown must wait for its already accepted request"
    );
    finish_health(&mut stream).await?;
    running.await??;
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn control_join_rejects_bad_requests_without_poisoning_healthy_shutdown() -> anyhow::Result<()>
{
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let connections = Arc::clone(&server.connections);
    // Queue and close these real clients before polling the server. Their reply
    // I/O cannot succeed: one is a pure snapshot, the other is rejected by the
    // actual spawn fence before State reaches its dispatch boundary.
    for (id, spawn_generation, method) in [
        (92, 1, crate::AgentdMethod::Health),
        (93, 2, crate::AgentdMethod::Drain),
    ] {
        queue_closed_request(
            &state.identity().control_socket,
            AgentdRequest {
                schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
                request_id: id,
                spawn_generation,
                method,
            },
        )?;
    }
    let running = tokio::spawn(server.run());
    let mut invalid = UnixStream::connect(&state.identity().control_socket).await?;
    invalid.write_all(b"invalid-json\n").await?;
    let mut discarded = Vec::new();
    timeout(
        Duration::from_secs(/*secs*/ 1),
        invalid.read_to_end(&mut discarded),
    )
    .await??;
    assert!(discarded.is_empty());
    let mut valid = UnixStream::connect(&state.identity().control_socket).await?;
    finish_health(&mut valid).await?;
    cancellation.cancel();
    running.await??;
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}

#[tokio::test]
async fn aborting_control_supervisor_closes_its_actual_pending_handler() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let connections = Arc::clone(&server.connections);
    let mut tasks = crate::RuntimeTasks::new(cancellation, Duration::from_millis(/*millis*/ 20))?;
    tasks.spawn_required("control-server", server.run())?;
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    await_accepted(&connections).await?;
    tasks.run_until(async { Ok(()) }).await?;
    let mut bytes = Vec::new();
    timeout(
        Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut bytes),
    )
    .await??;
    assert!(bytes.is_empty());
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}

fn queue_closed_request(path: &Path, request: AgentdRequest) -> anyhow::Result<()> {
    let mut stream = std::os::unix::net::UnixStream::connect(path)?;
    stream.set_write_timeout(Some(Duration::from_secs(/*secs*/ 1)))?;
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    // The listener is already bound. This one small synchronous local frame is
    // written and both ends shut down before the current-thread server is polled.
    std::io::Write::write_all(&mut stream, &bytes)?;
    stream.shutdown(std::net::Shutdown::Both)?;
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn control_join_retains_a_real_drain_ack_failure_after_owner_entry() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let registry = codex_hepta_fleet::FleetRegistry::open_existing(
        codex_hepta_paths::HeptaFleetRoot::parse(state.identity().fleet_root.clone())?,
    )?;
    registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 1,
        codex_hepta_fleet::AgentLifecycle::Running,
    )?;
    registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 2,
        codex_hepta_fleet::AgentLifecycle::Draining,
    )?;
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let connections = Arc::clone(&server.connections);
    queue_closed_request(
        &state.identity().control_socket,
        AgentdRequest {
            schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
            request_id: 94,
            spawn_generation: 1,
            method: crate::AgentdMethod::Drain,
        },
    )?;
    let running = tokio::spawn(server.run());
    timeout(IO_TIMEOUT + Duration::from_secs(/*secs*/ 1), async {
        loop {
            let response = state
                .response(
                    /*request_id*/ 95,
                    /*spawn_generation*/ 1,
                    crate::AgentdMethod::Events {
                        after_cursor: 0,
                        limit: 16,
                    },
                )
                .await?;
            let AgentdPayload::Events(batch) = response.payload else {
                return Err(AgentdError::Protocol("expected actual event batch".into()));
            };
            let drains = batch
                .events
                .iter()
                .filter(|event| matches!(event.kind, crate::AgentdEventKind::Draining))
                .count();
            if drains != 0 {
                assert_eq!(drains, 1, "the original request is not replayed");
                return Ok(());
            }
            tokio::task::yield_now().await;
        }
    })
    .await??;
    // A lost reply does not undo the real owner transition or stop new reads.
    let mut valid = UnixStream::connect(&state.identity().control_socket).await?;
    finish_health(&mut valid).await?;
    cancellation.cancel();
    assert!(matches!(
        running.await?,
        Err(AgentdError::Io(error))
            if matches!(
                error.kind(),
                ErrorKind::BrokenPipe | ErrorKind::ConnectionReset
            )
    ));
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}

#[tokio::test]
async fn control_join_retains_actual_owned_task_cancellation() -> anyhow::Result<()> {
    let mut handlers = tokio::task::JoinSet::<Result<(), AgentdError>>::new();
    let (started, start) = tokio::sync::oneshot::channel();
    handlers.spawn(async move {
        started
            .send(())
            .map_err(|()| AgentdError::Protocol("task observer was dropped".into()))?;
        std::future::pending::<Result<(), AgentdError>>().await
    });
    timeout(Duration::from_secs(/*secs*/ 1), start).await??;
    handlers.abort_all();
    let completion = handlers
        .join_next()
        .await
        .ok_or_else(|| anyhow::anyhow!("the owned cancelled task must have a join result"))?;
    assert!(matches!(&completion, Err(error) if error.is_cancelled()));
    let mut failure = None;
    retain_connection_failure(&mut failure, completion);
    assert!(matches!(
        failure,
        Some(AgentdError::Protocol(message))
            if message.starts_with("agentd control connection task failed:")
    ));
    assert!(handlers.is_empty());
    Ok(())
}

#[tokio::test(flavor = "current_thread")]
async fn control_health_reconciliation_keeps_a_lost_ack_as_owner_failure() -> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let registry = codex_hepta_fleet::FleetRegistry::open_existing(
        codex_hepta_paths::HeptaFleetRoot::parse(state.identity().fleet_root.clone())?,
    )?;
    registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 1,
        codex_hepta_fleet::AgentLifecycle::Running,
    )?;
    registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 2,
        codex_hepta_fleet::AgentLifecycle::Draining,
    )?;
    let mut server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        CancellationToken::new(),
    )
    .await?;
    queue_closed_request(
        &state.identity().control_socket,
        AgentdRequest {
            schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
            request_id: 96,
            spawn_generation: 1,
            method: crate::AgentdMethod::Health,
        },
    )?;
    let stream = server.listener.accept().await?;
    server.ensure_control_peer(&stream)?;
    let observation = Arc::new(diagnostics::ConnectionObservation::default());
    // Run the actual accepted handler before any other State observation can
    // consume the generation change. The closed peer makes its real ACK fail.
    let result = timeout(
        IO_TIMEOUT,
        diagnostics::observe(
            Arc::clone(&observation),
            serve_connection(stream, Arc::clone(&state)),
        ),
    )
    .await?;
    assert!(matches!(
        &result,
        Err(AgentdError::Io(error))
            if matches!(error.kind(), ErrorKind::BrokenPipe | ErrorKind::ConnectionReset)
    ));
    assert!(observation.retain_join_failure());
    let mut failure = None;
    retain_connection_failure(&mut failure, Ok(result));
    assert!(matches!(failure, Some(AgentdError::Io(_))));
    let response = state
        .response(
            /*request_id*/ 97,
            /*spawn_generation*/ 1,
            crate::AgentdMethod::Health,
        )
        .await?;
    assert_eq!(response.current_generation, 3);
    assert!(matches!(
        response.payload,
        AgentdPayload::Health(health)
            if health.lifecycle == codex_hepta_fleet::AgentLifecycle::Draining && !health.ready
    ));
    Ok(())
}

#[tokio::test]
async fn control_join_retains_internal_generation_failure_after_its_error_reply()
-> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let registry = codex_hepta_fleet::FleetRegistry::open_existing(
        codex_hepta_paths::HeptaFleetRoot::parse(state.identity().fleet_root.clone())?,
    )?;
    let lifecycle = state
        .identity()
        .run_root
        .join("lifecycle-00000000000000000001.json");
    let permissions = std::fs::metadata(&lifecycle)?.permissions();
    std::fs::remove_file(&lifecycle)?;
    std::fs::write(&lifecycle, b"invalid original lifecycle\n")?;
    std::fs::set_permissions(&lifecycle, permissions)?;
    assert!(registry.load_agent(&state.identity().agent_id).is_err());
    assert!(!state.is_fenced()?);
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let running = tokio::spawn(server.run());
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    let mut request = serde_json::to_vec(&AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 98,
        spawn_generation: 1,
        method: crate::AgentdMethod::Health,
    })?;
    request.push(b'\n');
    stream.write_all(&request).await?;
    let mut bytes = Vec::new();
    timeout(
        IO_TIMEOUT + Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut bytes),
    )
    .await??;
    let response: AgentdResponse = serde_json::from_slice(&bytes)?;
    assert!(matches!(
        response.payload,
        AgentdPayload::Error { code, message }
            if code == "request_rejected" && message.contains("control record is unavailable or invalid")
    ));
    assert!(state.is_fenced()?);
    cancellation.cancel();
    assert!(matches!(
        running.await?,
        Err(AgentdError::GenerationFenced(message))
            if message.contains("control record is unavailable or invalid")
    ));
    Ok(())
}

#[tokio::test]
async fn control_join_retains_a_real_durable_generation_regression_after_reply()
-> anyhow::Result<()> {
    let temp = tempfile::tempdir()?;
    let root = temp.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let registry = codex_hepta_fleet::FleetRegistry::open_existing(
        codex_hepta_paths::HeptaFleetRoot::parse(state.identity().fleet_root.clone())?,
    )?;
    registry.compare_and_transition(
        &state.identity().agent_id,
        /*expected_generation*/ 1,
        codex_hepta_fleet::AgentLifecycle::Running,
    )?;
    state.refresh_generation()?;
    std::fs::remove_file(
        state
            .identity()
            .run_root
            .join("lifecycle-00000000000000000002.json"),
    )?;
    let regressed = registry.load_agent(&state.identity().agent_id)?;
    assert_eq!(
        (
            regressed.lifecycle.generation,
            regressed.lifecycle.lifecycle
        ),
        (1, codex_hepta_fleet::AgentLifecycle::Starting)
    );
    let cancellation = CancellationToken::new();
    let server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let running = tokio::spawn(server.run());
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    let mut request = serde_json::to_vec(&AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 99,
        spawn_generation: 1,
        method: crate::AgentdMethod::Health,
    })?;
    request.push(b'\n');
    stream.write_all(&request).await?;
    let mut bytes = Vec::new();
    timeout(
        IO_TIMEOUT + Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut bytes),
    )
    .await??;
    let response: AgentdResponse = serde_json::from_slice(&bytes)?;
    let expected_message = AgentdError::GenerationFenced(
        "agent lifecycle observation predates the applied generation".to_string(),
    )
    .to_string();
    assert!(matches!(
        response.payload,
        AgentdPayload::Error { code, message }
            if code == "request_rejected" && message == expected_message
    ));
    // Classification does not alter the original State error or add a new
    // mark_fenced transition to this durable-regression path.
    assert!(!state.is_fenced()?);
    cancellation.cancel();
    assert!(matches!(
        running.await?,
        Err(AgentdError::GenerationFenced(message))
            if message == "agent lifecycle observation predates the applied generation"
    ));
    Ok(())
}
