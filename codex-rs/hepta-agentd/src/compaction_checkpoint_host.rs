//! Named Agentd product host for durable cognitive compaction checkpoints.
//!
//! The host composes the existing production writer owner with the canonical
//! compact.engine coordinator. It does not mint memory-write or compaction
//! authority and it never accepts a raw candidate, proof or trust key.

use std::collections::VecDeque;
use std::sync::Arc;
use std::sync::Mutex;
use std::time::Duration;
use std::time::Instant;

use codex_hepta_compact_engine::durable_v2::CompactionPublicationReceiptV2;
use codex_hepta_compact_engine::durable_v2::DurableCompactionOutboxEventV1;
use codex_hepta_compact_engine::durable_v2::MemoryCheckpointCoordinatorV2;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionPublicationV1;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionSelectionV2;
use codex_hepta_types::Digest32;
use tokio::sync::Semaphore;
use tokio::sync::SemaphorePermit;

use crate::AgentdError;
use crate::AgentdProductionWriterHost;

pub const AGENTD_COMPACTION_SCHEDULER_CALLER_V1: &str = "agentd.runtime.compaction-scheduler.v1";
const MAX_TIMING_SAMPLES: usize = 512;

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactEngineLatencySummaryV1 {
    pub p50_micros: u64,
    pub p95_micros: u64,
    pub p99_micros: u64,
    pub maximum_micros: u64,
}

#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub struct CompactEngineHostMetricsV1 {
    pub sample_count: u64,
    pub successful_operations: u64,
    pub failed_operations: u64,
    pub queue_wait: CompactEngineLatencySummaryV1,
    pub end_to_end: CompactEngineLatencySummaryV1,
}

#[derive(Clone, Copy)]
struct TimingSample {
    queue_wait: Duration,
    end_to_end: Duration,
    succeeded: bool,
}

struct TimingWindow(VecDeque<TimingSample>);

impl TimingWindow {
    fn record(&mut self, sample: TimingSample) {
        if self.0.len() == MAX_TIMING_SAMPLES {
            self.0.pop_front();
        }
        self.0.push_back(sample);
    }
}

#[derive(Clone)]
pub struct AgentdCompactionCheckpointHostV1 {
    production_writer: Arc<AgentdProductionWriterHost>,
    owner_id: String,
    coordinator: Arc<Mutex<Arc<MemoryCheckpointCoordinatorV2>>>,
    operation: Arc<Semaphore>,
    timing: Arc<Mutex<TimingWindow>>,
}

