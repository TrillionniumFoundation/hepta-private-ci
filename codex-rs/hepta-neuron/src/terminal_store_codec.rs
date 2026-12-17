//! Bounded HPTNTR01 post-journal terminal encoding; HPTNOR01 is not imported.

use super::NeuronTerminalRecordV1;
use super::NeuronTerminalStoreErrorV1;
use crate::JournalAnchor;
use crate::LocalModelRuntimeReceiptV1;
use crate::NeuronResourceReceiptV1;
use crate::NeuronRuntimeOutputV1;
use crate::NeuronSignalReceiptV1;
use crate::NeuronTickInputV1;
use crate::NeuronTickReceiptV1;
use crate::SparseTick;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;
use std::str::FromStr;

// Includes the original model/kernel interval and publication through J commit;
// excludes terminal persistence, witness CAS and later transport latency.
const POST_JOURNAL_MEASUREMENT_CUT_V1: u8 = 1;

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub(super) struct TerminalRecordDto {
    measurement_cut_version: u8,
    input: TickInputDto,
    tick_id: String,
    input_digest: String,
    expected: Option<AnchorDto>,
    next: AnchorDto,
    sparse_tick: SparseTickDto,
    output: RuntimeOutputDto,
}

impl TerminalRecordDto {
    pub(super) fn from_record(record: &NeuronTerminalRecordV1) -> Self {
        Self {
            measurement_cut_version: POST_JOURNAL_MEASUREMENT_CUT_V1,
            input: TickInputDto::from_input(&record.input),
            tick_id: record.tick_id.to_string(),
            input_digest: record.input_digest.to_string(),
            expected: record.expected.map(AnchorDto::from_anchor),
            next: AnchorDto::from_anchor(record.next),
            sparse_tick: SparseTickDto::from_tick(&record.sparse_tick),
            output: RuntimeOutputDto::from_output(&record.output),
        }
    }

