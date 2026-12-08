use super::*;
use codex_exec_server::EnvironmentObservedStatus;
use codex_exec_server_protocol::INITIALIZE_METHOD;
use codex_exec_server_protocol::InitializeParams;
use codex_exec_server_protocol::InitializeResponse;
use codex_exec_server_protocol::JSONRPCMessage;
use pretty_assertions::assert_eq;
use std::sync::Mutex;

#[derive(Default)]
struct RestartObservations {
    first_session_id: Option<String>,
    initializations: Vec<Option<String>>,
    discovery_attempts: usize,
    rejected_resume: bool,
}

async fn run_restart_discovery_proxy(
    listener: TcpListener,
    upstream_urls: [String; 2],
    observations: Arc<Mutex<RestartObservations>>,
    rejected_tx: oneshot::Sender<()>,
) -> anyhow::Result<()> {
    let mut rejected_tx = Some(rejected_tx);
    for connection_index in 0..3 {
        let (downstream, _) = listener.accept().await?;
        let mut downstream = accept_async(downstream).await?;
        let (mut upstream, _) =
            connect_async(&upstream_urls[usize::from(connection_index != 0)]).await?;
        let mut initialize_id = None;
        let result: anyhow::Result<()> = async {
            loop {
                tokio::select! {
                    message = downstream.next() => {
                        let Some(message) = message.transpose()? else { break };
                        if let Message::Text(text) = &message
                            && let JSONRPCMessage::Request(request) = serde_json::from_str(text)?
                        {
                            if request.method == INITIALIZE_METHOD {
                                let params: InitializeParams = serde_json::from_value(
                                    request.params.context("initialize params")?,
                                )?;
                                let mut seen = observations.lock().map_err(|_| anyhow::anyhow!("restart observations lock poisoned"))?;
                                let expected = if connection_index == 1 {
                                    Some(seen.first_session_id.clone().context("first session id")?)
                                } else {
                                    None
                                };
                                assert_eq!(params.resume_session_id, expected);
                                seen.initializations.push(params.resume_session_id);
                                initialize_id = Some(request.id);
                            } else if request.method == CAPABILITY_ROOTS_DISCOVER_METHOD {
                                observations.lock().map_err(|_| anyhow::anyhow!("restart observations lock poisoned"))?.discovery_attempts += 1;
                                if connection_index == 0 {
                                    // The request, rather than a timer, causes the restart boundary.
                                    break;
                                }
                                assert_eq!(connection_index, 2);
                            }
                        }
                        upstream.send(message).await?;
                    }
                    message = upstream.next() => {
                        let Some(message) = message.transpose()? else { break };
                        let mut rejected = false;
                        if let Message::Text(text) = &message {
                            match serde_json::from_str::<JSONRPCMessage>(text)? {
                                JSONRPCMessage::Response(response)
                                    if Some(&response.id) == initialize_id.as_ref()
                                        && connection_index == 0 =>
                                {
                                    let initialized: InitializeResponse =
                                        serde_json::from_value(response.result)?;
                                    observations.lock().map_err(|_| anyhow::anyhow!("restart observations lock poisoned"))?.first_session_id =
                                        Some(initialized.session_id);
                                }
                                JSONRPCMessage::Error(response)
                                    if Some(&response.id) == initialize_id.as_ref() =>
                                {
                                    assert_eq!(connection_index, 1);
                                    assert_eq!(response.error.code, -32600);
                                    assert!(response.error.message.contains("unknown session id"));
                                    observations.lock().map_err(|_| anyhow::anyhow!("restart observations lock poisoned"))?.rejected_resume = true;
                                    rejected = true;
                                }
                                _ => {}
                            }
                        }
                        downstream.send(message).await?;
                        if rejected {
                            rejected_tx.take().context("one resume rejection")?
                                .send(()).map_err(|_| anyhow::anyhow!("rejection observer dropped"))?;
                        }
                    }
                }
            }
            Ok(())
        }.await;
        if let Err(error) = result
            && !error
                .downcast_ref::<WebSocketError>()
                .is_some_and(is_proxy_connection_termination)
        {
            return Err(error);
        }
        // Dropping both sockets lets the next connection reach the replacement server.
    }
    anyhow::bail!("replacement discovery connection closed before the test finished")
}

