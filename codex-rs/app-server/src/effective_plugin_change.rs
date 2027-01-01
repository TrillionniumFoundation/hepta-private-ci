use std::collections::BTreeSet;
use std::sync::Arc;
use std::sync::Mutex;
use std::sync::Weak;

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
use tokio::sync::oneshot;
use tokio::task::JoinSet;
use tracing::warn;

use crate::config_manager::ConfigManager;
use crate::request_processors::ConfigRequestProcessor;
use crate::request_serialization::RequestSerializationAccess;
use crate::request_serialization::RequestSerializationQueueKey;
use crate::request_serialization::RequestSerializationQueues;

type EffectivePluginsChangedCallback = Arc<dyn Fn(EffectivePluginsChange) + Send + Sync>;

struct EffectivePluginChangeContext {
    auth_manager: Arc<AuthManager>,
    thread_manager: Arc<ThreadManager>,
    config_manager: ConfigManager,
    config_processor: ConfigRequestProcessor,
    request_serialization_queues: RequestSerializationQueues,
}

struct EffectivePluginChangeState {
    context: Option<EffectivePluginChangeContext>,
    tasks: JoinSet<()>,
    abort_handles: Vec<tokio::task::AbortHandle>,
}

impl EffectivePluginChangeState {
    fn spawn(
        &mut self,
        future: impl std::future::Future<Output = ()> + Send + 'static,
    ) -> oneshot::Receiver<()> {
        self.abort_handles.retain(|task| !task.is_finished());
        let task = tokio::spawn(future);
        self.abort_handles.push(task.abort_handle());
        let (completed, completion) = oneshot::channel();
        // This reaper owns no runtime resource. Signal completion only after
        // Tokio has joined and dropped the actual task, including cancellation.
        self.tasks.spawn(async move {
            if let Err(err) = task.await
                && !err.is_cancelled()
            {
                warn!(error = %err, "plugin change task failed");
            }
            let _ = completed.send(());
        });
        completion
    }

    fn stop(&mut self) {
        self.context = None;
        for task in &self.abort_handles {
            task.abort();
        }
    }
}

/// Own the app-server work without lending its owners to plugin I/O threads.
pub(crate) struct EffectivePluginChangeWorker {
    state: Arc<Mutex<EffectivePluginChangeState>>,
}

impl EffectivePluginChangeWorker {
    pub(crate) fn stop(&self) {
        let mut state = match self.state.lock() {
            Ok(state) => state,
            Err(err) => err.into_inner(),
        };
        state.stop();
    }

    pub(crate) async fn shutdown(&self) {
        let mut tasks = {
            let mut state = match self.state.lock() {
                Ok(state) => state,
                Err(err) => err.into_inner(),
            };
            // Disarm every retained callback before moving tasks out to join.
            state.stop();
            std::mem::take(&mut state.tasks)
        };
        while let Some(result) = tasks.join_next().await {
            if let Err(err) = result
                && !err.is_cancelled()
            {
                warn!(error = %err, "plugin change task failed during shutdown");
            }
        }
    }
}

impl Drop for EffectivePluginChangeWorker {
    fn drop(&mut self) {
        self.stop();
    }
}

async fn trust_plugin_change_in_scope(
    state: Weak<Mutex<EffectivePluginChangeState>>,
    materializations: Vec<RemotePluginMaterialization>,
) {
    let completion = {
        let Some(state) = state.upgrade() else {
            return;
        };
        let mut state = match state.lock() {
            Ok(state) => state,
            Err(err) => err.into_inner(),
        };
        let Some(context) = state.context.as_ref() else {
            return;
        };
        let auth_manager = Arc::clone(&context.auth_manager);
        let thread_manager = Arc::clone(&context.thread_manager);
        let config_manager = context.config_manager.clone();
        let config_processor = context.config_processor.clone();
        state.spawn(async move {
            if let Err(err) = trust_materialized_plugin_hooks(
                materializations,
                &auth_manager,
                &thread_manager,
                &config_manager,
                &config_processor,
            )
            .await
            {
                warn!(error = %err, "failed to trust materialized plugin hooks");
            }
        })
    };
    // Retain the original exclusive queue slot until the actual task has
    // been joined; a cancellation request alone is not completion.
    let _ = completion.await;
}

/// Refresh plugin consumers and trust hooks from newly materialized Workspace + Listed bundles.
pub(crate) fn effective_plugins_changed_callback(
    auth_manager: Arc<AuthManager>,
    thread_manager: Arc<ThreadManager>,
    config_manager: ConfigManager,
    config_processor: ConfigRequestProcessor,
    request_serialization_queues: RequestSerializationQueues,
) -> (EffectivePluginChangeWorker, EffectivePluginsChangedCallback) {
    let worker = EffectivePluginChangeWorker {
        state: Arc::new(Mutex::new(EffectivePluginChangeState {
            context: Some(EffectivePluginChangeContext {
                auth_manager,
                thread_manager,
                config_manager,
                config_processor,
                request_serialization_queues,
            }),
            tasks: JoinSet::new(),
            abort_handles: Vec::new(),
        })),
    };
    let state = Arc::downgrade(&worker.state);
    let callback = Arc::new(move |change: EffectivePluginsChange| {
        // Plugin sync can outlive the app-server. It must not extend the
        // lifetime of ThreadManager or the prompt runtime's writer lock.
        let Some(state_arc) = state.upgrade() else {
            return;
        };
        let mut state = match state_arc.lock() {
            Ok(state) => state,
            Err(err) => err.into_inner(),
        };
        while let Some(result) = state.tasks.try_join_next() {
            if let Err(err) = result
                && !err.is_cancelled()
            {
                warn!(error = %err, "plugin change reaper failed");
            }
        }
        let Some(context) = state.context.as_ref() else {
            return;
        };
        context.thread_manager.plugins_manager().clear_cache();
        context.thread_manager.skills_service().clear_cache();

        let refresh_thread_manager = Arc::clone(&context.thread_manager);
        let trust_request_serialization_queues = context.request_serialization_queues.clone();
        drop(state.spawn(async move {
            refresh_thread_manager.invalidate_mcp_runtimes().await;
            refresh_thread_manager.refresh_hook_runtimes().await;
        }));

        if change.materialized_remote_plugins.is_empty() {
            return;
        }

        // The serialization queue outlives an individual enqueue call. Keep
        // only a weak scope while queued; the actual work joins our task set.
        let trust_state = Arc::downgrade(&state_arc);
        drop(state.spawn(async move {
            trust_request_serialization_queues
                .enqueue_background(
                    RequestSerializationQueueKey::Global("config"),
                    RequestSerializationAccess::Exclusive,
                    trust_plugin_change_in_scope(trust_state, change.materialized_remote_plugins),
                )
                .await;
        }));
    });
    (worker, callback)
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
