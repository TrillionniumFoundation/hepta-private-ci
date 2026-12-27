use std::error::Error as StdError;
#[cfg(not(windows))]
use std::fs::OpenOptions;
#[cfg(not(windows))]
use std::io::Write;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::SystemTime;
use std::time::UNIX_EPOCH;

use codex_hepta_matrix_protocol::MatrixEventId;
use codex_hepta_matrix_store::MatrixDurableStore;
use codex_hepta_matrix_store::MatrixSyncCheckpoint;
use codex_hepta_matrix_store::OutboxRecord;
use codex_hepta_paths::HeptaAgentLayout;
use matrix_sdk::Client;
use matrix_sdk::Error as MatrixSdkTransportError;
use matrix_sdk::HttpError;
use matrix_sdk::config::SyncSettings;
use matrix_sdk::config::SyncToken;
use matrix_sdk::ruma::OwnedRoomId;
use matrix_sdk::ruma::OwnedTransactionId;
use matrix_sdk::ruma::UInt;
use matrix_sdk::ruma::api::client::filter::FilterDefinition;
use matrix_sdk::ruma::api::client::sync::sync_events::v3::Filter;
use matrix_sdk::ruma::api::error::ErrorKind;
use matrix_sdk::ruma::api::error::RetryAfter;
use matrix_sdk::store::StateStoreDataKey;
use serde_json::Value;
use tokio_util::sync::CancellationToken;
use url::Url;

#[cfg(not(windows))]
use super::MATRIX_SESSION_MAX_BYTES;
use crate::MatrixIngress;
use crate::MatrixOutboundIdentity;
use crate::MatrixOutboundTransport;
use crate::MatrixRawSendSeal;
use crate::MatrixSdkPaths;
use crate::MatrixSendFuture;
use crate::MatrixSession;
use crate::MatrixSidecarConfig;
use crate::MatrixSidecarConfigError;
use crate::MatrixTransportError;
use crate::sync::MatrixSyncComposer;

const MATRIX_ROOM_MESSAGE_EVENT_TYPE: &str = "m.room.message";
const MATRIX_ROOM_ENCRYPTED_EVENT_TYPE: &str = "m.room.encrypted";
// A Matrix companion must either reach its homeserver quickly or return to
// Supervisor for its bounded, generation-fenced retry schedule. Matrix SDK
// startup paths may otherwise consume several transport attempts and their
// individual timeouts before matrixd can bind its control socket.
const MATRIX_STARTUP_REQUEST_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(5);
// Preserve the original five-second bound for each local client build and
// authentication phase. One absolute startup deadline also covers initialization,
// authentication and any fresh-client fallback.
const MATRIX_STARTUP_TIMEOUT: std::time::Duration = std::time::Duration::from_secs(20);
const MATRIX_MIN_SUCCESSFUL_SYNC_INTERVAL: std::time::Duration =
    std::time::Duration::from_millis(/*millis*/ 100);

#[cfg(windows)]
type SessionOwner = std::sync::Arc<crate::sdk_session_windows::RetainedSessionStore>;
#[cfg(not(windows))]
type SessionOwner = std::path::PathBuf;

pub struct MatrixSdkClient {
    client: Client,
    config: MatrixSidecarConfig,
    paths: MatrixSdkPaths,
    session: SessionOwner,
    sync_fenced: AtomicBool,
    #[cfg(feature = "qualification-failpoints")]
    qualification_sync_gate: crate::qualification::SyncAcknowledgementGate,
}

impl MatrixSdkClient {
    pub async fn restore(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        session: MatrixSession,
        store_passphrase: Option<&str>,
    ) -> Result<Self, MatrixSdkError> {
        verify_session_identity(&config, &session)?;
        let startup_deadline = tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT;
        let build_deadline =
            startup_deadline.min(tokio::time::Instant::now() + MATRIX_STARTUP_REQUEST_TIMEOUT);
        let sidecar = Self::build_until(layout, config, store_passphrase, build_deadline).await?;
        Self::authenticate_until(
            startup_deadline,
            sidecar.client.restore_session(session.clone()),
        )
        .await?;
        persist_session(&sidecar.session, &session)?;
        sidecar.finish_startup(startup_deadline)?;
        Ok(sidecar)
    }

    pub async fn login_password(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        password: &str,
        store_passphrase: Option<&str>,
        device_display_name: Option<&str>,
    ) -> Result<(Self, MatrixSession), MatrixSdkError> {
        Self::login_password_until(
            layout,
            config,
            password,
            store_passphrase,
            device_display_name,
            tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT,
        )
        .await
    }

    async fn login_password_until(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        password: &str,
        store_passphrase: Option<&str>,
        device_display_name: Option<&str>,
        startup_deadline: tokio::time::Instant,
    ) -> Result<(Self, MatrixSession), MatrixSdkError> {
        let build_deadline =
            startup_deadline.min(tokio::time::Instant::now() + MATRIX_STARTUP_REQUEST_TIMEOUT);
        let sidecar = Self::build_until(layout, config, store_passphrase, build_deadline).await?;
        let mut login = sidecar
            .client
            .matrix_auth()
            .login_username(sidecar.config.binding.expected_mxid.as_str(), password)
            .device_id(sidecar.config.binding.expected_device_id.as_str())
            .request_refresh_token();
        if let Some(display_name) = device_display_name {
            login = login.initial_device_display_name(display_name);
        }
        // `LoginBuilder::send` replaces the client's request config with the
        // SDK's own three-attempt policy (whose individual timeout defaults
        // to 30s).  Bound the whole startup login so an offline replacement
        // returns to Supervisor instead of occupying the health window.
        let response = Self::authenticate_until(startup_deadline, login.send()).await?;
        let session = MatrixSession::from(&response);
        verify_session_identity(&sidecar.config, &session)?;
        persist_session(&sidecar.session, &session)?;
        sidecar.finish_startup(startup_deadline)?;
        Ok((sidecar, session))
    }

