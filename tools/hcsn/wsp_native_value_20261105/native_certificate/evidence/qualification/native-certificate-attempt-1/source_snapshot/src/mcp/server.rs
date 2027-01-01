// Copyright 2026 Muvon Un Limited
//
// Licensed under the Apache License, Version 2.0 (the "License");
// you may not use this file except in compliance with the License.
// You may obtain a copy of the License at
//
//     http://www.apache.org/licenses/LICENSE-2.0
//
// Unless required by applicable law or agreed to in writing, software
// distributed under the License is distributed on an "AS IS" BASIS,
// WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
// See the License for the specific language governing permissions and
// limitations under the License.

//! MCP server handlers, session state, and tool parameter schemas.

use std::sync::Arc;
use std::sync::RwLock;

use rmcp::handler::server::wrapper::Parameters;
use rmcp::handler::server::ServerHandler;
use rmcp::model::CacheScope;
use rmcp::model::CallToolRequestParams;
use rmcp::model::CallToolResponse;
use rmcp::model::CallToolResult;
use rmcp::model::ContentBlock;
use rmcp::model::CustomNotification;
use rmcp::model::ExperimentalCapabilities;
use rmcp::model::Implementation;
use rmcp::model::JsonObject;
use rmcp::model::ListResourcesResult;
use rmcp::model::ListToolsResult;
use rmcp::model::PaginatedRequestParams;
use rmcp::model::ProtocolVersion;
use rmcp::model::ReadResourceRequestParams;
use rmcp::model::ReadResourceResponse;
use rmcp::model::ReadResourceResult;
use rmcp::model::RequestId;
use rmcp::model::Resource;
use rmcp::model::ResourceContents;
use rmcp::model::ServerCapabilities;
use rmcp::model::ServerConfig;
use rmcp::model::ServerNotification;
use rmcp::model::SubscribeRequestParams;
use rmcp::model::SubscriptionFilter;
use rmcp::model::UnsubscribeRequestParams;
use rmcp::schemars;
use rmcp::service::Peer;
use rmcp::service::RequestContext;
use rmcp::service::SubscriptionContext;
use rmcp::service::SubscriptionSink;
use rmcp::tool;
use rmcp::tool_handler;
use rmcp::tool_router;
use rmcp::ErrorData;
use rmcp::RoleServer;
use serde::Deserialize;
use serde::Serialize;
use tracing::debug;
use tracing::warn;

use super::fs;
use super::rea;
use super::rea_artifact_zip;
use super::rea_evidence;
use super::rea_model;
use super::rea_provider;
use super::rea_store;
use super::request_ctx;
use super::runtime;
use super::weight;
use super::weight_artifact;
use super::weight_bellman;
use super::weight_certificate;
use super::weight_forward;
use super::weight_guard;
use super::weight_ridge;
use super::weight_tensor;
use super::McpToolCall;

/// Per-session working directory state.
/// Each server instance has its own workdir, isolated from other sessions.
#[derive(Debug)]
pub struct SessionWorkdir {
    /// The session root directory (set at session creation, never changes).
    pub root: PathBuf,
    /// The current working directory (can be changed via workdir tool).
    pub current: RwLock<Option<PathBuf>>,
}

impl SessionWorkdir {
    pub fn new(root: PathBuf) -> Self {
        Self {
            root,
            current: RwLock::new(None),
        }
    }

    /// Get the current working directory, or the root if not set.
    pub fn get_current(&self) -> PathBuf {
        self.current
            .read()
            .ok()
            .and_then(|guard| guard.clone())
            .unwrap_or_else(|| self.root.clone())
    }

    /// Set the current working directory.
    pub fn set_current(&self, path: PathBuf) {
        if let Ok(mut guard) = self.current.write() {
            *guard = Some(path);
        }
    }

    /// Reset to the session root.
    pub fn reset(&self) {
        if let Ok(mut guard) = self.current.write() {
            *guard = None;
        }
    }
}

/// Active `subscriptions/listen` streams opened by this session's client.
///
/// Sinks are registered when a client listens and removed when the stream
/// ends (client cancellation, transport close, or graceful teardown).
/// Background-job completion is delivered through matching sinks — the
/// 2026-07-28 contract path — and falls back to an unsolicited push for
/// clients that never opened a stream (see the `shell` tool's notifier).
#[derive(Debug, Default)]
struct SubscriptionRegistry {
    /// The guard is never held across an `.await`: sinks are cloned out first.
    sinks: std::sync::Mutex<Vec<SubscriptionSink>>,
}

impl SubscriptionRegistry {
    fn register(&self, sink: SubscriptionSink) {
        if let Ok(mut sinks) = self.sinks.lock() {
            sinks.push(sink);
        }
    }

    fn unregister(&self, id: &RequestId) {
        if let Ok(mut sinks) = self.sinks.lock() {
            sinks.retain(|sink| sink.id() != id);
        }
    }

    /// Sinks whose accepted filter covers `uri`, cloned out so no lock is held
    /// while sending.
    fn sinks_for(&self, uri: &str) -> Vec<SubscriptionSink> {
        self.sinks
            .lock()
            .map(|sinks| {
                sinks
                    .iter()
                    .filter(|sink| {
                        sink.accepted()
                            .resource_subscriptions
                            .as_ref()
                            .is_some_and(|uris| uris.iter().any(|u| u == uri))
                    })
                    .cloned()
                    .collect()
            })
            .unwrap_or_default()
    }
}

fn background_job_finished(uri: &str) -> bool {
    fs::background::job_id_from_uri(uri)
        .and_then(fs::background::status)
        .is_some_and(|status| matches!(status, fs::background::JobStatus::Exited(_)))
}

/// Deliver a completion to every matching live subscription. Failed sinks are
/// removed immediately so they cannot suppress the legacy peer fallback.
async fn notify_subscriptions(subscriptions: &SubscriptionRegistry, uri: &str) -> bool {
    let mut delivered = false;
    for sink in subscriptions.sinks_for(uri) {
        let id = sink.id().clone();
        match sink.notify_resource_updated(uri).await {
            Ok(()) => delivered = true,
            Err(error) => {
                debug!("subscription delivery for {uri} failed: {error}");
                subscriptions.unregister(&id);
            }
        }
    }
    delivered
}

async fn notify_peer_resource_updated(peer: &Peer<RoleServer>, uri: &str) {
    if let Err(error) = peer
        .notify_resource_updated(rmcp::model::ResourceUpdatedNotificationParam::new(uri))
        .await
    {
        warn!(
            "background job notification for {uri} could not be delivered: {error}; \
			 completion remains available through the job resource"
        );
    }
}

/// Claude Code ignores `resources/updated` for the model (it only evicts its read
/// cache), so a job's exit would never wake the session. Its one server-to-model
/// push is a channel: a server declaring the `claude/channel` experimental
/// capability sends `notifications/claude/channel`, and Claude Code injects the
/// content as `<channel source="octofs" job="…">` into the session, starting a turn.
/// It accepts channels only from servers the user enabled (`--channels`, or
/// `--dangerously-load-development-channels server:<name>` for a local server), in
/// interactive sessions, on pre-2026-07-28 connections; other clients ignore it.
const CLAUDE_CHANNEL_CAPABILITY: &str = "claude/channel";
const RUNTIME_TOOL_NAMES: &[&str] = &[
    "execution_shadow_admit",
    "effective_config",
    "usage_stats",
    "request_archive",
    "request_history",
    "request_status",
    "request_result",
    "request_start",
    "request_cancel",
    "operation_start",
    "operation_status",
    "operation_result",
    "operation_cancel",
    "host_health",
    "read_multiple_files",
    "search_start",
    "search_results",
    "search_list",
    "search_stop",
    "stream_handoff_prepare",
    "stream_handoff_status",
    "stream_handoff_read",
    "stream_handoff_write",
    "stream_handoff_close",
    "stream_handoff_list",
    "process_checkpoint",
    "pdf_security",
    "binary_patch_inode",
    "document_render",
    "worksheet_recalculate",
    "worksheet_edit",
    "pdf_edit",
    "file_info",
    "binary_read",
    "binary_write",
    "binary_upload",
    "document_read",
    "image_read",
    "document_write",
    "document_edit",
    "shell_start",
    "host_processes",
    "host_signal",
    "sudo_start",
    "host_list",
    "process_start",
    "process_status",
    "process_read",
    "process_wait",
    "process_cancel",
    "process_list",
    "process_list_page",
    "pty_start",
    "pty_read",
    "pty_write",
    "pty_close",
    "pty_list",
    "hardware_snapshot",
    "service_status",
    "network_inspect",
    "privileged_action",
    "rea_inspect_artifact",
    "rea_inspect_model",
    "rea_read_model",
    "rea_inspect_archive",
    "rea_static_profiles",
    "rea_static_start",
    "rea_static_status",
    "rea_static_read",
    "rea_static_cancel",
    "rea_verify_evidence",
    "rea_retain_preview",
    "rea_read_preview",
    "weight_profiles",
    "weight_artifact_patch",
    "weight_artifact_restore",
    "weight_linear_forward",
    "weight_guarded_linear_patch",
    "weight_linear_ridge_plan",
    "weight_bellman_plan",
    "weight_continuation_certificate",
    "weight_open",
    "weight_call",
    "weight_status",
    "weight_read",
    "weight_close",
];
const CLAUDE_CHANNEL_NOTIFICATION: &str = "notifications/claude/channel";
const WEIGHT_WORKER_TOOL_NAMES: &[&str] = &[
    "weight_profiles",
    "weight_open",
    "weight_call",
    "weight_status",
    "weight_read",
    "weight_close",
];

/// Push a finished job to Claude Code as a channel message carrying what
/// `resources/read` returns for it: the exit code and the output tail.
async fn notify_claude_channel(peer: &Peer<RoleServer>, uri: &str) {
    let Some(id) = fs::background::job_id_from_uri(uri) else {
        return;
    };
    let Some(body) = fs::background::resource_text(id) else {
        return;
    };
    let params = serde_json::json!({ "content": body, "meta": { "job": id } });
    let notification = CustomNotification::new(CLAUDE_CHANNEL_NOTIFICATION, Some(params));
    if let Err(error) = peer
        .send_notification(ServerNotification::CustomNotification(notification))
        .await
    {
        warn!("background job channel message for {uri} could not be delivered: {error}");
    }
}

/// Before 2026-07-28 a server may push notifications nobody subscribed to; the
/// 2026-07-28 revision routes every notification through a listen stream, and
/// Claude Code drops channels on such a connection.
fn allows_unsolicited_notifications(context: &RequestContext<RoleServer>) -> bool {
    !context
        .protocol_version()
        .is_some_and(|version| version >= ProtocolVersion::V_2026_07_28)
}

/// How often a running foreground `shell` command reports liveness. Well below
/// any sane client idle timeout so a single missed beat cannot cancel the call.
const SHELL_HEARTBEAT_INTERVAL: std::time::Duration = std::time::Duration::from_secs(10);

/// MCP server with per-session working directory isolation.
#[derive(Debug, Clone)]
pub struct OctofsServer {
    /// Opaque native-session owner; failed entropy disables searches.
    search_owner: Arc<Option<String>>,
    /// Trusted metadata authority, fixed for each native session.
    owner_binding: Arc<runtime::caller_scope::SessionOwnerBinding>,
    operation_crypto: Option<Arc<runtime::operation_crypto::ResultCryptoScope>>,
    /// Per-session working directory state.
    workdir: Arc<SessionWorkdir>,
    /// Whether the session context (workdir) has been applied from client
    /// capabilities. Applied once on the first tool call so a later `workdir`
    /// tool change is not overwritten by subsequent requests.
    session_applied: Arc<std::sync::atomic::AtomicBool>,
    /// Listen streams opened by this client, for contract-clean delivery of
    /// background-job completion notifications.
    subscriptions: Arc<SubscriptionRegistry>,
    /// Last full content served per file, so repeat whole-file views can
    /// return only what changed.
    view_cache: Arc<fs::delta::ViewCache>,
}

impl OctofsServer {
    /// Create a new server instance with the given session root directory.
    pub fn new() -> Self {
        Self::with_root(super::get_session_root_directory())
    }

