//! Explicit host control for one existing thread's observed physical material.
//!
//! Construction requires the embedding's existing sealed production writer.
//! Only MessageProcessor binds its actual ThreadManager. No raw record, lease,
//! owner ID, verification label, or source permission is accepted from a request.
//! Installing the optional capture forces HTTP/single-attempt transport as
//! documented by VisibleProviderCaptureV1; it never sends a second model turn.

use std::sync::Arc;
use std::sync::OnceLock;
use std::sync::Weak;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

use codex_core::CodexThread;
use codex_core::ThreadManager;
use codex_core::VisibleProviderCaptureV1;
use codex_hepta_memory::CognitiveAccess;
use codex_hepta_memory::KgFactSetDraft;
use codex_hepta_memory::MemoryDraft;
use codex_hepta_memory::ProductionCognitiveCommitAcknowledgementV1;
use codex_hepta_memory::ProductionCognitiveMutation;
use codex_hepta_memory::ProductionCognitiveMutationQueryV1;
use codex_hepta_memory::ProductionCognitiveReadbackError;
use codex_hepta_memory::SourceDraft;
use codex_protocol::ThreadId;
use tokio::sync::Mutex;
use tokio::sync::Semaphore;

#[path = "ordinary_memory_document.rs"]
mod document;

#[cfg(test)]
#[path = "ordinary_memory_bridge_tests.rs"]
mod tests;

#[derive(Debug, thiserror::Error)]
pub enum OrdinaryMemoryHostError {
    #[error("ordinary observation owner is unavailable")]
    Unavailable,
    #[error("ordinary observation owner is busy")]
    Busy,
    #[error("ordinary observation selection does not match this host")]
    SelectionMismatch,
    #[error("no completed physical observation is available")]
    NoObservation,
    #[error("physical observation exceeds the source material limit")]
    MaterialTooLarge,
    #[error("current writer rejected preparation")]
    PreparationRejected,
    #[error("prepared observation query does not match")]
    QueryMismatch,
    #[error("write was submitted; only historical readback is allowed")]
    AlreadySubmitted,
    #[error("submitted write was not acknowledged; query the original token")]
    CommitNotAcknowledged,
}

/// Inert until the original App Server binds its manager and an operator selects
/// a thread. One capture and one prepared material are retained per host. The
/// source JSON is bounded to 64 KiB before every serialization write. Its source
/// and Memory copies are each at most that bound; the capture keeps its separate
/// original slot/source limits. This is not a bound on total process RSS.
pub struct OrdinaryMemoryHostV1 {
    writer: Arc<dyn ProductionCognitiveMutation>,
    manager: OnceLock<Weak<ThreadManager>>,
    unavailable: AtomicBool,
    // Serialize complete mutating operations, including external writer awaits.
    // The separate data mutex is held only for synchronous selection access.
    operation: Semaphore,
    selection: Mutex<Option<Selection>>,
}

struct Selection {
    thread_id: ThreadId,
    thread: Weak<CodexThread>,
    capture: Arc<VisibleProviderCaptureV1>,
    stopped: bool,
    material: Material,
}

enum Material {
    Empty,
    Prepared {
        source: SourceDraft,
        draft: MemoryDraft,
        facts: KgFactSetDraft,
        query: Box<Option<ProductionCognitiveMutationQueryV1>>,
    },
    Submitted(ProductionCognitiveMutationQueryV1),
}

impl std::fmt::Debug for OrdinaryMemoryHostV1 {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        f.debug_struct("OrdinaryMemoryHostV1")
            .finish_non_exhaustive()
    }
}

impl OrdinaryMemoryHostV1 {
    pub fn new(writer: Arc<dyn ProductionCognitiveMutation>) -> Self {
        Self {
            writer,
            manager: OnceLock::new(),
            unavailable: AtomicBool::new(/*v*/ false),
            operation: Semaphore::new(/*permits*/ 1),
            selection: Mutex::new(/*t*/ None),
        }
    }

    pub fn owner_agent_id(&self) -> &str {
        self.writer.owner_agent_id().as_str()
    }

    pub(crate) fn bind_thread_manager(&self, manager: &Arc<ThreadManager>) {
        let candidate = Arc::downgrade(manager);
        let current = self.manager.get_or_init(|| candidate.clone());
        if !Weak::ptr_eq(current, &candidate) {
            // Do not silently move an installed owner to another runtime.
            self.unavailable.store(/*val*/ true, Ordering::Release);
        }
    }

    fn manager(&self) -> Result<Arc<ThreadManager>, OrdinaryMemoryHostError> {
        if self.unavailable.load(Ordering::Acquire) {
            return Err(OrdinaryMemoryHostError::Unavailable);
        }
        self.manager
            .get()
            .and_then(Weak::upgrade)
            .ok_or(OrdinaryMemoryHostError::Unavailable)
    }