    /// Restore the exact per-Agent Matrix session without contacting the
    /// homeserver when a previous login has already succeeded.  A failed
    /// local restore is isolated to that client instance; the fallback login
    /// builds a fresh client so a partially activated SDK session can never be
    /// reused after an error.
    pub async fn login_or_restore(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        password: &str,
        store_passphrase: Option<&str>,
        device_display_name: Option<&str>,
    ) -> Result<(Self, MatrixSession), MatrixSdkError> {
        let startup_deadline = tokio::time::Instant::now() + MATRIX_STARTUP_TIMEOUT;
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        #[cfg(test)]
        startup_diagnostics::event("login_or_restore", diagnostic_started, "start");
        let build_deadline =
            startup_deadline.min(tokio::time::Instant::now() + MATRIX_STARTUP_REQUEST_TIMEOUT);
        let sidecar =
            Self::build_until(layout, config.clone(), store_passphrase, build_deadline).await?;
        #[cfg(test)]
        startup_diagnostics::event("login_or_restore_build", diagnostic_started, "ready");

        if let Some(session) = load_session(&sidecar.session)? {
            #[cfg(test)]
            startup_diagnostics::event("login_or_restore_session", diagnostic_started, "present");
            verify_session_identity(&sidecar.config, &session)?;
            let restore = Self::authenticate_until(
                startup_deadline,
                sidecar.client.restore_session(session.clone()),
            )
            .await;
            #[cfg(test)]
            startup_diagnostics::event(
                "login_or_restore_authenticate",
                diagnostic_started,
                if restore.is_ok() { "ready" } else { "rejected" },
            );
            if restore.is_ok() {
                sidecar.finish_startup(startup_deadline)?;
                #[cfg(test)]
                startup_diagnostics::event("login_or_restore", diagnostic_started, "complete");
                return Ok((sidecar, session));
            }
        }

        #[cfg(test)]
        startup_diagnostics::event(
            "login_or_restore",
            diagnostic_started,
            "fresh_client_fallback",
        );
        drop(sidecar);
        Self::login_password_until(
            layout,
            config,
            password,
            store_passphrase,
            device_display_name,
            startup_deadline,
        )
        .await
    }

    fn finish_startup(&self, startup_deadline: tokio::time::Instant) -> Result<(), MatrixSdkError> {
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        #[cfg(test)]
        startup_diagnostics::event("finish_startup", diagnostic_started, "start");
        // Local persistence can finish after its deadline. Reject an expired
        // client before exposing it to sync/send callers. SDK 0.20 initializes
        // its event cache during build; completed store writes are not rolled back.
        if tokio::time::Instant::now() >= startup_deadline {
            #[cfg(test)]
            startup_diagnostics::event(
                "finish_startup",
                diagnostic_started,
                "expired_before_activation",
            );
            return Err(MatrixSdkError::Initialization);
        }
        self.verify_authenticated_identity()?;
        #[cfg(test)]
        startup_diagnostics::event("finish_startup_identity", diagnostic_started, "ready");
        #[cfg(test)]
        startup_diagnostics::event("finish_startup_event_cache", diagnostic_started, "start");
        self.require_event_cache()?;
        #[cfg(test)]
        startup_diagnostics::event("finish_startup_event_cache", diagnostic_started, "ready");
        if tokio::time::Instant::now() >= startup_deadline {
            #[cfg(test)]
            startup_diagnostics::event(
                "finish_startup",
                diagnostic_started,
                "expired_after_activation",
            );
            return Err(MatrixSdkError::Initialization);
        }
        #[cfg(test)]
        startup_diagnostics::event("finish_startup", diagnostic_started, "complete");
        Ok(())
    }

    async fn build_until(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        store_passphrase: Option<&str>,
        startup_deadline: tokio::time::Instant,
    ) -> Result<Self, MatrixSdkError> {
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        #[cfg(test)]
        startup_diagnostics::event("build_until", diagnostic_started, "start");
        if tokio::time::Instant::now() >= startup_deadline {
            #[cfg(test)]
            startup_diagnostics::event("build_until", diagnostic_started, "expired_before_poll");
            return Err(MatrixSdkError::Initialization);
        }
        let sidecar = tokio::time::timeout_at(
            startup_deadline,
            Self::build(layout, config, store_passphrase),
        )
        .await
        .map_err(|_| {
            #[cfg(test)]
            startup_diagnostics::event("build_until", diagnostic_started, "timer_elapsed");
            MatrixSdkError::Initialization
        })??;
        #[cfg(test)]
        startup_diagnostics::event("build_until", diagnostic_started, "inner_ready");
        // A synchronous KDF can finish a poll after the timer expires. Reject
        // that result before activating a session or starting a fresh request.
        if tokio::time::Instant::now() >= startup_deadline {
            #[cfg(test)]
            startup_diagnostics::event("build_until", diagnostic_started, "ready_after_deadline");
            return Err(MatrixSdkError::Initialization);
        }
        #[cfg(test)]
        startup_diagnostics::event("build_until", diagnostic_started, "complete");
        Ok(sidecar)
    }