    /// Create a server instance rooted at an explicit directory. HTTP sessions
    /// each build their own instance this way; tests use it to isolate the
    /// per-cwd background-job guard from sibling tests.
    pub fn with_root(root: PathBuf) -> Self {
        Self {
            search_owner: Arc::new(runtime::search_jobs::new_owner_id().ok()),
            owner_binding: Arc::new(runtime::caller_scope::SessionOwnerBinding::default()),
            operation_crypto: runtime::operation_crypto::ResultCryptoScope::stdio()
                .ok()
                .map(Arc::new),
            workdir: Arc::new(SessionWorkdir::new(root)),
            session_applied: Arc::new(std::sync::atomic::AtomicBool::new(false)),
            subscriptions: Arc::new(SubscriptionRegistry::default()),
            view_cache: Arc::new(fs::delta::ViewCache::default()),
        }
    }

    /// Apply the octomind session context from client capabilities
    /// (`experimental.session.workdir`) on the first tool call.
    ///
    /// Works for both protocol eras: modern clients (2026-07-28) carry
    /// capabilities in every request's `_meta`, legacy clients set them during
    /// the `initialize` handshake — `RequestContext::client_capabilities()`
    /// resolves both.
    fn ensure_session_workdir(&self, context: &RequestContext<RoleServer>) {
        if self
            .session_applied
            .swap(true, std::sync::atomic::Ordering::SeqCst)
        {
            return;
        }
        let Some(capabilities) = context.client_capabilities() else {
            return;
        };
        let Some(experimental) = &capabilities.experimental else {
            return;
        };
        if let Some(session_obj) = experimental.get("session") {
            if let Some(workdir_str) = session_obj.get("workdir").and_then(|v| v.as_str()) {
                let path = std::path::PathBuf::from(workdir_str);
                let policy_allows = runtime::config::maybe_runtime_config().is_none()
                    || runtime::config::check_local_path(&path).is_ok();
                if path.is_absolute() && path.is_dir() && policy_allows {
                    self.workdir.set_current(path.clone());
                    debug!("Session workdir set from capabilities: {}", path.display());
                } else {
                    debug!(
                        "Session workdir '{}' is not an absolute directory path, ignoring",
                        workdir_str
                    );
                }
            }
        }
    }
}

impl Default for OctofsServer {
    fn default() -> Self {
        Self::new()
    }
}

use std::path::PathBuf;

fn enforce_runtime_path_spec(
    path_spec: &str,
    workdir: &std::path::Path,
    write: bool,
) -> Result<(), String> {
    if runtime::config::maybe_runtime_config().is_none() {
        return Ok(());
    }
    if path_spec.starts_with("octofs://") {
        return Err("Octofs background resources are disabled in runtime mode".to_string());
    }
    for raw in path_spec.split('|') {
        let raw = raw.trim();
        if raw.is_empty() {
            return Err("path must not contain an empty root".to_string());
        }
        match fs::remote::resolve_path_source(raw, workdir) {
            fs::PathSource::Local(path) => {
                runtime::config::check_local_path(&path).map_err(|error| error.to_string())?;
            }
            fs::PathSource::Remote {
                host,
                path,
                user_explicit,
                port_explicit,
                ..
            } => {
                runtime::config::check_remote_path(
                    &host,
                    &path,
                    user_explicit,
                    port_explicit,
                    write,
                )
                .map_err(|error| error.to_string())?;
            }
        }
    }
    Ok(())
}

