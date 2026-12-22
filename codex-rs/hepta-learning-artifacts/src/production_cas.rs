use std::fs::File;
use std::path::Path;
use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;
use std::time::Instant;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::PhaseLatencyHistogramV1;
use codex_hepta_types::PhaseLatencySnapshotV1;
use codex_hepta_types::PhaseMetricEventV1;
use codex_hepta_types::PhaseMetricKindV1;
use codex_hepta_types::PhaseMetricSinkV1;
use codex_hepta_types::StableId;
use ed25519_dalek::Signer;
use ed25519_dalek::SigningKey;
use super::ArtifactLoadReceiptV1;
use super::ArtifactWriteReceiptV1;
use super::ProductionOwnerError;
use crate::ArtifactRegistry;
use crate::read_candidate_payload;
use crate::write_candidate_payload_beneath;

#[derive(Clone, Debug)]
pub struct ArtifactCasOwnerV1 {
    owner_id: StableId,
    signing_key: SigningKey,
    cas_latency: Arc<PhaseLatencyHistogramV1>,
    signature_latency: Arc<PhaseLatencyHistogramV1>,
    metrics: Option<Arc<dyn PhaseMetricSinkV1>>,
    failed_metric_records: Arc<AtomicU64>,
}

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub struct ArtifactCasLatencySnapshotV1 {
    pub cas: PhaseLatencySnapshotV1,
    pub signature: PhaseLatencySnapshotV1,
}

impl ArtifactCasOwnerV1 {
    pub fn new(owner_id: StableId, signing_key: SigningKey) -> Result<Self, ProductionOwnerError> {
        if owner_id.as_str().is_empty() {
            return Err(ProductionOwnerError::InvalidReceipt);
        }
        Ok(Self {
            owner_id,
            signing_key,
            cas_latency: Arc::new(PhaseLatencyHistogramV1::default()),
            signature_latency: Arc::new(PhaseLatencyHistogramV1::default()),
            metrics: None,
            failed_metric_records: Arc::new(AtomicU64::new(0)),
        })
    }

    /// Atomic, advisory measurements of CAS I/O and signing/verification.
    pub fn latency_observations(&self) -> ArtifactCasLatencySnapshotV1 {
        ArtifactCasLatencySnapshotV1 {
            cas: self.cas_latency.snapshot(),
            signature: self.signature_latency.snapshot(),
        }
    }

    /// Production callers install the Evidence-owned sink before CAS use.
    pub fn with_metrics_sink(mut self, sink: Arc<dyn PhaseMetricSinkV1>) -> Self {
        self.metrics = Some(sink);
        self
    }

    pub fn production_metrics_ready(&self) -> bool {
        self.metrics.as_ref().is_some_and(|sink| sink.healthy())
            && self.failed_metric_records.load(Ordering::Acquire) == 0
    }

    /// External qualification must cross the Evidence fsync barrier.
    pub fn flush_production_metrics(&self) -> bool {
        let Some(sink) = &self.metrics else {
            return false;
        };
        if sink.flush().is_err() {
            self.failed_metric_records.fetch_add(1, Ordering::Release);
            return false;
        }
        self.production_metrics_ready()
    }

    fn timed<T, E>(
        &self,
        scope: Digest32,
        operation: Digest32,
        phase: PhaseMetricKindV1,
        invoke: impl FnOnce() -> Result<T, E>,
    ) -> Result<T, E> {
        let started = Instant::now();
        let result = invoke();
        let latency = started.elapsed();
        let histogram = if phase == PhaseMetricKindV1::Cas {
            &self.cas_latency
        } else {
            &self.signature_latency
        };
        histogram.observe(latency, result.is_ok());
        if let Some(sink) = &self.metrics {
            if sink
                .record(PhaseMetricEventV1 {
                    scope_digest: scope,
                    operation_digest: operation,
                    phase,
                    latency_micros: u64::try_from(latency.as_micros()).unwrap_or(u64::MAX),
                    succeeded: result.is_ok(),
                })
                .is_err()
            {
                self.failed_metric_records.fetch_add(1, Ordering::Release);
            }
        }
        result
    }