    async fn authenticate_until<T, E>(
        startup_deadline: tokio::time::Instant,
        request: impl std::future::Future<Output = Result<T, E>>,
    ) -> Result<T, MatrixSdkError> {
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        let now = tokio::time::Instant::now();
        if now >= startup_deadline {
            #[cfg(test)]
            startup_diagnostics::event(
                "authenticate_until",
                diagnostic_started,
                "expired_before_poll",
            );
            return Err(MatrixSdkError::Authentication);
        }
        let request_deadline = startup_deadline.min(now + MATRIX_STARTUP_REQUEST_TIMEOUT);
        #[cfg(test)]
        startup_diagnostics::event("authenticate_until", diagnostic_started, "start");
        let response = tokio::time::timeout_at(request_deadline, request)
            .await
            .map_err(|_| {
                #[cfg(test)]
                startup_diagnostics::event(
                    "authenticate_until",
                    diagnostic_started,
                    "timer_elapsed",
                );
                MatrixSdkError::Authentication
            })?
            .map_err(|_| {
                #[cfg(test)]
                startup_diagnostics::event(
                    "authenticate_until",
                    diagnostic_started,
                    "request_error",
                );
                MatrixSdkError::Authentication
            })?;
        if tokio::time::Instant::now() >= request_deadline {
            #[cfg(test)]
            startup_diagnostics::event(
                "authenticate_until",
                diagnostic_started,
                "ready_after_deadline",
            );
            return Err(MatrixSdkError::Authentication);
        }
        #[cfg(test)]
        startup_diagnostics::event("authenticate_until", diagnostic_started, "complete");
        Ok(response)
    }

    async fn build(
        layout: &HeptaAgentLayout,
        config: MatrixSidecarConfig,
        store_passphrase: Option<&str>,
    ) -> Result<Self, MatrixSdkError> {
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        #[cfg(test)]
        startup_diagnostics::event("build", diagnostic_started, "start");
        #[cfg(windows)]
        let (paths, session) = MatrixSdkPaths::prepare_retained(layout, &config)?;
        #[cfg(windows)]
        let session = std::sync::Arc::new(session);
        #[cfg(not(windows))]
        let paths = MatrixSdkPaths::prepare(layout, &config)?;
        #[cfg(not(windows))]
        let session = paths.session().to_path_buf();
        #[cfg(test)]
        startup_diagnostics::event("build_paths", diagnostic_started, "ready");
        #[cfg(test)]
        startup_diagnostics::event("build_client", diagnostic_started, "start");
        let client = Client::builder()
            .homeserver_url(config.binding.homeserver.as_str())
            .sqlite_store_with_cache_path(paths.state(), paths.cache(), store_passphrase)
            .with_event_cache(/*enable*/ true)
            .handle_refresh_tokens()
            .build()
            .await
            .map_err(|error| {
                #[cfg(test)]
                startup_diagnostics::event(
                    "build_client",
                    diagnostic_started,
                    startup_diagnostics::client_error_class(&error),
                );
                #[cfg(not(test))]
                let _ = error;
                MatrixSdkError::Initialization
            })?;
        #[cfg(test)]
        startup_diagnostics::event("build_client", diagnostic_started, "ready");
        // The SDK's own sync token is only an optimization for its normal
        // sync loop.  Hepta persists the authoritative cursor in its durable
        // inbox store and always supplies that cursor explicitly.  Clear a
        // stale SDK token before session activation so a process restart
        // cannot discard a replay whose `next_batch` happens to equal the
        // SDK token that was persisted before the prior inbox commit.
        client
            .state_store()
            .remove_kv_data(StateStoreDataKey::SyncToken)
            .await
            .map_err(|_| {
                #[cfg(test)]
                startup_diagnostics::event(
                    "build_remove_sync_token",
                    diagnostic_started,
                    "store_error",
                );
                MatrixSdkError::Initialization
            })?;
        #[cfg(test)]
        startup_diagnostics::event("build_remove_sync_token", diagnostic_started, "ready");
        // Refresh callbacks retain this exact owner after wrapper/Client clones.
        let save_session_owner = session.clone();
        let reload_session_owner = session.clone();
        client
            .set_session_callbacks(
                Box::new(move |_client| {
                    let session = load_session(&reload_session_owner)
                        .map_err(|error| {
                            Box::new(error) as Box<dyn std::error::Error + Send + Sync>
                        })?
                        .ok_or_else(|| {
                            Box::new(MatrixSdkError::Authentication)
                                as Box<dyn std::error::Error + Send + Sync>
                        })?;
                    Ok(session.tokens)
                }),
                Box::new(move |client| {
                    let session = client.matrix_auth().session().ok_or_else(|| {
                        Box::new(MatrixSdkError::Authentication)
                            as Box<dyn std::error::Error + Send + Sync>
                    })?;
                    persist_session(&save_session_owner, &session).map_err(|error| {
                        Box::new(error) as Box<dyn std::error::Error + Send + Sync>
                    })
                }),
            )
            .map_err(|_| {
                #[cfg(test)]
                startup_diagnostics::event(
                    "build_session_callbacks",
                    diagnostic_started,
                    "registration_error",
                );
                MatrixSdkError::Initialization
            })?;
        #[cfg(test)]
        startup_diagnostics::event("build_session_callbacks", diagnostic_started, "ready");
        verify_homeserver(&config, &client)?;
        #[cfg(test)]
        startup_diagnostics::event("build", diagnostic_started, "complete");

        Ok(Self {
            client,
            config,
            paths,
            session,
            sync_fenced: AtomicBool::new(false),
            #[cfg(feature = "qualification-failpoints")]
            qualification_sync_gate: crate::qualification::SyncAcknowledgementGate::default(),
        })
    }

    #[cfg(feature = "qualification-failpoints")]
    pub(super) fn qualification_sync_gate(&self) -> &crate::qualification::SyncAcknowledgementGate {
        &self.qualification_sync_gate
    }

    pub fn client(&self) -> &Client {
        &self.client
    }

    pub fn config(&self) -> &MatrixSidecarConfig {
        &self.config
    }

    pub fn paths(&self) -> &MatrixSdkPaths {
        &self.paths
    }

