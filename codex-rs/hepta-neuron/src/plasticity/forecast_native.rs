//! Differential HIA path for the witnessed two-input, one-signal readout.
//! The host owns the actual executable and its isolation. Only projected
//! numbers cross this boundary, never model names, receipt IDs or raw input.

use super::FrozenTemporalCreditProposalV1;
use super::Q;
use super::TemporalCreditArmV1;
use super::TemporalCreditContractV1;
use super::TemporalEligibilityActionV1;
use super::TemporalFeedbackV1;
use super::mul_q24;
use super::temporal_credit::decay_power_q24;
use crate::CellExecutionError;
use codex_hepta_types::Digest32;

const IMAGE: &str = "a2b12628f5833af6bb76fd229ee59afc39b44b77b29c19adaa57a93ccdd08854";
const MISMATCH: CellExecutionError = CellExecutionError::ModelBindingMismatch;

/// Synchronous borrowed-buffer port for the pinned Linux x86-64 f0 module.
/// The host must verify the mapping independently. Return the full status
/// word, including wrapper status, and use an empty workspace. Calls have no
/// authority to mutate the journal or train a model.
pub trait CellTemporalForecastNativeV1 {
    fn library_digest(&self) -> Digest32;
    fn invoke(&mut self, source: &[u8], output: &mut [u8; 80]) -> Result<u64, CellExecutionError>;
}

fn exchange(
    port: &mut dyn CellTemporalForecastNativeV1,
    request: &[i64],
    expected: [i64; 10],
) -> Result<(), CellExecutionError> {
    let image: Digest32 = IMAGE
        .parse()
        .map_err(|_| CellExecutionError::InvalidDefinition)?;
    if port.library_digest() != image {
        return Err(MISMATCH);
    }
    let source: Vec<u8> = request.iter().flat_map(|v| v.to_le_bytes()).collect();
    let expected: Vec<u8> = expected.into_iter().flat_map(i64::to_le_bytes).collect();
    // Complement every byte: a missing write cannot match by coincidence.
    let mut output = [0; 80];
    for (byte, reference) in output.iter_mut().zip(&expected) {
        *byte = !*reference;
    }
    let status = port.invoke(&source, &mut output)?;
    if port.library_digest() != image || status != 80 || output.as_slice() != expected {
        return Err(MISMATCH);
    }
    Ok(())
}

fn mul(x: i64, y: i64) -> Result<i64, CellExecutionError> {
    mul_q24(x, y).map_err(|_| CellExecutionError::StateTransitionRejected)
}

// Called only with the just-validated frozen preview. Compare every step,
// including the cumulative (unclamped) sums. Capping must never hide a
// different control word, decay, rounding decision or intermediate value.
pub(crate) fn verify(
    port: &mut dyn CellTemporalForecastNativeV1,
    actions: &[TemporalEligibilityActionV1],
    feedback: &[TemporalFeedbackV1],
    contract: TemporalCreditContractV1,
    expected: &FrozenTemporalCreditProposalV1,
) -> Result<(), CellExecutionError> {
    let mode = match expected.arm {
        TemporalCreditArmV1::Routed => 0,
        TemporalCreditArmV1::NoEligibility => 3,
        _ => return Err(CellExecutionError::InvalidInput),
    };
    let trust = contract.trust_region;
    let cap = trust.maximum_group_delta_q24;
    let bound = trust.maximum_global_l1_q24;
    let mut sums = [0_i64; 2];
    let mut count = 0_i64;
    if actions.len() != feedback.len() + 1 || actions.len() > 64 || expected.group_deltas.len() != 2
    {
        return Err(MISMATCH);
    }
    let mut ordered: Vec<_> = actions.iter().zip(feedback).collect();
    ordered.sort_by(|(a, _), (b, _)| a.action_id.cmp(&b.action_id));
    for (action, outcome) in ordered {
        if outcome.action_id != action.action_id
            || outcome.available_sequence > contract.cutoff_sequence
        {
            return Err(MISMATCH);
        }
        let lag = outcome
            .available_sequence
            .checked_sub(action.sequence)
            .ok_or(MISMATCH)?;
        if lag > contract.maximum_feedback_lag {
            continue;
        }
        let [x, z] = action.eligibility_q24.as_slice() else {
            return Err(MISMATCH);
        };
        let [signal] = outcome.modulator_q24.as_slice() else {
            return Err(MISMATCH);
        };
        let decay = decay_power_q24(contract.decay_q24, lag).map_err(|_| MISMATCH)?;
        // Header, sample, two projection rows, then previous sums.
        let request = [
            1,
            1,
            2,
            2,
            1,
            count,
            lag as i64,
            contract.decay_q24,
            trust.learning_rate_q24,
            cap,
            bound,
            mode,
            0,
            0,
            0,
            0,
            *x,
            *z,
            *signal,
            Q,
            0,
            Q,
            0,
            Q,
            Q,
            sums[0],
            sums[1],
        ];
        for (sum, feature) in sums.iter_mut().zip([*x, *z]) {
            let lagged = mul(if mode == 0 { feature } else { 0 }, decay)?;
            let update = mul(mul(trust.learning_rate_q24, lagged)?, *signal)?;
            *sum = sum.checked_add(update).ok_or(MISMATCH)?;
        }
        count += 1;
        exchange(
            port,
            &request,
            [1, 1, 2, count, decay, 0, 0, 0, sums[0], sums[1]],
        )?;
    }
    if i64::from(expected.matched_feedback_count) != count {
        return Err(MISMATCH);
    }
    let norm: i64 = sums.iter().map(|v| v.abs().min(cap)).sum();
    exchange(
        port,
        &[
            1, 2, 2, 0, 0, count, 0, 0, 0, cap, bound, 0, 0, 0, 0, 0, sums[0], sums[1],
        ],
        [
            1,
            2,
            2,
            count,
            i64::from(expected.projection_count),
            norm,
            i64::from(norm > bound),
            0,
            expected.group_deltas[0].delta_q24,
            expected.group_deltas[1].delta_q24,
        ],
    )
}