    pub async fn enable(&self, thread_id: ThreadId) -> Result<(), OrdinaryMemoryHostError> {
        let manager = self.manager()?;
        let thread = manager
            .get_thread(thread_id)
            .await
            .map_err(|_| OrdinaryMemoryHostError::SelectionMismatch)?;
        let _operation = self
            .operation
            .acquire()
            .await
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        let mut selection = self.selection.lock().await;
        if let Some(current) = selection.as_mut() {
            if !current.stopped {
                if current.thread_id != thread_id {
                    return Err(OrdinaryMemoryHostError::Busy);
                }
                let installed = thread
                    .thread_extension_data()
                    .get::<VisibleProviderCaptureV1>()
                    .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
                return if Arc::ptr_eq(&installed, &current.capture) {
                    Ok(())
                } else {
                    Err(OrdinaryMemoryHostError::SelectionMismatch)
                };
            }
            if current
                .capture
                .pending_count()
                .map_err(|_| OrdinaryMemoryHostError::Unavailable)?
                != 0
            {
                return Err(OrdinaryMemoryHostError::Busy);
            }
            if current.thread_id == thread_id
                && let Some(installed) = thread
                    .thread_extension_data()
                    .get::<VisibleProviderCaptureV1>()
            {
                if !Arc::ptr_eq(&installed, &current.capture) {
                    return Err(OrdinaryMemoryHostError::SelectionMismatch);
                }
                current
                    .capture
                    .restart()
                    .map_err(|_| OrdinaryMemoryHostError::Busy)?;
                current.stopped = false;
                return Ok(());
            }
        }
        // get_or_init returns the exact Arc installed under the extension lock.
        // Existing foreign handles are not adopted, removed, or overwritten.
        let capture = VisibleProviderCaptureV1::new(/*capacity*/ 1)
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        let mut inserted = false;
        let capture = thread.thread_extension_data().get_or_init(|| {
            inserted = true;
            capture
        });
        if !inserted {
            return Err(OrdinaryMemoryHostError::SelectionMismatch);
        }
        *selection = Some(Selection {
            thread_id,
            thread: Arc::downgrade(&thread),
            capture,
            stopped: false,
            material: Material::Empty,
        });
        Ok(())
    }

    /// Discard only volatile material. An already submitted write remains a
    /// historical operation; the returned token is never a rollback receipt.
    pub async fn disable(
        &self,
        thread_id: ThreadId,
    ) -> Result<Option<ProductionCognitiveMutationQueryV1>, OrdinaryMemoryHostError> {
        let _operation = self
            .operation
            .acquire()
            .await
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        let mut selection = self.selection.lock().await;
        let current = selection
            .as_mut()
            .filter(|current| current.thread_id == thread_id)
            .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
        current
            .capture
            .stop()
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        current.stopped = true;
        let query = match &current.material {
            Material::Empty => None,
            Material::Prepared { query, .. } => query.as_ref().clone(),
            Material::Submitted(query) => Some(query.clone()),
        };
        current.material = Material::Empty;
        if let Some(thread) = current.thread.upgrade() {
            thread
                .thread_extension_data()
                .remove_if_same(&current.capture);
        }
        Ok(query)
    }

    pub async fn prepare(
        &self,
        thread_id: ThreadId,
    ) -> Result<ProductionCognitiveMutationQueryV1, OrdinaryMemoryHostError> {
        let manager = self.manager()?;
        let thread = manager
            .get_thread(thread_id)
            .await
            .map_err(|_| OrdinaryMemoryHostError::SelectionMismatch)?;
        let _operation = self
            .operation
            .acquire()
            .await
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        let (source, draft, facts) = {
            let mut selection = self.selection.lock().await;
            let current = selection
                .as_mut()
                .filter(|current| current.thread_id == thread_id && !current.stopped)
                .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
            let installed = thread
                .thread_extension_data()
                .get::<VisibleProviderCaptureV1>()
                .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
            if !Arc::ptr_eq(&installed, &current.capture) {
                return Err(OrdinaryMemoryHostError::SelectionMismatch);
            }
            if matches!(current.material, Material::Empty) {
                let record = current
                    .capture
                    .take()
                    .ok_or(OrdinaryMemoryHostError::NoObservation)?;
                if record.binding().thread_id != thread_id.to_string() {
                    return Err(OrdinaryMemoryHostError::SelectionMismatch);
                }
                let (source, draft) = document::material(self.owner_agent_id(), &record)?;
                // Freeze the exact time/material before the first await. Cancellation
                // during read-only preparation cannot replace it with a later turn.
                current.material = Material::Prepared {
                    source,
                    draft,
                    facts: KgFactSetDraft::default(),
                    query: Box::default(),
                };
            }
            match &current.material {
                Material::Empty => return Err(OrdinaryMemoryHostError::NoObservation),
                Material::Submitted(query) => return Ok(query.clone()),
                Material::Prepared {
                    source,
                    draft,
                    facts,
                    query,
                } => {
                    if let Some(query) = query.as_ref() {
                        return Ok(query.clone());
                    }
                    (source.clone(), draft.clone(), facts.clone())
                }
            }
        };
        // Keep the operation permit across this await, but not the data lock.
        // These bounded temporary copies leave the frozen material available
        // for a later prepare if this read-only request is cancelled.
        let query = self
            .writer
            .prepare_remember_query(
                &CognitiveAccess::agent_private(self.writer.owner_agent_id().clone()),
                &source,
                &draft,
                &facts,
            )
            .await
            .map_err(|_| OrdinaryMemoryHostError::PreparationRejected)?;
        let mut selection = self.selection.lock().await;
        let current = selection
            .as_mut()
            .filter(|current| current.thread_id == thread_id && !current.stopped)
            .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
        let Material::Prepared {
            query: prepared, ..
        } = &mut current.material
        else {
            return Err(OrdinaryMemoryHostError::PreparationRejected);
        };
        // No enable, disable, prepare or commit can replace this selection
        // before the operation permit is released.
        **prepared = Some(query.clone());
        Ok(query)
    }