    /// Run `/sync` using the Hepta durable cursor as the only ingress
    /// authority.
    ///
    /// matrix-sdk 0.18 persists its internal `next_batch` before awaiting
    /// application event handlers.  An ordinary handler can therefore lose a
    /// message if the process dies after the SDK cursor commit but before the
    /// Hepta inbox write.  This loop always supplies the Hepta cursor
    /// explicitly, normalizes the returned batch, and advances that cursor in
    /// the same SQLite transaction as all accepted inbox events.
    pub async fn sync_durable_until_cancelled(
        &self,
        store: &MatrixDurableStore,
        ingress: &MatrixIngress,
        cancel: &CancellationToken,
    ) -> Result<MatrixSyncExit, MatrixSdkError> {
        loop {
            if cancel.is_cancelled() {
                return Ok(MatrixSyncExit::Cancelled);
            }
            let started = tokio::time::Instant::now();
            tokio::select! {
                biased;
                _ = cancel.cancelled() => {
                    // The SDK may have advanced its private cursor before
                    // the owner commit completed. Never reuse a cancelled client.
                    self.sync_fenced.store(/*val*/ true, Ordering::Release);
                    ingress.fence();
                    return Ok(MatrixSyncExit::Cancelled);
                }
                result = self.sync_durable_once(store, ingress) => result?,
            }
            if cancel.is_cancelled() {
                return Ok(MatrixSyncExit::Cancelled);
            }
            // A homeserver may return an immediate empty response despite the
            // requested long-poll timeout. Bound local successful-sync churn.
            tokio::select! {
                biased;
                _ = cancel.cancelled() => return Ok(MatrixSyncExit::Cancelled),
                _ = tokio::time::sleep_until(started + MATRIX_MIN_SUCCESSFUL_SYNC_INTERVAL) => {}
            }
        }
    }

    /// Obtain a fresh owner result for one complete processed response before
    /// recovery can expose inbox work. Unchanged observations do not journal a
    /// commit. An error fences this SDK instance: its internal cursor may already
    /// have advanced, so retry requires rebuilding the client from Hepta's cursor.
    pub async fn sync_durable_once(
        &self,
        store: &MatrixDurableStore,
        ingress: &MatrixIngress,
    ) -> Result<(), MatrixSdkError> {
        if ingress.fatal()
            || self
                .sync_fenced
                .compare_exchange(false, true, Ordering::AcqRel, Ordering::Acquire)
                .is_err()
        {
            return Err(MatrixSdkError::Sync);
        }
        #[cfg(feature = "qualification-failpoints")]
        let qualification_cycle = self.qualification_sync_gate.sync_cycle();
        let result = async {
            self.verify_authenticated_identity()?;
            let checkpoint = store
                .sync_checkpoint(self.config.binding.revision, self.config.matrix_generation)
                .await
                .map_err(|_| MatrixSdkError::Store)?;
            let settings =
                bounded_sync_settings(&self.config)?.token(hepta_sync_token(checkpoint.as_ref()));
            #[cfg(feature = "qualification-failpoints")]
            let qualification_sync_deadline = tokio::time::Instant::now()
                + self.config.sync_timeout
                + MATRIX_STARTUP_REQUEST_TIMEOUT;
            let response = tokio::time::timeout(
                self.config.sync_timeout + MATRIX_STARTUP_REQUEST_TIMEOUT,
                self.client.sync_once(settings),
            )
            .await
            .map_err(|_| MatrixSdkError::Sync)?
            .map_err(|_| MatrixSdkError::Sync)?;
            // In the explicit response-loss fixture only, the independent
            // /sync acknowledgement waits for the second real PUT response.
            // Keep the entire response and checkpoint; do not filter events or
            // advance the Hepta cursor while waiting. This uses the original
            // sync request's absolute deadline, not an additional allowance.
            #[cfg(feature = "qualification-failpoints")]
            tokio::time::timeout_at(
                qualification_sync_deadline,
                self.qualification_sync_gate.wait_for_second_response(),
            )
            .await
            .map_err(|_| MatrixSdkError::Sync)?
            .map_err(|_| MatrixSdkError::Sync)?;
            MatrixSyncComposer {
                config: &self.config,
                ingress,
                store,
            }
            .commit_response(
                &response,
                checkpoint.as_ref(),
                system_time_ms()?,
                |room_id| {
                    self.client.get_room(room_id).and_then(|room| {
                        room.clone_info()
                            .room_version()
                            .and_then(matrix_sdk::ruma::RoomVersionId::rules)
                    })
                },
            )
            .await
        }
        .await;
        if result.is_ok() {
            #[cfg(feature = "qualification-failpoints")]
            qualification_cycle.complete();
            self.sync_fenced.store(false, Ordering::Release);
        } else {
            ingress.fence();
        }
        result
    }

    // SDK 0.20 initializes an enabled cache before ClientBuilder::build returns.
    // A missing cache must still reject readiness; there is no subscribe call.
    fn require_event_cache(&self) -> Result<(), MatrixSdkError> {
        #[cfg(test)]
        let diagnostic_started = std::time::Instant::now();
        if self.client.event_cache().is_none() {
            #[cfg(test)]
            startup_diagnostics::event(
                "require_event_cache",
                diagnostic_started,
                "cache_unavailable",
            );
            return Err(MatrixSdkError::Initialization);
        }
        Ok(())
    }

    fn verify_authenticated_identity(&self) -> Result<(), MatrixSdkError> {
        let user_id = self
            .client
            .user_id()
            .ok_or(MatrixSdkError::Authentication)?;
        let device_id = self
            .client
            .device_id()
            .ok_or(MatrixSdkError::Authentication)?;
        if user_id.as_str() != self.config.binding.expected_mxid.as_str()
            || device_id.as_str() != self.config.binding.expected_device_id.as_str()
        {
            return Err(MatrixSdkError::IdentityMismatch);
        }
        verify_homeserver(&self.config, &self.client)
    }
}