#[tool_router]
impl OctofsServer {
    #[tool(
        title = "Read Redacted Effective Configuration",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read bounded effective Hepta capabilities and configured host aliases from a strict allowlist projection. Returns authorization switches and counts, never SSH destinations, private paths, credentials, environment values, privileged commands or raw policy. Does not modify configuration; administrator changes require reviewed version-controlled configuration and rollback."
    )]
    async fn effective_config(
        &self,
        Parameters(params): Parameters<runtime::effective_config::EffectiveConfigParams>,
    ) -> Result<String, String> {
        runtime::effective_config::effective_config(params).map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Private Local Usage Statistics",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read per-tool counts, dispatch outcomes and first/last admission times owned by the same verified private HTTP credential or native stdio session. Includes metadata retained when the archive was introduced and all subsequent admitted native requests; it is not retroactive lifetime accounting. Metadata archive is retained when the bounded hot history cache evicts entries. Never returns parameters, output, secrets or vendor billing. Counts describe dispatch observations, not delivery or business success."
    )]
    async fn usage_stats(
        &self,
        Parameters(params): Parameters<runtime::request_audit::UsageStatsParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::request_audit::usage_stats(scope.owner(), params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Page Retained Request Metadata Archive",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Page private dispatch metadata retained at archive introduction and all subsequent admitted native requests. This archive is not automatically evicted with the hot request_history cache. At most 32 records per page, independent after_id cursors; no parameters or output are stored. Uses the same verified private HTTP credential or native stdio session ownership. History is live, and observed completion proves neither delivery nor business success. No dispatch or replay occurs."
    )]
    async fn request_archive(
        &self,
        Parameters(params): Parameters<runtime::request_audit::RequestHistoryParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::request_audit::archive_history(scope.owner(), params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Credential or Native Session Request History",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read bounded redacted dispatch metadata owned by the verified private HTTP operator credential; the same credential resumes its retained metadata after reconnect or controller restart. All users sharing that credential share this scope; this is not authenticated ChatGPT caller isolation. Stdio remains native-session-only. Independent retained-record cursors; server request identity, canonical tool name, timing and observed status only. Unknown effects must never be replayed automatically. Records prove neither delivery nor business success. Transport-invalid requests and facade-local refusals are outside native dispatch history."
    )]
    async fn request_history(
        &self,
        Parameters(params): Parameters<runtime::request_audit::RequestHistoryParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::request_audit::history(scope.owner(), params)
            .await
            .and_then(|result| scope.annotate(result, false))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Owned Request Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read dispatch and bounded original-result retention state by an exact server-generated request id owned by the verified private HTTP credential or this stdio native session. Never accepts caller-selected owner. Retention currently supports only host_list, host_health and effective_config validated DTO results; other tools, history and result lookup are metadata-only. Configuration changes revoke retained-result access. Unknown, unavailable or overflow does not prove an effect failed; never replay automatically. Does not prove delivery, business completion, ChatGPT caller isolation or early-return asynchronous execution."
    )]
    async fn request_status(
        &self,
        Parameters(params): Parameters<runtime::request_results::RequestStatusParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|e| e.to_string())?;
        let async_observation =
            runtime::request_async::observation(scope.owner(), &params.request_id)
                .await
                .map_err(|error| error.to_string())?;
        let request_id = params.request_id.clone();
        let text = match runtime::request_results::request_status(scope.owner(), params).await {
            Ok(text) => text,
            Err(error) => {
                let absent_at_first_observation = async_observation
                    .as_ref()
                    .and_then(|observation| observation.get("audit_metadata_available"))
                    == Some(&serde_json::Value::Bool(false));
                if !absent_at_first_observation
                    || runtime::request_audit::optional_observation(scope.owner(), &request_id)
                        .await
                        .map_err(|error| error.to_string())?
                        .is_some()
                {
                    return Err(error.to_string());
                }
                serde_json::json!({
					"request_id": request_id, "dispatch_state": "unknown", "result_state": "unavailable",
					"inner_receipt_available": false, "automatic_retry": false,
					"metadata_lookup_does_not_prove_delivery_or_business_success": true
				})
				.to_string()
            }
        };
        let mut value: serde_json::Value =
            serde_json::from_str(&text).map_err(|_| "request status unavailable".to_string())?;
        if let Some(observation) = async_observation {
            if let (Some(object), Some(extra)) = (value.as_object_mut(), observation.as_object()) {
                object.extend(extra.clone());
            }
        }
        scope
            .annotate(value.to_string(), false)
            .map_err(|error| error.to_string())
    }
    #[tool(
        title = "Read Bounded Original Request Result",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Page immutable serialized original native CallToolResult bytes using an exact server-generated owned request id and independent byte offset. At most 16384 bytes per page, base64 plus full SHA256; at most 64 KiB retained per result. Only validated host_list, host_health and effective_config DTO successes are retained; arbitrary output, errors, request parameters and credentials are not stored. Original boundary includes the server request identity before retention acknowledgement and transport-version normalization. The same verified private HTTP credential may resume after restart only while the complete current policy binding is unchanged; stdio remains native-session-only. Unknown, overflow, expired or unretained results are refused without replay. Not universal DC get_tool_result equivalence, early-return async start, business completion or authenticated ChatGPT caller isolation."
    )]
    async fn request_result(
        &self,
        Parameters(params): Parameters<runtime::request_results::RequestResultParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|e| e.to_string())?;
        runtime::request_async::observation(scope.owner(), &params.request_id)
            .await
            .map_err(|error| error.to_string())?;
        runtime::request_results::request_result(scope.owner(), params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Start Idempotent Owned Read Request",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Admit one background request from the explicit host_list, host_health or effective_config typed whitelist. Requires a private idempotency key: identical retries under the same verified HTTP credential or native stdio session return the original server-generated inner request_id without redispatch; changed arguments or policy refuse reuse. Durable private key hashes precede admission and effects. Only eight requests globally and four per owner may be active; key retention is finite and never silently evicts or rebinds keys. Response acknowledges admission, not dispatch completion or transport delivery. Use request_status/request_result for the inner id. A controller restart makes unfinished work unknown; no request is automatically replayed or resumed. Users sharing a private credential share this scope; no authenticated ChatGPT caller isolation. No arbitrary tools, commands, addresses or process ids."
    )]
    async fn request_start(
        &self,
        Parameters(params): Parameters<runtime::request_async::RequestStartParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::request_async::start(scope.owner(), params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|error| error.to_string())
    }
    #[tool(
        title = "Cancel Owned Read Request Future",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Request cancellation of this controller's own background Rust future using the exact request_start inner request_id and the same verified private credential or native stdio session. Current policy must still authorize the immutable key binding. Never accepts an OS pid, command or arbitrary tool. Cancellation does not kill arbitrary processes or prove remote work stopped; effects started before cancellation may continue. Result settlement cannot be cancelled and late cancellation never discards a retained original result. Missing futures after controller restart remain unknown and are never recreated or replayed."
    )]
    async fn request_cancel(
        &self,
        Parameters(params): Parameters<runtime::request_async::RequestCancelParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::request_async::cancel(scope.owner(), params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Start Owned Native Read Operation",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Admit one background operation from ten closed native read APIs: read_multiple_files, file_info, binary_read, process_status, process_read, process_wait, process_list, hardware_snapshot, service_status and network_inspect. Original configured-host, filesystem and operator-account policies apply. No write, command, privilege, maintenance, recursive async or arbitrary tool dispatch. Required private idempotency key has a secret HMAC binding; identical retries return the original operation_id without replay. Admission acknowledges neither completion nor delivery. Original SDK success/tool-error/RPC-error bytes up to 1 MiB are encrypted at rest with trusted credential-derived keys; all users sharing that credential share retrieval. Stdio keys are ephemeral. Shared request/operation concurrency is eight globally and four per owner; immutable key retention defaults to 512 globally and 128 per owner and may be raised by validated administrator startup limits up to 65536. Capacity refuses new keys without deleting, expiring or rebinding previous identities. No restart execution resume, ChatGPT caller isolation or full Desktop Commander replacement is implied."
    )]
    async fn operation_start(
        &self,
        Parameters(params): Parameters<runtime::operation_async::OperationStartParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        let (scope, crypto) = self
            .owner_binding
            .resolve_operation_crypto(
                &context,
                self.search_owner.as_ref().as_deref(),
                self.operation_crypto.as_ref(),
            )
            .map_err(|e| e.to_string())?;
        runtime::operation_async::start(scope.owner(), crypto, params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|e| e.to_string())
    }
    #[tool(
        title = "Read Owned Native Operation Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read the same trusted credential or native stdio session's immutable operation_id state and authenticated encrypted-result availability. Current policy must match. Ordinary redacted audit eviction does not erase the separate operation binding or encrypted payload. Completion means a handler generated a result, not delivery or business success. Unfinished restart work remains unknown with no replay; users sharing a credential share this scope."
    )]
    async fn operation_status(
        &self,
        Parameters(params): Parameters<runtime::operation_async::OperationStatusParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let (scope, crypto) = self
            .owner_binding
            .resolve_operation_crypto(
                &context,
                self.search_owner.as_ref().as_deref(),
                self.operation_crypto.as_ref(),
            )
            .map_err(|e| e.to_string())?;
        runtime::operation_async::status(scope.owner(), crypto, params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|e| e.to_string())
    }
    #[tool(
        title = "Read Original Owned Native Operation Result",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Page up to 16384 bytes of the immutable original native SDK payload by operation_id, independent byte offset and SHA256. Supports serialized CallToolResult success/tool-error or ErrorData RPC-error bytes, before operation metadata and transport normalization; at most 1 MiB per retained result. Payloads are encrypted at rest with trusted token-derived private keys and an authenticated ID/tool/policy/ledger binding. Token or policy changes require controller restart and then revoke old retrieval; there is no live file-reload revocation; stdio restart cannot recover ephemeral-key results. This API never dispatches, interprets or follows payload links. Missing/corrupt/overflow/unknown output never grants replay and does not prove an effect failed."
    )]
    async fn operation_result(
        &self,
        Parameters(params): Parameters<runtime::operation_async::OperationResultParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let (scope, crypto) = self
            .owner_binding
            .resolve_operation_crypto(
                &context,
                self.search_owner.as_ref().as_deref(),
                self.operation_crypto.as_ref(),
            )
            .map_err(|e| e.to_string())?;
        runtime::operation_async::result(scope.owner(), crypto, params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|e| e.to_string())
    }
    #[tool(
        title = "Cancel Owned Native Read Operation Future",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Request cancellation of this controller's owned read-operation future by immutable operation_id under the same verified private credential or native stdio session and unchanged policy. Never accepts a process ID, shell, signal or arbitrary tool. This does not prove remote work stopped or reverse an effect. Settlement cannot be cancelled; late cancellation cannot discard committed result bytes. Missing futures after restart remain unknown and are never reconstructed or replayed."
    )]
    async fn operation_cancel(
        &self,
        Parameters(params): Parameters<runtime::operation_async::OperationCancelParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let (scope, crypto) = self
            .owner_binding
            .resolve_operation_crypto(
                &context,
                self.search_owner.as_ref().as_deref(),
                self.operation_crypto.as_ref(),
            )
            .map_err(|e| e.to_string())?;
        runtime::operation_async::cancel(scope.owner(), crypto, params)
            .await
            .and_then(|text| scope.annotate(text, false))
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "View",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read files, list directories, search content. Lines render as \
			`N:hh|content`; copy `N:hh` verbatim — it is the line id edit tools target. Listings \
			are recursive and gitignore-aware, one `path\tNL\t~Nt` (lines, ~tokens) per file. \
			Re-viewing a whole file returns only the hunks changed since your last view (or an \
			unchanged marker); ranged reads always return the requested lines. Reuse returned \
			content: read a complete block in one call, combine adjacent windows, never re-read \
			overlapping ranges or narrow one just to pick edit targets; re-read only when the file \
			may have changed or output was truncated."
    )]
    async fn view(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<ViewParams>,
    ) -> Result<String, String> {
        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.path, &workdir, false)?;
        let call = McpToolCall {
            tool_name: "view".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::execute_view(&call).await.map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Text Editor",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "File operations. create: new file only — fails if it exists, parent \
			directories are made. str_replace: raw file text (real newlines, no `N:hh|` \
			prefixes); old_text must match exactly once, or set replace_all: true — on no or \
			multiple matches the error lists candidate line ids for batch_edit. delete: remove a \
			file (not a directory). undo_edit: revert the last edit to `path` (10 levels, delete \
			included). Prefer batch_edit when you already hold line ids."
    )]
    async fn text_editor(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<TextEditorParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.path, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "text_editor".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::execute_text_editor(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Create Workspace Directory",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Create a directory tree only inside the configured controller-local workspace. \
			Existing directories succeed without change, while files or symlink components are refused. \
			No command execution, remote host selection, privilege escalation or overwrite. Linux only."
    )]
    async fn directory_create(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<DirectoryCreateParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.path, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "directory_create".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::parity_ops::execute_directory_create(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Move Workspace File Without Overwrite",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Move one regular file between two configured controller-local workspace paths. \
			Never overwrite an existing destination or follow source/parent symlinks. Requires an \
			existing destination parent and same-device atomic rename support; no copy/delete fallback. \
			This removes the old filename but retains the file inode. Linux only."
    )]
    async fn file_move(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<FileMoveParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.source, &workdir, true)?;
        enforce_runtime_path_spec(&params.destination, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "file_move".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::parity_ops::execute_file_move(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Publish Bounded Workspace UTF-8 Text",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Create a new UTF-8 file, replace its full content, or append bounded text only in a configured controller-local workspace. Creates require expected_sha256='absent'; replace/append require the existing content's exact SHA256. Refuses symlinks, hard links, executable files, xattrs/ACLs, large content, remote targets and unmanaged overwrite. Publication uses a temporary file and atomic same-directory rename, changing inode on replacement; not a transaction against external concurrent writers. No shell, remote execution or privilege escalation. Never blindly retry an unknown outcome."
    )]
    async fn text_file_write(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<TextFileWriteParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.path, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "text_file_write".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::text_file_write::execute_text_file_write(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Move Workspace Directory Without Overwrite",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Atomically rename one existing controller-local directory tree inside configured workspace roots to an absent target path. \
            Existing destination, symlinked parents/source, missing destination parent and cross-device moves are refused. \
            This moves an entire directory tree without traversing its entries and removes the original pathname. \
            No shell, remote host, privilege escalation or copy/delete fallback. Linux only; not a transaction with independent writers."
    )]
    async fn directory_move(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<DirectoryMoveParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.source, &workdir, true)?;
        enforce_runtime_path_spec(&params.destination, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "directory_move".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::parity_ops::execute_directory_move(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Batch Edit",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Apply insert/replace operations (max 50) to one file atomically. Targets \
			are line ids (\"12:a3\") from view or edit output, verified before anything is written; \
			a stale id fails with the current content. All targets refer to the original file and \
			must not overlap. The result diff carries fresh ids for follow-up edits — no re-view \
			needed; removed lines, and the middle of a long added block, show as an id range, and \
			a trailing `shift:` line says how later \
			original line numbers moved. Insert anchors 0 (file start) and -1 (end) are plain \
			integers. Content is raw text without id prefixes."
    )]
    async fn batch_edit(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<BatchEditParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.path, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "batch_edit".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::execute_batch_edit(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Extract Lines",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Copy a line range from one file and append it into another without \
			retyping it — moving code between files, splitting modules. The source is left \
			untouched; to move, follow with a batch_edit that removes the range."
    )]
    async fn extract_lines(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<ExtractLinesParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        enforce_runtime_path_spec(&params.from_path, &workdir, false)?;
        enforce_runtime_path_spec(&params.append_path, &workdir, true)?;
        let call = McpToolCall {
            tool_name: "extract_lines".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        request_ctx::with_request_context(self.view_cache.clone(), async move {
            let result = fs::execute_extract_lines(&call)
                .await
                .map_err(|e| e.to_string())?;
            Ok(append_hints(result))
        })
        .await
    }

    #[tool(
        title = "Shell",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Run a shell command: builds, tests, git, project CLIs. `sh -c` (`cmd /C` \
			on Windows) in the current workdir, local machine only, no stdin or TTY — never run \
			interactive commands or prefix `cd` to the workdir (`cd <other> && …` is fine one-off; \
			`workdir` switches permanently; a remote ssh:// workdir disables shell). Use `view` to \
			read, list and search files (cat/grep/ls except as a later pipe stage, `sed -i` and \
			echo/cat writes into the workdir are rejected). Output is terminal-clean \
			(ANSI and progress redraws stripped, repeated lines collapsed with a count; pipe \
			through `od -c` or `xxd` for exact bytes); a non-zero exit returns as an error with \
			the output. A command still running after ~10s moves to the background and returns a \
			job resource; you are notified with the exit code and output tail when it exits. Do \
			NOT poll, sleep, re-run or `ps` it — start the next independent step or end your turn. \
			Distinct commands run concurrently; an identical command in the same directory is \
			rejected while it runs."
    )]
    async fn shell(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<ShellParams>,
    ) -> Result<CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        if runtime::config::maybe_runtime_config().is_some() {
            return Err(
				"the unrestricted local shell tool is disabled in runtime mode; use process_start or an exact privileged_action"
					.to_string(),
			);
        }
        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        let call = McpToolCall {
            tool_name: "shell".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        // Heartbeat while a command is inside the foreground window, so the MCP
        // idle timeout does not cancel a call that is silent by nature. Anything
        // still running at the boundary is returned as a background resource, so
        // there is no held-open call or polling after promotion.
        let progress_token = context.meta.get_progress_token();
        let peer = context.peer.clone();
        // A background job outlives this call; when it exits, emit
        // `resources/updated` for its resource URI so the client can read the
        // output. Two delivery paths, by what the client set up: 2026-07-28
        // clients that opened a `subscriptions/listen` stream get the
        // notification on it (tagged with their subscription id by the sink);
        // everyone else gets the unsolicited push the pre-2026-07-28 spec
        // allowed. On pre-2026-07-28 connections the exit also goes out as a Claude
        // Code channel message, the only push that reaches its model. The peer and
        // registry handles are captured here and hidden behind an opaque callback so
        // the fs layer stays protocol-free.
        let completion_peer = context.peer.clone();
        let subscriptions = self.subscriptions.clone();
        let push_channel = allows_unsolicited_notifications(&context);
        let notifier: fs::shell::BackgroundNotify = Box::new(move |uri| {
            tokio::spawn(async move {
                if !notify_subscriptions(&subscriptions, &uri).await {
                    notify_peer_resource_updated(&completion_peer, &uri).await;
                }
                if push_channel {
                    notify_claude_channel(&completion_peer, &uri).await;
                }
            });
        });
        // The resource link carries the command as its name, so a client can
        // describe the job ("make reldebug … still running") without re-deriving
        // it — e.g. when preserving pending jobs across a context compaction.
        let job_label: String = params.command.trim().chars().take(80).collect();
        let exec = request_ctx::with_request_context(self.view_cache.clone(), async move {
            let outcome = fs::execute_shell_command(&call, Some(notifier))
                .await
                .map_err(|e| e.to_string())?;
            let mut content = vec![ContentBlock::text(append_hints(outcome.text))];
            if let Some(uri) = outcome.resource_uri {
                // A ResourceLink is the protocol-native "watch this" signal: the
                // client follows it generically, with no octofs-specific
                // knowledge, so shell can be served by any MCP server.
                let name = if job_label.is_empty() {
                    "background shell job".to_string()
                } else {
                    format!("shell: {job_label}")
                };
                content.push(ContentBlock::resource_link(Resource::new(uri, name)));
            }
            Ok::<_, String>(CallToolResult::success(content))
        });
        tokio::pin!(exec);
        let mut beats = 0.0_f64;
        loop {
            tokio::select! {
                biased;
                done = &mut exec => return done,
                _ = tokio::time::sleep(SHELL_HEARTBEAT_INTERVAL) => {
                    let Some(token) = progress_token.clone() else { continue };
                    beats += 1.0;
                    let _ = peer
                        .notify_progress(
                            rmcp::model::ProgressNotificationParam::new(token, beats)
                                .with_message("command still running"),
                        )
                        .await;
                }
            }
        }
    }

    #[tool(
        title = "Shell Start",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Run a shell command on an administrator-configured operator host with the SSH account authority. Durable job identity, logs and idempotency use process_status/read/wait/cancel. Never retry uncertain execution with a new key. Isolated hosts deny this tool."
    )]
    async fn shell_start(
        &self,
        Parameters(params): Parameters<runtime::operator::ShellStartParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::operator::shell_start(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Host Processes",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "List actual host processes with bounded PID pagination and start identities, not only runtime jobs. Operator hosts only. Command arguments are omitted to avoid exposing secrets."
    )]
    async fn host_processes(
        &self,
        Parameters(params): Parameters<runtime::operator::HostProcessesParams>,
    ) -> Result<String, String> {
        runtime::operator::host_processes(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Host Signal",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Signal one positive target-host PID, including processes not created by this runtime. Operator hosts only; existing OS permissions and sudoers apply. Prefer expected_identity from host_processes. Result confirms signal delivery, not process termination. Never blindly retry uncertain delivery."
    )]
    async fn host_signal(
        &self,
        Parameters(params): Parameters<runtime::operator::HostSignalParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::operator::host_signal(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Sudo Start",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Start a temporary arbitrary sudo command through an operator-host SSH PTY, using only that login account existing sudoers/PAM rights. Does not grant permissions or install NOPASSWD. Use pty_read/write/close. Never put passwords in arguments; input is not persisted by the runtime audit but may be retained by the MCP client."
    )]
    async fn sudo_start(
        &self,
        Parameters(params): Parameters<runtime::operator::SudoStartParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::operator::sudo_start(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Execution Shadow Admission",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Validate and hash a canonical execution_intent v1 against an allowlisted host. Shadow only: never starts a process, grants FinalUse or acknowledges an effect."
    )]
    async fn execution_shadow_admit(
        &self,
        Parameters(params): Parameters<runtime::execution::ShadowExecutionIntentParams>,
    ) -> Result<String, String> {
        runtime::execution::admit_shadow_intent(params).map_err(|error| error.to_string())
    }

    #[tool(
        title = "Host List",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List configured runtime host names and their capability flags. SSH destinations and credentials are never accepted from tool input."
    )]
    async fn host_list(
        &self,
        Parameters(_params): Parameters<runtime::inspect::HostListParams>,
    ) -> Result<String, String> {
        runtime::inspect::host_list().map_err(|error| error.to_string())
    }

    #[tool(
        title = "Start Bounded Native Search",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Start a bounded background file-name or content search under one configured read root. Omitted options preserve case-sensitive literal matching; explicit query_mode selects literal, regex or file glob. Supports case folding, file/exclusion globs, context lines and early exact-name termination. DOCX/XLSX text is extracted under expansion limits; PDF requires the administrator-configured host interpreter with a bounded pypdf parser. Skipped formats and limits are explicit in statistics. No shell or arbitrary targets. Refuses symlinks and hard links; skips binary content and bounds traversal, bytes, results and time. HTTP ownership is the verified private operator credential, shared by all its users; stdio ownership remains this native session. Never takes caller-selected ownership. The same HTTP credential can resume retained metadata and immutable terminal pages after reconnect or controller restart only while the current host binding and read-root policy authorize access; unfinished searches become interrupted without relaunch. Not authenticated ChatGPT caller isolation or running-program resume. Regex uses bounded Python syntax; glob filters do not imply gitignore parity."
    )]
    async fn search_start(
        &self,
        Parameters(params): Parameters<runtime::search_jobs::SearchStartParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::search_jobs::search_start(scope.owner(), params)
            .await
            .map(|result| scope.annotate_search_effect(result))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Search Snapshot Page",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read an immutable terminal page for a search owned by the verified private HTTP operator credential, or by this stdio native session. Same-credential HTTP reconnect and controller restart preserve metadata access only while the current host binding and read-root policy authorize access; credential changes never grant older ownership. Running work reports snapshot_ready=false and exposes only its fsynced committed result prefix with progressive=true. Terminal pages remain immutable. Maximum 32 rows and 96 KiB per page, independent row cursors. No host or owner override, running-program restore or authenticated ChatGPT caller isolation."
    )]
    async fn search_results(
        &self,
        Parameters(params): Parameters<runtime::search_jobs::SearchResultsParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::search_jobs::search_results(scope.owner(), params)
            .await
            .and_then(|result| scope.annotate(result, true))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "List Owned Searches",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List bounded persisted searches owned by the verified private HTTP operator credential, shared by all its users, or this stdio native session. Independent pagination; never accepts caller-selected ownership. The same HTTP credential resumes retained metadata after reconnect or controller restart only while the current host binding and read-root policy authorize access. Revoked receipts are omitted. Stdio and legacy native-session receipts remain inaccessible to fresh sessions. Not authenticated ChatGPT caller isolation."
    )]
    async fn search_list(
        &self,
        Parameters(params): Parameters<runtime::search_jobs::SearchListParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::search_jobs::search_list(scope.owner(), params)
            .await
            .and_then(|result| scope.annotate(result, true))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Cancel Own Native Search",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Request cooperative cancellation only for a bounded search owned by the verified private HTTP operator credential, or this stdio native session. Current host binding and read-root authorization are checked even for terminal receipts. Uses its pinned job cancellation marker, never an arbitrary PID or signal. Repeated stop is idempotent; retained terminal snapshots are preserved. After controller restart, unfinished searches are interrupted and are never relaunched. Not authenticated ChatGPT caller isolation."
    )]
    async fn search_stop(
        &self,
        Parameters(params): Parameters<runtime::search_jobs::SearchRefParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<String, String> {
        let scope = self
            .owner_binding
            .resolve(&context, self.search_owner.as_ref().as_deref())
            .map_err(|error| error.to_string())?;
        runtime::search_jobs::search_stop(scope.owner(), params)
            .await
            .map(|result| scope.annotate_search_effect(result))
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Multiple UTF-8 Files",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read 1 to 16 complete small UTF-8 files on one configured operator host. Each path is authorized independently and opened without symlinks or hard links. Per-file byte cap defaults to 16 KiB, maximum 64 KiB; serialized MCP text response budget defaults to 64 KiB, maximum 256 KiB including escaping. Any bad path, invalid UTF-8, changed file or exceeded budget fails the whole call without partial content. Returns independent file versions and SHA256; not an atomic snapshot across files. No shell or arbitrary SSH targets."
    )]
    async fn read_multiple_files(
        &self,
        Parameters(params): Parameters<runtime::multi_read::MultiReadParams>,
    ) -> Result<String, String> {
        runtime::multi_read::read(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Configured Host Health",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Measure authenticated SSH reachability and command roundtrip latency for one configured host alias, including authentication and remote startup. Uses a fixed bounded read-only challenge and a 10-second deadline. No caller-supplied network destinations or commands; failures are redacted. This is not ICMP ping or pure network RTT."
    )]
    async fn host_health(
        &self,
        Parameters(params): Parameters<runtime::health::HostHealthParams>,
    ) -> Result<String, String> {
        runtime::health::host_health(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "REA Native Artifact Header",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read a local file header and SHA-256 in a configured controller workspace. Experimental Rust-only preview for ELF, PE, Mach-O, WASM, GGUF, safetensors and ZIP. Returns partial coverage with a NON-REA evidence identity; does not decompile, verify signatures, inspect remote hosts or establish REA 6.8.0 parity."
    )]
    async fn rea_inspect_artifact(
        &self,
        Parameters(params): Parameters<rea::InspectArtifactParams>,
    ) -> Result<String, String> {
        rea::inspect_artifact(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Inspect Native Model Artifact",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Inspect GGUF or safetensors using a bounded native parser and a read-only descriptor inside configured controller roots. Returns paginated tensor/metadata directories, explicit layout coverage, a header commitment and an observation token. Optional full SHA-256 streams the file with a 64 KiB buffer. Later pages require both identities. Does not load or execute a model, and header identity does not verify all payload bytes."
    )]
    async fn rea_inspect_model(
        &self,
        Parameters(params): Parameters<rea_model::InspectModelArtifactParams>,
    ) -> Result<String, String> {
        rea_model::inspect_model_artifact(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Native Model Byte Range",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read at most 64 KiB from an explicitly selected model file range or an exact known tensor range. Requires the inspection observation token and header SHA-256; an optional complete-file commitment is streamed and checked. Returns exact hexadecimal bytes and range digest. Tensor-relative reads require a known byte extent. Never interprets bytes as inference results."
    )]
    async fn rea_read_model(
        &self,
        Parameters(params): Parameters<rea_model::ReadModelArtifactParams>,
    ) -> Result<String, String> {
        rea_model::read_model_artifact(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Inspect Native Archive Directory",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read a bounded, paginated classic ZIP central directory through an isolated native descriptor parser. Indexes ZIP/JAR/APK entry names, manifest/DEX/native-library roles and validated local-header/data extents, with optional streamed full SHA-256 and pinned page identity. Does not decompress, verify content CRC or application signatures, or establish that an APK/JAR is runnable. Unsupported ZIP64 and multipart archives are explicitly refused."
    )]
    async fn rea_inspect_archive(
        &self,
        Parameters(params): Parameters<rea_artifact_zip::InspectArchiveParams>,
    ) -> Result<String, String> {
        rea_artifact_zip::inspect_archive(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Static Analysis Profiles",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List configured static analyzers and their exact profile commitments. Profiles bind the host, runtime, backend executable SHA-256 and version, admitted artifact roots, fixed operations and resource budgets."
    )]
    async fn rea_static_profiles(
        &self,
        Parameters(_params): Parameters<runtime::inspect::HostListParams>,
    ) -> Result<String, String> {
        rea_provider::profiles().map_err(|error| error.to_string())
    }

    #[tool(
        title = "Start Pinned Static Analysis",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Admit one fixed GNU readelf/objdump operation through the existing durable job owner. Requires exact profile and artifact SHA-256 identities. Preserve the complete request and idempotency key after uncertainty. Reads owned build artifacts without running them; output, time and snapshot sizes are bounded."
    )]
    async fn rea_static_start(
        &self,
        Parameters(params): Parameters<rea_provider::ReaStaticRequest>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        rea_provider::start(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Observe Original Static Analysis",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Observe the original static analysis request through the native runtime facade. Requires its unchanged full request and pinned profile. This operation cannot create or relaunch a job."
    )]
    async fn rea_static_status(
        &self,
        Parameters(params): Parameters<rea_provider::ReaStaticRequest>,
    ) -> Result<String, String> {
        rea_provider::status(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Verified Static Analysis Result",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read and validate the bounded terminal output of the original static analysis job, including pinned backend and input identities and complete output commitments. Incomplete, failed or changed results do not become successful analysis. Reading does not execute the provider."
    )]
    async fn rea_static_read(
        &self,
        Parameters(params): Parameters<rea_provider::ReaStaticRequest>,
    ) -> Result<String, String> {
        rea_provider::read(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Cancel Original Static Analysis",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Request cancellation of the original static analysis job and its process group through the existing runtime owner. Requires the unchanged original request. Observe terminal status separately; cancellation never launches replacement work."
    )]
    async fn rea_static_cancel(
        &self,
        Parameters(params): Parameters<rea_provider::ReaStaticRequest>,
    ) -> Result<String, String> {
        rea_provider::cancel(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "REA Evidence Digest Check (Limited)",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Verify a workspace-local REA Evidence JSON record semantic SHA-256 commitment for finite IEEE-754 JSON numbers and UTF-16 key ordering. Rejects duplicate JSON keys and mismatched hashes. Does not establish full REA Zod schema or provider parity."
    )]
    async fn rea_verify_evidence(
        &self,
        Parameters(params): Parameters<rea_evidence::VerifyEvidenceParams>,
    ) -> Result<String, String> {
        rea_evidence::verify_evidence(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Retain Native REA Preview (Experimental)",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Inspect a workspace-confined local artifact with the isolated Rust worker and persist its explicitly NON-REA preview under the controller state directory. Uses exclusive atomic publication, full-record readback and stable native ID. Writes private controller state only; does not modify the source file or claim REA 6.8.0 parity."
    )]
    async fn rea_retain_preview(
        &self,
        Parameters(params): Parameters<rea_store::RetainPreviewParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        rea_store::retain_preview(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Retained Native REA Preview",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read an exact previously retained Hepta REA native preview ID across controller restarts. Verifies the durable record SHA-256 and versioned native preview semantic identity, rejects damaged/unknown records, and does not re-open the original artifact. Does not authenticate records against a malicious controller state owner."
    )]
    async fn rea_read_preview(
        &self,
        Parameters(params): Parameters<rea_store::ReadPreviewParams>,
    ) -> Result<String, String> {
        rea_store::read_preview(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Create Native Weight Patch Artifact",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Create a separate native safetensors artifact by applying 1 to 1024 exact F32/F16/BF16 element-byte replacements to one tensor. Requires the complete source SHA-256 and exact prior bytes. Streams at most 2 GiB with bounded buffers; source remains unchanged. Publishes the verified candidate and reverse-patch manifest together in private runtime storage. Exact no-ops preserve every source byte. Identical requests verify and reuse their artifact. No Python, inference, training or production activation."
    )]
    async fn weight_artifact_patch(
        &self,
        Parameters(params): Parameters<weight_tensor::PatchTensorParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        weight_artifact::patch(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Restore Native Weight Artifact",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read a verified private native weight artifact by exact ID and apply its recorded reverse patch into a new artifact. The restored full SHA-256 must match the original parent commitment. Revalidates stored model and manifest identities and never overwrites the source or candidate. Requires no resident model worker."
    )]
    async fn weight_artifact_restore(
        &self,
        Parameters(params): Parameters<weight_artifact::RestoreParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        weight_artifact::restore(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Native F32 Linear Forward",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Evaluate a bounded F32 Linear matrix from a complete-SHA-pinned safetensors file or a verified private artifact ID. Computes inputs times weight transpose with optional explicit bias in Rust, using finite F32 sequential accumulation. Pins the source descriptor and streams its complete identity while capturing only the selected tensor. At most 64 rows, 4096 dimensions, 1,048,576 weights and 16,777,216 multiply-add pairs. This is a single-layer CPU operation; it does not load an arbitrary model graph or train weights."
    )]
    async fn weight_linear_forward(
        &self,
        Parameters(params): Parameters<weight_forward::ForwardLinearParams>,
    ) -> Result<String, String> {
        weight_forward::forward(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Plan a Native Proximal Linear Head Edit",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Solve a bounded supervised proximal weighted-ridge problem for frozen features in Rust using F64 Cholesky, optionally solve a joint L2 trust region with a bounded shared-multiplier search, then expose F32 lowering and exact element-edit proposals. A budgeted plan requires exact F32 anchors and independently verifies represented-F32 feasibility; it does not certify a F32 optimum. Targets and sample weights are explicit training data, not model inputs. Reports numerical residuals; publishes no files. Caller-supplied initial weights are not authenticated to a checkpoint until a subsequent hash-pinned exact patch. No gradient steps, whole-task optimality or production eligibility claim."
    )]
    async fn weight_linear_ridge_plan(
        &self,
        Parameters(params): Parameters<weight_ridge::RidgePlanParams>,
    ) -> Result<String, String> {
        weight_ridge::plan(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Plan a Bounded Finite-DAG Value Policy",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Compute Q values and first-maximum actions for a caller-declared finite DAG in Rust. At most 4096 topologically ordered states, six fixed action slots, two continuing actions per state and three branches per action. Keeps each fee and reward inside the ordered branch multiplication, skips zero probabilities, and never normalizes probabilities. Reports numerical consistency and tie diagnostics, canonical request and implementation identities, and bounded work. No file access, parameter editing, verification of the true environment law or checkpoint, real-arithmetic certificate, held-out task-value claim, or production activation."
    )]
    async fn weight_bellman_plan(
        &self,
        Parameters(params): Parameters<weight_bellman::BellmanPlanParams>,
    ) -> Result<String, String> {
        weight_bellman::plan(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Verify an Exact Continuation Ordering Certificate",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Verify a fixed-representation continuation-ordering separation witness using exact binary64 integer arithmetic. Checks a caller-pinned joint-policy-v1 checkpoint, extracts its 147 continuation coefficients, verifies supplied hidden bytes and first-max labels, then checks ideal and conservative binary64-relaxed infeasibility separately. At most 8192 rows, 1 MiB checkpoint and 8 MiB request; bounded workers with cooperative deadlines. The SHA values bind supplied bytes, not authenticated provenance: hidden features and teacher programs are not reexecuted. No file access, weight edit, witness search, task-value improvement, whole-network impossibility or production eligibility."
    )]
    async fn weight_continuation_certificate(
        &self,
        Parameters(params): Parameters<weight_certificate::CertificateParams>,
    ) -> Result<String, String> {
        weight_certificate::verify(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Evaluate Native Weight Edit With Exact Recovery",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Evaluate one exact F32 linear-head edit on fixed supplied rows in Rust. With max_update_l2_norm, independently enforce an exact numeric budget on this patch's authenticated F32 differences before publication; this excludes supplied bias, environment changes and cumulative drift. Requires strict negative-MSE or realized-action-value improvement plus all declared probability, terminal-Q and preservation constraints. On failure, automatically publishes the reverse patch and verifies original hash and predictions; recovery errors remain explicit. At most 64 input rows and 1 MiB per request. Original weights remain unchanged. Supplied rows are not independently verified holdout data; no production activation or global optimization claim."
    )]
    async fn weight_guarded_linear_patch(
        &self,
        Parameters(params): Parameters<weight_guard::GuardedPatchParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        weight_guard::evaluate(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Weight Worker Profiles",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List enabled administrator-owned model experiment profiles and resource ceilings. Profiles bind host, model read roots, worker code and isolated output storage. No profile grants production model promotion."
    )]
    async fn weight_profiles(
        &self,
        Parameters(_params): Parameters<runtime::inspect::HostListParams>,
    ) -> Result<String, String> {
        weight::profiles().map_err(|error| error.to_string())
    }

    #[tool(
        title = "Open Weight Experiment Worker",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Start or recover an isolated resident model worker through the existing durable process owner. Select a configured profile and preserve the same idempotency key and parameters after timeouts. Returns an admitted original job, not completed inference. Read the open result with weight_read without request_id; use weight_status for lifecycle. Source models are read-only and candidate outputs remain isolated."
    )]
    async fn weight_open(
        &self,
        Parameters(params): Parameters<weight::WeightOpenParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        weight::open(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Call Weight Experiment Worker",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Submit a typed inspect/probe/intervene/analyze/patch/seal/query request to an existing resident worker. The bounded client is an original durable job and uses the worker Unix socket. Reuse the same request_id after uncertainty; changed payloads conflict. Results and large-array artifact references arrive through weight_read with that request_id. No arbitrary code, executable choice or production activation."
    )]
    async fn weight_call(
        &self,
        Parameters(params): Parameters<weight::WeightCallParams>,
    ) -> Result<String, String> {
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;
        weight::call(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Weight Job Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Observe the original resident-worker or request job through its stored owner binding. Optional wait is bounded to 30 seconds and cannot restart a job. Process success and model quality are distinct; inspect the JSON worker result as well."
    )]
    async fn weight_status(
        &self,
        Parameters(params): Parameters<weight::WeightStatusParams>,
    ) -> Result<String, String> {
        weight::status(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Read Weight Job Result",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read bounded original stdout/stderr using independent byte cursors. Omit request_id for the worker open response; supply it for a call. The worker emits JSON responses with artifact references, not full tensors. Continue with next_offset when needed. Reading never reruns inference or reopens source weights."
    )]
    async fn weight_read(
        &self,
        Parameters(params): Parameters<weight::WeightReadParams>,
    ) -> Result<String, String> {
        weight::read(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Close Weight Experiment Worker",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Close a stored session to new calls and request cancellation of only its original resident worker through the existing process owner. Inspect weight_status for terminal confirmation. Candidate artifacts and all prior records remain available; this identity cannot be reused to relaunch."
    )]
    async fn weight_close(
        &self,
        Parameters(params): Parameters<weight::WeightCloseParams>,
    ) -> Result<String, String> {
        weight::close(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process Start",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Start an explicit executable and argv on one configured host. No shell syntax is parsed. Jobs have durable metadata and logs, survive MCP reconnects, require a stable idempotency_key, and may be resource-limited."
    )]
    async fn process_start(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessStartParams>,
    ) -> Result<String, String> {
        runtime::jobs::start_job(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Read the authoritative state of a durable process created by this runtime. A job id is always bound to its original configured host."
    )]
    async fn process_status(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessRefParams>,
    ) -> Result<String, String> {
        runtime::jobs::status_job(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process Read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Read bounded stdout and stderr ranges from a durable process using independent byte offsets. The response returns next offsets for lossless pagination."
    )]
    async fn process_read(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessReadParams>,
    ) -> Result<String, String> {
        runtime::jobs::read_job(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process Wait",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Wait up to 30 seconds for a durable process state change, then return its current state. This never starts or duplicates a job."
    )]
    async fn process_wait(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessWaitParams>,
    ) -> Result<String, String> {
        runtime::jobs::wait_job(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process Cancel",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Cancel only a durable process created by this runtime. Ownership is verified from stored unit/job metadata; arbitrary PID signalling is not exposed."
    )]
    async fn process_cancel(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessCancelParams>,
    ) -> Result<String, String> {
        runtime::jobs::cancel_job(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Process List",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List locally persisted durable job identities, optionally restricted to one configured host. Use process_status for live state."
    )]
    async fn process_list(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessListParams>,
    ) -> Result<String, String> {
        runtime::jobs::list_jobs(params).map_err(|error| error.to_string())
    }

    #[tool(
        title = "Page Durable Job Identities",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Page retained durable job metadata with an optional configured-host filter, opaque snapshot cursor and independent page limit of 1..128. Every response is bounded to 64 KiB. Continue next_cursor until null; inventory_complete is true only on the last page. A fresh first page observes current metadata. Continuations refer to that observation and may be invalidated by source changes, controller restart or bounded snapshot-cache expiry; start a new first page when refused. No job is started, stopped or replayed. Use process_status for authoritative live status."
    )]
    async fn process_list_page(
        &self,
        Parameters(params): Parameters<runtime::jobs::ProcessListPageParams>,
    ) -> Result<String, String> {
        tokio::task::spawn_blocking(move || runtime::jobs::list_jobs_page(params))
            .await
            .map_err(|_| "Durable job inventory worker unavailable".to_string())?
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "document_read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read PDF pages, DOCX outline/XML, XLS stored results and XLSX worksheet ranges on the controller or an explicit configured operator host. Native remote transfers verify versions and SHA256. Optional PDF render returns native MCP images. No URL fetching, decryption, macros or recalculation."
    )]
    async fn document_read(
        &self,
        Parameters(params): Parameters<runtime::documents::DocumentReadParams>,
    ) -> Result<CallToolResult, String> {
        runtime::documents::read(params, false)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "image_read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read a raster image on the controller or an explicit configured operator host as native MCP image content, with original SHA256 and dimensions. Preview is resized; use binary_read for lossless original bytes."
    )]
    async fn image_read(
        &self,
        Parameters(params): Parameters<runtime::documents::DocumentReadParams>,
    ) -> Result<CallToolResult, String> {
        runtime::documents::read(params, true)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "document_write",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Create or replace PDF/DOCX from basic markdown, or XLSX from sheet row arrays, locally or on a configured operator host. Requires expected_sha256 or absent for create-only; no executable HTML, URL fetching or formula calculation."
    )]
    async fn document_write(
        &self,
        Parameters(params): Parameters<runtime::documents::DocumentWriteParams>,
    ) -> Result<CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::write(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "document_edit",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Apply a fingerprint-checked exact XML replacement to a local or configured-operator-host DOCX body/header/footer. Preserve unselected package payloads. Reject invalid XML, stale versions and unexpected match counts. No shell operation."
    )]
    async fn document_edit(
        &self,
        Parameters(params): Parameters<runtime::documents::DocumentEditParams>,
    ) -> Result<CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::edit(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "file_info",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Return a regular target file size, immutable-read version token, POSIX mode and full SHA256. Explicit configured operator host; rejects symlinks and special files."
    )]
    async fn file_info(
        &self,
        Parameters(params): Parameters<runtime::binary::FileInfoParams>,
    ) -> Result<String, String> {
        runtime::binary::info(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "binary_read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Read bounded base64 file bytes with independent chunk SHA256 and next_offset. Pin expected_version from the first chunk. No 1 MiB total file limit."
    )]
    async fn binary_read(
        &self,
        Parameters(params): Parameters<runtime::binary::BinaryReadParams>,
    ) -> Result<String, String> {
        runtime::binary::read(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "binary_write",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Atomically publish at most 1 MiB of decoded base64 under the target account. expected_version is mandatory; absent is create-only. Preserves supported descriptor-bound ownership/mode, xattrs and ACLs with verification; rejects hard-link splits and special execution flags before publication."
    )]
    async fn binary_write(
        &self,
        Parameters(params): Parameters<runtime::binary::BinaryWriteParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::binary::write(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "binary_upload",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Stage binary files in bounded chunks and commit only after total size and SHA256 verification. Retries are bound to upload ID and offsets; destination is unchanged until commit. Commit replay verifies the published destination; abort never deletes committed output. This does not lock out noncooperating writers."
    )]
    async fn binary_upload(
        &self,
        Parameters(params): Parameters<runtime::binary::BinaryUploadParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::binary::upload(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "PDF Page Edit",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Insert/delete PDF pages into a distinct output file, preserving the source. Source/output fingerprints are required; inserted PDF sources also need SHA256. Supports local or explicitly configured operator-host paths. Page deletion is not secure redaction; signed/encrypted PDFs are rejected."
    )]
    async fn pdf_edit(
        &self,
        Parameters(params): Parameters<runtime::documents::PdfEditParams>,
    ) -> Result<rmcp::model::CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::edit_pdf(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Worksheet Range Edit",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Edit a bounded XLSX/XLSM cell range with source SHA256 validation. Preserves unselected OOXML package payloads and cell styles; invalidates formula caches and requests recalculation on open. Does NOT calculate formulas. Signed workbooks, merged sheets and shared/array formula edits are refused. Supports local and explicit operator-host files."
    )]
    async fn worksheet_edit(
        &self,
        Parameters(params): Parameters<runtime::documents::WorksheetEditParams>,
    ) -> Result<rmcp::model::CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::edit_worksheet(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Rich Document PDF Render",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Render HTML/CSS, Markdown or inline SVG to PDF locally or on a configured operator host. Assets require declared names, paths and SHA256 and are referenced as asset:name. No implicit file/HTTP requests, scripts or external resources. Return render warnings and actual page count; no pixel-identity claim to a browser."
    )]
    async fn document_render(
        &self,
        Parameters(params): Parameters<runtime::documents::DocumentRenderParams>,
    ) -> Result<rmcp::model::CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::render_rich(params)
            .await
            .map_err(|e| e.to_string())
    }
    #[tool(
        title = "Worksheet Formula Recalculate",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Compute supported XLSX/XLSM dependencies offline, including static global/local names, shared formulas, bounded declared fixed arrays and 1904 calendar serials. Preserve source formula encoding and unmodified OOXML payloads; require current SHA256. Reject circular/dynamic/external/relative-name/unsupported constructs before publication. Returns calculated caches and explicit error cells, not Microsoft Excel engine identity."
    )]
    async fn worksheet_recalculate(
        &self,
        Parameters(params): Parameters<runtime::documents::WorksheetRecalculateParams>,
    ) -> Result<rmcp::model::CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::recalculate(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Recoverable Inode Patch",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Linux-only explicit same-size patch of at most 64 KiB, preserving inode/hard links/open-file identity. Requires expected version/hash, transaction ID and acknowledgement of NON-ATOMIC visibility. Durable private receipts support status/recovery. Optional special mode-bit preservation uses existing owner rights only. Not a transactional snapshot for concurrent readers; capabilities/immutable flags are refused."
    )]
    async fn binary_patch_inode(
        &self,
        Parameters(params): Parameters<runtime::binary::InodePatchParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::binary::patch_inode(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "PDF Protection and Signature Integrity",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Inspect PDF detached-CMS byte-range integrity, create AES-256 encrypted or owner-authorized decrypted copies, or append an explicitly acknowledged unsigned metadata revision. Source/output SHA256 required. Passwords are private owned files on the chosen host, never raw parameters. Original files remain unchanged. Optional trust_store_file plus SHA256 validates the chain only against caller-supplied public roots. validate_policy additionally checks DocMDP/FieldMDP revision differences offline. fill_form_copy creates a distinct incremental text-form output only with explicit roots, allow_unsigned_revision and verified form-filling permission; locked fields or invalid revisions are refused. Revocation, trusted signing time and certificate-purpose policy remain unevaluated. Existing signatures do not sign a new revision."
    )]
    async fn pdf_security(
        &self,
        Parameters(params): Parameters<runtime::documents::PdfSecurityParams>,
    ) -> Result<rmcp::model::CallToolResult, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::documents::secure_pdf(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff Prepare",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Prepare a controller-local receiver for a cooperating same-login old I/O owner. The first PID is the application leader; optional additional PIDs must be descendants. This does not open /proc fds, signal/capture processes, or steal DC sessions. Reuse the same idempotency key after uncertain acknowledgement. The returned private Unix socket is consumed by the reviewed owner-export helper; runtime restarts do not close accepted kernel pipe objects."
    )]
    async fn stream_handoff_prepare(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamPrepareParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::stream::prepare(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read the status of a controller-local cooperative stream receiver, including bound application identities, accepted owner state and retained output lengths. This never adopts a new descriptor or starts an application."
    )]
    async fn stream_handoff_status(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamRefParams>,
    ) -> Result<String, String> {
        runtime::stream::status(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff Read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read exact bounded bytes from the retained stdout or stderr archive of an accepted cooperative handoff. Uses byte offsets/base64 and SHA256; it never consumes the application's kernel pipe directly."
    )]
    async fn stream_handoff_read(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamReadParams>,
    ) -> Result<String, String> {
        runtime::stream::read(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff Write",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = false
        ),
        description = "Write up to 64 KiB of exact base64-decoded input to a previously accepted cooperative stdin pipe. request_id is mandatory: same ID/same bytes returns the prior receipt; partial or uncertain writes are never blindly replayed. This does not signal the application."
    )]
    async fn stream_handoff_write(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamWriteParams>,
    ) -> Result<String, String> {
        runtime::stream::write(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff Close Input",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Close only the runtime owner's accepted stdin-writer pipe. This may deliver EOF to the application when no other writer remains. It does not send a signal or claim termination."
    )]
    async fn stream_handoff_close(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamRefParams>,
    ) -> Result<String, String> {
        runtime::stream::close(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Stream Handoff List",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List bounded controller-local cooperative stream sessions persisted by this runtime. Use status/read for authoritative state. No remote host or descriptor source can be supplied by the caller."
    )]
    async fn stream_handoff_list(
        &self,
        Parameters(params): Parameters<runtime::stream::StreamListParams>,
    ) -> Result<String, String> {
        runtime::stream::list(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "Process Checkpoint Lifecycle",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Same-boot single-process Linux CRIU snapshots, only on administrator-pinned operator hosts. Inspect returns exact identity and resource limits. Dump stops/exits the original only after a validated private snapshot. Restore returns restored_stopped, never claims the program is running. A separate resume requires exact restored identity and acknowledge_resume. Old requests never silently relaunch; status exposes uncertain states. Internal pipes/unchanged files only; external sockets/terminals/GPU/multi-process state not supported. Uses existing sudo authority; no images or secrets returned."
    )]
    async fn process_checkpoint(
        &self,
        Parameters(params): Parameters<runtime::checkpoint::CheckpointParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::checkpoint::execute(params)
            .await
            .map_err(|e| e.to_string())
    }

    #[tool(
        title = "PTY Start",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Start a real terminal on a configured host. Operator terminals are owned by a target-account daemon, retain a full disk archive and survive controller restarts. Use an idempotency_key to reconcile uncertain launches. Target reboot does not resume a running program. Isolated-host terminals remain controller-scoped."
    )]
    async fn pty_start(
        &self,
        Parameters(params): Parameters<runtime::pty::PtyStartParams>,
    ) -> Result<String, String> {
        runtime::pty::start_pty(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "PTY Read",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Read bounded PTY output using byte cursors. By default text pages preserve complete UTF-8 characters (a tiny limit may extend up to 3 bytes); utf8_pending means an incomplete live character needs more input. Set raw_bytes=true for exact byte pages and decode bytes_hex for binary output. text_is_lossy labels invalid text; output_complete is false on capture errors. The ring reports dropped prefixes."
    )]
    async fn pty_read(
        &self,
        Parameters(params): Parameters<runtime::pty::PtyReadParams>,
    ) -> Result<String, String> {
        runtime::pty::read_pty_async(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "PTY Write",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Write exact UTF-8 bytes, including control characters, to a PTY session created by this runtime."
    )]
    async fn pty_write(
        &self,
        Parameters(params): Parameters<runtime::pty::PtyWriteParams>,
    ) -> Result<String, String> {
        runtime::pty::write_pty(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "PTY Close",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Close a runtime-created terminal. Operator mode asks its target owner to terminate the terminal child group and retains the complete archive. This does not guarantee containment of privileged or deliberately detached descendants."
    )]
    async fn pty_close(
        &self,
        Parameters(params): Parameters<runtime::pty::PtyRefParams>,
    ) -> Result<String, String> {
        runtime::pty::close_pty(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "PTY List",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "List interactive PTY sessions owned by this runtime process, optionally restricted to one configured host."
    )]
    async fn pty_list(
        &self,
        Parameters(params): Parameters<runtime::pty::PtyListParams>,
    ) -> Result<String, String> {
        runtime::pty::list_ptys_async(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Hardware Snapshot",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Return a typed, read-only hardware snapshot from a configured host: DMI/CPU/memory, hwmon temperatures and power, GPU state, power supplies and limits, NPU devices, and USB4/Thunderbolt peers."
    )]
    async fn hardware_snapshot(
        &self,
        Parameters(params): Parameters<runtime::inspect::HostParams>,
    ) -> Result<String, String> {
        runtime::inspect::hardware_snapshot(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Service Status",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Read exact systemd unit or launchd label status from a configured host. This tool never starts, stops, enables, or disables services."
    )]
    async fn service_status(
        &self,
        Parameters(params): Parameters<runtime::inspect::ServiceStatusParams>,
    ) -> Result<String, String> {
        runtime::inspect::service_status(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Network Inspect",
        annotations(
            read_only_hint = true,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = true
        ),
        description = "Read links, addresses, routes, listeners, and USB4/Thunderbolt peers from a configured host without changing network state."
    )]
    async fn network_inspect(
        &self,
        Parameters(params): Parameters<runtime::inspect::HostParams>,
    ) -> Result<String, String> {
        runtime::inspect::network_inspect(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Privileged Action",
        annotations(
            read_only_hint = false,
            destructive_hint = true,
            idempotent_hint = false,
            open_world_hint = true
        ),
        description = "Run one exact, administrator-configured sudo action on a configured host. Requires a stable idempotency_key. A lost response is indeterminate and is never automatically replayed. Arbitrary sudo commands and executable paths are rejected."
    )]
    async fn privileged_action(
        &self,
        Parameters(params): Parameters<runtime::inspect::PrivilegedActionParams>,
    ) -> Result<String, String> {
        // Optional cross-process new-effect admission. Must be configured on
        // every controller and ingress before any owner transfer is eligible.
        let _owner_admission = runtime::effect_owner_fence::admit_new_effect()
            .await
            .map_err(|error| error.to_string())?;

        runtime::inspect::privileged_action(params)
            .await
            .map_err(|error| error.to_string())
    }

    #[tool(
        title = "Working Directory",
        annotations(
            read_only_hint = false,
            destructive_hint = false,
            idempotent_hint = true,
            open_world_hint = false
        ),
        description = "Switch the working directory for later calls (`path`) or revert to the \
			session root (`reset: true`). Every tool resolves relative paths against it; do not \
			call it just to check the directory. A remote (ssh://) workdir disables `shell`."
    )]
    async fn workdir(
        &self,
        context: RequestContext<RoleServer>,
        Parameters(params): Parameters<WorkdirParams>,
    ) -> Result<String, String> {
        self.ensure_session_workdir(&context);
        let workdir = self.workdir.get_current();
        if !params.reset.unwrap_or(false) {
            if let Some(path) = params.path.as_deref() {
                enforce_runtime_path_spec(path, &workdir, false)?;
            }
        }
        let call = McpToolCall {
            tool_name: "workdir".to_string(),
            parameters: serde_json::to_value(&params).unwrap_or_default(),
            tool_id: String::new(),
            workdir,
        };
        let result = fs::execute_workdir_command(&call)
            .await
            .map_err(|e| e.to_string())?;

        // Update session workdir state based on the structured result
        match &result {
            fs::WorkdirResult::Set { current, .. } => {
                self.workdir.set_current(current.clone());
            }
            fs::WorkdirResult::Reset => {
                self.workdir.reset();
            }
            fs::WorkdirResult::Get { .. } => {}
        }

        Ok(result.to_json_string())
    }
}

