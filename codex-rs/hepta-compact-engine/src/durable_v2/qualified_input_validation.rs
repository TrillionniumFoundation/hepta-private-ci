//! Bounded scheduling of the existing independent input verifier.
//!
//! Every input keeps its original validation and strict signature checks. Only
//! scheduling changes: the returned error is still the first failing input in
//! caller order, and grouping/lineage construction starts after validation.

use std::sync::atomic::AtomicUsize;
use std::sync::atomic::Ordering;

use super::CompactionInputRecordV2;
use super::QualifiedCompactionError;
use super::TrustedTokenizerV1;

const MIN_PARALLEL_INPUTS: usize = 4_096;
const MAX_VALIDATION_WORKERS: usize = 16;
const INPUTS_PER_CHUNK: usize = 64;

pub(super) fn validate(
    inputs: &[CompactionInputRecordV2],
    tokenizer: &TrustedTokenizerV1,
) -> Result<(), QualifiedCompactionError> {
    let workers = std::thread::available_parallelism()
        .map(usize::from)
        .unwrap_or(1)
        .min(MAX_VALIDATION_WORKERS);
    if inputs.len() < MIN_PARALLEL_INPUTS || workers == 1 {
        return inputs
            .iter()
            .try_for_each(|input| input.validate(tokenizer));
    }
    validate_with_workers(inputs, tokenizer, workers)
}

fn validate_with_workers(
    inputs: &[CompactionInputRecordV2],
    tokenizer: &TrustedTokenizerV1,
    workers: usize,
) -> Result<(), QualifiedCompactionError> {
    let workers = workers.clamp(1, MAX_VALIDATION_WORKERS);
    let next_chunk = AtomicUsize::new(0);
    let first_failure = AtomicUsize::new(inputs.len());
    let worker = || {
        loop {
            let start = next_chunk.fetch_add(INPUTS_PER_CHUNK, Ordering::Relaxed);
            if start >= inputs.len() || start >= first_failure.load(Ordering::Relaxed) {
                return None;
            }
            let end = start.saturating_add(INPUTS_PER_CHUNK).min(inputs.len());
            for (offset, input) in inputs[start..end].iter().enumerate() {
                let index = start + offset;
                if index >= first_failure.load(Ordering::Relaxed) {
                    return None;
                }
                if let Err(error) = input.validate(tokenizer) {
                    first_failure.fetch_min(index, Ordering::Relaxed);
                    return Some((index, error));
                }
            }
        }
    };

    std::thread::scope(|scope| {
        let mut handles = Vec::with_capacity(workers - 1);
        for worker_index in 1..workers {
            let worker = &worker;
            if let Ok(handle) = std::thread::Builder::new()
                .name(format!("hepta-compact-check-{worker_index}"))
                .spawn_scoped(scope, worker)
            {
                handles.push(handle);
            }
            // A thread allocation failure leaves its work in the shared queue.
            // The caller always participates, so resource pressure preserves
            // the original serial result rather than adding an admission error.
        }
        let mut failures = Vec::with_capacity(workers);
        if let Some(failure) = worker() {
            failures.push(failure);
        }
        for handle in handles {
            match handle.join() {
                Ok(Some(failure)) => failures.push(failure),
                Ok(None) => {}
                Err(panic) => std::panic::resume_unwind(panic),
            }
        }
        // Chunks are claimed monotonically. Work below a later failure keeps
        // running; work at or above it may stop. Joining every worker therefore
        // retains the smallest failing index, independent of completion order.
        failures
            .into_iter()
            .min_by_key(|(index, _)| *index)
            .map_or(Ok(()), |(_, error)| Err(error))
    })
}

#[cfg(test)]
#[path = "qualified_input_validation_tests.rs"]
mod tests;