fn hepta_sync_token(checkpoint: Option<&MatrixSyncCheckpoint>) -> SyncToken {
    checkpoint
        .map(|checkpoint| SyncToken::Specific(checkpoint.next_batch.clone()))
        .unwrap_or(SyncToken::NoToken)
}

impl MatrixOutboundTransport for MatrixSdkClient {
    fn identity(&self) -> Result<MatrixOutboundIdentity, MatrixTransportError> {
        self.verify_authenticated_identity()
            .map_err(|_| MatrixTransportError::Permanent)?;
        Ok(MatrixOutboundIdentity {
            homeserver_id: self.config.binding.homeserver.as_str().to_string(),
            matrix_user_id: self.config.binding.expected_mxid.as_str().to_string(),
            device_id: self.config.binding.expected_device_id.as_str().to_string(),
            session_generation: self.config.matrix_generation,
        })
    }

    fn send<'a>(
        &'a self,
        record: &'a OutboxRecord,
        _seal: MatrixRawSendSeal,
    ) -> MatrixSendFuture<'a> {
        Box::pin(async move {
            if !self.config.binding.allowed_rooms.contains(&record.room_id)
                || record.binding_revision != self.config.binding.revision
                || record.generation != self.config.matrix_generation
            {
                return Err(MatrixTransportError::Permanent);
            }
            let body = std::str::from_utf8(&record.payload)
                .map_err(|_| MatrixTransportError::Permanent)?;
            let room_id = OwnedRoomId::try_from(record.room_id.as_str())
                .map_err(|_| MatrixTransportError::Permanent)?;
            let room = self
                .client
                .get_room(&room_id)
                .ok_or(MatrixTransportError::Retryable)?;
            let txn_id = OwnedTransactionId::from(record.stable_txn_id.as_str());
            let content = outbound_message_content(body, record.replaces_event_id.as_ref());
            let response = room
                .send_raw(MATRIX_ROOM_MESSAGE_EVENT_TYPE, content)
                .with_transaction_id(&txn_id)
                .await
                .map_err(|error| classify_sdk_send_error(&error))?;
            // A server response means the request may already have crossed
            // the effect boundary. If its event id is unusable, preserve the
            // stable transaction as indeterminate and reconcile/retry it.
            let event_id = MatrixEventId::parse(response.response.event_id.as_str())
                .map_err(|_| MatrixTransportError::ResponseLost)?;
            #[cfg(feature = "qualification-failpoints")]
            if crate::qualification::consume_post_send_pre_mark_ack_drop(
                self.paths.root(),
                record,
                &event_id,
            )
            .map_err(|_| MatrixTransportError::ResponseLost)?
            {
                // Synapse has accepted the PUT and returned `event_id`, but
                // deliberately hide that acknowledgement from the durable
                // dispatcher. The next claim must reuse `stable_txn_id`.
                return Err(MatrixTransportError::ResponseLost);
            }
            Ok(event_id)
        })
    }
}

fn outbound_message_content(body: &str, replaces_event_id: Option<&MatrixEventId>) -> Value {
    if let Some(replaces_event_id) = replaces_event_id {
        serde_json::json!({
            "msgtype": "m.text",
            "body": body,
            "m.new_content": {
                "msgtype": "m.text",
                "body": body,
            },
            "m.relates_to": {
                "rel_type": "m.replace",
                "event_id": replaces_event_id.as_str(),
            },
        })
    } else {
        serde_json::json!({
            "msgtype": "m.text",
            "body": body,
        })
    }
}

fn classify_sdk_send_error(error: &MatrixSdkTransportError) -> MatrixTransportError {
    match error {
        MatrixSdkTransportError::Http(error) => classify_http_error(error),
        MatrixSdkTransportError::Timeout => MatrixTransportError::ReadTimeout,
        MatrixSdkTransportError::ConcurrentRequestFailed => MatrixTransportError::Retryable,
        // At this point `send_raw(...).await` was entered. Any SDK error not
        // proven to be a local pre-dispatch rejection is an unknown external
        // effect and must retain the stable Matrix transaction for recovery.
        _ => MatrixTransportError::ResponseLost,
    }
}

fn classify_http_error(error: &HttpError) -> MatrixTransportError {
    match error {
        HttpError::Reqwest(error) => {
            if error.is_connect() {
                classify_connect_error(error, error.is_timeout())
            } else if error.is_timeout() {
                MatrixTransportError::ReadTimeout
            } else {
                // A request/body/decode error can occur after bytes reached the
                // homeserver. Preserve the effect as unknown.
                MatrixTransportError::ResponseLost
            }
        }
        HttpError::Api(_) => {
            let Some(client_error) = error.as_client_api_error() else {
                return MatrixTransportError::ResponseLost;
            };
            if let Some(ErrorKind::LimitExceeded(limit_exceeded)) = client_error.error_kind() {
                return MatrixTransportError::RateLimited {
                    retry_after_ms: retry_after_ms(limit_exceeded.retry_after.as_ref()),
                };
            }
            classify_http_status(client_error.status_code.as_u16())
        }
        HttpError::Cached(error) => classify_http_error(error),
        // Serialization and refresh-token failures occur before the Matrix PUT
        // can enter the physical adapter.
        HttpError::IntoHttp(_) | HttpError::RefreshToken(_) => MatrixTransportError::Permanent,
    }
}