/// Collapse `"type": [T, "null"]` to `T` and `anyOf: [X, {"type": "null"}]` to
/// `X` throughout a tool schema, merging the surviving branch into the parent
/// so field-level keys (description) win.
///
/// schemars emits those nullable forms for every `Option<T>` parameter. Serving
/// stacks build their tool-call grammar from `"type"` and some read it as a
/// plain string: given the array form they fall through to the string branch and
/// constrain the model to emit the argument as text — `"3"` instead of `3` —
/// which rmcp then rejects while deserializing parameters. Measured on Alibaba
/// Model Studio's Qwen path and on CoreWeave; the same weights on Parasail,
/// Chutes and DeepInfra are unaffected.
///
/// Lossless: optionality is carried by `required`. Genuine multi-branch unions
/// (the `string | integer` line endpoints) have nothing to collapse to and are
/// left alone — `parse_endpoint` accepts either form anyway.
fn strip_null_variants(value: &mut serde_json::Value) {
    match value {
        serde_json::Value::Object(obj) => {
            for nested in obj.values_mut() {
                strip_null_variants(nested);
            }

            let collapsed_type =
                obj.get_mut("type")
                    .and_then(|t| t.as_array_mut())
                    .and_then(|types| {
                        types.retain(|t| t.as_str() != Some("null"));
                        (types.len() == 1).then(|| types[0].clone())
                    });
            if let Some(single) = collapsed_type {
                obj.insert("type".to_string(), single);
            }

            for key in ["anyOf", "oneOf"] {
                let only = obj
                    .get_mut(key)
                    .and_then(|v| v.as_array_mut())
                    .and_then(|variants| {
                        variants.retain(|v| v.get("type").and_then(|t| t.as_str()) != Some("null"));
                        (variants.len() == 1).then(|| variants[0].clone())
                    });
                if let Some(serde_json::Value::Object(only)) = only {
                    obj.remove(key);
                    for (k, v) in only {
                        obj.entry(k).or_insert(v);
                    }
                }
            }
        }
        serde_json::Value::Array(items) => {
            for item in items.iter_mut() {
                strip_null_variants(item);
            }
        }
        _ => {}
    }
}

