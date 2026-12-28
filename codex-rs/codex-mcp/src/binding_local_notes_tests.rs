use std::collections::HashMap;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use anyhow::Context;
use codex_exec_server::LOCAL_ENVIRONMENT_ID;
use codex_protocol::mcp::McpServerInfo;
use codex_rmcp_client::RmcpClient;
use pretty_assertions::assert_eq;
use serde_json::json;
use tokio::sync::RwLock;

use super::TestInProcessTransportFactory;
use super::TestStep;
use crate::McpBinding;
use crate::PreparedMcpCall;
use crate::SelectedPluginSnapshot;
use crate::binding_clients::McpBindingClients;
use crate::connection_manager::McpConnectionSet;
use crate::rmcp_client::ManagedClient;
use crate::server::McpServerMetadata;
use crate::server::McpServerOrigin;
use crate::tools::ToolInfo;

const NOTES_SERVER: &str = "notes";
const HINT_TOOL: &str = "thread_hint";

async fn local_notes_step() -> anyhow::Result<TestStep> {
    let tool = ToolInfo {
        server_name: NOTES_SERVER.to_string(),
        supports_parallel_tool_calls: false,
        server_origin: None,
        callable_name: HINT_TOOL.to_string(),
        callable_namespace: NOTES_SERVER.to_string(),
        namespace_description: None,
        tool: serde_json::from_value(json!({
            "name": HINT_TOOL,
            "description": "local thread hint",
            "inputSchema": {"type": "object"},
            "annotations": {"readOnlyHint": true},
            "_meta": {"ui": {"visibility": ["app"]}},
        }))?,
        openai_file_input_optional_fields: Default::default(),
        connector_id: None,
        connector_name: None,
        plugin_display_names: Vec::new(),
    };
    let client =
        Arc::new(RmcpClient::new_in_process_client(Arc::new(TestInProcessTransportFactory)).await?);
    let managed = Arc::new(ManagedClient {
        client: Arc::clone(&client),
        server_info: McpServerInfo {
            name: NOTES_SERVER.to_string(),
            title: None,
            version: "1.0.0".to_string(),
            description: None,
            icons: None,
            website_url: None,
        },
        tools: vec![tool.clone()],
        tool_timeout: None,
        server_instructions: None,
        server_supports_sandbox_state_meta_capability: false,
        codex_apps_tools_cache_context: None,
    });
    let connections = Arc::new(McpConnectionSet::empty(/*prefix_mcp_tool_names*/ true));
    let clients = Arc::new(McpBindingClients::new(HashMap::from([(
        NOTES_SERVER.to_string(),
        Arc::clone(&managed),
    )])));
    let config = Arc::new(crate::mcp::tests::test_mcp_config(std::env::temp_dir()));
    let revision = Arc::new(RwLock::new(/*value*/ 0));
    let call = PreparedMcpCall::new(
        Arc::clone(&connections),
        managed,
        Arc::clone(&config),
        /*catalog_revision*/ 0,
        Arc::clone(&revision),
        tool,
        McpServerMetadata {
            environment_id: LOCAL_ENVIRONMENT_ID.to_string(),
            pollutes_memory: false,
            origin: Some(McpServerOrigin::Stdio),
            supports_parallel_tool_calls: false,
            default_tools_approval_mode: None,
            tool_approval_modes: HashMap::new(),
        },
        /*plugin_id*/ None,
        /*selected_plugin_server*/ false,
    );
    Ok(TestStep {
        step: Arc::new(McpBinding::new(
            connections,
            clients,
            config,
            /*plugins_available*/ false,
            Arc::new(SelectedPluginSnapshot::default()),
            Vec::new(),
            HashMap::from([((NOTES_SERVER.to_string(), HINT_TOOL.to_string()), call)]),
        )),
        client,
        tool_catalog_revision: revision,
    })
}

#[derive(Clone, Copy, Debug)]
enum RejectedNotesAuthority {
    RemoteEnvironment,
    MissingOrigin,
    HttpOrigin,
    PluginIdentity,
    SelectedPluginServer,
    MissingAnnotations,
    MissingReadOnlyHint,
    WritableTool,
}

