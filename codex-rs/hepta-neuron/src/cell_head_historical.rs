//! Pure numerical queries of a fixed head on already available Q24 features.
//! Source authentication, current permissions and train/holdout separation belong
//! to the host. This module neither runs an Encoder nor emits a Cell receipt.

use std::fmt;
use std::sync::Arc;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::canonical_shared_encoder_feature_digest_v1;

use super::CellHeadError;
use super::CellHeadV1;
use super::MAX_CELL_HEAD_Q24_V1;
use super::push_id;
use super::push_q24_vector;

/// Numerical predictions, distinct from a live CellHeadOutputV1/action digest.
/// `head_generation` names these parameters, not the historical behavior Cell.
/// The feature digest hashes the supplied vector; it is not proof of an Encoder
/// execution. Public values and hashes confer no source or model-use authority.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadHistoricalPredictionV1 {
    pub cell_id: StableId,
    pub head_generation: Generation,
    pub encoder_digest: Digest32,
    pub head_digest: Digest32,
    pub feature_digest: Digest32,
    pub prediction_digest: Digest32,
    pub action_predictions_q24: Arc<[i64]>,
    pub value_q24: i64,
    pub uncertainty_q24: i64,
    pub authority: AuthorityPosture,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub enum CellHeadHistoricalErrorV1 {
    FeatureRangeViolation,
    Head(CellHeadError),
}

impl fmt::Display for CellHeadHistoricalErrorV1 {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(formatter, "{self:?}")
    }
}

impl std::error::Error for CellHeadHistoricalErrorV1 {}

impl CellHeadV1 {
    /// Query the same checked affine arithmetic without inventing a live batch.
    ///
    /// Features must match this head's Encoder identity, width and Q24 domain.
    /// Both entry points truncate Q48 sums toward zero and reject invalid output
    /// ranges or negative uncertainty. This query has no route or behavior
    /// generation claim; the host must independently authenticate historical data.
    /// The existing live `evaluate` gates and output digest are unchanged.
    pub fn predict_historical_features_q24_v1(
        &self,
        encoder_digest: Digest32,
        features_q24: &[i64],
    ) -> Result<CellHeadHistoricalPredictionV1, CellHeadHistoricalErrorV1> {
        use CellHeadHistoricalErrorV1 as Error;

        if encoder_digest != self.encoder_digest() {
            return Err(Error::Head(CellHeadError::EncoderBindingMismatch));
        }
        if features_q24.len() != self.input_width() {
            return Err(Error::Head(CellHeadError::FeatureWidthMismatch));
        }
        if features_q24
            .iter()
            .any(|value| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(value))
        {
            return Err(Error::FeatureRangeViolation);
        }
        let values = self.affine_values(features_q24).map_err(Error::Head)?;
        let feature_digest = canonical_shared_encoder_feature_digest_v1(features_q24);
        let mut bytes = b"hepta.neuron.cell-head.historical-prediction.v1\0".to_vec();
        push_id(&mut bytes, self.cell_id());
        bytes.extend_from_slice(&self.generation().get().to_be_bytes());
        bytes.extend_from_slice(self.encoder_digest().as_array());
        bytes.extend_from_slice(self.head_digest().as_array());
        bytes.extend_from_slice(feature_digest.as_array());
        push_q24_vector(&mut bytes, &values.action_logits_q24);
        bytes.extend_from_slice(&values.value_q24.to_be_bytes());
        bytes.extend_from_slice(&values.uncertainty_q24.to_be_bytes());
        Ok(CellHeadHistoricalPredictionV1 {
            cell_id: self.cell_id().clone(),
            head_generation: self.generation(),
            encoder_digest: self.encoder_digest(),
            head_digest: self.head_digest(),
            feature_digest,
            prediction_digest: Digest32::of_bytes(&bytes),
            action_predictions_q24: values.action_logits_q24,
            value_q24: values.value_q24,
            uncertainty_q24: values.uncertainty_q24,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
