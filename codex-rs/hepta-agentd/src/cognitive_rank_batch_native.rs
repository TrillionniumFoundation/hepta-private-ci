//! Pure ordered scoring for the existing, CURRENT-fenced rank owner.
//!
//! This helper neither owns CURRENT nor mutates metrics or items. Its caller
//! retains those effects and the original UnsupportedCell cache-restoration
//! path. Later action-encoding errors are deferred behind earlier predictions.

use codex_hepta_bellman_operator::LoadedTabularOperatorV1;
use codex_hepta_bellman_operator::TabularPayloadError;
use codex_hepta_types::StableId;

#[derive(Debug, Eq, PartialEq)]
pub(super) enum BatchScoreError {
    UnsupportedCell,
    Prediction(String),
}

pub(super) fn score<T>(
    model: &LoadedTabularOperatorV1,
    sensor: &StableId,
    items: &[T],
    encode: impl Fn(&T) -> Result<StableId, String>,
) -> Result<Vec<(usize, i64)>, BatchScoreError> {
    if items.len() > 1024 {
        return Err(BatchScoreError::Prediction(
            "ranking candidates exceed cognitive read bound".to_owned(),
        ));
    }
    let mut scored = Vec::with_capacity(items.len());
    for (window_index, window) in items.chunks(512).enumerate() {
        let mut actions = Vec::with_capacity(window.len());
        let mut action_error = None;
        for item in window {
            match encode(item) {
                Ok(action) => actions.push(action),
                Err(error) => {
                    action_error = Some(error);
                    break;
                }
            }
        }
        match model.predict_batch_values(sensor, &actions) {
            Ok(values) => {
                for (index, value) in values.into_iter().enumerate() {
                    scored.push((window_index * 512 + index, value.raw()));
                }
            }
            Err(TabularPayloadError::UnsupportedCell) => {
                return Err(BatchScoreError::UnsupportedCell);
            }
            Err(error) => return Err(BatchScoreError::Prediction(error.to_string())),
        }
        if let Some(error) = action_error {
            return Err(BatchScoreError::Prediction(error));
        }
    }
    Ok(scored)
}

#[cfg(test)]
#[path = "cognitive_rank_batch_values_tests.rs"]
mod tests;