fn classify_connect_error(
    error: &(dyn StdError + 'static),
    timed_out: bool,
) -> MatrixTransportError {
    if error_chain_contains(
        error,
        &[
            "dns",
            "failed to lookup address",
            "name or service not known",
            "temporary failure in name resolution",
            "nodename nor servname",
            "no such host",
        ],
    ) {
        MatrixTransportError::Dns
    } else if error_chain_contains(
        error,
        &[
            "tls",
            "rustls",
            "certificate",
            "invalid peer certificate",
            "handshake",
        ],
    ) {
        MatrixTransportError::Tls
    } else if timed_out {
        MatrixTransportError::ConnectTimeout
    } else {
        MatrixTransportError::ConnectFailure
    }
}

fn error_chain_contains(error: &(dyn StdError + 'static), needles: &[&str]) -> bool {
    let mut current = Some(error);
    while let Some(error) = current {
        let message = error.to_string().to_ascii_lowercase();
        if needles.iter().any(|needle| message.contains(needle)) {
            return true;
        }
        current = error.source();
    }
    false
}

fn retry_after_ms(value: Option<&RetryAfter>) -> u64 {
    retry_after_ms_at(value, SystemTime::now())
}

fn retry_after_ms_at(value: Option<&RetryAfter>, now: SystemTime) -> u64 {
    value
        .and_then(|value| match value {
            RetryAfter::Delay(duration) => u64::try_from(duration.as_millis()).ok(),
            RetryAfter::DateTime(deadline) => deadline
                .duration_since(now)
                .ok()
                .and_then(|duration| u64::try_from(duration.as_millis()).ok()),
        })
        .unwrap_or(0)
}

fn classify_http_status(status: u16) -> MatrixTransportError {
    match status {
        408 => MatrixTransportError::ReadTimeout,
        429 => MatrixTransportError::RateLimited { retry_after_ms: 0 },
        500..=599 => MatrixTransportError::ServerUnavailable,
        _ => MatrixTransportError::Permanent,
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum MatrixSyncExit {
    Cancelled,
    IngressFenced,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq, thiserror::Error)]
pub enum MatrixSdkError {
    #[error("invalid Matrix sidecar configuration")]
    Configuration,
    #[error("Matrix SDK persistent store initialization failed")]
    Initialization,
    #[error("Matrix authentication failed")]
    Authentication,
    #[error("Matrix session identity differs from the exact binding")]
    IdentityMismatch,
    #[error("Matrix sync failed")]
    Sync,
    #[error("Matrix durable sync checkpoint failed")]
    Store,
    #[error("Matrix durable sync journal capacity is exhausted")]
    CapacityExhausted,
}

impl From<MatrixSidecarConfigError> for MatrixSdkError {
    fn from(_: MatrixSidecarConfigError) -> Self {
        Self::Configuration
    }
}

fn verify_session_identity(
    config: &MatrixSidecarConfig,
    session: &MatrixSession,
) -> Result<(), MatrixSdkError> {
    if session.meta.user_id.as_str() != config.binding.expected_mxid.as_str()
        || session.meta.device_id.as_str() != config.binding.expected_device_id.as_str()
    {
        return Err(MatrixSdkError::IdentityMismatch);
    }
    Ok(())
}

fn verify_homeserver(config: &MatrixSidecarConfig, client: &Client) -> Result<(), MatrixSdkError> {
    let expected = Url::parse(config.binding.homeserver.as_str())
        .map_err(|_| MatrixSdkError::Configuration)?;
    if client.homeserver() != expected {
        return Err(MatrixSdkError::IdentityMismatch);
    }
    Ok(())
}

#[cfg(windows)]
fn load_session(owner: &SessionOwner) -> Result<Option<MatrixSession>, MatrixSdkError> {
    owner.load()
}

#[cfg(windows)]
fn persist_session(owner: &SessionOwner, session: &MatrixSession) -> Result<(), MatrixSdkError> {
    owner.persist(session)
}

#[cfg(not(windows))]
fn load_session(path: &std::path::Path) -> Result<Option<MatrixSession>, MatrixSdkError> {
    #[cfg(test)]
    let diagnostic_started = std::time::Instant::now();
    let metadata = match std::fs::symlink_metadata(path) {
        Ok(metadata) => metadata,
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => {
            #[cfg(test)]
            startup_diagnostics::event("load_session", diagnostic_started, "absent");
            return Ok(None);
        }
        Err(_) => {
            #[cfg(test)]
            startup_diagnostics::event("load_session", diagnostic_started, "metadata_io_error");
            return Err(MatrixSdkError::Initialization);
        }
    };
    if !metadata.file_type().is_file()
        || !session_file_is_single_link(&metadata)
        || metadata.len() == 0
        || metadata.len() > MATRIX_SESSION_MAX_BYTES
        || !session_file_mode_is_private(&metadata)
    {
        #[cfg(test)]
        startup_diagnostics::event("load_session", diagnostic_started, "metadata_rejected");
        return Err(MatrixSdkError::Initialization);
    }
    serde_json::from_slice(&std::fs::read(path).map_err(|_| {
        #[cfg(test)]
        startup_diagnostics::event("load_session", diagnostic_started, "read_io_error");
        MatrixSdkError::Initialization
    })?)
    .map(Some)
    .map_err(|_| {
        #[cfg(test)]
        startup_diagnostics::event("load_session", diagnostic_started, "decode_error");
        MatrixSdkError::Initialization
    })
}

#[cfg(not(windows))]
#[derive(Debug)]
enum PersistSessionIoStage {
    ParentMetadata,
    TemporaryCreate,
    TemporaryWrite,
    TemporarySync,
    PublishSyncedFile,
}

#[cfg(not(windows))]
fn session_persist_io_error(stage: PersistSessionIoStage, error: std::io::Error) -> MatrixSdkError {
    // Unit-test diagnostics must not include paths, session data, or error text.
    #[cfg(test)]
    eprintln!(
        "matrix_session_persist_io stage={stage:?} kind={:?} raw_os_error={:?}",
        error.kind(),
        error.raw_os_error(),
    );
    #[cfg(not(test))]
    let _ = (stage, error);
    MatrixSdkError::Initialization
}

#[cfg(not(windows))]
fn persist_session(path: &std::path::Path, session: &MatrixSession) -> Result<(), MatrixSdkError> {
    let parent = path.parent().ok_or(MatrixSdkError::Initialization)?;
    let parent_metadata = std::fs::symlink_metadata(parent)
        .map_err(|error| session_persist_io_error(PersistSessionIoStage::ParentMetadata, error))?;
    if !parent_metadata.file_type().is_dir() {
        return Err(MatrixSdkError::Initialization);
    }
    if let Ok(metadata) = std::fs::symlink_metadata(path) {
        if !metadata.file_type().is_file()
            || !session_file_is_single_link(&metadata)
            || !session_file_mode_is_private(&metadata)
        {
            return Err(MatrixSdkError::Initialization);
        }
    } else if path.exists() {
        return Err(MatrixSdkError::Initialization);
    }
    let bytes = serde_json::to_vec(session).map_err(|_| MatrixSdkError::Initialization)?;
    if bytes.is_empty() || bytes.len() as u64 > MATRIX_SESSION_MAX_BYTES {
        return Err(MatrixSdkError::Initialization);
    }
    let file_name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or(MatrixSdkError::Initialization)?;
    let temporary = parent.join(format!(
        ".{file_name}.{}-{}.tmp",
        std::process::id(),
        system_time_ms().map_err(|_| MatrixSdkError::Initialization)?
    ));
    let result = (|| -> Result<(), MatrixSdkError> {
        let mut options = OpenOptions::new();
        options.write(true).create_new(true);
        #[cfg(unix)]
        {
            use std::os::unix::fs::OpenOptionsExt;
            options.mode(0o600);
        }
        let mut output = options.open(&temporary).map_err(|error| {
            session_persist_io_error(PersistSessionIoStage::TemporaryCreate, error)
        })?;
        output.write_all(&bytes).map_err(|error| {
            session_persist_io_error(PersistSessionIoStage::TemporaryWrite, error)
        })?;
        output.sync_all().map_err(|error| {
            session_persist_io_error(PersistSessionIoStage::TemporarySync, error)
        })?;
        drop(output);
        codex_utils_path::publish_synced_file(&temporary, path).map_err(|error| {
            session_persist_io_error(PersistSessionIoStage::PublishSyncedFile, error)
        })?;
        Ok(())
    })();
    if result.is_err() {
        let _ = std::fs::remove_file(&temporary);
    }
    result
}

#[cfg(unix)]
fn session_file_mode_is_private(metadata: &std::fs::Metadata) -> bool {
    use std::os::unix::fs::PermissionsExt;

    metadata.permissions().mode() & 0o777 == 0o600
}

#[cfg(unix)]
fn session_file_is_single_link(metadata: &std::fs::Metadata) -> bool {
    use std::os::unix::fs::MetadataExt;

    metadata.nlink() == 1
}

#[cfg(not(any(unix, windows)))]
fn session_file_is_single_link(_metadata: &std::fs::Metadata) -> bool {
    true
}

#[cfg(not(any(unix, windows)))]
fn session_file_mode_is_private(_metadata: &std::fs::Metadata) -> bool {
    true
}

fn bounded_sync_settings(config: &MatrixSidecarConfig) -> Result<SyncSettings, MatrixSdkError> {
    let mut definition = FilterDefinition::default();
    definition.room.rooms = Some(
        config
            .binding
            .allowed_rooms
            .iter()
            .map(|room_id| OwnedRoomId::try_from(room_id.as_str()))
            .collect::<Result<Vec<_>, _>>()
            .map_err(|_| MatrixSdkError::Configuration)?,
    );
    definition.room.timeline.limit = Some(UInt::from(config.sync_timeline_limit));
    definition.room.timeline.types = Some(bounded_timeline_event_types());
    definition.room.include_leave = true;
    Ok(SyncSettings::new()
        .timeout(config.sync_timeout)
        .filter(Filter::FilterDefinition(definition)))
}

fn bounded_timeline_event_types() -> Vec<String> {
    vec![
        MATRIX_ROOM_MESSAGE_EVENT_TYPE.to_string(),
        MATRIX_ROOM_ENCRYPTED_EVENT_TYPE.to_string(),
        "m.room.redaction".to_string(),
        "m.room.member".to_string(),
        "m.room.tombstone".to_string(),
    ]
}

fn system_time_ms() -> Result<u64, MatrixSdkError> {
    let millis = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map_err(|_| MatrixSdkError::Sync)?
        .as_millis();
    u64::try_from(millis).map_err(|_| MatrixSdkError::Sync)
}

#[cfg(test)]
#[path = "sdk_session_publication_tests.rs"]
mod session_publication_tests;

#[cfg(test)]
mod tests {
    use super::*;
    use pretty_assertions::assert_eq;

    #[derive(Debug)]
    struct TestConnectError(&'static str);

    impl std::fmt::Display for TestConnectError {
        fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
            formatter.write_str(self.0)
        }
    }

    impl StdError for TestConnectError {}

    #[test]
    fn send_status_classification_preserves_retry_semantics() {
        fn assert_send_sync<T: Send + Sync>() {}

        assert_send_sync::<MatrixSdkClient>();
        assert_eq!(classify_http_status(403), MatrixTransportError::Permanent);
        assert_eq!(classify_http_status(404), MatrixTransportError::Permanent);
        assert_eq!(classify_http_status(408), MatrixTransportError::ReadTimeout);
        assert_eq!(
            classify_http_status(429),
            MatrixTransportError::RateLimited { retry_after_ms: 0 }
        );
        assert_eq!(
            classify_http_status(500),
            MatrixTransportError::ServerUnavailable
        );
        assert_eq!(
            classify_http_status(503),
            MatrixTransportError::ServerUnavailable
        );
    }

    #[test]
    fn malformed_http_acknowledgement_cannot_prove_a_permanent_send_failure()
    -> Result<(), Box<dyn StdError>> {
        use matrix_sdk::ruma::api::error::FromHttpResponseError;

        let malformed = serde_json::from_str::<Value>(r#"{"event_id":}"#)
            .err()
            .ok_or("a truncated send acknowledgement must fail decoding")?;
        let error = HttpError::Api(Box::new(FromHttpResponseError::Deserialization(
            malformed.into(),
        )));
        let direct = classify_http_error(&error);
        let cached = HttpError::Cached(std::sync::Arc::new(error));
        assert_eq!(
            [
                direct,
                classify_sdk_send_error(&MatrixSdkTransportError::Http(Box::new(cached)))
            ],
            [
                MatrixTransportError::ResponseLost,
                MatrixTransportError::ResponseLost
            ]
        );
        Ok(())
    }

    #[test]
    fn retry_after_delay_and_date_are_normalized_to_milliseconds() {
        let now = UNIX_EPOCH + std::time::Duration::from_secs(100);
        assert_eq!(
            retry_after_ms_at(
                Some(&RetryAfter::Delay(std::time::Duration::from_millis(1_250))),
                now,
            ),
            1_250
        );
        assert_eq!(
            retry_after_ms_at(
                Some(&RetryAfter::DateTime(
                    now + std::time::Duration::from_millis(2_500),
                )),
                now,
            ),
            2_500
        );
        assert_eq!(
            retry_after_ms_at(
                Some(&RetryAfter::DateTime(
                    now - std::time::Duration::from_millis(1),
                )),
                now,
            ),
            0
        );
    }

    #[test]
    fn connect_error_chain_separates_dns_tls_and_timeout() {
        assert_eq!(
            classify_connect_error(&TestConnectError("dns error: no such host"), false),
            MatrixTransportError::Dns
        );
        assert_eq!(
            classify_connect_error(&TestConnectError("rustls certificate failure"), false),
            MatrixTransportError::Tls
        );
        assert_eq!(
            classify_connect_error(&TestConnectError("connection timed out"), true),
            MatrixTransportError::ConnectTimeout
        );
        assert_eq!(
            classify_connect_error(&TestConnectError("connection refused"), false),
            MatrixTransportError::ConnectFailure
        );
    }

    #[test]
    fn logical_stream_revision_uses_matrix_replace_content() {
        let root = MatrixEventId::parse("$root:example.test").expect("valid event id");
        let content = outbound_message_content("complete response", Some(&root));
        assert_eq!(content["body"], "complete response");
        assert_eq!(content["m.new_content"]["body"], "complete response");
        assert_eq!(content["m.relates_to"]["rel_type"], "m.replace");
        assert_eq!(content["m.relates_to"]["event_id"], root.as_str());
        let root_content = outbound_message_content("first response", None);
        assert!(root_content.get("m.relates_to").is_none());
    }

    #[test]
    fn missing_hepta_checkpoint_never_reuses_the_sdk_cursor() {
        assert!(matches!(hepta_sync_token(None), SyncToken::NoToken));
    }

    #[test]
    fn bounded_sync_keeps_ciphertext_needed_for_sdk_decryption() {
        assert_eq!(
            bounded_timeline_event_types(),
            vec![
                MATRIX_ROOM_MESSAGE_EVENT_TYPE.to_string(),
                MATRIX_ROOM_ENCRYPTED_EVENT_TYPE.to_string(),
                "m.room.redaction".to_string(),
                "m.room.member".to_string(),
                "m.room.tombstone".to_string(),
            ]
        );
    }
}

#[cfg(test)]
#[path = "startup_deadline_tests.rs"]
mod startup_deadline_tests;

#[cfg(test)]
#[path = "sdk_store_version_migration_tests.rs"]
mod store_version_migration_tests;

// Diagnostics are emitted only by the existing unit-test binary. These helpers
// never format errors, paths, passphrases, sessions, database bytes or identities.
#[cfg(test)]
mod startup_diagnostics {
    pub(super) fn event(stage: &'static str, started: std::time::Instant, class: &'static str) {
        eprintln!(
            "matrix_startup stage={stage} class={class} elapsed_us={}",
            started.elapsed().as_micros(),
        );
    }

    pub(super) fn client_error_class(error: &matrix_sdk::ClientBuildError) -> &'static str {
        match error {
            matrix_sdk::ClientBuildError::SqliteStore(error) => {
                use matrix_sdk_sqlite::OpenStoreError;

                match error {
                    OpenStoreError::CreateDir(_) => "sqlite_create_directory",
                    OpenStoreError::CreatePool(_) => "sqlite_create_pool",
                    OpenStoreError::LoadVersion(_) => "sqlite_load_version",
                    OpenStoreError::MissingVersion => "sqlite_missing_version",
                    OpenStoreError::InvalidVersion => "sqlite_invalid_version",
                    OpenStoreError::Migration(_) => "sqlite_migration",
                    OpenStoreError::Pool(_) => "sqlite_pool",
                    OpenStoreError::InitCipher(_) => "sqlite_initialize_cipher",
                    OpenStoreError::LoadCipher(_) => "sqlite_load_cipher",
                    OpenStoreError::SaveCipher(_) => "sqlite_save_cipher",
                    _ => "sqlite_other",
                }
            }
            _ => "client_build_other",
        }
    }
}

#[cfg(all(test, feature = "qualification-failpoints"))]
#[path = "qualification_sync_owner_tests.rs"]
mod qualification_sync_owner_tests;