    #[allow(clippy::too_many_arguments)]
    pub fn write_candidate(
        &self,
        operation_id: StableId,
        root: impl AsRef<Path>,
        relative: impl AsRef<Path>,
        registry: &ArtifactRegistry,
        artifact_id: &StableId,
        bytes: &[u8],
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<ArtifactWriteReceiptV1, ProductionOwnerError> {
        let scope = Digest32::of_bytes(artifact_id.as_str().as_bytes());
        let operation = Digest32::of_bytes(operation_id.as_str().as_bytes());
        let digest = self.timed(scope, operation, PhaseMetricKindV1::Cas, || {
            write_candidate_payload_beneath(root, &relative, registry, artifact_id, bytes)
        })?;
        let manifest = registry
            .manifest(artifact_id)
            .ok_or_else(|| ProductionOwnerError::ArtifactUnavailable(artifact_id.clone()))?;
        let mut receipt = ArtifactWriteReceiptV1 {
            operation_id,
            artifact_id: artifact_id.clone(),
            artifact_digest: digest,
            encoded_size_bytes: manifest.encoded_size_bytes,
            registry_head_digest: registry.snapshot().head_digest,
            path_digest: path_digest(relative),
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.timed(scope, operation, PhaseMetricKindV1::Signature, || {
            Ok::<_, ProductionOwnerError>(
                self.signing_key.sign(&receipt.signing_bytes()).to_bytes(),
            )
        })?;
        Ok(receipt)
    }

    #[allow(clippy::too_many_arguments)]
    pub fn load_candidate(
        &self,
        operation_id: StableId,
        file: File,
        registry: &ArtifactRegistry,
        artifact_id: &StableId,
        expected_write: &ArtifactWriteReceiptV1,
        relative: impl AsRef<Path>,
        host_evidence_digest: Option<Digest32>,
        observer_evidence_digest: Option<Digest32>,
    ) -> Result<(Vec<u8>, ArtifactLoadReceiptV1), ProductionOwnerError> {
        let scope = Digest32::of_bytes(artifact_id.as_str().as_bytes());
        let operation = Digest32::of_bytes(operation_id.as_str().as_bytes());
        self.timed(scope, operation, PhaseMetricKindV1::Signature, || {
            expected_write.verify(&self.signing_key.verifying_key())
        })?;
        if expected_write.artifact_id != *artifact_id
            || expected_write.path_digest != path_digest(relative)
        {
            return Err(ProductionOwnerError::PayloadMismatch);
        }
        let bytes = self.timed(scope, operation, PhaseMetricKindV1::Cas, || {
            read_candidate_payload(file, registry, artifact_id)
        })?;
        let manifest = registry
            .manifest(artifact_id)
            .ok_or_else(|| ProductionOwnerError::ArtifactUnavailable(artifact_id.clone()))?;
        if expected_write.artifact_digest != manifest.content_digest
            || expected_write.encoded_size_bytes != bytes.len() as u64
            || Digest32::of_bytes(&bytes) != expected_write.artifact_digest
        {
            return Err(ProductionOwnerError::PayloadMismatch);
        }
        let mut receipt = ArtifactLoadReceiptV1 {
            operation_id,
            artifact_id: artifact_id.clone(),
            artifact_digest: manifest.content_digest,
            encoded_size_bytes: bytes.len() as u64,
            payload_digest: Digest32::of_bytes(&bytes),
            registry_head_digest: registry.snapshot().head_digest,
            path_digest: expected_write.path_digest,
            owner_id: self.owner_id.clone(),
            host_evidence_digest,
            observer_evidence_digest,
            authority: AuthorityPosture::DENY_ALL,
            receipt_digest: Digest32::ZERO,
            signature: [0; 64],
        };
        receipt.receipt_digest = receipt.content_digest();
        receipt.signature = self.timed(scope, operation, PhaseMetricKindV1::Signature, || {
            Ok::<_, ProductionOwnerError>(
                self.signing_key.sign(&receipt.signing_bytes()).to_bytes(),
            )
        })?;
        Ok((bytes, receipt))
    }
}

fn path_digest(path: impl AsRef<Path>) -> Digest32 {
    Digest32::of_bytes(path.as_ref().to_string_lossy().as_bytes())
}