    pub async fn commit(
        &self,
        thread_id: ThreadId,
        query: &ProductionCognitiveMutationQueryV1,
    ) -> Result<ProductionCognitiveCommitAcknowledgementV1, OrdinaryMemoryHostError> {
        self.manager()?;
        let _operation = self
            .operation
            .acquire()
            .await
            .map_err(|_| OrdinaryMemoryHostError::Unavailable)?;
        let (source, draft, facts) = {
            let mut selection = self.selection.lock().await;
            let current = selection
                .as_mut()
                .filter(|current| current.thread_id == thread_id && !current.stopped)
                .ok_or(OrdinaryMemoryHostError::SelectionMismatch)?;
            match &current.material {
                Material::Prepared {
                    query: prepared, ..
                } if prepared.as_ref().as_ref() == Some(query) => {}
                Material::Submitted(submitted) if submitted == query => {
                    return Err(OrdinaryMemoryHostError::AlreadySubmitted);
                }
                Material::Submitted(_) => return Err(OrdinaryMemoryHostError::QueryMismatch),
                Material::Empty | Material::Prepared { .. } => {
                    return Err(OrdinaryMemoryHostError::QueryMismatch);
                }
            }
            let old = std::mem::replace(&mut current.material, Material::Submitted(query.clone()));
            let Material::Prepared {
                source,
                draft,
                facts,
                ..
            } = old
            else {
                return Err(OrdinaryMemoryHostError::QueryMismatch);
            };
            (source, draft, facts)
        };
        // Submitted is installed before await and survives cancellation. No
        // later commit request may repeat this write, even when no reply arrived.
        // The operation permit preserves serialization while the data lock is free.
        let receipt = self
            .writer
            .remember_prepared(
                query,
                &CognitiveAccess::agent_private(self.writer.owner_agent_id().clone()),
                &source,
                &draft,
                &facts,
            )
            .await
            .map_err(|_| OrdinaryMemoryHostError::CommitNotAcknowledged)?;
        Ok(ProductionCognitiveCommitAcknowledgementV1 {
            query: query.clone(),
            memory: receipt.write.memory.id,
            source: receipt.write.source,
            provenance_event_id: receipt.provenance_event_id,
            provenance_outbox_id: receipt.provenance_outbox_id,
            provenance_commit_event_id: receipt.provenance_commit_event_id,
            write_digest: receipt.write_digest,
            projection_output_sha256: receipt.write.projection.output_sha256,
        })
    }

    /// Cold query metadata never restores live capture. A legitimate current
    /// owner of the same lease performs the original historical read checks.
    pub async fn read_commit(
        &self,
        query: &ProductionCognitiveMutationQueryV1,
    ) -> Result<Option<ProductionCognitiveCommitAcknowledgementV1>, ProductionCognitiveReadbackError>
    {
        self.writer
            .read_remember_commit(
                &CognitiveAccess::agent_private(self.writer.owner_agent_id().clone()),
                query,
            )
            .await
    }
}

impl Drop for OrdinaryMemoryHostV1 {
    fn drop(&mut self) {
        if let Some(selection) = self.selection.get_mut().as_mut() {
            // The installed handle may outlive this host; stop future capture
            // without cancelling the actual provider or undoing durable writes.
            let _ = selection.capture.stop();
            if let Some(thread) = selection.thread.upgrade() {
                thread
                    .thread_extension_data()
                    .remove_if_same(&selection.capture);
            }
        }
    }
}
