//! Durable telemetry acknowledgments on the original CellSplit owner.
//! These local records bind a successful Evidence flush to a signed effect;
//! neither the records nor this audit can authorize another physical effect.

use std::fs;
use std::path::Path;
use std::str::FromStr;
use std::sync::Arc;
use std::time::Duration;

use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use serde::Deserialize;
use serde::Serialize;

use super::CellSplitExecutionErrorV1;
use super::CellSplitExecutionIntentV1;
use super::CellSplitExecutionOwnerV1;
use super::CellSplitExecutionPortV1;
use super::CellSplitExecutionReceiptV1;
use super::CellSplitExecutionStepV1;
use super::STEP_COUNT;
use super::decode_committed_receipt;
use super::frame_path;
use super::read_frame;
use super::read_frame_with_snapshot;
use super::verify_split_frame_namespace;
use crate::durable::canonical_json;
use crate::durable::same_file_snapshot;
use crate::durable::sha256;
use crate::durable::write_private_new_with_snapshot;

const METRICS_ACK_SCHEMA: &str = "hepta.learning.cell-split.metrics-ack.v1";

/// Exact local Evidence ACK binding to an independently signed effect.
/// Original live owner readback remains necessary to prove the operation.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitMetricsAcknowledgedStepV1 {
    pub index: usize,
    pub step: CellSplitExecutionStepV1,
    pub owner_id: String,
    pub idempotency_key: String,
    pub committed_owner_receipt_digest: String,
    pub original_metrics_ack_frame_digest: String,
}

/// Read-only result from the original exclusively locked Split ledger.
/// This is not an independent Evidence signature, approval or Final-use.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct CellSplitVerifiedMetricsLedgerV1 {
    pub plan_digest: String,
    pub transcript_digest: String,
    pub acknowledged_steps: Vec<CellSplitMetricsAcknowledgedStepV1>,
    pub all_four_original_signed_owner_readbacks: bool,
    pub all_four_original_metrics_ack_frames: bool,
    pub production_activation_authorized: bool,
}

/// Capture presence, exact bytes and the original opened identity before any
/// remote recovery callback. Malformed prior telemetry remains inspectable as
/// forensic data; only the strict ACK audit may accept its canonical binding.
pub(super) fn capture_original_metrics_ack_frames(
    root: &Path,
) -> Result<Vec<Option<(Vec<u8>, fs::Metadata)>>, CellSplitExecutionErrorV1> {
    (0..STEP_COUNT)
        .map(|index| read_frame_with_snapshot(&frame_path(root, index, "metrics-acked")))
        .collect()
}

/// Equal bytes on a substituted inode do not preserve live custody. Absence
/// is pinned too: a callback cannot inject an unobserved positive ACK.
pub(super) fn verify_original_metrics_ack_frames(
    root: &Path,
    original: &[Option<(Vec<u8>, fs::Metadata)>],
) -> Result<(), CellSplitExecutionErrorV1> {
    if original.len() != STEP_COUNT {
        return Err(CellSplitExecutionErrorV1::Invalid(
            "metrics frame inventory",
        ));
    }
    for (index, expected) in original.iter().enumerate() {
        let current = read_frame_with_snapshot(&frame_path(root, index, "metrics-acked"))?;
        match (expected, current) {
            (None, None) => {}
            (Some((bytes, identity)), Some((current_bytes, current_identity)))
                if bytes == &current_bytes && same_file_snapshot(identity, &current_identity) => {}
            _ => {
                return Err(CellSplitExecutionErrorV1::Invalid(
                    "original metrics acknowledgment changed",
                ));
            }
        }
    }
    Ok(())
}

pub(super) fn metrics_ack_bytes(
    receipt: &CellSplitExecutionReceiptV1,
) -> Result<Vec<u8>, CellSplitExecutionErrorV1> {
    Ok(canonical_json(&(
        METRICS_ACK_SCHEMA,
        &receipt.intent.idempotency_key,
        &receipt.receipt_digest,
    ))?)
}

