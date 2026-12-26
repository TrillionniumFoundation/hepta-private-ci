//! Bounded cleanup after normal returns. The durable caller selects when a
//! terminal thread can be unsubscribed; Drop never claims to complete an RPC.

use codex_app_server_client::RemoteAppServerClient;
use codex_app_server_protocol::ClientRequest;
use codex_app_server_protocol::RequestId;
use codex_app_server_protocol::ThreadUnsubscribeParams;
use std::future::Future;
use std::pin::Pin;
use tokio::time::timeout;

use super::RPC_TIMEOUT;

pub(super) type CleanupFuture<'a> = Pin<Box<dyn Future<Output = bool> + Send + 'a>>;

pub(super) trait CleanupTransport {
    fn unsubscribe(&self, thread_id: String) -> CleanupFuture<'_>;
    fn shutdown(self) -> CleanupFuture<'static>;
}

impl CleanupTransport for RemoteAppServerClient {
    fn unsubscribe(&self, thread_id: String) -> CleanupFuture<'_> {
        Box::pin(async move {
            matches!(
                self.request(ClientRequest::ThreadUnsubscribe {
                    request_id: RequestId::Integer(/*value*/ 4),
                    params: ThreadUnsubscribeParams { thread_id },
                })
                .await,
                Ok(Ok(_))
            )
        })
    }

    fn shutdown(self) -> CleanupFuture<'static> {
        Box::pin(async move { RemoteAppServerClient::shutdown(self).await.is_ok() })
    }
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum Phase {
    Prepared,
    EffectPossible,
    TerminalDurable,
}

pub(super) struct ThreadLifecycle {
    thread_id: Option<String>,
    phase: Phase,
    finished: bool,
}

pub(super) struct PendingThread<C = RemoteAppServerClient> {
    client: C,
    lifecycle: ThreadLifecycle,
}

impl<C: CleanupTransport> PendingThread<C> {
    pub(super) fn connected(client: C) -> Self {
        Self {
            client,
            lifecycle: ThreadLifecycle {
                thread_id: None,
                phase: Phase::Prepared,
                finished: false,
            },
        }
    }

    pub(super) fn parts_mut(&mut self) -> (&mut C, &mut ThreadLifecycle) {
        (&mut self.client, &mut self.lifecycle)
    }

    pub(super) fn terminal_durable(&mut self) {
        self.lifecycle.phase = Phase::TerminalDurable;
    }

    pub(super) async fn finish(self) {
        let Self {
            client,
            mut lifecycle,
        } = self;
        if let Some(thread_id) = lifecycle.thread_id.as_ref() {
            match lifecycle.phase {
                Phase::Prepared | Phase::TerminalDurable => {
                    eprintln!("runtime.codex.thread_cleanup_attempted");
                    match timeout(RPC_TIMEOUT, client.unsubscribe(thread_id.clone())).await {
                        Ok(true) => eprintln!("runtime.codex.thread_cleanup_acknowledged"),
                        Ok(false) | Err(_) => eprintln!("runtime.codex.thread_cleanup_unknown"),
                    }
                }
                Phase::EffectPossible => {
                    eprintln!("runtime.codex.thread_retained_for_reconciliation");
                }
            }
        }
        match timeout(RPC_TIMEOUT, client.shutdown()).await {
            Ok(true) => {}
            Ok(false) => eprintln!("runtime.codex.client_shutdown_failed"),
            Err(_) => eprintln!("runtime.codex.client_shutdown_timeout"),
        }
        lifecycle.finished = true;
    }
}

impl ThreadLifecycle {
    pub(super) fn prepared(&mut self, thread_id: String) {
        self.thread_id = Some(thread_id);
    }

    pub(super) fn effect_possible(&mut self) {
        self.phase = Phase::EffectPossible;
    }
}

impl Drop for ThreadLifecycle {
    fn drop(&mut self) {
        if !self.finished {
            eprintln!("runtime.codex.thread_cleanup_abandoned");
        }
    }
}

#[cfg(test)]
#[path = "native_thread_lifecycle_tests.rs"]
mod tests;
