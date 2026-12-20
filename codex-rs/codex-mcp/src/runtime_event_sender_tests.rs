use super::*;
use codex_exec_server_test_support::environment_manager_without_environments;
use pretty_assertions::assert_eq;

fn input(
    codex_home: &std::path::Path,
    submit_id: &str,
    tx_event: Sender<Event>,
) -> McpRuntimeInput {
    McpRuntimeInput {
        startup_policy: McpStartupPolicy::Eager,
        config: Arc::new(crate::mcp::tests::test_mcp_config(codex_home.to_path_buf())),
        plugins_available: false,
        selected_plugins: Arc::new(crate::SelectedPluginSnapshot::default()),
        ready_selected_capability_roots: Vec::new(),
        mcp_servers: HashMap::new(),
        submit_id: submit_id.to_owned(),
        tx_event: Some(tx_event),
        startup_cancellation_token: CancellationToken::new(),
        runtime_context: McpRuntimeContext::new(
            Arc::new(environment_manager_without_environments()),
            codex_home.to_path_buf(),
        ),
        codex_apps_tools_cache: ConnectorRuntimeManager::default(),
        tool_catalog_cache: McpToolCatalogCache::default(),
        codex_apps_tools_cache_key: ConnectorRuntimeContextKey::personal(
            /*account_id*/ None, /*chatgpt_user_id*/ None,
        ),
        client_mcp_extensions: ClientMcpExtensions::default(),
        auth: None,
        codex_apps_auth_manager: None,
        elicitation_reviewer: None,
        elicitation_lifecycle: None,
    }
}

async fn receive_summary(
    receiver: &async_channel::Receiver<Event>,
    submit_id: &str,
) -> anyhow::Result<()> {
    let event = tokio::time::timeout(Duration::from_secs(/*secs*/ 2), receiver.recv()).await??;
    assert_eq!(event.id, submit_id);
    assert!(matches!(event.msg, EventMsg::McpStartupComplete(_)));
    Ok(())
}

#[tokio::test]
async fn host_callback_routes_all_publication_modes_and_raw_input_stays_compatible() -> anyhow::Result<()> {
    let codex_home = tempfile::tempdir()?;
    let (raw_sender, raw_events) = async_channel::bounded(/*cap*/ 1);
    let (host_sender, host_events) = async_channel::bounded(/*cap*/ 1);
    let event_sender = crate::McpEventSender::new(move |event| {
        let sender = host_sender.clone();
        async move { sender.send(event).await }
    });

    let runtime = McpRuntime::new_with_event_sender(
        input(codex_home.path(), "new", raw_sender.clone()),
        event_sender.clone(),
    )
    .await;
    receive_summary(&host_events, "new").await?;
    assert!(raw_events.is_empty());

    runtime
        .replace_with_event_sender(
            input(codex_home.path(), "replace", raw_sender.clone()),
            event_sender.clone(),
        )
        .await;
    receive_summary(&host_events, "replace").await?;
    assert!(raw_events.is_empty());

    let error = runtime
        .replace_fresh_with_event_sender(
            input(codex_home.path(), "fresh", raw_sender.clone()),
            event_sender,
        )
        .await
        .expect_err("an empty configuration must retain the missing-Apps error");
    assert_eq!(
        error.to_string(),
        format!("unknown MCP server '{}'", crate::CODEX_APPS_MCP_SERVER_NAME)
    );
    receive_summary(&host_events, "fresh").await?;
    assert!(raw_events.is_empty());

    let _legacy = McpRuntime::new(input(codex_home.path(), "raw", raw_sender)).await;
    receive_summary(&raw_events, "raw").await?;
    assert!(host_events.is_empty());
    Ok(())
}
