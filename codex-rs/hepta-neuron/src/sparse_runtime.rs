//! Reconstruct the original signal receipt from an authenticated checkpoint.

use super::*;

impl SparseCheckpoint {
    pub(crate) fn receipt_for_operation(
        &self,
        config_digest: Digest32,
        predecessor: Digest32,
        tick: &SparseTick,
    ) -> Result<SparseSignalReceipt, SparseError> {
        if tick.drive_q24.len() != self.activation.len()
            || tick.prediction_q24.len() != self.activation.len()
            || self.activation.is_empty()
            || tick
                .drive_q24
                .iter()
                .chain(&tick.prediction_q24)
                .any(|value| !(-H..=H).contains(value))
        {
            return Err(SparseError::InvalidInput);
        }
        let mut input = Vec::new();
        for digest in [
            tick.scope_digest,
            tick.objective_digest,
            tick.ndu_digest,
            tick.body_digest,
            tick.input_digest,
        ] {
            input.extend_from_slice(digest.as_array());
        }
        for value in tick.drive_q24.iter().chain(&tick.prediction_q24) {
            input.extend_from_slice(&value.to_be_bytes());
        }
        if !self.matches_runtime_context(config_digest, predecessor, self.projection_count)
            || self.scope != tick.scope_digest
            || self.objective != tick.objective_digest
            || self.body != tick.body_digest
            || self.sequence != tick.sequence
            || self.monotonic_micros != tick.monotonic_micros
            || self.input != Digest32::of_bytes(&input)
        {
            return Err(SparseError::InvalidCheckpoint);
        }
        Ok(SparseSignalReceipt {
            config_digest,
            input_digest: self.input,
            checkpoint_before: predecessor,
            checkpoint_after: self.digest,
            activation_q24: self.activation.clone(),
            active_fraction_ppm: (self.activation.iter().filter(|&&value| value > 0).count()
                * 1_000_000
                / self.activation.len()) as u32,
            prediction_error_q24: tick
                .drive_q24
                .iter()
                .zip(&tick.prediction_q24)
                .map(|(observed, predicted)| (observed - predicted).abs())
                .max()
                .unwrap_or(/*default*/ 0),
            projection_count: self.projection_count,
            requires_calibration: true,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