#[tokio::test]
#[serial_test::serial(remote_exec_server)]
async fn capability_discovery_replays_after_lazy_client_replacement() -> anyhow::Result<()> {
    let first_server = exec_server().await?;
    let replacement_server = exec_server().await?;
    let listener = TcpListener::bind("127.0.0.1:0").await?;
    let websocket_url = format!("ws://{}", listener.local_addr()?);
    let observations = Arc::new(Mutex::new(RestartObservations::default()));
    let (rejected_tx, rejected_rx) = oneshot::channel();
    let mut proxy = AbortOnDropHandle::new(tokio::spawn(run_restart_discovery_proxy(
        listener,
        [
            first_server.websocket_url().to_owned(),
            replacement_server.websocket_url().to_owned(),
        ],
        Arc::clone(&observations),
        rejected_tx,
    )));
    let manager = Arc::new(
        EnvironmentManager::create_for_tests(
            Some(websocket_url),
            /*local_runtime_paths*/ None,
        )
        .await,
    );
    let environment = manager
        .default_environment()
        .context("remote environment")?;
    environment.info().await?;
    let cache = ExecutorCapabilityDiscoveryCache::new(Arc::clone(&manager));
    let skill_root = tempfile::tempdir()?;
    let selected_roots = vec![SelectedCapabilityRoot {
        id: "restarted-skill".to_string(),
        location: CapabilityRootLocation::Environment {
            environment_id: REMOTE_ENVIRONMENT_ID.to_string(),
            path: PathUri::from_host_native_path(skill_root.path())?,
        },
    }];
    let sandbox_contexts = HashMap::new();
    let reconnect = async {
        rejected_rx
            .await
            .context("real server rejected the old session")?;
        // Recovering and Failed share the watch value Disconnected. Observe the
        // terminal error before using a normal operation to create a new client.
        loop {
            if let EnvironmentObservedStatus::Disconnected { error } = environment.status().await
                && error.contains("failed to resume exec-server session")
                && error.contains("unknown session id")
            {
                break;
            }
            sleep(Duration::from_millis(10)).await;
        }
        environment.force_info().await?;
        Ok::<(), anyhow::Error>(())
    };
    let exercise = async {
        let (snapshot, reconnected) = tokio::join!(
            cache.snapshot(&selected_roots, &sandbox_contexts),
            reconnect,
        );
        reconnected?;
        Ok::<_, anyhow::Error>(snapshot)
    };
    // Same outer bound as the existing disconnect regression. Production keeps
    // its original eight-second recovery window, with no deadline override.
    let snapshot = timeout(Duration::from_secs(12), async {
        tokio::select! {
            result = exercise => result,
            result = &mut proxy => {
                result.context("restart proxy task failed")??;
                anyhow::bail!("restart proxy stopped before discovery completed")
            }
        }
    })
    .await
    .context("discovery did not replay after client replacement")??;
    assert_eq!(snapshot.roots().len(), 1);
    let discovered = snapshot.roots()[0]
        .result
        .as_ref()
        .map_err(|error| anyhow::anyhow!("{error}"))?;
    assert_eq!(discovered.id, "restarted-skill");
    let seen = observations
        .lock()
        .map_err(|_| anyhow::anyhow!("restart observations lock poisoned"))?;
    assert!(seen.rejected_resume);
    assert_eq!(seen.discovery_attempts, 2);
    assert_eq!(
        seen.initializations,
        vec![None, seen.first_session_id.clone(), None]
    );
    Ok(())
}
