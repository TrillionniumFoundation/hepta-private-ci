//! Real loaded Q24 factors behind the original durable generation controller.
//! Linux VmRSS is observed, never substituted with model size. The separately
//! named numerical allocation metric counts requested Vec capacities in input,
//! forward intermediates, readout channels and the result packet. Host journal,
//! thread, allocator overhead and serialization costs are outside that metric.

use std::fs::File;
use std::io::Read;
use std::mem::size_of;
use std::sync::Arc;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;
use std::time::Instant;

use codex_hepta_learning_artifacts::CellCompatibilityBundleV1;
use codex_hepta_neuron::CellBackendManifestV2;
use codex_hepta_neuron::CellCostAccountingV2;
use codex_hepta_neuron::CellCostEntryV2;
use codex_hepta_neuron::CellCostMetricsV2;
use codex_hepta_neuron::CellCostOutcomeV2;
use codex_hepta_neuron::CellCostStageV2;
use codex_hepta_neuron::CellFeatureInputV1;
use codex_hepta_neuron::CellFeatureResultV1;
use codex_hepta_neuron::CellGenerationDispositionV2;
use codex_hepta_neuron::CellGenerationErrorV2;
use codex_hepta_neuron::CellGenerationProposalV2;
use codex_hepta_neuron::CellGenerationRequestV2;
use codex_hepta_neuron::CellGenerationWorkerV2;
use codex_hepta_neuron::CellTaskCostIdentityV2;
use codex_hepta_neuron::CellTaskCostV2;
use codex_hepta_neuron::cell_q24_feature_manifest_v1;
use codex_hepta_types::Digest32;

use super::LoadedCellQ24ModelV1;

pub struct CellQ24FeatureWorkerV1 {
    model: Arc<LoadedCellQ24ModelV1>,
    manifest: CellBackendManifestV2,
    generation: u64,
    model_id_digest: Digest32,
    clock: Arc<dyn Fn() -> u64 + Send + Sync>,
}

impl LoadedCellQ24ModelV1 {
    /// Only the loaded stateless composed profile is supported. Construction
    /// validates the original complete bundle before deriving the feature ABI.
    pub fn into_feature_worker(
        self,
        bundle: &CellCompatibilityBundleV1,
        manifest: CellBackendManifestV2,
        clock: Arc<dyn Fn() -> u64 + Send + Sync>,
    ) -> Result<CellQ24FeatureWorkerV1, CellGenerationErrorV2> {
        let worker = self.into_worker(bundle, manifest, clock)?;
        Ok(CellQ24FeatureWorkerV1 {
            model: worker.model,
            manifest: cell_q24_feature_manifest_v1(worker.manifest),
            generation: bundle.generation.get(),
            model_id_digest: Digest32::of_bytes(bundle.artifact_id.as_str().as_bytes()),
            clock: worker.clock,
        })
    }
}

impl CellQ24FeatureWorkerV1 {
    pub fn manifest(&self) -> &CellBackendManifestV2 {
        &self.manifest
    }

    fn allocation_reservation(&self, input_capacity: usize) -> u64 {
        let model = &self.model;
        let ranks = model.organ.as_ref().map_or(/*default*/ 0, |a| a.down.rows)
            + model.cell.as_ref().map_or(/*default*/ 0, |a| a.down.rows);
        let values = input_capacity
            + model.encoder.rows
            + 3 * model.base.rows
            + ranks
            + 2 * model.heads.rows;
        (values * size_of::<i64>() + 34 + 8 * model.heads.rows) as u64
    }
}