/// schemars emits keys no model acts on: `$schema`, the `format` of every integer
/// (`int64`, `uint` — `minimum` already bounds the unsigned ones) and `default: null`
/// on every optional field. Always-loaded tool definitions ride on every request, so
/// they are dropped. Keyword-aware: under `properties`/`$defs` the keys are names,
/// so a parameter called `format` or `default` survives.
fn strip_generator_noise(schema: &mut serde_json::Map<String, serde_json::Value>) {
    schema.remove("$schema");
    schema.remove("format");
    if schema
        .get("default")
        .is_some_and(serde_json::Value::is_null)
    {
        schema.remove("default");
    }
    for (key, value) in schema.iter_mut() {
        match (key.as_str(), value) {
            ("properties" | "$defs", serde_json::Value::Object(named)) => {
                for sub in named.values_mut() {
                    if let serde_json::Value::Object(sub) = sub {
                        strip_generator_noise(sub);
                    }
                }
            }
            (_, serde_json::Value::Object(sub)) => strip_generator_noise(sub),
            (_, serde_json::Value::Array(items)) => {
                for item in items {
                    if let serde_json::Value::Object(sub) = item {
                        strip_generator_noise(sub);
                    }
                }
            }
            _ => {}
        }
    }
}

/// 2026-07-28 makes `ttlMs` and `cacheScope` required on list and read results;
/// older protocol versions don't define them. rmcp's generated `list_tools` sets
/// them, so the overrides below must too — a strict 2026-07-28 client (Claude
/// Code's `server/discover` runtime) rejects the result and loads no tools at all.
fn supports_cache_hints(context: &RequestContext<RoleServer>) -> bool {
    context
        .protocol_version()
        .is_some_and(|version| version >= ProtocolVersion::V_2026_07_28)
}

