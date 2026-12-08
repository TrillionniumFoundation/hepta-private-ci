//! Head arithmetic, compatibility indexing, and retired-ID validation.

use std::collections::BTreeMap;
use std::collections::BTreeSet;

use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use super::BatchReceiptV1;
use super::DataPlaneError;
use super::FeatureSnapshotV1;
use super::MAX_FEATURES;
use super::MAX_MODELS;
use super::MAX_OUTPUTS;
use super::MAX_RETIRED_IDS;
use super::NEURON_WIRE_MAX_FEATURES_V1;
use super::NEURON_WIRE_MAX_OUTPUTS_V1;
use super::OUTPUT_LIMIT_Q24;
use super::Q24;
use super::validate_digest;

/// A small head that maps a shared feature vector to a bounded output vector.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LightweightHeadV1 {
    pub head_digest: Digest32,
    pub feature_width: usize,
    pub output_width: usize,
    pub weights_q24: Vec<Vec<i64>>,
    pub bias_q24: Vec<i64>,
}

impl LightweightHeadV1 {
    /// Reject shapes that cannot be represented by the existing Neuron wire.
    /// This is separate from `validate` because an offline/reference head may
    /// use the wider shared-feature fixture bounds.
    pub fn validate_neuron_wire_compatibility(&self) -> Result<(), DataPlaneError> {
        self.validate()?;
        if self.feature_width > NEURON_WIRE_MAX_FEATURES_V1
            || self.output_width > NEURON_WIRE_MAX_OUTPUTS_V1
        {
            return Err(DataPlaneError::WireDimensionMismatch);
        }
        Ok(())
    }

    fn validate(&self) -> Result<(), DataPlaneError> {
        validate_digest(self.head_digest, "head")?;
        if !(1..=MAX_FEATURES).contains(&self.feature_width)
            || !(1..=MAX_OUTPUTS).contains(&self.output_width)
            || self.weights_q24.len() != self.output_width
            || self.bias_q24.len() != self.output_width
            || self
                .weights_q24
                .iter()
                .any(|row| row.len() != self.feature_width)
        {
            return Err(DataPlaneError::InvalidHead);
        }
        if self
            .weights_q24
            .iter()
            .flatten()
            .any(|value| !(-8 * Q24 as i64..=8 * Q24 as i64).contains(value))
            || self
                .bias_q24
                .iter()
                .any(|value| !(-8 * Q24 as i64..=8 * Q24 as i64).contains(value))
        {
            return Err(DataPlaneError::InvalidHead);
        }
        Ok(())
    }

    pub(super) fn execute(&self, features: &[i64]) -> Result<Vec<i64>, DataPlaneError> {
        self.validate()?;
        if features.len() != self.feature_width {
            return Err(DataPlaneError::FeatureWidthMismatch);
        }
        let mut output = Vec::with_capacity(self.output_width);
        for (row, bias) in self.weights_q24.iter().zip(&self.bias_q24) {
            let mut accumulator = i128::from(*bias) * Q24;
            for (feature, weight) in features.iter().zip(row) {
                accumulator = accumulator
                    .checked_add(i128::from(*feature) * i128::from(*weight))
                    .ok_or(DataPlaneError::Arithmetic)?;
            }
            let value = accumulator / Q24;
            let value = i64::try_from(value).map_err(|_| DataPlaneError::Arithmetic)?;
            if !(-OUTPUT_LIMIT_Q24..=OUTPUT_LIMIT_Q24).contains(&value) {
                return Err(DataPlaneError::OutputOutOfRange);
            }
            output.push(value);
        }
        Ok(output)
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Ord, PartialOrd)]
struct CompatibilityKey {
    encoder_digest: Digest32,
    encoder_generation: Generation,
    feature_width: usize,
    output_width: usize,
}

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) struct ModelDescriptor {
    pub(super) generation: Generation,
    pub(super) encoder_digest: Digest32,
    pub(super) head: LightweightHeadV1,
}

/// Secondary index for finding all heads that can consume one encoder output
/// from the exact encoder generation and shape.
#[derive(Clone, Debug, Eq, PartialEq, Default)]
pub struct CompatibleModelIndexV1 {
    by_id: BTreeMap<StableId, ModelDescriptor>,
    by_compatibility: BTreeMap<CompatibilityKey, BTreeSet<StableId>>,
}

