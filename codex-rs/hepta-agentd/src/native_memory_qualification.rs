//! Explicit lifecycle and original callback format for controlled qualification.
//! These APIs use the same qualified cell worker as the existing native-cell
//! runtime profile. They do not enroll a default daemon factory or claim its
//! independent current-owner or journal-reconciliation qualification.

use std::future::Future;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_memory::MemoryCellQueryV1;
use codex_hepta_types::StableId;
use tokio_util::sync::CancellationToken;

use super::AgentdNativeMemoryCell;
use crate::AgentdError;
use crate::AgentdNativeMemoryShadowOwner;
use crate::NativeMemoryContextAuthorityV1;
use crate::NativeMemoryError;
use crate::NativeMemoryShadowFilesV1;
use crate::NativeMemoryShadowProfileV1;
use crate::RuntimeTasks;
use crate::native_memory_shadow_namespace::reject;
use crate::native_memory_tick_owner::NativeMemoryShadowFormat;

impl AgentdNativeMemoryCell {
    /// Explicitly preserve the original native-shadow V1/V2 receipt namespace
    /// for controlled qualification. Source, context and independent witness
    /// checks are identical to the existing managed legacy enrollment path.
    pub async fn legacy_shadow_owner<C: NativeMemoryContextAuthorityV1 + 'static>(
        &self,
        files: NativeMemoryShadowFilesV1,
        profile: NativeMemoryShadowProfileV1,
        context: C,
    ) -> Result<Arc<AgentdNativeMemoryShadowOwner<C>>, NativeMemoryError> {
        let host = self.shadow_binding();
        let now = std::time::SystemTime::now()
            .duration_since(std::time::UNIX_EPOCH)
            .map_err(reject)?
            .as_millis();
        let query = MemoryCellQueryV1 {
            request_id: StableId::new("memory-cell-shadow-install").map_err(reject)?,
            key: host.key.clone(),
            deadline_unix_ms: u64::try_from(now).map_err(reject)? + 300_000,
        };
        AgentdNativeMemoryShadowOwner::open_for_query_with_format(
            host,
            files,
            profile,
            context,
            &query,
            NativeMemoryShadowFormat::LegacyNativeV1,
        )
        .await
    }

    /// Own and join the existing qualified native-cell worker while the supplied
    /// operation runs. Completion requests shutdown, never authorizes a read.
    /// Errors, cancellation or unconfirmed work cannot become a successful ACK.
    pub async fn run_qualification_until<S>(&self, completion: S) -> Result<(), AgentdError>
    where
        S: Future<Output = Result<(), AgentdError>> + Send,
    {
        let cancellation = CancellationToken::new();
        let mut tasks = RuntimeTasks::new(cancellation.clone(), Duration::from_secs(/*secs*/ 3))?;
        tasks.spawn_required(
            "native-memory-qualification",
            self.lifecycle.prepare_worker(cancellation)?,
        )?;
        let outcome = tasks.run_until(completion).await;
        self.confirm_shutdown()?;
        outcome
    }
}
