//! Explicit runtime admission for the existing compaction metadata owner.
//!
//! This schedules bounded durable recovery only. It neither produces new
//! checkpoints nor dispatches publication events or grants current payload use.
//! The composition owner supplies an independently recovered writer, the opened
//! compaction host and the same protected time domain that issued its leases.

use std::fs::File;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_contracts::AuthorityClock;
use tokio::time::sleep;
use tokio_util::sync::CancellationToken;

use crate::AgentdConfig;
use crate::AgentdError;
use crate::AgentdIdentity;
use crate::AgentdProductionWriterHost;
use crate::AgentdState;
use crate::compaction_checkpoint_host::AgentdCompactionCheckpointHostV1;

/// Opt-in metadata recovery for an explicitly supplied compaction owner.
/// No clock, root key, verifier, manifest or delivery target is manufactured.
pub struct AgentdCompactionRecoveryRuntimeConfigV1 {
    host: Arc<AgentdCompactionCheckpointHostV1>,
    clock: Arc<dyn AuthorityClock>,
    interval: Duration,
}

impl AgentdCompactionRecoveryRuntimeConfigV1 {
    pub fn new(
        host: Arc<AgentdCompactionCheckpointHostV1>,
        clock: Arc<dyn AuthorityClock>,
        interval: Duration,
    ) -> Result<Self, AgentdError> {
        if interval.is_zero() {
            return Err(AgentdError::Invalid(
                "compaction recovery interval must be non-zero".to_string(),
            ));
        }
        Ok(Self {
            host,
            clock,
            interval,
        })
    }

    pub(crate) fn require_configuration(&self, config: &AgentdConfig) -> Result<(), AgentdError> {
        let writer = config.production_writer_host().ok_or_else(|| {
            AgentdError::Invalid(
                "compaction recovery requires an independently recovered production writer"
                    .to_string(),
            )
        })?;
        self.host
            .require_runtime_writer(config.identity(), writer.as_ref())
    }

    pub(crate) fn attach(
        self,
        identity: &AgentdIdentity,
        writer: Arc<AgentdProductionWriterHost>,
    ) -> Result<CompactionRecoveryRuntimeOwnerV1, AgentdError> {
        self.host
            .require_runtime_writer(identity, writer.as_ref())?;
        Ok(CompactionRecoveryRuntimeOwnerV1 {
            host: self.host,
            clock: self.clock,
            interval: self.interval,
            writer,
        })
    }
}

pub(crate) struct CompactionRecoveryRuntimeOwnerV1 {
    host: Arc<AgentdCompactionCheckpointHostV1>,
    clock: Arc<dyn AuthorityClock>,
    interval: Duration,
    writer: Arc<AgentdProductionWriterHost>,
}

impl CompactionRecoveryRuntimeOwnerV1 {
    pub(crate) async fn reconcile_once(&self, state: &AgentdState) -> Result<(), AgentdError> {
        state.refresh_generation()?;
        // The host holds its original complete-operation permit and verifies
        // the live writer after waiting. Both 256-row phases borrow this clock;
        // their SQLite transactions resample after lock waits and reject expiry.
        self.host
            .reconcile_startup_with_clock(self.clock.as_ref())
            .await?;
        // Reconciliation may have committed metadata before this check. A
        // failure remains an uncertain result, never a dispatch acknowledgement.
        self.writer.writer().verify_current_authority().await?;
        state.refresh_generation()?;
        Ok(())
    }

    pub(crate) async fn run(
        self,
        state: Arc<AgentdState>,
        cancellation: CancellationToken,
        writer_lock: Arc<File>,
    ) -> Result<(), AgentdError> {
        // Retain the same process writer lock until this supervised task drops.
        // No independent blocking task or unsupervised worker is introduced.
        let _writer_lock = writer_lock;
        loop {
            tokio::select! {
                biased;
                () = cancellation.cancelled() => return Ok(()),
                () = sleep(self.interval) => {}
            }
            // Do not select cancellation across a metadata operation. The
            // existing RuntimeTasks drain/abort policy owns final shutdown;
            // an interrupted operation is reconciled, never blindly replayed.
            self.reconcile_once(state.as_ref()).await?;
        }
    }
}