#[tool_handler(router = Self::tool_router())]
impl ServerHandler for OctofsServer {
    async fn call_tool(
        &self,
        request: CallToolRequestParams,
        context: RequestContext<RoleServer>,
    ) -> Result<CallToolResponse, ErrorData> {
        use runtime::request_audit::AuditCompletion;
        let cancelled = context.ct.clone();
        let router = Self::tool_router();
        let enabled = runtime::config::maybe_runtime_config().is_some();
        let known = router.get(request.name.as_ref());
        let visible = known.is_some()
            && if enabled {
                request.name.as_ref() != "shell"
            } else {
                !RUNTIME_TOOL_NAMES.contains(&request.name.as_ref())
            };
        let readonly = known
            .and_then(|tool| tool.annotations.as_ref())
            .and_then(|hints| hints.read_only_hint)
            == Some(true);
        let canonical = known.map_or("_unknown_tool", |tool| tool.name.as_ref());
        // Observation must not change its own totals or keep invalidating the
        // archive index. Only exact canonical metadata routes omit admission.
        let metadata_observer = matches!(
            canonical,
            "request_history" | "request_archive" | "usage_stats"
        );
        let ticket = if enabled && !metadata_observer {
            let scope = self
                .owner_binding
                .resolve(&context, self.search_owner.as_ref().as_deref())
                .map_err(|_| {
                    ErrorData::internal_error(
                        "request authority unavailable; dispatch refused",
                        None,
                    )
                })?;
            Some(
                runtime::request_audit::begin_with_read(
                    scope.owner(),
                    canonical,
                    if matches!(canonical, "request_status" | "request_result") {
                        match request
                            .arguments
                            .as_ref()
                            .and_then(|a| a.get("request_id"))
                            .and_then(serde_json::Value::as_str)
                        {
                            Some(id) => {
                                runtime::request_async::audit_read_target(scope.owner(), id)
                                    .await
                                    .map_err(|_| {
                                        ErrorData::invalid_params(
                                            "request unavailable to this scope or current policy",
                                            None,
                                        )
                                    })?
                            }
                            None => None,
                        }
                    } else {
                        None
                    },
                )
                .await
                .map_err(|_| {
                    ErrorData::internal_error("request audit unavailable; dispatch refused", None)
                })?,
            )
        } else {
            None
        };
        let result_intent = if let Some(ticket) = ticket
            .as_ref()
            .filter(|t| runtime::request_results::eligible(&t.identity().tool_name))
        {
            match runtime::request_results::admit(ticket.identity()).await {
                Ok(intent) => Some(intent),
                Err(_) => {
                    let mut result = Err(ErrorData::internal_error(
                        "result admission unavailable; tool was not dispatched",
                        None,
                    ));
                    runtime::request_results::attach_identity(&mut result, ticket.request_id());
                    runtime::request_results::attach_ack(
                        &mut result,
                        "durability_unknown_not_dispatched",
                        false,
                    );
                    return result;
                }
            }
        } else {
            None
        };
        let mut result = if visible {
            let call = rmcp::handler::server::tool::ToolCallContext::new(self, request, context);
            router.call(call).await
        } else {
            Err(ErrorData::invalid_params(
                "tool not found in this runtime mode",
                None,
            ))
        };
        if let Some(ticket) = ticket {
            let id = ticket.request_id().to_owned();
            let tool = ticket.identity().tool_name;
            let expose_id = runtime::request_results::exposes_identity(&tool);
            if expose_id {
                runtime::request_results::attach_identity(&mut result, &id);
                runtime::request_results::reserve_final_wire(&mut result, &tool, &id);
            }
            let completion = match &result {
                _ if cancelled.is_cancelled() => AuditCompletion::Unknown,
                Ok(CallToolResponse::Complete(value)) if !value.is_error.unwrap_or(false) => {
                    AuditCompletion::Completed
                }
                _ if !visible || readonly => AuditCompletion::Failed,
                _ => AuditCompletion::Unknown,
            };
            let retained = if let Some(intent) = result_intent {
                let response = match &result {
                    Ok(CallToolResponse::Complete(value))
                        if !cancelled.is_cancelled() && !value.is_error.unwrap_or(false) =>
                    {
                        Some(value.clone())
                    }
                    _ => None,
                };
                runtime::request_results::complete(intent, response)
                    .await
                    .unwrap_or("durability_unknown")
            } else {
                "not_retained_policy"
            };
            let audit_durable = runtime::request_audit::finish(ticket, completion)
                .await
                .is_ok();
            if !audit_durable {
                warn!("request audit completion unavailable; dispatch result preserved; no automatic retry");
            }
            if expose_id {
                runtime::request_results::attach_ack(&mut result, retained, audit_durable);
            }
        }
        result
    }

