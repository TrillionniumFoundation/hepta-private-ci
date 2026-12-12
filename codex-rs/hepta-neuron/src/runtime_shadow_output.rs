//! Pure uncalibrated output construction, completed before journal publication.

use codex_hepta_types::AuthorityPosture;

use crate::NeuronShadowConfigV1;
use crate::NeuronShadowOutputV1;
use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::runtime_types::*;

pub(super) fn prepare_output(
    config: &NeuronShadowConfigV1,
    input: &NeuronTickInputV1,
    model: &NeuronModelOutputV1,
    checkpoint: &SparseCheckpoint,
    receipt: &SparseSignalReceipt,
    execution_micros: u64,
) -> Result<NeuronShadowOutputV1, NeuronRuntimeError> {
    let checkpoint_bytes = checkpoint.bounded_encoded_bytes() as u64;
    let journal_bytes_written = u64::try_from(304_usize + 16 * config.state_width)
        .map_err(|_| NeuronRuntimeError::Arithmetic)?;
    let numerator = u128::from(journal_bytes_written)
        .checked_mul(/*rhs*/ 1_000_000)
        .ok_or(NeuronRuntimeError::Arithmetic)?;
    let denominator = u128::from(checkpoint_bytes);
    let rounded_up = numerator
        .checked_add(denominator.saturating_sub(/*rhs*/ 1))
        .ok_or(NeuronRuntimeError::Arithmetic)?
        / denominator;
    let write_amplification_ppm =
        u32::try_from(rounded_up).map_err(|_| NeuronRuntimeError::Arithmetic)?;
    Ok(NeuronShadowOutputV1 {
        tick_id: input.tick_id.clone(),
        input_digest: input.semantic_digest()?,
        checkpoint_before: receipt.checkpoint_before,
        checkpoint_after: receipt.checkpoint_after,
        activation_digest: checkpoint.activation_digest(),
        temporal_state_digest: checkpoint.temporal_state_digest(),
        model_runtime_digest: digest_model_binding(model)?,
        signals_q24: receipt.activation_q24.clone(),
        sparsity_ppm: receipt.active_fraction_ppm,
        resource_receipt: NeuronResourceReceiptV1 {
            execution_micros,
            transient_allocation_bytes: model.transient_allocation_bytes,
            checkpoint_bytes,
            journal_bytes_written,
            write_amplification_ppm,
            saturation_count: receipt.projection_count,
            queue_age_micros: model.queue_age_micros,
        },
        model_runtime: model.runtime_receipt.clone(),
        abstain: true,
        authority: AuthorityPosture::DENY_ALL,
    })
}