impl<P: CellSplitExecutionPortV1> CellSplitExecutionOwnerV1<P> {
    /// Optional coordinator-observed timing. The caller must still admit the
    /// exact Scope and Final-use; telemetry never grants any original effect.
    pub fn with_metric_sink(mut self, sink: Arc<dyn PhaseMetricSinkV1>) -> Self {
        self.metric_sink = Some(sink);
        self
    }

    pub(super) fn ensure_metrics_ready_for_new_effect(
        &mut self,
    ) -> Result<(), CellSplitExecutionErrorV1> {
        if self.metrics_poisoned
            || self
                .metric_sink
                .as_ref()
                .is_some_and(|sink| !sink.healthy())
        {
            self.metrics_poisoned = true;
            return Err(CellSplitExecutionErrorV1::Invalid(
                "cell split telemetry unavailable for new effects",
            ));
        }
        Ok(())
    }

    /// Record only an actual RPC/signature observation. A failed record
    /// fences future new effects; it never causes re-execution of a prepared
    /// original effect or invents its lost dispatch latency during recovery.
    pub(super) fn record_phase_metric(
        &mut self,
        intent: &CellSplitExecutionIntentV1,
        phase: PhaseMetricKindV1,
        elapsed: Duration,
        succeeded: bool,
    ) {
        let Some(sink) = self.metric_sink.as_ref() else {
            return;
        };
        let (Ok(scope_digest), Ok(operation_digest)) = (
            Digest32::from_str(&self.plan.scope_digest),
            Digest32::from_str(&intent.idempotency_key),
        ) else {
            self.metrics_poisoned = true;
            return;
        };
        if sink
            .record(PhaseMetricEventV1 {
                scope_digest,
                operation_digest,
                phase,
                latency_micros: u64::try_from(elapsed.as_micros()).unwrap_or(u64::MAX),
                succeeded,
            })
            .is_err()
        {
            self.metrics_poisoned = true;
        }
    }

    /// Missing or corrupted predecessor ACKs fence new effects after restart.
    /// A diagnostic signed transcript may still report the physical effect.
    pub(super) fn verify_metrics_committed_prefix(&self) -> Result<(), CellSplitExecutionErrorV1> {
        if self.metric_sink.is_none() {
            return Ok(());
        }
        verify_original_metrics_ack_frames(&self.root, &self.metrics_ack_frames)?;
        for index in 0..self.cursor {
            let bytes = read_frame(&frame_path(&self.root, index, "committed"))?.ok_or(
                CellSplitExecutionErrorV1::Invalid("metrics owner lost original committed step"),
            )?;
            let receipt = decode_committed_receipt(&bytes)?;
            if read_frame(&frame_path(&self.root, index, "metrics-acked"))?
                != Some(metrics_ack_bytes(&receipt)?)
            {
                return Err(CellSplitExecutionErrorV1::Invalid(
                    "cell split metrics acknowledgment missing or changed",
                ));
            }
        }
        for index in self.cursor..STEP_COUNT {
            if read_frame(&frame_path(&self.root, index, "metrics-acked"))?.is_some() {
                return Err(CellSplitExecutionErrorV1::Invalid(
                    "unexpected future metrics acknowledgment",
                ));
            }
        }
        Ok(())
    }

