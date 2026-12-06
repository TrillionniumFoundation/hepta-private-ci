//! Complete operation receipt construction, shared by execution and recovery.

use super::*;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use codex_hepta_types::StableId;

pub(super) fn build_output(
    config: &NeuronRuntimeConfigV1,
    tick_id: &StableId,
    logical_sequence: u64,
    model_output: &NeuronModelOutputV1,
    sparse_receipt: &SparseSignalReceipt,
    checkpoint: &SparseCheckpoint,
    execution_micros: u64,
) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
    let model_runtime_digest = digest_model_binding(model_output)?;
    let (confidence_ppm, ood_ppm, mut abstain) =
        calibrate(&config.calibration, sparse_receipt, logical_sequence)?;
    let checkpoint_bytes = checkpoint.bounded_encoded_bytes() as u64;
    let journal_bytes_written = u64::try_from(304_usize + 16 * config.state_width)
        .map_err(|_| NeuronRuntimeError::Arithmetic)?;
    let write_amplification_ppm = {
        let numerator = u128::from(journal_bytes_written)
            .checked_mul(/*rhs*/ 1_000_000)
            .ok_or(NeuronRuntimeError::Arithmetic)?;
        let denominator = u128::from(checkpoint_bytes);
        let rounded_up = numerator
            .checked_add(denominator.saturating_sub(/*rhs*/ 1))
            .ok_or(NeuronRuntimeError::Arithmetic)?
            / denominator;
        u32::try_from(rounded_up).map_err(|_| NeuronRuntimeError::Arithmetic)?
    };
    if execution_micros > config.resource_envelope.p99_latency_micros
        || model_output.transient_allocation_bytes
            > config.resource_envelope.transient_allocation_bytes
        || checkpoint_bytes > config.resource_envelope.checkpoint_bytes
        || write_amplification_ppm > config.resource_envelope.write_amplification_ppm
    {
        abstain = true;
    }
    let active_indices = checkpoint
        .activation_q24()
        .iter()
        .enumerate()
        .filter(|(_, value)| **value > 0)
        .map(|(index, _)| u32::try_from(index).map_err(|_| NeuronRuntimeError::Arithmetic))
        .collect::<Result<Vec<_>, _>>()?;
    let resource_receipt = NeuronResourceReceiptV1 {
        execution_micros,
        transient_allocation_bytes: model_output.transient_allocation_bytes,
        checkpoint_bytes,
        journal_bytes_written,
        write_amplification_ppm,
        saturation_count: sparse_receipt.projection_count,
        queue_age_micros: model_output.queue_age_micros,
    };
    let tick = NeuronTickReceiptV1 {
        tick_id: tick_id.clone(),
        checkpoint_before: sparse_receipt.checkpoint_before,
        checkpoint_after: sparse_receipt.checkpoint_after,
        activation_digest: checkpoint.activation_digest(),
        active_indices,
        sparsity_ppm: sparse_receipt.active_fraction_ppm,
        threshold_digest: checkpoint.threshold_digest(),
        eligibility_digest: checkpoint.eligibility_digest(),
        prediction_error_q24: sparse_receipt.prediction_error_q24,
        confidence_ppm,
        ood_ppm,
        abstain,
        resource_receipt,
    };
    let signal = NeuronSignalReceiptV1 {
        signal_set_id: tick_id.clone(),
        model_runtime_digest,
        temporal_state_digest: checkpoint.temporal_state_digest(),
        signals_q24: sparse_receipt.activation_q24.clone(),
        activation_sparsity_ppm: sparse_receipt.active_fraction_ppm,
        ood_ppm,
        abstain,
        authority: AuthorityPosture::DENY_ALL,
    };
    Ok(NeuronRuntimeOutputV1 {
        tick,
        signal,
        model_runtime: model_output.runtime_receipt.clone(),
    })
}