impl CompatibleModelIndexV1 {
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    /// Registers a model in the primary map and compatibility secondary index.
    pub fn register(
        &mut self,
        model_id: StableId,
        generation: Generation,
        encoder_digest: Digest32,
        head: LightweightHeadV1,
    ) -> Result<BatchReceiptV1, DataPlaneError> {
        validate_digest(encoder_digest, "encoder")?;
        head.validate()?;
        if self.by_id.len() >= MAX_MODELS || self.by_id.contains_key(&model_id) {
            return Err(DataPlaneError::ModelConflict);
        }
        let receipt_model_id = model_id.clone();
        let head_digest = head.head_digest;
        let key = CompatibilityKey {
            encoder_digest,
            encoder_generation: generation,
            feature_width: head.feature_width,
            output_width: head.output_width,
        };
        self.by_compatibility
            .entry(key)
            .or_default()
            .insert(model_id.clone());
        self.by_id.insert(
            model_id,
            ModelDescriptor {
                generation,
                encoder_digest,
                head,
            },
        );
        BatchReceiptV1::new(
            "register-model",
            &[
                receipt_model_id.as_str().as_bytes(),
                &generation.get().to_be_bytes(),
                encoder_digest.as_array(),
                head_digest.as_array(),
            ],
        )
    }

    /// Returns active IDs compatible with the exact snapshot shape and encoder.
    #[must_use]
    pub fn compatible_models(
        &self,
        snapshot: &FeatureSnapshotV1,
        output_width: usize,
    ) -> Vec<StableId> {
        self.by_compatibility
            .get(&CompatibilityKey {
                encoder_digest: snapshot.encoder_digest,
                encoder_generation: snapshot.encoder_generation,
                feature_width: snapshot.features_q24.len(),
                output_width,
            })
            .map(|models| models.iter().cloned().collect())
            .unwrap_or_default()
    }

    pub(super) fn get(&self, model_id: &StableId) -> Option<&ModelDescriptor> {
        self.by_id.get(model_id)
    }
}

#[derive(Clone, Debug, Eq, PartialEq)]
struct RetiredModelRecord {
    retired_generation: Generation,
    replacement_id: StableId,
    replacement_generation: Generation,
    retirement_digest: Digest32,
}

/// Durable-style retired-ID fence. A retired ID can never be silently reused.
#[derive(Clone, Debug, Eq, PartialEq, Default)]
pub struct RetiredIdRegistryV1 {
    records: BTreeMap<StableId, RetiredModelRecord>,
}

impl RetiredIdRegistryV1 {
    #[must_use]
    pub fn new() -> Self {
        Self::default()
    }

    pub fn retire(
        &mut self,
        retired_id: StableId,
        retired_generation: Generation,
        replacement_id: StableId,
        replacement_generation: Generation,
    ) -> Result<BatchReceiptV1, DataPlaneError> {
        if self.records.len() >= MAX_RETIRED_IDS
            || retired_id == replacement_id
            || self.records.contains_key(&retired_id)
            || self.records.contains_key(&replacement_id)
            || self
                .records
                .values()
                .any(|record| record.replacement_id == replacement_id)
            || replacement_generation <= retired_generation
        {
            return Err(DataPlaneError::InvalidRollover);
        }
        let retirement_digest = Digest32::of_parts(&[
            b"hepta.neuron.retired-id-rollover.v1\0",
            retired_id.as_str().as_bytes(),
            &retired_generation.get().to_be_bytes(),
            replacement_id.as_str().as_bytes(),
            &replacement_generation.get().to_be_bytes(),
        ]);
        self.records.insert(
            retired_id,
            RetiredModelRecord {
                retired_generation,
                replacement_id,
                replacement_generation,
                retirement_digest,
            },
        );
        Ok(BatchReceiptV1 {
            operation: StableId::new("retire-model")
                .map_err(|_| DataPlaneError::InvalidIdentifier)?,
            digest: retirement_digest,
            authority: AuthorityPosture::DENY_ALL,
        })
    }

    #[must_use]
    pub fn is_retired(&self, model_id: &StableId) -> bool {
        self.records.contains_key(model_id)
    }

    #[must_use]
    pub fn replacement(&self, model_id: &StableId) -> Option<(&StableId, Generation)> {
        self.records
            .get(model_id)
            .map(|record| (&record.replacement_id, record.replacement_generation))
    }

    #[must_use]
    pub fn retirement_digest(&self, model_id: &StableId) -> Option<Digest32> {
        self.records
            .get(model_id)
            .map(|record| record.retirement_digest)
    }

    /// Verifies that every rollover is bound to the model generations that
    /// are actually loaded in the execution index.  The retired model may
    /// already have been removed from the index, but if it is still present
    /// its generation must match the durable retirement record.  A rollover
    /// target is required to exist at exactly the recorded generation and may
    /// not itself be retired; otherwise a route could silently terminate in a
    /// missing or stale model.
    pub fn validate_against(&self, models: &CompatibleModelIndexV1) -> Result<(), DataPlaneError> {
        for (retired_id, record) in &self.records {
            if models
                .get(retired_id)
                .is_some_and(|retired| retired.generation != record.retired_generation)
            {
                return Err(DataPlaneError::InvalidRollover);
            }
            let Some(replacement) = models.get(&record.replacement_id) else {
                return Err(DataPlaneError::InvalidRollover);
            };
            if replacement.generation != record.replacement_generation
                || self.is_retired(&record.replacement_id)
            {
                return Err(DataPlaneError::InvalidRollover);
            }
        }
        Ok(())
    }
}