impl AgentdCompactionCheckpointHostV1 {
    #[allow(clippy::too_many_arguments)]
    pub async fn open(
        production_writer: Arc<AgentdProductionWriterHost>,
        database_url: &str,
        pinned_root_key: [u8; 32],
        manifest_chain: &[Vec<u8>],
        lease_token: &str,
        lease_epoch: u64,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<Self, AgentdError> {
        production_writer
            .writer()
            .verify_current_authority()
            .await?;
        let owner_id = production_writer
            .writer()
            .owner_agent_id()
            .as_str()
            .to_string();
        let coordinator = MemoryCheckpointCoordinatorV2::open_with_manifest_chain(
            database_url,
            &owner_id,
            pinned_root_key,
            manifest_chain,
            lease_token,
            lease_epoch,
            lease_expires_at_unix_seconds,
            now_unix_seconds,
        )
        .await
        .map_err(AgentdError::from)?;
        coordinator
            .verify_integrity(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        coordinator
            .reconcile_claims(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        production_writer
            .writer()
            .verify_current_authority()
            .await?;
        Ok(Self {
            production_writer,
            owner_id,
            coordinator: Arc::new(Mutex::new(Arc::new(coordinator))),
            operation: Arc::new(Semaphore::new(1)),
            timing: Arc::new(Mutex::new(TimingWindow(VecDeque::with_capacity(
                MAX_TIMING_SAMPLES,
            )))),
        })
    }

    #[must_use]
    pub fn owner_agent_id(&self) -> &str {
        &self.owner_id
    }

    /// The generation already authenticated by the existing production host.
    #[must_use]
    pub fn spawn_generation(&self) -> u64 {
        self.production_writer.spawn_generation()
    }

    /// A bounded process-local sample of checkpoint publications and recoveries.
    /// These observations are neither a durable receipt nor a service guarantee.
    pub async fn metrics_snapshot(&self) -> CompactEngineHostMetricsV1 {
        let samples = {
            let timing = self
                .timing
                .lock()
                .unwrap_or_else(std::sync::PoisonError::into_inner);
            timing.0.clone()
        };
        summarize_timings(samples)
    }

    // Serialize a complete host operation, then validate current authority after
    // the wait. The state mutex only protects the in-memory manifest snapshot.
    async fn checked_coordinator(
        &self,
        timing: Option<(Instant, &mut Option<Duration>)>,
    ) -> Result<(SemaphorePermit<'_>, Arc<MemoryCheckpointCoordinatorV2>), AgentdError> {
        let operation = self.operation.acquire().await.map_err(compaction_error)?;
        if let Some((queued_at, queue_wait)) = timing {
            *queue_wait = Some(queued_at.elapsed());
        }
        self.production_writer
            .writer()
            .verify_current_authority()
            .await?;
        let coordinator = self.coordinator.lock().map_err(compaction_error)?.clone();
        Ok((operation, coordinator))
    }

    fn record_timing(&self, started: Instant, queue_wait: Option<Duration>, succeeded: bool) {
        let end_to_end = started.elapsed();
        self.timing
            .lock()
            .unwrap_or_else(std::sync::PoisonError::into_inner)
            .record(TimingSample {
                queue_wait: queue_wait.unwrap_or(end_to_end),
                end_to_end,
                succeeded,
            });
    }

    pub async fn renew_owner_lease(
        &self,
        lease_expires_at_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .renew_lease(lease_expires_at_unix_seconds, now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn install_successor_manifest(
        &self,
        manifest_bytes: &[u8],
        now_unix_seconds: u64,
    ) -> Result<Digest32, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        let mut successor = (*coordinator).clone();
        let digest = successor
            .install_successor_manifest(manifest_bytes, now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        *self.coordinator.lock().map_err(compaction_error)? = Arc::new(successor);
        Ok(digest)
    }

    pub async fn publish_checkpoint(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        now_unix_seconds: u64,
    ) -> Result<CompactionPublicationReceiptV2, AgentdError> {
        let started = Instant::now();
        let mut queue_wait = None;
        let result = async {
            let (_operation, coordinator) = self
                .checked_coordinator(Some((started, &mut queue_wait)))
                .await?;
            coordinator
                .publish_verified_checkpoint(
                    idempotency_key,
                    publication,
                    retain_source_until_unix_seconds,
                    now_unix_seconds,
                )
                .await
                .map_err(AgentdError::from)
        }
        .await;
        self.record_timing(started, queue_wait, result.is_ok());
        result
    }

    /// Read CURRENT under the existing serialized owner and authority checks.
    /// This does not reconcile claims or finalize pending admissions.
    pub async fn read_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, AgentdError> {
        let started = Instant::now();
        let mut queue_wait = None;
        let result = async {
            let (_operation, coordinator) = self
                .checked_coordinator(Some((started, &mut queue_wait)))
                .await?;
            let selection = coordinator
                .read_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
                .await
                .map_err(AgentdError::from)?;
            // A historical signature does not outlive current writer authority.
            self.production_writer
                .writer()
                .verify_current_authority()
                .await?;
            Ok(selection)
        }
        .await;
        self.record_timing(started, queue_wait, result.is_ok());
        result
    }

    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        now_unix_seconds: u64,
    ) -> Result<Option<VerifiedCompactionSelectionV2>, AgentdError> {
        let started = Instant::now();
        let mut queue_wait = None;
        let result = async {
            let (_operation, coordinator) = self
                .checked_coordinator(Some((started, &mut queue_wait)))
                .await?;
            let selection = coordinator
                .recover_current_checkpoint(scope_id, purpose_id, now_unix_seconds)
                .await
                .map_err(AgentdError::from)?;
            // A historical signature does not outlive current writer authority.
            self.production_writer
                .writer()
                .verify_current_authority()
                .await?;
            Ok(selection)
        }
        .await;
        self.record_timing(started, queue_wait, result.is_ok());
        result
    }

    pub async fn revoke_checkpoint(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
    ) -> Result<Digest32, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .revoke_checkpoint(checkpoint_digest, reason_digest, revoked_at_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn release_source_retention(
        &self,
        checkpoint_digest: Digest32,
        now_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .release_source_retention(checkpoint_digest, now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn claim_next_publication_event(
        &self,
        now_unix_seconds: u64,
        claim_token: &str,
    ) -> Result<Option<DurableCompactionOutboxEventV1>, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .claim_next_outbox(now_unix_seconds, claim_token)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn complete_publication_event(
        &self,
        event: &DurableCompactionOutboxEventV1,
        delivered_at_unix_seconds: u64,
    ) -> Result<(), AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .complete_outbox(event, delivered_at_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn reconcile_startup(&self, now_unix_seconds: u64) -> Result<u64, AgentdError> {
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .verify_integrity(now_unix_seconds)
            .await
            .map_err(AgentdError::from)?;
        coordinator
            .reconcile_claims(now_unix_seconds)
            .await
            .map_err(AgentdError::from)
    }
}

fn compaction_error(error: impl std::fmt::Display) -> AgentdError {
    AgentdError::Protocol(format!(
        "compact.engine product boundary rejected the operation: {error}"
    ))
}

fn summarize_timings(samples: VecDeque<TimingSample>) -> CompactEngineHostMetricsV1 {
    let sample_count = samples.len() as u64;
    let successful_operations = samples.iter().filter(|sample| sample.succeeded).count() as u64;
    CompactEngineHostMetricsV1 {
        sample_count,
        successful_operations,
        failed_operations: sample_count - successful_operations,
        queue_wait: latency_summary(samples.iter().map(|sample| sample.queue_wait).collect()),
        end_to_end: latency_summary(samples.iter().map(|sample| sample.end_to_end).collect()),
    }
}

fn latency_summary(mut values: Vec<Duration>) -> CompactEngineLatencySummaryV1 {
    if values.is_empty() {
        return CompactEngineLatencySummaryV1::default();
    }
    values.sort_unstable();
    let [p50_micros, p95_micros, p99_micros, maximum_micros] =
        [50, 95, 99, 100].map(|percentile| {
            let rank = (values.len() * percentile).div_ceil(100);
            u64::try_from(values[rank - 1].as_micros()).unwrap_or(u64::MAX)
        });
    CompactEngineLatencySummaryV1 {
        p50_micros,
        p95_micros,
        p99_micros,
        maximum_micros,
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn rolling_timing_window_retains_only_recent_completed_operations() {
        let mut window = TimingWindow(VecDeque::new());
        let abandoned = TimingSample {
            queue_wait: Duration::MAX,
            end_to_end: Duration::MAX,
            succeeded: false,
        };
        window.record(abandoned);
        for index in 1..=MAX_TIMING_SAMPLES as u64 {
            window.record(TimingSample {
                queue_wait: Duration::from_micros(index),
                end_to_end: Duration::from_micros(index * 2),
                succeeded: index.is_multiple_of(2),
            });
        }
        let summary = summarize_timings(window.0);
        assert_eq!(summary.sample_count, 512);
        assert_eq!(summary.successful_operations, 256);
        assert_eq!(summary.failed_operations, 256);
        assert_eq!(
            summary.queue_wait,
            CompactEngineLatencySummaryV1 {
                p50_micros: 256,
                p95_micros: 487,
                p99_micros: 507,
                maximum_micros: 512,
            }
        );
        assert_eq!(summary.end_to_end.maximum_micros, 1024);
    }
}