impl CellGenerationWorkerV2 for CellQ24FeatureWorkerV1 {
    fn execute(
        &self,
        manifest: &CellBackendManifestV2,
        request: &CellGenerationRequestV2,
        cancellation: &AtomicBool,
    ) -> Result<CellGenerationProposalV2, CellGenerationErrorV2> {
        let started = Instant::now();
        let request_digest = request.digest()?;
        let input = CellFeatureInputV1::decode(&request.input)?;
        let initial = (self.clock)();
        if manifest != &self.manifest
            || request.predecessor.manifest_digest != manifest.digest()?
            || request.predecessor.generation != self.generation
            || !request.predecessor.state.is_empty()
            || !request.predecessor.prefix.is_empty()
            || request.predecessor.stopped
            || input.generation != self.generation
            || input.model_id_digest != self.model_id_digest
            || input.encoder_digest != self.model.components.encoder
            || input.head_digest != self.model.components.heads
            || input.weights_digest != self.model.effective_weights_digest()
            || input.tokenizer_digest != self.model.components.tokenizer
            || input.preprocessor_digest != self.model.components.normalizer
            || input.quantization_digest != self.model.components.numeric_profile
            || input.features_q24.len() != self.model.input_width()
            || input.output_width != self.model.output_width()
        {
            return Err(CellGenerationErrorV2::InvalidBinding);
        }
        if initial == 0 || initial < request.admitted_at_micros {
            return Err(CellGenerationErrorV2::Unavailable);
        }
        let mut output = Vec::new();
        let mut disposition = if cancellation.load(Ordering::Acquire) {
            CellGenerationDispositionV2::Cancelled
        } else if initial >= request.deadline_micros {
            CellGenerationDispositionV2::DeadlineExceeded
        } else if self.allocation_reservation(input.features_q24.capacity())
            > input.budget.maximum_numerical_heap_allocation_bytes
            || process_resident_bytes()? > input.budget.maximum_process_resident_bytes
        {
            CellGenerationDispositionV2::Rejected
        } else {
            let (heads, allocations) = self.model.forward(&input.features_q24);
            let (drive, prediction) = heads.split_at(input.output_width);
            let mut result = CellFeatureResultV1 {
                drive_q24: drive.to_vec(),
                prediction_q24: prediction.to_vec(),
                process_resident_bytes: process_resident_bytes()?,
                numerical_heap_allocation_bytes: allocations,
                latency_micros: 0,
            };
            result.numerical_heap_allocation_bytes += ((input.features_q24.capacity()
                + result.drive_q24.capacity()
                + result.prediction_q24.capacity())
                * size_of::<i64>()) as u64
                + (34 + 8 * heads.len()) as u64;
            result.latency_micros = u64::try_from(started.elapsed().as_micros())
                .map_err(|_| CellGenerationErrorV2::Capacity)?;
            if result.process_resident_bytes > input.budget.maximum_process_resident_bytes
                || result.numerical_heap_allocation_bytes
                    > input.budget.maximum_numerical_heap_allocation_bytes
            {
                CellGenerationDispositionV2::Rejected
            } else {
                output = result.encode()?;
                if output.capacity() != 34 + 8 * heads.len() {
                    return Err(CellGenerationErrorV2::Unavailable);
                }
                CellGenerationDispositionV2::Stopped
            }
        };
        let completed = (self.clock)();
        if completed < initial {
            return Err(CellGenerationErrorV2::Unavailable);
        }
        if cancellation.load(Ordering::Acquire) {
            disposition = CellGenerationDispositionV2::Cancelled;
        } else if completed >= request.deadline_micros {
            disposition = CellGenerationDispositionV2::DeadlineExceeded;
        }
        if disposition != CellGenerationDispositionV2::Stopped {
            output.clear();
        }
        let mut cost = CellTaskCostV2::new(CellTaskCostIdentityV2 {
            task_digest: request.task_digest,
            source_digest: manifest.source_digest,
        })
        .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        cost.record(CellCostEntryV2 {
            event_id: Digest32::of_parts(&[b"hepta.cell.q24-feature-cost.v1\0", &request_digest])
                .into_array(),
            identity: cost.identity(),
            stage: CellCostStageV2::Inference,
            outcome: match disposition {
                CellGenerationDispositionV2::Stopped | CellGenerationDispositionV2::Advanced => {
                    CellCostOutcomeV2::Succeeded
                }
                CellGenerationDispositionV2::Cancelled
                | CellGenerationDispositionV2::DeadlineExceeded => CellCostOutcomeV2::Cancelled,
                CellGenerationDispositionV2::Rejected => CellCostOutcomeV2::Rejected,
                CellGenerationDispositionV2::Failed => CellCostOutcomeV2::Failed,
            },
            accounting: CellCostAccountingV2::Exclusive,
            metrics: CellCostMetricsV2 {
                wall_micros: Some(
                    u64::try_from(started.elapsed().as_micros())
                        .map_err(|_| CellGenerationErrorV2::Capacity)?,
                ),
                ..CellCostMetricsV2::default()
            },
        })
        .map_err(|_| CellGenerationErrorV2::InvalidBinding)?;
        Ok(CellGenerationProposalV2 {
            request_digest,
            bundle_digest: manifest.bundle_digest,
            runtime_digest: manifest.runtime_digest,
            device_digest: manifest.device_digest,
            successor_state: Vec::new(),
            output_delta: output,
            disposition,
            cost,
        })
    }
}

fn process_resident_bytes() -> Result<u64, CellGenerationErrorV2> {
    // Fixed-size observation buffer; no allocation is hidden in the tensor meter.
    let mut file =
        File::open("/proc/self/status").map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let mut buffer = [0_u8; 8192];
    let mut used = 0;
    loop {
        let count = file
            .read(&mut buffer[used..])
            .map_err(|_| CellGenerationErrorV2::Unavailable)?;
        if count == 0 {
            break;
        }
        used += count;
        if used == buffer.len() {
            return Err(CellGenerationErrorV2::Unavailable);
        }
    }
    let status =
        std::str::from_utf8(&buffer[..used]).map_err(|_| CellGenerationErrorV2::Unavailable)?;
    let value = status
        .lines()
        .find_map(|line| line.strip_prefix("VmRSS:"))
        .ok_or(CellGenerationErrorV2::Unavailable)?;
    let mut fields = value.split_whitespace();
    let kib: u64 = fields
        .next()
        .ok_or(CellGenerationErrorV2::Unavailable)?
        .parse()
        .map_err(|_| CellGenerationErrorV2::Unavailable)?;
    if fields.next() != Some("kB") || fields.next().is_some() || kib == 0 {
        return Err(CellGenerationErrorV2::Unavailable);
    }
    kib.checked_mul(1024).ok_or(CellGenerationErrorV2::Capacity)
}