    /// The physical effect is already committed. A flush or local persistence
    /// failure can deny only subsequent new effects, never turn this receipt
    /// into a request to dispatch the original operation again.
    pub(super) fn acknowledge_committed_metrics(
        &mut self,
        index: usize,
        receipt: &CellSplitExecutionReceiptV1,
    ) {
        if self.metric_sink.is_none() {
            return;
        }
        if self.metrics_poisoned || self.verify_local_prefix_after_callback().is_err() {
            self.metrics_poisoned = true;
            return;
        }
        let flushed = self
            .metric_sink
            .as_ref()
            .is_some_and(|sink| sink.flush().is_ok() && sink.healthy());
        if !flushed {
            self.metrics_poisoned = true;
            return;
        }
        let accepted = (|| -> Result<(), CellSplitExecutionErrorV1> {
            // A sink callback may block or mutate the named ledger. Retain
            // all original f7b identity/namespace checks after the real flush.
            self.verify_local_prefix_after_callback()?;
            let bytes = metrics_ack_bytes(receipt)?;
            let identity = write_private_new_with_snapshot(
                &frame_path(&self.root, index, "metrics-acked"),
                &bytes,
            )?;
            self.metrics_ack_frames[index] = Some((bytes, identity));
            self.verify_local_prefix_after_callback()
        })();
        if accepted.is_err() {
            self.metrics_poisoned = true;
        }
    }

    /// Strict forensic ACK audit of the existing locked completed owner.
    /// All four original signed owners are reread; this never initializes a
    /// root, dispatches, reconciles or synthesizes missing telemetry.
    pub fn verified_metrics_ack_ledger_v1(
        &mut self,
    ) -> Result<CellSplitVerifiedMetricsLedgerV1, CellSplitExecutionErrorV1> {
        if !self.read_only || self.reconcile_only || self.pending {
            return Err(CellSplitExecutionErrorV1::Invalid(
                "Evidence ACK audit requires existing read-only completed owner",
            ));
        }
        verify_original_metrics_ack_frames(&self.root, &self.metrics_ack_frames)?;
        let transcript = self
            .verified_transcript()?
            .ok_or(CellSplitExecutionErrorV1::Invalid(
                "Evidence ACK audit requires four committed effects",
            ))?;
        if transcript.receipts.len() != STEP_COUNT || self.cursor != STEP_COUNT {
            return Err(CellSplitExecutionErrorV1::Invalid(
                "Evidence ACK audit requires original four-effect prefix",
            ));
        }
        self._lock.verify_current(&self.root)?;
        verify_split_frame_namespace(&self.root)?;
        let mut acknowledged_steps = Vec::with_capacity(STEP_COUNT);
        for (index, receipt) in transcript.receipts.iter().enumerate() {
            let expected = metrics_ack_bytes(receipt)?;
            if read_frame(&frame_path(&self.root, index, "metrics-acked"))?
                != Some(expected.clone())
            {
                return Err(CellSplitExecutionErrorV1::Invalid(
                    "original metrics-acked frame absent or changed",
                ));
            }
            acknowledged_steps.push(CellSplitMetricsAcknowledgedStepV1 {
                index,
                step: receipt.intent.step,
                owner_id: receipt.intent.owner_id.clone(),
                idempotency_key: receipt.intent.idempotency_key.clone(),
                committed_owner_receipt_digest: receipt.receipt_digest.clone(),
                original_metrics_ack_frame_digest: sha256(&expected),
            });
        }
        self.read_verified_prefix(
            /*collect_receipts*/ false, /*verify_original_owner*/ false,
        )?;
        self._lock.verify_current(&self.root)?;
        verify_split_frame_namespace(&self.root)?;
        verify_original_metrics_ack_frames(&self.root, &self.metrics_ack_frames)?;
        for (index, receipt) in transcript.receipts.iter().enumerate() {
            if read_frame(&frame_path(&self.root, index, "metrics-acked"))?
                != Some(metrics_ack_bytes(receipt)?)
            {
                return Err(CellSplitExecutionErrorV1::Invalid(
                    "original metrics-acked frame changed during live audit",
                ));
            }
        }
        Ok(CellSplitVerifiedMetricsLedgerV1 {
            plan_digest: self.plan_digest.clone(),
            transcript_digest: transcript.transcript_digest,
            acknowledged_steps,
            all_four_original_signed_owner_readbacks: true,
            all_four_original_metrics_ack_frames: true,
            production_activation_authorized: false,
        })
    }
}
