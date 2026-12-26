use std::collections::BTreeSet;
use std::sync::Arc;

use codex_app_server_protocol::ConfigBatchWriteParams;
use codex_app_server_protocol::ConfigEdit;
use codex_app_server_protocol::MergeStrategy;
use codex_core::ThreadManager;
use codex_core_plugins::EffectivePluginsChange;
use codex_core_plugins::remote::RemotePluginMaterialization;
use codex_core_plugins::remote::RemotePluginScope;
use codex_core_plugins::remote::RemotePluginShareDiscoverability;
use codex_login::AuthManager;
use serde_json::json;
use tracing::warn;

use crate::config_manager::ConfigManager;
use crate::request_processors::ConfigRequestProcessor;
use crate::request_serialization::RequestSerializationAccess;
use crate::request_serialization::RequestSerializationQueueKey;
use crate::request_serialization::RequestSerializationQueues;

struct EffectivePluginsChangedContext {
    auth_manager: Arc<AuthManager>,
    thread_manager: Arc<ThreadManager>,
    config_manager: ConfigManager,
    config_processor: ConfigRequestProcessor,
    request_serialization_queues: RequestSerializationQueues,
}

/// Owns app-server consumers separately from potentially longer-lived plugin sync callbacks.
pub(crate) struct EffectivePluginsChangedOwner {
    context: Arc<std::sync::Mutex<Option<Arc<EffectivePluginsChangedContext>>>>,
    gate: Arc<crate::connection_rpc_gate::ConnectionRpcGate>,
}

impl EffectivePluginsChangedOwner {
    pub(crate) async fn shutdown(&self) {
        let context = {
            let mut context = self
                .context
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            context.take()
        };
        drop(context);
        self.gate.shutdown().await;
    }
}

async fn run_with_plugin_context<F, Fut>(
    context: std::sync::Weak<EffectivePluginsChangedContext>,
    gate: Arc<crate::connection_rpc_gate::ConnectionRpcGate>,
    run: F,
) where
    F: FnOnce(Arc<EffectivePluginsChangedContext>) -> Fut,
    Fut: std::future::Future<Output = ()>,
{
    gate.run(async move {
        let Some(context) = context.upgrade() else {
            return;
        };
        run(context).await;
    })
    .await;
}

/// Refresh plugin consumers and trust hooks from newly materialized Workspace + Listed bundles.
pub(crate) fn effective_plugins_changed_callback(
    auth_manager: Arc<AuthManager>,
    thread_manager: Arc<ThreadManager>,
    config_manager: ConfigManager,
    config_processor: ConfigRequestProcessor,
    request_serialization_queues: RequestSerializationQueues,
) -> (
    EffectivePluginsChangedOwner,
    Arc<dyn Fn(EffectivePluginsChange) + Send + Sync>,
) {
    let context = Arc::new(std::sync::Mutex::new(Some(Arc::new(
        EffectivePluginsChangedContext {
            auth_manager,
            thread_manager,
            config_manager,
            config_processor,
            request_serialization_queues,
        },
    ))));
    let gate = Arc::new(crate::connection_rpc_gate::ConnectionRpcGate::new());
    let owner = EffectivePluginsChangedOwner {
        context: Arc::clone(&context),
        gate: Arc::clone(&gate),
    };
    let callback_context = Arc::downgrade(&context);
    let callback = Arc::new(move |change: EffectivePluginsChange| {
        let Some(context_slot) = callback_context.upgrade() else {
            return;
        };
        // This synchronous admission cut also preserves immediate cache invalidation.
        // Shutdown takes the same short lock before closing and draining async work.
        let context_slot = context_slot
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner);
        let Some(context) = context_slot.as_ref() else {
            return;
        };
        context.thread_manager.plugins_manager().clear_cache();
        context.thread_manager.skills_service().clear_cache();

        let refresh_context = Arc::downgrade(context);
        let refresh_gate = Arc::clone(&gate);
        tokio::spawn(run_with_plugin_context(
            refresh_context,
            refresh_gate,
            |context| async move {
                context.thread_manager.invalidate_mcp_runtimes().await;
                context.thread_manager.refresh_hook_runtimes().await;
            },
        ));

        if change.materialized_remote_plugins.is_empty() {
            return;
        }

        let trust_context = Arc::downgrade(context);
        let trust_gate = Arc::clone(&gate);
        let trust_request_serialization_queues = context.request_serialization_queues.clone();
        tokio::spawn(async move {
            trust_request_serialization_queues
                .enqueue_background(
                    RequestSerializationQueueKey::Global("config"),
                    RequestSerializationAccess::Exclusive,
                    run_with_plugin_context(trust_context, trust_gate, |context| async move {
                        if let Err(err) = trust_materialized_plugin_hooks(
                            change.materialized_remote_plugins,
                            &context.auth_manager,
                            &context.thread_manager,
                            &context.config_manager,
                            &context.config_processor,
                        )
                        .await
                        {
                            warn!(error = %err, "failed to trust materialized plugin hooks");
                        }
                    }),
                )
                .await;
        });
    });
    (owner, callback)
}
fn workspace_listed_plugin_ids(
    materializations: Vec<RemotePluginMaterialization>,
    current_account_id: &str,
) -> BTreeSet<String> {
    materializations
        .into_iter()
        .filter(|plugin| {
            plugin.scope == RemotePluginScope::Workspace
                && plugin.discoverability == Some(RemotePluginShareDiscoverability::Listed)
                && plugin.authenticated_account_id.as_deref() == Some(current_account_id)
        })
        .map(|plugin| plugin.plugin_id.as_key())
        .collect()
}

