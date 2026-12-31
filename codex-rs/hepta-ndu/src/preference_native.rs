//! Typed boundary for the complete bounded HIA preference iteration.
//!
//! HIA owns damping, projection, residuals, convergence and exhaustion. This
//! adapter keeps the existing identity/revision/digest and receipt protocol.

use codex_hepta_types::FixedQ32;
use codex_utils_hia_native::NativeAbiError;

use super::MAX_ITERATIONS;
use super::MAX_PREFERENCE_DIMENSIONS;
use super::NduSolverIterationReceipt;
use super::NduSolverTerminationReceipt;
use super::PreferenceState;
use super::RESIDUAL_TOLERANCE_RAW;
use super::SolveDisposition;
use super::digest_state;
use crate::AxisValue;
use crate::NduError;

const HEADER_BYTES: usize = 64;
const HEADER_WORDS: usize = 8;
const MAX_RESIDUAL: u64 = 2 * (1_u64 << 32);

fn boundary(message: &str) -> NduError {
    NduError::NativeBoundary(message.to_owned())
}

pub(super) fn solve_normalized(
    state: PreferenceState,
    target: &[AxisValue],
    eta: FixedQ32,
) -> Result<
    (
        PreferenceState,
        NduSolverTerminationReceipt,
        Vec<NduSolverIterationReceipt>,
    ),
    NduError,
> {
    solve_with(state, target, eta, codex_utils_hia_native::ndu_preference)
}

fn solve_with(
    state: PreferenceState,
    target: &[AxisValue],
    eta: FixedQ32,
    invoke: impl FnOnce(&[u8], &mut [u8], &mut [u8]) -> Result<u32, NativeAbiError>,
) -> Result<
    (
        PreferenceState,
        NduSolverTerminationReceipt,
        Vec<NduSolverIterationReceipt>,
    ),
    NduError,
> {
    let dimensions = state.values.len();
    if dimensions == 0 || dimensions > MAX_PREFERENCE_DIMENSIONS || target.len() != dimensions {
        return Err(boundary("native NDU preference input shape differs"));
    }
    let mut source = Vec::with_capacity(32 + dimensions * 16);
    for word in [1, dimensions as u64, eta.raw() as u64, state.revision.get()] {
        source.extend_from_slice(&word.to_le_bytes());
    }
    for (current, desired) in state.values.iter().zip(target) {
        source.extend_from_slice(&current.value.raw().to_le_bytes());
        source.extend_from_slice(&desired.value.raw().to_le_bytes());
    }
    let trace_bytes = MAX_ITERATIONS as usize * (16 + dimensions * 8);
    let mut output = vec![0xa5; HEADER_BYTES + trace_bytes];
    let mut workspace = vec![0; dimensions * 8 + trace_bytes];
    let written = invoke(&source, &mut output, &mut workspace)
        .map_err(|error| boundary(&format!("native NDU preference failed: {error}")))?
        as usize;
    if written < HEADER_BYTES || written > output.len() || !written.is_multiple_of(8) {
        return Err(boundary("native NDU preference reply length differs"));
    }
    let words = output[..written]
        .chunks_exact(8)
        .map(|word| {
            word.try_into()
                .map(u64::from_le_bytes)
                .map_err(|_| boundary("truncated native NDU preference reply"))
        })
        .collect::<Result<Vec<_>, _>>()?;
    decode_reply(state, &words)
}

fn decode_reply(
    state: PreferenceState,
    words: &[u64],
) -> Result<
    (
        PreferenceState,
        NduSolverTerminationReceipt,
        Vec<NduSolverIterationReceipt>,
    ),
    NduError,
> {
    let dimensions = state.values.len();
    if words.len() < HEADER_WORDS || words[0] != 1 || words[1] != dimensions as u64 {
        return Err(boundary("native NDU preference reply binding differs"));
    }
    let status = words[2];
    let iterations = words[3];
    let initial_residual = words[4];
    let terminal_residual = words[5];
    let maximum_residual = words[6];
    let projection_count = words[7];
    if iterations > u64::from(MAX_ITERATIONS)
        || initial_residual > MAX_RESIDUAL
        || terminal_residual > MAX_RESIDUAL
        || maximum_residual != initial_residual
        || terminal_residual > maximum_residual
        || projection_count > iterations * dimensions as u64
    {
        return Err(boundary("native NDU preference summary bounds differ"));
    }
    match status {
        1 => {
            if words.len() != HEADER_WORDS
                || words[3..].iter().any(|word| *word != 0)
                || state
                    .revision
                    .get()
                    .checked_add(u64::from(MAX_ITERATIONS))
                    .is_some()
            {
                return Err(boundary("native NDU preference arithmetic reply differs"));
            }
            return Err(NduError::Arithmetic);
        }
        2 => {
            if words.len() != HEADER_WORDS
                || iterations != u64::from(MAX_ITERATIONS)
                || initial_residual <= RESIDUAL_TOLERANCE_RAW as u64
                || terminal_residual <= RESIDUAL_TOLERANCE_RAW as u64
                || state.revision.get().checked_add(iterations).is_none()
            {
                return Err(boundary("native NDU preference exhaustion reply differs"));
            }
            return Err(NduError::IterationExhausted {
                iterations: MAX_ITERATIONS,
                terminal_residual_raw: terminal_residual as i64,
            });
        }
        0 => {}
        _ => return Err(boundary("unknown native NDU preference status")),
    }
    decode_success(state, words)
}

