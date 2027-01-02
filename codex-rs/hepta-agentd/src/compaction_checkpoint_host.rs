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

use codex_hepta_compact_engine::durable_v2::CompactionAdmissionReconciliationSummaryV1;
use codex_hepta_compact_engine::durable_v2::CompactionClaimReconciliationSummaryV1;
use codex_hepta_compact_engine::durable_v2::CompactionOperationStatusV1;
use codex_hepta_compact_engine::durable_v2::CompactionOutboxClaimRequestV3;
use codex_hepta_compact_engine::durable_v2::CompactionPublicationReceiptV2;
use codex_hepta_compact_engine::durable_v2::CompactionRecoveryStartupSummaryV1;
use codex_hepta_compact_engine::durable_v2::CurrentSourceValidatedRecoveryErrorV1;
use codex_hepta_compact_engine::durable_v2::CurrentSourceValidatedSelectionV1;
use codex_hepta_compact_engine::durable_v2::DurableCompactionOutboxClaimV2;
use codex_hepta_compact_engine::durable_v2::DurableCompactionOutboxEventV1;
use codex_hepta_compact_engine::durable_v2::MemoryCheckpointCoordinatorV2;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionPublicationV1;
use codex_hepta_compact_engine::durable_v2::VerifiedCompactionSelectionV2;
use codex_hepta_compact_engine::operational_contract::CurrentSourceUseValidatorV1;
use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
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
    #[cfg(test)]
    pub(crate) async fn hold_mutation_operation_for_test(
        &self,
    ) -> Result<SemaphorePermit<'_>, AgentdError> {
        self.operation.acquire().await.map_err(compaction_error)
    }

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

    /// Bind runtime recovery to this exact independently recovered writer.
    /// A clone with added dispatch targets is allowed; a same-identity but
    /// independently constructed writer or qualification-only host is not.
    pub(crate) fn require_runtime_writer(
        &self,
        identity: &crate::AgentdIdentity,
        writer: &AgentdProductionWriterHost,
    ) -> Result<(), AgentdError> {
        let bound = self.production_writer.writer();
        let supplied = writer.writer();
        if self.owner_id != identity.agent_id.as_str()
            || bound.owner_agent_id() != &identity.agent_id
            || supplied.owner_agent_id() != &identity.agent_id
            || self.production_writer.spawn_generation() != identity.spawn_generation
            || writer.spawn_generation() != identity.spawn_generation
            || !Arc::ptr_eq(&bound, &supplied)
        {
            return Err(AgentdError::GenerationFenced(
                "compaction recovery is not bound to the runtime's exact writer owner".to_string(),
            ));
        }
        if self.production_writer.production_mutation().is_none()
            || writer.production_mutation().is_none()
        {
            return Err(AgentdError::Invalid(
                "compaction recovery requires retained live production-writer authority"
                    .to_string(),
            ));
        }
        Ok(())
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

    /// Explicit live-clock publication. The same borrowed clock covers every
    /// reservation, artifact and finalization transaction. Postcommit failure
    /// can mean durable progress; resolve with the original operation key.
    pub async fn publish_checkpoint_with_clock(
        &self,
        idempotency_key: &str,
        publication: &VerifiedCompactionPublicationV1,
        retain_source_until_unix_seconds: u64,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionPublicationReceiptV2, AgentdError> {
        let started = Instant::now();
        let mut queue_wait = Some(Duration::ZERO);
        let result = async {
            let clock = CompactionOperationClock::new(authority_clock);
            clock.now_unix_ms().map_err(compaction_error)?;
            queue_wait = None;
            let queued_at = Instant::now();
            let (_operation, coordinator) = self
                .checked_coordinator(Some((queued_at, &mut queue_wait)))
                .await?;
            coordinator
                .publish_verified_checkpoint_with_clock(
                    idempotency_key,
                    publication,
                    retain_source_until_unix_seconds,
                    &clock,
                )
                .await
                .map_err(AgentdError::from)
        }
        .await;
        self.record_timing(started, queue_wait, result.is_ok());
        result
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// This route does not advertise fresh live-clock checks after waits.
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

    /// Return a payload only after explicit current-source admission.
    ///
    /// The existing complete-operation permit remains held across both
    /// external waits. The final transaction occurs after the writer-authority
    /// check, so it samples the same clock again before releasing the payload.
    pub async fn recover_current_checkpoint(
        &self,
        scope_id: &str,
        purpose_id: &str,
        authority_clock: &dyn AuthorityClock,
        validator: &dyn CurrentSourceUseValidatorV1,
    ) -> Result<Option<CurrentSourceValidatedSelectionV1>, AgentdError> {
        let started = Instant::now();
        let mut queue_wait = None;
        let result = async {
            let (_operation, coordinator) = self
                .checked_coordinator(Some((started, &mut queue_wait)))
                .await?;
            let Some(mut prepared) = coordinator
                .prepare_current_source_use(scope_id, purpose_id, authority_clock)
                .await?
            else {
                self.production_writer
                    .writer()
                    .verify_current_authority()
                    .await?;
                return Ok(None);
            };
            let now = prepared.validation_time_unix_seconds()?;
            let receipt = validator
                .validate_current_use(prepared.binding(), now)
                .await
                .map_err(CurrentSourceValidatedRecoveryErrorV1::from)?;
            prepared.validate_receipt(&receipt)?;
            self.production_writer
                .writer()
                .verify_current_authority()
                .await?;
            coordinator
                .finish_current_source_use(prepared, receipt)
                .await
                .map(Some)
                .map_err(AgentdError::from)
        }
        .await;
        self.record_timing(started, queue_wait, result.is_ok());
        result
    }

    /// Resolve an uncertain publication result by its original idempotency key.
    /// The result is a historical operation status, not current-source admission.
    pub async fn query_publication_operation(
        &self,
        idempotency_key: &str,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionOperationStatusV1, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .query_operation(idempotency_key, &clock)
            .await
            .map_err(AgentdError::from)
    }

    /// Explicit live-clock revocation. The original event time remains part
    /// of the immutable digest; the supplied clock is the execution clock.
    pub async fn revoke_checkpoint_with_clock(
        &self,
        checkpoint_digest: Digest32,
        reason_digest: Digest32,
        revoked_at_unix_seconds: u64,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<Digest32, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .revoke_checkpoint_with_clock(
                checkpoint_digest,
                reason_digest,
                revoked_at_unix_seconds,
                &clock,
            )
            .await
            .map_err(AgentdError::from)
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// This route does not advertise fresh live-clock checks after waits.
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

    /// Explicit live-clock release with the existing settlement, child and
    /// retention prerequisites and immutable known release timestamp.
    pub async fn release_source_retention_with_clock(
        &self,
        checkpoint_digest: Digest32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<(), AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .release_source_retention_with_clock(checkpoint_digest, &clock)
            .await
            .map_err(AgentdError::from)
    }

    /// Compatibility entry: one caller-supplied whole-second timestamp.
    /// This route does not advertise fresh live-clock checks after waits.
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

    /// Worker claims retain this host's complete-operation serialization and
    /// writer-authority check. The borrowed clock also covers the permit wait.
    pub async fn claim_next_publication_event_for_worker(
        &self,
        request: CompactionOutboxClaimRequestV3<'_>,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<Option<DurableCompactionOutboxClaimV2>, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .claim_next_outbox_for_worker(request, &clock)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn complete_publication_claim(
        &self,
        claim: &DurableCompactionOutboxClaimV2,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<(), AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .complete_outbox_claim(claim, &clock)
            .await
            .map_err(AgentdError::from)
    }

    pub async fn reconcile_publication_claims(
        &self,
        limit: u32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionClaimReconciliationSummaryV1, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .reconcile_claims_bounded(limit, &clock)
            .await
            .map_err(AgentdError::from)
    }

    /// Metadata-only bounded admission recovery under the existing complete
    /// operation permit and live production-writer check after acquiring it.
    /// The result does not authorize current source or payload use.
    pub async fn reconcile_publication_admissions(
        &self,
        limit: u32,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionAdmissionReconciliationSummaryV1, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .reconcile_admissions_bounded(limit, &clock)
            .await
            .map_err(AgentdError::from)
    }

    /// Explicit clocked recovery of one original 256-row batch per phase.
    /// The legacy supplied-seconds startup API remains distinct. Runtime
    /// construction must provide its actual protected clock before adopting
    /// this path; this method does not manufacture that dependency.
    pub async fn reconcile_startup_with_clock(
        &self,
        authority_clock: &dyn AuthorityClock,
    ) -> Result<CompactionRecoveryStartupSummaryV1, AgentdError> {
        let clock = CompactionOperationClock::new(authority_clock);
        clock.now_unix_ms().map_err(compaction_error)?;
        let (_operation, coordinator) = self.checked_coordinator(/*timing*/ None).await?;
        coordinator
            .reconcile_startup_with_clock(&clock)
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

// This adapter adds only rollback detection for this one host operation. It
// borrows the supplied clock, does not cache successful authority, and never
// substitutes a System clock or manufactures a trust attestation.
struct CompactionOperationClock<'a> {
    source: &'a dyn AuthorityClock,
    last_milliseconds: Mutex<Option<u64>>,
}

impl<'a> CompactionOperationClock<'a> {
    fn new(source: &'a dyn AuthorityClock) -> Self {
        Self {
            source,
            last_milliseconds: Mutex::new(None),
        }
    }
}

impl AuthorityClock for CompactionOperationClock<'_> {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        let mut previous = self
            .last_milliseconds
            .lock()
            .map_err(|_| AuthorityTrustError::Unavailable)?;
        let now = self.source.now_unix_ms()?;
        if previous.is_some_and(|previous| now < previous) {
            return Err(AuthorityTrustError::Conflict);
        }
        *previous = Some(now);
        Ok(now)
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
            let rank = (values.len() * percentile).div_ceil(/*rhs*/ 100);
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
#[path = "compaction_checkpoint_host_tests.rs"]
mod tests;
