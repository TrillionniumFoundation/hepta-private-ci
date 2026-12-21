use super::*;

use std::future::Future;
use std::pin::Pin;

use codex_extension_api::ExtensionFuture;
use codex_extension_api::ExtensionRegistryBuilder;
use codex_extension_api::McpServerContribution;
use codex_extension_api::McpServerContributionContext;
use codex_extension_api::McpServerContributor;
use codex_thread_store::InMemoryThreadStore;
use codex_thread_store::InMemoryThreadStoreCalls;
use pretty_assertions::assert_eq;

const STARTUP_WAIT_TIMEOUT: Duration = Duration::from_secs(/*secs*/ 10);

struct PendingMcpContributor {
    entered: Notify,
    release: Semaphore,
}

impl PendingMcpContributor {
    fn new() -> Self {
        Self {
            entered: Notify::new(),
            release: Semaphore::new(/*permits*/ 0),
        }
    }
}

impl McpServerContributor<Config> for PendingMcpContributor {
    fn id(&self) -> &'static str {
        "initialization-persistence-test"
    }

    fn contribute<'a>(
        &'a self,
        _context: McpServerContributionContext<'a, Config>,
    ) -> ExtensionFuture<'a, Vec<McpServerContribution>> {
        Box::pin(async move {
            self.entered.notify_one();
            let permit = self.release.acquire().await;
            assert!(permit.is_ok(), "the test semaphore must not be closed");
            // Returning the permit allows later normal resolutions to proceed as well.
            Vec::new()
        })
    }
}

enum PersistenceExpectation {
    Created,
    Ephemeral,
}

async fn wait_for_pending_initialization<F>(
    initialization: Pin<&mut F>,
    gate: &PendingMcpContributor,
    store: &InMemoryThreadStore,
    expectation: PersistenceExpectation,
) -> anyhow::Result<()>
where
    F: Future<Output = anyhow::Result<(Arc<Session>, async_channel::Receiver<Event>)>>,
{
    let ready = async {
        gate.entered.notified().await;
        match expectation {
            PersistenceExpectation::Created => loop {
                if store.calls().await.create_thread == 1 {
                    break;
                }
                tokio::task::yield_now().await;
            },
            PersistenceExpectation::Ephemeral => {}
        }
    };
    tokio::select! {
        result = initialization => {
            result?;
            anyhow::bail!("Session::new completed before the controlled MCP wait")
        }
        result = timeout(STARTUP_WAIT_TIMEOUT, ready) => {
            result?;
            Ok(())
        }
    }
}

#[tokio::test]
async fn completed_initialization_keeps_persistence_until_normal_shutdown() -> anyhow::Result<()> {
    let store = Arc::new(InMemoryThreadStore::default());
    let gate = Arc::new(PendingMcpContributor::new());
    gate.release.add_permits(/*n*/ 1);
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.mcp_server_contributor(gate);
    let (session, _rx_event) = timeout(
        STARTUP_WAIT_TIMEOUT,
        make_session_with_startup_overrides_and_rx(
            |config| config.ephemeral = false,
            SessionInitTestOverrides {
                thread_store: Some(store.clone()),
                extensions: Some(Arc::new(extensions.build())),
            },
        ),
    )
    .await??;
    assert!(session.services.live_thread.is_some());
    let before_shutdown = store.calls().await;
    assert_eq!(
        (
            before_shutdown.create_thread,
            before_shutdown.discard_thread
        ),
        (1, 0),
    );
    assert!(handlers::shutdown(&session, "init-lifecycle".to_string()).await);
    let after_shutdown = store.calls().await;
    assert_eq!(
        (
            after_shutdown.shutdown_thread,
            after_shutdown.discard_thread
        ),
        (1, 0),
    );
    Ok(())
}

#[tokio::test]
async fn cancelling_pending_mcp_init_discards_the_completed_persistence_branch()
-> anyhow::Result<()> {
    let store = Arc::new(InMemoryThreadStore::default());
    let gate = Arc::new(PendingMcpContributor::new());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.mcp_server_contributor(gate.clone());
    let mut initialization = Box::pin(make_session_with_startup_overrides_and_rx(
        |config| config.ephemeral = false,
        SessionInitTestOverrides {
            thread_store: Some(store.clone()),
            extensions: Some(Arc::new(extensions.build())),
        },
    ));
    wait_for_pending_initialization(
        initialization.as_mut(),
        &gate,
        &store,
        PersistenceExpectation::Created,
    )
    .await?;
    // This drops the real Session::new future while its other join branch is pending.
    drop(initialization);
    let after_cleanup = timeout(STARTUP_WAIT_TIMEOUT, async {
        loop {
            let calls = store.calls().await;
            if calls.discard_thread != 0 {
                break calls;
            }
            tokio::task::yield_now().await;
        }
    })
    .await?;
    assert_eq!(
        after_cleanup,
        InMemoryThreadStoreCalls {
            create_thread: 1,
            discard_thread: 1,
            ..Default::default()
        },
    );
    Ok(())
}

#[tokio::test]
async fn cancelling_ephemeral_init_has_no_persistence_to_discard() -> anyhow::Result<()> {
    let store = Arc::new(InMemoryThreadStore::default());
    let gate = Arc::new(PendingMcpContributor::new());
    let mut extensions = ExtensionRegistryBuilder::new();
    extensions.mcp_server_contributor(gate.clone());
    let mut initialization = Box::pin(make_session_with_startup_overrides_and_rx(
        |config| config.ephemeral = true,
        SessionInitTestOverrides {
            thread_store: Some(store.clone()),
            extensions: Some(Arc::new(extensions.build())),
        },
    ));
    wait_for_pending_initialization(
        initialization.as_mut(),
        &gate,
        &store,
        PersistenceExpectation::Ephemeral,
    )
    .await?;
    drop(initialization);
    assert_eq!(store.calls().await, InMemoryThreadStoreCalls::default());
    Ok(())
}
