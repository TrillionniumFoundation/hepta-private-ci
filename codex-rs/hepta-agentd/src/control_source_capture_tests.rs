//! The receipt is emitted by the actual accepted-handler supervisor.

use super::tests::control_owner_test_state;
use super::*;

async fn await_handler(connections: &Arc<Semaphore>) -> anyhow::Result<()> {
    timeout(Duration::from_secs(/*secs*/ 1), async {
        while connections.available_permits() == CONNECTION_CAPACITY {
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY - 1);
    Ok(())
}

#[tokio::test]
async fn original_source_join_follows_the_actual_accepted_handler() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let cancellation = CancellationToken::new();
    let mut server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let joined = server.original_source_capture_join()?;
    assert!(server.original_source_capture_join().is_err());
    let connections = Arc::clone(&server.connections);
    let mut running = tokio::spawn(server.run());
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    await_handler(&connections).await?;
    cancellation.cancel();
    let still_waiting = timeout(Duration::from_millis(/*millis*/ 20), &mut running)
        .await
        .is_err();
    let request = AgentdRequest {
        schema_version: AGENTD_CONTROL_SCHEMA_VERSION,
        request_id: 101,
        spawn_generation: 1,
        method: crate::AgentdMethod::Health,
    };
    let mut bytes = serde_json::to_vec(&request)?;
    bytes.push(b'\n');
    stream.write_all(&bytes).await?;
    let mut response = Vec::new();
    timeout(
        Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut response),
    )
    .await??;
    let response: AgentdResponse = serde_json::from_slice(&response)?;
    running.await??;
    let original_join = joined.require_original_control_join();
    assert!(still_waiting);
    assert_eq!(response.request_id, request.request_id);
    assert!(matches!(response.payload, AgentdPayload::Health(_)));
    assert!(original_join.is_ok());
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}

#[tokio::test]
async fn original_source_join_rejects_an_aborted_real_supervisor() -> anyhow::Result<()> {
    let directory = tempfile::tempdir()?;
    let root = directory.path().canonicalize()?;
    let state = control_owner_test_state(&root)?;
    let cancellation = CancellationToken::new();
    let mut server = AgentdControlServer::bind(
        state.identity().control_socket.clone(),
        Arc::clone(&state),
        cancellation.clone(),
    )
    .await?;
    let joined = server.original_source_capture_join()?;
    let connections = Arc::clone(&server.connections);
    let mut tasks = crate::RuntimeTasks::new(cancellation, Duration::from_millis(/*millis*/ 20))?;
    tasks.spawn_required("control-server", server.run())?;
    let mut stream = UnixStream::connect(&state.identity().control_socket).await?;
    await_handler(&connections).await?;
    tasks.run_until(async { Ok(()) }).await?;
    let mut bytes = Vec::new();
    timeout(
        Duration::from_secs(/*secs*/ 1),
        stream.read_to_end(&mut bytes),
    )
    .await??;
    assert!(bytes.is_empty());
    assert!(joined.require_original_control_join().is_err());
    assert_eq!(connections.available_permits(), CONNECTION_CAPACITY);
    assert_eq!(Arc::strong_count(&state), 1);
    Ok(())
}
