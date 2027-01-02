//! Fresh observations from the original admitted ranker. These values are not
//! Context utilities, authority, or a retained transcript of an earlier rank.

use codex_hepta_bellman_operator::TabularOperatorPredictionV1;
use codex_hepta_bellman_operator::TabularPayloadError;
use codex_hepta_bellman_operator::TabularPayloadPinV1;
use codex_hepta_contracts::AgentId;

use crate::CognitiveContextItem;

use super::CognitiveRankModel;
use super::PinnedCognitiveRanker;
use super::cognitive_action_id;
use super::cognitive_sensor_id;

pub(crate) struct CognitiveRankPredictionsV1 {
    pub(crate) model_pin: TabularPayloadPinV1,
    pub(crate) predictions: Vec<TabularOperatorPredictionV1>,
}

impl PinnedCognitiveRanker {
    /// Observe complete typed predictions in the supplied identity order.
    /// CURRENT and optional selection trust use the original cache owner.
    /// An unsupported cell yields no predictions for the complete group.
    pub(crate) fn observe_predictions(
        &self,
        owner: &AgentId,
        body_generation: u64,
        query: &str,
        items: &[CognitiveContextItem],
    ) -> Result<Option<CognitiveRankPredictionsV1>, String> {
        self.require_identity(owner, body_generation)?;
        if items.is_empty() || items.len() > 1024 {
            return Err("prediction group outside bounded read profile".to_string());
        }
        let sensor = cognitive_sensor_id(query)?;
        self.with_current(|| {
            // Neural scores cannot supply the original typed tabular value pin.
            // Observe the original CURRENT/selection guard before abstaining.
            let CognitiveRankModel::Tabular(model, model_pin) = &self.model else {
                return Ok(None);
            };
            let mut predictions = Vec::with_capacity(items.len());
            for window in items.chunks(512) {
                let actions = window
                    .iter()
                    .map(cognitive_action_id)
                    .collect::<Result<Vec<_>, _>>()?;
                match model.predict_batch(&sensor, &actions) {
                    Ok(values) => predictions.extend(values),
                    Err(TabularPayloadError::UnsupportedCell) => return Ok(None),
                    Err(error) => return Err(error.to_string()),
                }
            }
            Ok(Some(CognitiveRankPredictionsV1 {
                model_pin: model_pin.clone(),
                predictions,
            }))
        })
    }
}