#[tokio::test]
async fn local_notes_hint_requires_local_read_only_non_plugin_authority() -> anyhow::Result<()> {
    let mut fixture = local_notes_step().await?;
    assert!(fixture.step.tools().is_empty());
    assert!(fixture.step.prepare_call(NOTES_SERVER, HINT_TOOL).is_none());
    let accepted = fixture
        .step
        .prepare_local_notes_thread_hint()
        .context("the exact local read-only notes hint should be available")?;
    assert_eq!(accepted.server_name(), NOTES_SERVER);
    assert_eq!(accepted.tool_info().tool.name.as_ref(), HINT_TOOL);
    assert_eq!(accepted.server_environment_id(), LOCAL_ENVIRONMENT_ID);
    assert_eq!(accepted.server_origin(), Some("stdio"));
    assert!(accepted.plugin_id().is_none());
    assert!(!accepted.is_selected_plugin_server());
    assert!(Arc::ptr_eq(&accepted.client.client, &fixture.client));

    let binding =
        Arc::get_mut(&mut fixture.step).context("fixture binding must be uniquely owned")?;
    let key = (NOTES_SERVER.to_string(), HINT_TOOL.to_string());
    let valid = binding
        .calls
        .get(&key)
        .context("local notes call must be captured")?
        .clone();
    for rejected in [
        RejectedNotesAuthority::RemoteEnvironment,
        RejectedNotesAuthority::MissingOrigin,
        RejectedNotesAuthority::HttpOrigin,
        RejectedNotesAuthority::PluginIdentity,
        RejectedNotesAuthority::SelectedPluginServer,
        RejectedNotesAuthority::MissingAnnotations,
        RejectedNotesAuthority::MissingReadOnlyHint,
        RejectedNotesAuthority::WritableTool,
    ] {
        let mut call = valid.clone();
        match rejected {
            RejectedNotesAuthority::RemoteEnvironment => {
                call.server_metadata.environment_id = "remote-executor".to_string();
            }
            RejectedNotesAuthority::MissingOrigin => {
                call.server_metadata.origin = None;
            }
            RejectedNotesAuthority::HttpOrigin => {
                call.server_metadata.origin = Some(McpServerOrigin::StreamableHttp(
                    "https://notes.invalid/mcp".to_string(),
                ));
            }
            RejectedNotesAuthority::PluginIdentity => {
                call.plugin_id = Some("plugin/notes".to_string());
            }
            RejectedNotesAuthority::SelectedPluginServer => {
                call.selected_plugin_server = true;
            }
            RejectedNotesAuthority::MissingAnnotations => {
                call.tool_info.tool.annotations = None;
            }
            RejectedNotesAuthority::MissingReadOnlyHint => {
                call.tool_info
                    .tool
                    .annotations
                    .as_mut()
                    .context("valid fixture annotations")?
                    .read_only_hint = None;
            }
            RejectedNotesAuthority::WritableTool => {
                call.tool_info
                    .tool
                    .annotations
                    .as_mut()
                    .context("valid fixture annotations")?
                    .read_only_hint = Some(false);
            }
        }
        binding.calls.insert(key.clone(), call);
        assert!(
            binding.prepare_local_notes_thread_hint().is_none(),
            "the hidden local-notes exception must reject {rejected:?}"
        );
        assert!(
            binding.prepare_call(NOTES_SERVER, HINT_TOOL).is_none(),
            "rejecting {rejected:?} must not expose the hidden tool to the model"
        );
    }
    binding.calls.insert(key, valid);
    assert!(binding.prepare_local_notes_thread_hint().is_some());
    Ok(())
}

#[tokio::test]
async fn local_notes_hint_rejects_stale_catalog_before_preparation() -> anyhow::Result<()> {
    let fixture = local_notes_step().await?;
    let call = fixture
        .step
        .prepare_local_notes_thread_hint()
        .context("prepare the valid local notes hint")?;
    *fixture.tool_catalog_revision.write().await += 1;
    let preparation_ran = Arc::new(AtomicBool::new(/*v*/ false));
    let marker = Arc::clone(&preparation_ran);

    let error = call
        .call_with_preparation(/*requested_timeout*/ None, || async move {
            marker.store(/*val*/ true, Ordering::SeqCst);
            Err(anyhow::anyhow!("stale preparation must not run"))
        })
        .await
        .err()
        .context("a stale hidden notes call must be rejected")?;
    assert!(
        format!("{error:#}").contains("catalog changed"),
        "expected catalog rejection before preparation: {error:#}"
    );
    assert!(!preparation_ran.load(Ordering::SeqCst));
    Ok(())
}
