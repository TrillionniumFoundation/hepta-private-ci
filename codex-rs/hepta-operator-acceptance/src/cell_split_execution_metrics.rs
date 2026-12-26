//! Phase observations around the existing durable owner state machine.
//!
//! Admission can refuse a new intent. Observation failure after an original
//! effect settles cannot turn its successful receipt into a retryable error.

use std::time::Instant;

use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;

use super::CellSplitExecutionErrorV1;
use super::CellSplitExecutionOwnerV1;
use super::CellSplitExecutionPortV1;
use super::CellSplitExecutionReceiptV1;

impl<P: CellSplitExecutionPortV1> CellSplitExecutionOwnerV1<P> {
    /// Preserve the existing prepared-intent recovery path. Only the callback
    /// for a new intent checks sink health, after original-owner preflight and
    /// before the owner writes a prepared frame or dispatches any effect.
    pub fn advance_with_admission_and_metrics(
        &mut self,
        metric_sink: &dyn PhaseMetricSinkV1,
        mut revalidate: impl FnMut() -> Result<(), String>,
    ) -> Result<Option<CellSplitExecutionReceiptV1>, CellSplitExecutionErrorV1> {
        let scope_digest: Digest32 = self.plan.scope_digest.parse().map_err(|_| {
            CellSplitExecutionErrorV1::Invalid("metric scope differs from frozen plan")
        })?;
        let operation_digest: Digest32 = self.plan_digest.parse().map_err(|_| {
            CellSplitExecutionErrorV1::Invalid("metric operation differs from frozen plan")
        })?;
        let started = Instant::now();
        let result = self.advance_with_admission(|| {
            if !metric_sink.healthy() {
                return Err("Evidence-owned durable phase metric sink is unavailable".to_string());
            }
            let admitted_at = Instant::now();
            let admitted = revalidate();
            let recorded = metric_sink.record(PhaseMetricEventV1 {
                scope_digest,
                operation_digest,
                phase: PhaseMetricKindV1::Admission,
                latency_micros: u64::try_from(admitted_at.elapsed().as_micros())
                    .unwrap_or(u64::MAX),
                succeeded: admitted.is_ok(),
            });
            // Preserve an independent authority rejection if observation also
            // fails. A metric never turns a denied selection into permission.
            admitted?;
            recorded.map_err(|_| {
                "Evidence-owned durable phase metric sink rejected admission observation"
                    .to_string()
            })?;
            if !metric_sink.healthy() {
                return Err(
                    "Evidence-owned durable phase metric sink became unavailable".to_string(),
                );
            }
            Ok(())
        });
        // A pending recovery can return a real committed receipt while the
        // sink is unhealthy. Keep that result and never dispatch it again
        // merely because this best-effort post-settlement observation fails.
        let _ = metric_sink.record(PhaseMetricEventV1 {
            scope_digest,
            operation_digest,
            phase: PhaseMetricKindV1::Wal,
            latency_micros: u64::try_from(started.elapsed().as_micros()).unwrap_or(u64::MAX),
            succeeded: result.is_ok(),
        });
        result
    }
}