    fn get_info(&self) -> ServerConfig {
        ServerConfig::new(
            // Resources (read/list) advertise automatically promoted shell jobs
            // as handles. `subscribe` is advertised because resource updates are
            // deliverable both ways: on a `subscriptions/listen` stream (the
            // 2026-07-28 contract path, see `listen` below) and as the
            // unsolicited push legacy clients expect (the `shell` notifier's
            // fallback path). `claude/channel` lets Claude Code sessions that
            // enabled octofs as a channel receive job exits (see
            // `notify_claude_channel`).
            ServerCapabilities::builder()
                .enable_experimental_with(ExperimentalCapabilities::from([(
                    CLAUDE_CHANNEL_CAPABILITY.to_string(),
                    JsonObject::new(),
                )]))
                .enable_tools()
                .enable_resources()
                .enable_resources_subscribe()
                .build(),
        )
        .with_server_info(Implementation::from_build_env())
        .with_protocol_version(ProtocolVersion::V_2026_07_28)
        .with_instructions(
            "Filesystem tools. File lines render as `N:hh|content`; `N:hh` is the line id edit \
				 tools target, and edit results are diffs with fresh ids, so edits chain without \
				 re-viewing files. Reuse returned content and ids; read complete relevant blocks, \
				 then act on them. Each response costs a round trip: first decide what you need \
				 next, then request every call that doesn't depend on another's result in that one \
				 response."
                .to_string(),
        )
    }

