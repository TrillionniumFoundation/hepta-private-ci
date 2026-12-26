//! Pure construction of runtime receipts before a journal publication begins.

use codex_hepta_types::AuthorityPosture;

use crate::SparseCheckpoint;
use crate::SparseSignalReceipt;
use crate::runtime_types::*;

#[cfg(feature = "hia-native")]
#[path = "runtime_output_native.rs"]
pub(super) mod native;

#[derive(Debug, Eq, PartialEq)]
struct OutputPlan {
    checkpoint_bytes: u64,
    journal_bytes_written: u64,
    write_amplification_ppm: u32,
    abstain: bool,
    active_indices: Vec<u32>,
}

pub(super) fn prepare_output(
    config: &NeuronRuntimeConfigV1,
    input: &NeuronTickInputV1,
    model: &NeuronModelOutputV1,
    checkpoint: &SparseCheckpoint,
    receipt: &SparseSignalReceipt,
    execution_micros: u64,
) -> Result<NeuronRuntimeOutputV1, NeuronRuntimeError> {
    let (confidence_ppm, ood_ppm, abstain) =
        calibrate(&config.calibration, receipt, input.logical_sequence)?;
    #[cfg(not(feature = "hia-native"))]
    let plan = {
        let mut abstain = abstain;
        let checkpoint_bytes = checkpoint.bounded_encoded_bytes() as u64;
        let journal_bytes_written = u64::try_from(304_usize + 16 * config.state_width)
            .map_err(|_| NeuronRuntimeError::Arithmetic)?;
        let numerator = u128::from(journal_bytes_written)
            .checked_mul(1_000_000)
            .ok_or(NeuronRuntimeError::Arithmetic)?;
        let denominator = u128::from(checkpoint_bytes);
        let rounded_up = numerator
            .checked_add(denominator.saturating_sub(1))
            .ok_or(NeuronRuntimeError::Arithmetic)?
            / denominator;
        let write_amplification_ppm =
            u32::try_from(rounded_up).map_err(|_| NeuronRuntimeError::Arithmetic)?;
        if execution_micros > config.resource_envelope.p99_latency_micros
            || model.transient_allocation_bytes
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
        OutputPlan {
            checkpoint_bytes,
            journal_bytes_written,
            write_amplification_ppm,
            abstain,
            active_indices,
        }
    };
    #[cfg(feature = "hia-native")]
    let plan = native::plan(config, model, checkpoint, execution_micros, abstain)?;
    let OutputPlan {
        checkpoint_bytes,
        journal_bytes_written,
        write_amplification_ppm,
        abstain,
        active_indices,
    } = plan;
    Ok(NeuronRuntimeOutputV1 {
        tick: NeuronTickReceiptV1 {
            tick_id: input.tick_id.clone(),
            checkpoint_before: receipt.checkpoint_before,
            checkpoint_after: receipt.checkpoint_after,
            activation_digest: checkpoint.activation_digest(),
            active_indices,
            sparsity_ppm: receipt.active_fraction_ppm,
            threshold_digest: checkpoint.threshold_digest(),
            eligibility_digest: checkpoint.eligibility_digest(),
            prediction_error_q24: receipt.prediction_error_q24,
            confidence_ppm,
            ood_ppm,
            abstain,
            resource_receipt: NeuronResourceReceiptV1 {
                execution_micros,
                transient_allocation_bytes: model.transient_allocation_bytes,
                checkpoint_bytes,
                journal_bytes_written,
                write_amplification_ppm,
                saturation_count: receipt.projection_count,
                queue_age_micros: model.queue_age_micros,
            },
        },
        signal: NeuronSignalReceiptV1 {
            signal_set_id: input.tick_id.clone(),
            model_runtime_digest: digest_model_binding(model)?,
            temporal_state_digest: checkpoint.temporal_state_digest(),
            signals_q24: receipt.activation_q24.clone(),
            activation_sparsity_ppm: receipt.active_fraction_ppm,
            ood_ppm,
            abstain,
            authority: AuthorityPosture::DENY_ALL,
        },
        model_runtime: model.runtime_receipt.clone(),
    })
}