    pub(super) fn into_record(self) -> Result<NeuronTerminalRecordV1, NeuronTerminalStoreErrorV1> {
        if self.measurement_cut_version != POST_JOURNAL_MEASUREMENT_CUT_V1 {
            return Err(NeuronTerminalStoreErrorV1::Corrupt);
        }
        Ok(NeuronTerminalRecordV1 {
            input: self.input.into_input()?,
            tick_id: parse_id(&self.tick_id)?,
            input_digest: parse_digest(&self.input_digest)?,
            expected: self.expected.map(AnchorDto::into_anchor).transpose()?,
            next: self.next.into_anchor()?,
            sparse_tick: self.sparse_tick.into_tick()?,
            output: self.output.into_output()?,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct AnchorDto {
    sequence: u64,
    checkpoint_digest: String,
}

impl AnchorDto {
    fn from_anchor(anchor: JournalAnchor) -> Self {
        Self {
            sequence: anchor.sequence,
            checkpoint_digest: anchor.checkpoint_digest.to_string(),
        }
    }

    fn into_anchor(self) -> Result<JournalAnchor, NeuronTerminalStoreErrorV1> {
        Ok(JournalAnchor {
            sequence: self.sequence,
            checkpoint_digest: parse_digest(&self.checkpoint_digest)?,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SparseTickDto {
    scope_digest: String,
    objective_digest: String,
    ndu_digest: String,
    body_digest: String,
    input_digest: String,
    sequence: u64,
    monotonic_micros: u64,
    drive_q24: Vec<i64>,
    prediction_q24: Vec<i64>,
}

impl SparseTickDto {
    fn from_tick(value: &SparseTick) -> Self {
        Self {
            scope_digest: value.scope_digest.to_string(),
            objective_digest: value.objective_digest.to_string(),
            ndu_digest: value.ndu_digest.to_string(),
            body_digest: value.body_digest.to_string(),
            input_digest: value.input_digest.to_string(),
            sequence: value.sequence,
            monotonic_micros: value.monotonic_micros,
            drive_q24: value.drive_q24.clone(),
            prediction_q24: value.prediction_q24.clone(),
        }
    }

    fn into_tick(self) -> Result<SparseTick, NeuronTerminalStoreErrorV1> {
        Ok(SparseTick {
            scope_digest: parse_digest(&self.scope_digest)?,
            objective_digest: parse_digest(&self.objective_digest)?,
            ndu_digest: parse_digest(&self.ndu_digest)?,
            body_digest: parse_digest(&self.body_digest)?,
            input_digest: parse_digest(&self.input_digest)?,
            sequence: self.sequence,
            monotonic_micros: self.monotonic_micros,
            drive_q24: self.drive_q24,
            prediction_q24: self.prediction_q24,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RuntimeOutputDto {
    tick: TickReceiptDto,
    signal: SignalReceiptDto,
    model_runtime: ModelRuntimeDto,
}

impl RuntimeOutputDto {
    fn from_output(value: &NeuronRuntimeOutputV1) -> Self {
        Self {
            tick: TickReceiptDto::from_receipt(&value.tick),
            signal: SignalReceiptDto::from_receipt(&value.signal),
            model_runtime: ModelRuntimeDto::from_receipt(&value.model_runtime),
        }
    }

    fn into_output(self) -> Result<NeuronRuntimeOutputV1, NeuronTerminalStoreErrorV1> {
        Ok(NeuronRuntimeOutputV1 {
            tick: self.tick.into_receipt()?,
            signal: self.signal.into_receipt()?,
            model_runtime: self.model_runtime.into_receipt()?,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TickReceiptDto {
    tick_id: String,
    checkpoint_before: String,
    checkpoint_after: String,
    activation_digest: String,
    active_indices: Vec<u32>,
    sparsity_ppm: u32,
    threshold_digest: String,
    eligibility_digest: String,
    prediction_error_q24: i64,
    confidence_ppm: u32,
    ood_ppm: u32,
    abstain: bool,
    resource_receipt: ResourceReceiptDto,
}

impl TickReceiptDto {
    fn from_receipt(value: &NeuronTickReceiptV1) -> Self {
        Self {
            tick_id: value.tick_id.to_string(),
            checkpoint_before: value.checkpoint_before.to_string(),
            checkpoint_after: value.checkpoint_after.to_string(),
            activation_digest: value.activation_digest.to_string(),
            active_indices: value.active_indices.clone(),
            sparsity_ppm: value.sparsity_ppm,
            threshold_digest: value.threshold_digest.to_string(),
            eligibility_digest: value.eligibility_digest.to_string(),
            prediction_error_q24: value.prediction_error_q24,
            confidence_ppm: value.confidence_ppm,
            ood_ppm: value.ood_ppm,
            abstain: value.abstain,
            resource_receipt: ResourceReceiptDto::from_receipt(&value.resource_receipt),
        }
    }

    fn into_receipt(self) -> Result<NeuronTickReceiptV1, NeuronTerminalStoreErrorV1> {
        Ok(NeuronTickReceiptV1 {
            tick_id: parse_id(&self.tick_id)?,
            checkpoint_before: parse_digest_allow_zero(&self.checkpoint_before)?,
            checkpoint_after: parse_digest(&self.checkpoint_after)?,
            activation_digest: parse_digest(&self.activation_digest)?,
            active_indices: self.active_indices,
            sparsity_ppm: self.sparsity_ppm,
            threshold_digest: parse_digest(&self.threshold_digest)?,
            eligibility_digest: parse_digest(&self.eligibility_digest)?,
            prediction_error_q24: self.prediction_error_q24,
            confidence_ppm: self.confidence_ppm,
            ood_ppm: self.ood_ppm,
            abstain: self.abstain,
            resource_receipt: self.resource_receipt.into_receipt(),
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ResourceReceiptDto {
    execution_micros: u64,
    transient_allocation_bytes: u64,
    checkpoint_bytes: u64,
    journal_bytes_written: u64,
    write_amplification_ppm: u32,
    saturation_count: u32,
    queue_age_micros: u64,
}

impl ResourceReceiptDto {
    fn from_receipt(value: &NeuronResourceReceiptV1) -> Self {
        Self {
            execution_micros: value.execution_micros,
            transient_allocation_bytes: value.transient_allocation_bytes,
            checkpoint_bytes: value.checkpoint_bytes,
            journal_bytes_written: value.journal_bytes_written,
            write_amplification_ppm: value.write_amplification_ppm,
            saturation_count: value.saturation_count,
            queue_age_micros: value.queue_age_micros,
        }
    }

    fn into_receipt(self) -> NeuronResourceReceiptV1 {
        NeuronResourceReceiptV1 {
            execution_micros: self.execution_micros,
            transient_allocation_bytes: self.transient_allocation_bytes,
            checkpoint_bytes: self.checkpoint_bytes,
            journal_bytes_written: self.journal_bytes_written,
            write_amplification_ppm: self.write_amplification_ppm,
            saturation_count: self.saturation_count,
            queue_age_micros: self.queue_age_micros,
        }
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct SignalReceiptDto {
    signal_set_id: String,
    model_runtime_digest: String,
    temporal_state_digest: String,
    signals_q24: Vec<i64>,
    activation_sparsity_ppm: u32,
    ood_ppm: u32,
    abstain: bool,
    authority: String,
}

impl SignalReceiptDto {
    fn from_receipt(value: &NeuronSignalReceiptV1) -> Self {
        Self {
            signal_set_id: value.signal_set_id.to_string(),
            model_runtime_digest: value.model_runtime_digest.to_string(),
            temporal_state_digest: value.temporal_state_digest.to_string(),
            signals_q24: value.signals_q24.clone(),
            activation_sparsity_ppm: value.activation_sparsity_ppm,
            ood_ppm: value.ood_ppm,
            abstain: value.abstain,
            authority: "deny_all".to_owned(),
        }
    }

    fn into_receipt(self) -> Result<NeuronSignalReceiptV1, NeuronTerminalStoreErrorV1> {
        if self.authority != "deny_all" {
            return Err(NeuronTerminalStoreErrorV1::Corrupt);
        }
        Ok(NeuronSignalReceiptV1 {
            signal_set_id: parse_id(&self.signal_set_id)?,
            model_runtime_digest: parse_digest(&self.model_runtime_digest)?,
            temporal_state_digest: parse_digest(&self.temporal_state_digest)?,
            signals_q24: self.signals_q24,
            activation_sparsity_ppm: self.activation_sparsity_ppm,
            ood_ppm: self.ood_ppm,
            abstain: self.abstain,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct ModelRuntimeDto {
    model_id: String,
    model_manifest_digest: String,
    weights_digest: String,
    tokenizer_digest: String,
    preprocessor_digest: String,
    quantization_id: String,
    quantization_digest: String,
    backend_id: String,
    runtime_digest: String,
    device_identity_digest: String,
    latency_micros: u64,
    resident_bytes: u64,
}

impl ModelRuntimeDto {
    fn from_receipt(value: &LocalModelRuntimeReceiptV1) -> Self {
        Self {
            model_id: value.model_id.to_string(),
            model_manifest_digest: value.model_manifest_digest.to_string(),
            weights_digest: value.weights_digest.to_string(),
            tokenizer_digest: value.tokenizer_digest.to_string(),
            preprocessor_digest: value.preprocessor_digest.to_string(),
            quantization_id: value.quantization_id.to_string(),
            quantization_digest: value.quantization_digest.to_string(),
            backend_id: value.backend_id.to_string(),
            runtime_digest: value.runtime_digest.to_string(),
            device_identity_digest: value.device_identity_digest.to_string(),
            latency_micros: value.latency_micros,
            resident_bytes: value.resident_bytes,
        }
    }

    fn into_receipt(self) -> Result<LocalModelRuntimeReceiptV1, NeuronTerminalStoreErrorV1> {
        Ok(LocalModelRuntimeReceiptV1 {
            model_id: parse_id(&self.model_id)?,
            model_manifest_digest: parse_digest(&self.model_manifest_digest)?,
            weights_digest: parse_digest(&self.weights_digest)?,
            tokenizer_digest: parse_digest(&self.tokenizer_digest)?,
            preprocessor_digest: parse_digest(&self.preprocessor_digest)?,
            quantization_id: parse_id(&self.quantization_id)?,
            quantization_digest: parse_digest(&self.quantization_digest)?,
            backend_id: parse_id(&self.backend_id)?,
            runtime_digest: parse_digest(&self.runtime_digest)?,
            device_identity_digest: parse_digest(&self.device_identity_digest)?,
            latency_micros: self.latency_micros,
            resident_bytes: self.resident_bytes,
        })
    }
}

fn parse_id(value: &str) -> Result<StableId, NeuronTerminalStoreErrorV1> {
    StableId::new(value).map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)
}

fn parse_digest(value: &str) -> Result<Digest32, NeuronTerminalStoreErrorV1> {
    let digest = Digest32::from_str(value).map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)?;
    if digest.is_zero() {
        Err(NeuronTerminalStoreErrorV1::Corrupt)
    } else {
        Ok(digest)
    }
}

fn parse_digest_allow_zero(value: &str) -> Result<Digest32, NeuronTerminalStoreErrorV1> {
    Digest32::from_str(value).map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)
}

#[derive(Serialize, Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct TickInputDto {
    tick_id: String,
    subject_id: String,
    logical_sequence: u64,
    monotonic_time_micros: u64,
    checkpoint_digest: String,
    input_feature_digest: String,
    feature_vector_q24: Vec<i64>,
    objective_digest: String,
    ndu_snapshot_digest: String,
    body_generation: Option<u64>,
    modulator_digest: Option<String>,
}

impl TickInputDto {
    fn from_input(input: &NeuronTickInputV1) -> Self {
        Self {
            tick_id: input.tick_id.to_string(),
            subject_id: input.subject_id.to_string(),
            logical_sequence: input.logical_sequence,
            monotonic_time_micros: input.monotonic_time_micros,
            checkpoint_digest: input.checkpoint_digest.to_string(),
            input_feature_digest: input.input_feature_digest.to_string(),
            feature_vector_q24: input.feature_vector_q24.clone(),
            objective_digest: input.objective_digest.to_string(),
            ndu_snapshot_digest: input.ndu_snapshot_digest.to_string(),
            body_generation: input.body_generation,
            modulator_digest: input.modulator_digest.map(|value| value.to_string()),
        }
    }

    fn into_input(self) -> Result<NeuronTickInputV1, NeuronTerminalStoreErrorV1> {
        let input = NeuronTickInputV1 {
            tick_id: parse_id(&self.tick_id)?,
            subject_id: parse_id(&self.subject_id)?,
            logical_sequence: self.logical_sequence,
            monotonic_time_micros: self.monotonic_time_micros,
            checkpoint_digest: parse_digest_allow_zero(&self.checkpoint_digest)?,
            input_feature_digest: parse_digest(&self.input_feature_digest)?,
            feature_vector_q24: self.feature_vector_q24,
            objective_digest: parse_digest(&self.objective_digest)?,
            ndu_snapshot_digest: parse_digest(&self.ndu_snapshot_digest)?,
            body_generation: self.body_generation,
            modulator_digest: self
                .modulator_digest
                .map(|value| parse_digest(&value))
                .transpose()?,
        };
        input
            .semantic_digest()
            .map_err(|_| NeuronTerminalStoreErrorV1::Corrupt)?;
        Ok(input)
    }
}