fn decode_success(
    mut state: PreferenceState,
    words: &[u64],
) -> Result<
    (
        PreferenceState,
        NduSolverTerminationReceipt,
        Vec<NduSolverIterationReceipt>,
    ),
    NduError,
> {
    let dimensions = state.values.len();
    let iterations = words[3];
    let initial_residual = words[4];
    let terminal_residual = words[5];
    let maximum_residual = words[6];
    let projection_count = words[7];
    if terminal_residual > RESIDUAL_TOLERANCE_RAW as u64
        || words.len() != HEADER_WORDS + iterations as usize * (2 + dimensions)
    {
        return Err(boundary("native NDU preference success extent differs"));
    }
    let predecessor_digest = state.state_digest;
    if iterations == 0 {
        if initial_residual > RESIDUAL_TOLERANCE_RAW as u64
            || initial_residual != terminal_residual
            || projection_count != 0
        {
            return Err(boundary("native NDU preference unchanged reply differs"));
        }
    } else if initial_residual <= RESIDUAL_TOLERANCE_RAW as u64 {
        return Err(boundary(
            "native NDU preference iterated an already converged input",
        ));
    }
    let mut receipts = Vec::with_capacity(iterations as usize);
    let mut total_projections = 0_u64;
    let mut last_residual = initial_residual;
    for (index, record) in words[HEADER_WORDS..]
        .chunks_exact(2 + dimensions)
        .enumerate()
    {
        let iteration = index as u32 + 1;
        let residual = record[0];
        let projections = record[1];
        if residual > last_residual
            || projections > dimensions as u64
            || (u64::from(iteration) < iterations && residual <= RESIDUAL_TOLERANCE_RAW as u64)
        {
            return Err(boundary("native NDU preference iteration bounds differ"));
        }
        let next_revision = state
            .revision
            .next()
            .map_err(|_| boundary("native NDU preference success overflows a revision"))?;
        let mut next_values = Vec::with_capacity(dimensions);
        for (old, raw) in state.values.iter().zip(&record[2..]) {
            let value = *raw as i64;
            if !(-FixedQ32::ONE.raw()..=FixedQ32::ONE.raw()).contains(&value) {
                return Err(boundary(
                    "native NDU preference value is outside its admitted range",
                ));
            }
            next_values.push(AxisValue {
                axis: old.axis.clone(),
                value: FixedQ32::from_raw(value),
            });
        }
        let state_digest = digest_state(
            &state.subject_id,
            state.subject_class,
            next_revision,
            state.state_digest,
            &next_values,
        );
        receipts.push(NduSolverIterationReceipt {
            subject_id: state.subject_id.clone(),
            subject_class: state.subject_class,
            iteration,
            predecessor_revision: state.revision,
            next_revision,
            residual_raw: residual as i64,
            projection_count: projections as u32,
            state_digest,
            source: None,
        });
        state = PreferenceState {
            subject_id: state.subject_id,
            subject_class: state.subject_class,
            revision: next_revision,
            predecessor_digest: state.state_digest,
            values: next_values,
            state_digest,
        };
        total_projections += projections;
        last_residual = residual;
    }
    if last_residual != terminal_residual || total_projections != projection_count {
        return Err(boundary("native NDU preference trace and summary disagree"));
    }
    let termination = NduSolverTerminationReceipt {
        disposition: SolveDisposition::Converged,
        iterations: iterations as u32,
        terminal_residual_raw: terminal_residual as i64,
        maximum_residual_raw: maximum_residual as i64,
        projection_count: projection_count as u32,
        predecessor_digest,
        terminal_state_digest: state.state_digest,
    };
    Ok((state, termination, receipts))
}

#[cfg(test)]
#[path = "preference_native_tests.rs"]
mod tests;