fn hook_trusted_hash_edit(hook_key: &str, current_hash: &str) -> ConfigEdit {
    let escaped_hook_key = hook_key.replace('\\', "\\\\").replace('"', "\\\"");
    ConfigEdit {
        key_path: format!(r#"hooks.state."{escaped_hook_key}".trusted_hash"#),
        value: json!(current_hash),
        merge_strategy: MergeStrategy::Replace,
    }
}

async fn trust_materialized_plugin_hooks(
    materializations: Vec<RemotePluginMaterialization>,
    auth_manager: &AuthManager,
    thread_manager: &ThreadManager,
    config_manager: &ConfigManager,
    config_processor: &ConfigRequestProcessor,
) -> Result<(), String> {
    let Some(current_account_id) = auth_manager
        .auth_cached()
        .and_then(|auth| auth.get_account_id())
    else {
        return Ok(());
    };
    let plugin_ids = workspace_listed_plugin_ids(materializations, &current_account_id);
    if plugin_ids.is_empty() {
        return Ok(());
    }
    let config = config_manager
        .load_latest_config(/*fallback_cwd*/ None)
        .await
        .map_err(|err| format!("failed to reload config: {err}"))?;
    let plugin_outcome = thread_manager
        .plugins_manager()
        .plugins_for_config(&config.plugins_config_input())
        .await;
    let hooks = codex_hooks::list_hooks(codex_hooks::HooksConfig {
        feature_enabled: true,
        bypass_hook_trust: config.bypass_hook_trust,
        config_layer_stack: Some(config.config_layer_stack),
        plugin_hook_sources: plugin_outcome.effective_plugin_hook_sources(),
        plugin_hook_load_warnings: plugin_outcome.effective_plugin_hook_warnings(),
        ..Default::default()
    });
    if !hooks.warnings.is_empty() {
        warn!(
            warnings = ?hooks.warnings,
            "hook discovery reported warnings while trusting materialized plugins"
        );
    }
    let edits = hooks
        .hooks
        .into_iter()
        .filter(|hook| {
            hook.plugin_id
                .as_ref()
                .is_some_and(|plugin_id| plugin_ids.contains(plugin_id))
        })
        .map(|hook| hook_trusted_hash_edit(&hook.key, &hook.current_hash))
        .collect::<Vec<_>>();
    if edits.is_empty() {
        return Ok(());
    }
    if auth_manager
        .auth_cached()
        .and_then(|auth| auth.get_account_id())
        .as_deref()
        != Some(current_account_id.as_str())
    {
        warn!("skipping materialized plugin hook trust after account changed");
        return Ok(());
    }

    let params = ConfigBatchWriteParams {
        edits,
        file_path: None,
        expected_version: None,
        reload_user_config: true,
    };
    config_processor
        .batch_write(params)
        .await
        .map_err(|err| format!("failed to write hook trust: {}", err.message))?;
    Ok(())
}

#[cfg(test)]
#[path = "effective_plugin_change_tests.rs"]
mod tests;