    async fn list_tools(
        &self,
        _request: Option<PaginatedRequestParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<ListToolsResult, ErrorData> {
        let runtime_enabled = runtime::config::maybe_runtime_config().is_some();
        let tools = Self::tool_router()
            .list_all()
            .into_iter()
            .filter(|tool| {
                if tool.name.starts_with("rea_static_")
                    && runtime::config::maybe_runtime_config()
                        .is_none_or(|c| c.rea_static_profiles.is_empty())
                {
                    return false;
                }
                if WEIGHT_WORKER_TOOL_NAMES.contains(&tool.name.as_ref())
                    && runtime::config::maybe_runtime_config()
                        .is_none_or(|c| c.weight_workers.is_empty())
                {
                    return false;
                }
                if runtime_enabled {
                    tool.name.as_ref() != "shell"
                } else {
                    !RUNTIME_TOOL_NAMES.contains(&tool.name.as_ref())
                }
            })
            .map(|mut tool| {
                let mut schema = tool.input_schema.as_ref().clone();
                for value in schema.values_mut() {
                    strip_null_variants(value);
                }
                strip_generator_noise(&mut schema);
                tool.input_schema = Arc::new(schema);
                tool
            })
            .collect();
        let result = ListToolsResult::with_all_items(tools);
        if !supports_cache_hints(&context) {
            return Ok(result);
        }
        // ttl 0 matches rmcp's generated handler; the list is identical for every caller.
        Ok(result.with_ttl_ms(0).with_cache_scope(CacheScope::Public))
    }

    // Background shell jobs are surfaced as resources: each promoted command is
    // `octofs://jobs/<id>`, readable for its status and output tail. On exit the
    // job's wait task emits `resources/updated` for that URI (see the `shell`
    // handler's notifier), so a client learns a build finished without polling.
    async fn list_resources(
        &self,
        _request: Option<PaginatedRequestParams>,
        context: RequestContext<RoleServer>,
    ) -> Result<ListResourcesResult, ErrorData> {
        let resources = fs::background::list()
            .into_iter()
            .map(|job| {
                let state = match job.status() {
                    fs::background::JobStatus::Running => "running",
                    fs::background::JobStatus::Exited(_) => "finished",
                };
                Resource::new(
                    fs::background::resource_uri(&job.id),
                    format!("background shell job ({state}): {}", job.command),
                )
            })
            .collect();
        let result = ListResourcesResult::with_all_items(resources);
        if !supports_cache_hints(&context) {
            return Ok(result);
        }
        // Jobs come and go and belong to this session: never fresh, never shared.
        Ok(result.with_ttl_ms(0).with_cache_scope(CacheScope::Private))
    }

    async fn read_resource(
        &self,
        request: ReadResourceRequestParams,
        context: RequestContext<RoleServer>,
    ) -> Result<ReadResourceResponse, ErrorData> {
        let uri = request.uri;
        let id = fs::background::job_id_from_uri(&uri)
            .ok_or_else(|| ErrorData::resource_not_found(format!("Not a job URI: {uri}"), None))?;
        let body = fs::background::resource_text(id).ok_or_else(|| {
            ErrorData::resource_not_found(format!("No such background job: {uri}"), None)
        })?;
        let result = ReadResourceResult::new(vec![ResourceContents::text(body, uri)]);
        if !supports_cache_hints(&context) {
            return Ok(result.into());
        }
        // A running job's tail changes between reads, and it is this session's job.
        Ok(result
            .with_ttl_ms(0)
            .with_cache_scope(CacheScope::Private)
            .into())
    }

    // 2026-07-28 change notifications are opt-in: the client opens a
    // `subscriptions/listen` stream filtered to what it wants, and the SDK
    // acknowledges the accepted subset before `listen` runs. Accept whatever
    // the client asked for — the SDK intersects it with the capabilities
    // advertised in `get_info` (resources.subscribe gates URI subscriptions).
    fn accepted_subscription_filter(
        &self,
        requested: &SubscriptionFilter,
    ) -> Option<SubscriptionFilter> {
        Some(requested.clone())
    }

    // Keep the sink registered for the life of the stream so background-job
    // completion can be delivered on it. `cancelled` resolves on client
    // cancellation, transport close, or graceful teardown — however the
    // stream ends, the sink is removed. A sink whose stream died between
    // registration and delivery self-reports as closed on send.
    async fn listen(&self, context: SubscriptionContext) -> Result<(), ErrorData> {
        let sink = context.sink().clone();
        let id = sink.id().clone();
        let uris = sink
            .accepted()
            .resource_subscriptions
            .clone()
            .unwrap_or_default();
        self.subscriptions.register(sink.clone());

        // Registration happens before this check. If the job exits concurrently,
        // either its completion path sees this sink or this replay sees the exited
        // state (possibly both, which is safe for a change notification).
        for uri in uris.into_iter().filter(|uri| background_job_finished(uri)) {
            if let Err(error) = sink.notify_resource_updated(uri.clone()).await {
                debug!("late subscription replay for {uri} failed: {error}");
                self.subscriptions.unregister(&id);
                notify_peer_resource_updated(&context.request_context().peer, &uri).await;
            }
        }
        context.cancelled().await;
        self.subscriptions.unregister(&id);
        Ok(())
    }

    // Legacy (pre-2026-07-28) clients that see `subscribe` advertised may run
    // the `resources/subscribe` handshake. Normal delivery is the unsolicited
    // push sent on job exit. If that happened before this subscription arrived,
    // replay it now from the retained job state.
    async fn subscribe(
        &self,
        request: SubscribeRequestParams,
        context: RequestContext<RoleServer>,
    ) -> Result<(), ErrorData> {
        if background_job_finished(&request.uri) {
            notify_peer_resource_updated(&context.peer, &request.uri).await;
        }
        Ok(())
    }

    async fn unsubscribe(
        &self,
        _request: UnsubscribeRequestParams,
        _context: RequestContext<RoleServer>,
    ) -> Result<(), ErrorData> {
        Ok(())
    }

    // The default `initialize` (legacy clients) and `discover` (2026-07-28
    // clients) implementations handle version negotiation; the session
    // workdir from client capabilities is applied per-request in
    // `ensure_session_workdir`, which covers both eras.
}

#[cfg(test)]
#[path = "server_tests.rs"]
mod server_tests;

/// Drain this request's hints and append them to the tool result.
/// Called after tool execution (inside the request scope) to surface guidance to the LLM.
fn append_hints(mut result: String) -> String {
    let hints = request_ctx::drain_hints();
    if !hints.is_empty() {
        result.push_str("\n\n");
        for hint in hints {
            result.push_str("⚠️ ");
            result.push_str(&hint);
            result.push('\n');
        }
    }
    result
}
// ── Tool parameter schemas ─────────────────────────────────────────────────────

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct ViewParams {
    /// File or directory. `a|b` searches several roots with `content` (max 32); several
    /// files take parallel view calls. Remote: ssh://[user@]host[:port]/path (host may be an
    /// ~/.ssh/config alias; `ssh://host` or `ssh://host/~/dir` is the login home).
    pub path: String,
    /// First line (inclusive): line id or integer (negative counts from the end, -1 = last).
    /// Default: line 1.
    #[serde(default)]
    #[schemars(schema_with = "line_endpoint_schema")]
    pub start: Option<serde_json::Value>,
    /// Last line (inclusive): line id or integer (negative counts from the end). Default: end
    /// of file; omit both `start` and `end` for the whole file.
    #[serde(default)]
    #[schemars(schema_with = "line_endpoint_schema")]
    pub end: Option<serde_json::Value>,
    /// Ripgrep -g globs bounding listings and searches: without `/` a name at any depth,
    /// with `/` the relative path; `*`, `**`, `?`, `[abc]`, `{rs,toml}`, leading `!`; `|`
    /// joins ordered globs (later wins), e.g. `**/*.rs|!target/**`. Applied after
    /// gitignore/hidden filtering; one line, max 4096 bytes, 64 globs.
    #[serde(default)]
    pub pattern: Option<String>,
    /// Locate code: searches the whole file/tree (`start`/`end` ignored) for a literal
    /// substring, or a Rust regex with `regex: true` (`(?i)` case-insensitive; alternation for
    /// related terms).
    #[serde(default)]
    pub content: Option<String>,
    /// Treat `content` as a regex. Default: false.
    #[serde(default)]
    pub regex: Option<bool>,
    /// Directory depth bound. Default: unlimited, except a bare remote listing (no
    /// `pattern`/`content`) stops at the root entries. Searches walk the whole tree.
    #[serde(default)]
    pub max_depth: Option<usize>,
    /// Include dotfiles and dot-directories.
    #[serde(default)]
    pub include_hidden: Option<bool>,
    /// Lines around each `content` match. Default: 0.
    #[serde(default)]
    pub context: Option<usize>,
    /// Force the complete file when re-viewing a whole file (normally only changed hunks),
    /// e.g. after losing earlier context. No effect on ranges or searches; output limits
    /// unchanged.
    #[serde(default)]
    pub full: Option<bool>,
}

/// JSON schema for a single line endpoint (`start`/`end`/`append_line`/op `start`/`end`).
///
/// One shape everywhere: a line id string "N:hh" copied from view output (verified
/// against the file before edits), or a plain integer line number where positions are
/// allowed (view ranges, insert anchors 0/-1). `anyOf` (not `oneOf`) is used because
/// it has strictly wider cross-stack support.
fn line_endpoint_schema(_gen: &mut schemars::SchemaGenerator) -> schemars::Schema {
    let schema = serde_json::json!({
        "description": "Line id \"N:hh\" from view/edit output, or an integer line number (negative counts from the end). Edit targets require ids.",
        "anyOf": [
            { "type": "string" },
            { "type": "integer", "format": "int64" }
        ],
        "examples": ["12:a3", -1]
    });
    serde_json::from_value(schema).expect("static schema is valid JSON")
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum TextEditorCommand {
    Create,
    StrReplace,
    Delete,
    UndoEdit,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum TextFileWriteMode {
    Create,
    Replace,
    Append,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(deny_unknown_fields)]
pub struct TextFileWriteParams {
    /// Controller-local target path under an explicitly configured workspace.
    pub path: String,
    /// Explicit create, replace or append semantics.
    pub mode: TextFileWriteMode,
    /// UTF-8 input up to 64 KiB. Repeated unknown-outcome writes must not be blindly retried.
    pub content: String,
    /// 'absent' for create; lowercase 64-hex original SHA256 for replace or append.
    pub expected_sha256: String,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct DirectoryCreateParams {
    /// Directory path in the configured local controller workspace. Remote paths are refused.
    pub path: String,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct DirectoryMoveParams {
    /// Existing controller-local workspace directory, never a symlink or file.
    pub source: String,
    /// Absent target directory path with an existing authorized parent.
    pub destination: String,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct FileMoveParams {
    /// Existing local ordinary file to move, never a symlink or directory.
    pub source: String,
    /// Absent destination path with an existing non-symlink parent directory.
    pub destination: String,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct TextEditorParams {
    /// Operation to perform.
    pub command: TextEditorCommand,
    /// File path (ssh://user@host:port/path for remote).
    pub path: String,
    /// Content for `create`.
    #[serde(default)]
    pub content: Option<String>,
    /// `str_replace`: exact text to find (required).
    #[serde(default)]
    pub old_text: Option<String>,
    /// `str_replace`: replacement text (required).
    #[serde(default)]
    pub new_text: Option<String>,
    /// `str_replace`: replace every occurrence (rename-style). Default: false.
    #[serde(default)]
    pub replace_all: Option<bool>,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
#[serde(rename_all = "snake_case")]
pub enum BatchEditOperationType {
    Insert,
    Replace,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct BatchEditOperation {
    /// `insert` (after `start`) or `replace` (`start`..`end`).
    pub operation: BatchEditOperationType,
    /// Line id in the ORIGINAL file: first line to replace, or the anchor to insert after
    /// (for `insert` also the integers 0 = file start, -1 = after the last line).
    #[schemars(schema_with = "line_endpoint_schema")]
    pub start: serde_json::Value,
    /// `replace` only: last line to replace (inclusive), as a line id. Default: `start`.
    #[serde(default)]
    #[schemars(schema_with = "line_endpoint_schema")]
    pub end: Option<serde_json::Value>,
    /// Raw text to insert or replace with, no line-id prefixes.
    #[serde(deserialize_with = "string_or_lines")]
    pub content: String,
}

/// Accept content as a string or as a list of lines. A list names exactly one
/// block of text, so joining it beats rejecting the call and being re-sent the
/// same edit as a string.
fn string_or_lines<'de, D>(deserializer: D) -> Result<String, D::Error>
where
    D: serde::Deserializer<'de>,
{
    match serde_json::Value::deserialize(deserializer)? {
        serde_json::Value::String(s) => Ok(s),
        serde_json::Value::Array(items) => items
            .iter()
            .map(|item| match item {
                serde_json::Value::String(s) => Ok(s.as_str()),
                other => Err(serde::de::Error::custom(format!(
                    "content list must hold strings, found {other}"
                ))),
            })
            .collect::<Result<Vec<_>, _>>()
            .map(|lines| lines.join("\n")),
        other => Err(serde::de::Error::custom(format!(
            "content must be a string or a list of lines, found {other}"
        ))),
    }
}

#[derive(Debug, Clone, Serialize, schemars::JsonSchema)]
pub struct BatchEditParams {
    /// File to edit (ssh://user@host:port/path for remote).
    pub path: String,
    /// Operations on this one file (max 50).
    #[schemars(length(max = 50))]
    pub operations: Vec<BatchEditOperation>,
}

/// The tool edits one file, so callers sometimes carry `path` on each operation
/// instead of at the top level. When every operation names the same file that is
/// the file to edit, so it is hoisted rather than refused; disagreeing paths stay
/// an error because no single target is named.
impl<'de> Deserialize<'de> for BatchEditParams {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: serde::Deserializer<'de>,
    {
        #[derive(Deserialize)]
        struct Raw {
            #[serde(default)]
            path: Option<String>,
            operations: Vec<serde_json::Value>,
        }

        let mut raw = Raw::deserialize(deserializer)?;
        let mut per_op: Vec<String> = Vec::new();
        for op in &mut raw.operations {
            if let Some(obj) = op.as_object_mut() {
                if let Some(serde_json::Value::String(p)) = obj.remove("path") {
                    per_op.push(p);
                }
            }
        }

        let path = match raw.path {
            Some(p) => p,
            None => {
                let mut unique: Vec<&String> = Vec::new();
                for p in &per_op {
                    if !unique.contains(&p) {
                        unique.push(p);
                    }
                }
                match unique.as_slice() {
                    [only] => (*only).clone(),
                    [] => return Err(serde::de::Error::missing_field("path")),
                    _ => return Err(serde::de::Error::custom(
                        "batch_edit edits a single file, but the operations name different paths; \
							 issue one batch_edit per file",
                    )),
                }
            }
        };

        let operations = raw
            .operations
            .into_iter()
            .map(serde_json::from_value::<BatchEditOperation>)
            .collect::<Result<Vec<_>, _>>()
            .map_err(serde::de::Error::custom)?;

        Ok(BatchEditParams { path, operations })
    }
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct ExtractLinesParams {
    /// Source file (ssh://user@host:port/path for remote).
    pub from_path: String,
    /// First line to copy (inclusive): integer or line id (verified against the source).
    #[schemars(schema_with = "line_endpoint_schema")]
    pub from_start: serde_json::Value,
    /// Last line to copy (inclusive): integer or line id. Default: `from_start`.
    #[serde(default)]
    #[schemars(schema_with = "line_endpoint_schema")]
    pub from_end: Option<serde_json::Value>,
    /// Target file the lines are appended to (ssh://user@host:port/path for remote).
    pub append_path: String,
    /// Where to append in the target: 0 = beginning, -1 = end, N = after line N, or a line
    /// id (verified against the target).
    #[schemars(schema_with = "line_endpoint_schema")]
    pub append_line: serde_json::Value,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct ShellParams {
    /// Command line for `sh -c`; use non-interactive flags (`-y`, `--no-pager`, `CI=1`) for
    /// anything that might prompt.
    pub command: String,
}

#[derive(Debug, Clone, Deserialize, Serialize, schemars::JsonSchema)]
pub struct WorkdirParams {
    /// Directory to switch into, absolute or relative to the current workdir; required unless
    /// `reset`. Not `"."` (a no-op). Remote: ssh://user@host:port/path; `ssh://host` or
    /// `ssh://host/~/dir` is the login home.
    #[serde(default)]
    pub path: Option<String>,
    /// Revert to the session root.
    #[serde(default)]
    pub reset: Option<bool>,
}

// ── Server implementation ───────────────────────────────────────────────────────
