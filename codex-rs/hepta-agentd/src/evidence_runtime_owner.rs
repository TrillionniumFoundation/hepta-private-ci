//! Keep the registered writer until the exact admitted evidence pool closes.
//!
//! Caller cancellation only requests close; it does not cancel the owner task.
//! If that task is itself dropped during runtime teardown or panic, its File
//! reference remains retained until process exit. This intentionally holds one
//! writer descriptor and its lock rather than permit an unproved clean handoff.
//! A store-open error without a completed close barrier retains the same File
//! in the same way; its original error still returns to the caller.

use std::fs::File;
use std::future::Future;
use std::sync::Arc;

use codex_hepta_evidence::HeptaEvidenceStore;
use tokio::sync::oneshot;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::evidence_frontier_v4::EvidenceRecoveryOpenError;

pub(crate) struct EvidenceRuntimeOwner {
    store: HeptaEvidenceStore,
    request_close: oneshot::Sender<()>,
    closed: oneshot::Receiver<()>,
}

impl EvidenceRuntimeOwner {
    pub(crate) fn open(
        config: &AgentdConfig,
    ) -> impl Future<Output = Result<Self, AgentdError>> + Send + 'static + use<> {
        // Only owned inputs cross the await; AgentdConfig need not be Sync.
        let prepared = crate::evidence_frontier_v4::load_evidence_recovery_for_config(config).map(
            |frontier| {
                (
                    frontier,
                    config.identity().clone(),
                    config.retain_registered_writer(),
                )
            },
        );
        // Box at this constructor boundary so callers do not embed admission
        // state in every enclosing startup future. The close owner is unchanged.
        Box::pin(async move {
            let (frontier, identity, writer) = prepared?;
            Self::open_owned(
                writer,
                async move { frontier.open_with_close_status(&identity).await },
                CloseSchedule::default(),
            )
            .await
        })
    }

    async fn open_owned<Open>(
        writer: Arc<File>,
        opening: Open,
        schedule: CloseSchedule,
    ) -> Result<Self, AgentdError>
    where
        Open:
            Future<Output = Result<HeptaEvidenceStore, EvidenceRecoveryOpenError>> + Send + 'static,
    {
        let runtime = tokio::runtime::Handle::try_current().map_err(|error| {
            AgentdError::Protocol(format!(
                "evidence close owner requires the runtime: {error}"
            ))
        })?;
        let mut writer = WriterUntilClosed {
            writer: Some(writer),
        };
        let (ready, opened) = oneshot::channel();
        let (request_close, close_requested) = oneshot::channel();
        let (complete, closed) = oneshot::channel();
        let owner_task = runtime.spawn(async move {
            // Neither opening nor closing is selected against caller cancellation.
            // The opener distinguishes completed cleanup from errors that return
            // no pool handle. Only completed cleanup permits writer release.
            match opening.await {
                Ok(store) => {
                    let _ = ready.send(Ok(store.clone()));
                    // Dropping the sender during open, use, or close requests the
                    // same close as an explicit successful shutdown.
                    let _ = close_requested.await;
                    #[cfg(test)]
                    if let Some((reached, resume)) = schedule.before_close {
                        let _ = reached.send(());
                        let _ = resume.await;
                    }
                    store.close().await;
                }
                Err(EvidenceRecoveryOpenError::Closed(error)) => {
                    let _ = ready.send(Err(error));
                }
                Err(EvidenceRecoveryOpenError::Unconfirmed(error)) => {
                    let _ = ready.send(Err(error));
                    // The original error is preserved, but no close completion is
                    // claimed. WriterUntilClosed retains this File until exit.
                    return;
                }
            }
            // Only completed opening/error cleanup and actual pool close reach here.
            drop(writer.writer.take());
            #[cfg(test)]
            if let Some(observed) = schedule.completed {
                let _ = observed.send(());
            }
            #[cfg(not(test))]
            let _ = schedule;
            let _ = complete.send(());
        });
        // A dropped JoinHandle detaches; cancellation of this opening future
        // must not abort the separate close owner.
        drop(owner_task);
        let store = opened.await.map_err(|_| {
            AgentdError::Protocol(
                "evidence close owner stopped before admission; writer remains fenced".into(),
            )
        })??;
        Ok(Self {
            store,
            request_close,
            closed,
        })
    }

    pub(crate) fn store(&self) -> HeptaEvidenceStore {
        self.store.clone()
    }

    pub(crate) async fn close(self) -> Result<(), AgentdError> {
        let Self {
            store,
            request_close,
            closed,
        } = self;
        drop(request_close);
        let result = closed.await.map_err(|_| {
            AgentdError::Protocol(
                "evidence close owner stopped before close; writer remains fenced".into(),
            )
        });
        drop(store);
        result
    }
}

struct WriterUntilClosed {
    writer: Option<Arc<File>>,
}

impl Drop for WriterUntilClosed {
    fn drop(&mut self) {
        if let Some(writer) = self.writer.take() {
            // Async Drop cannot prove that the pool has finished closing.
            // Keep the existing lock until process exit if cleanup is aborted.
            std::mem::forget(writer);
        }
    }
}

#[derive(Default)]
struct CloseSchedule {
    #[cfg(test)]
    before_close: Option<(oneshot::Sender<()>, oneshot::Receiver<()>)>,
    #[cfg(test)]
    completed: Option<oneshot::Sender<()>>,
}

#[cfg(test)]
#[path = "evidence_runtime_owner_tests.rs"]
mod tests;
