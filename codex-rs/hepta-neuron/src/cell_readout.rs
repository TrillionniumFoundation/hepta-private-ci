//! Fixed-feature diagonal readouts: y[j] = round(x[j] * w[j] / 2^24).
//! Numeric artifacts and admitted data are not source authorization or adoption.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::IdProfileV1;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellExecutionError;

pub(crate) const Q: i64 = 1 << 24;
const ARTIFACT_SCHEMA: &str = "hepta.cell.diagonal-readout.q24.v1";
const DATA_SCHEMA: &str = "hepta.cell.diagonal-readout.data.v1";
const MAX_BYTES: usize = 1_048_576;

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutLineageV1 {
    pub parent: [u8; 32],
    pub dataset: [u8; 32],
    pub profile: [u8; 32],
    pub parameter_mask: [u8; 32],
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutArtifactV1 {
    pub schema: String,
    pub generation: u64,
    pub feature_schema: [u8; 32],
    pub parameter_ids: Vec<String>,
    pub weights_q24: Vec<i64>,
    pub lineage: Option<CellReadoutLineageV1>,
}

impl CellReadoutArtifactV1 {
    pub fn new(
        feature_schema: [u8; 32],
        parameter_ids: Vec<String>,
        weights_q24: Vec<i64>,
    ) -> Result<Self, CellExecutionError> {
        let artifact = Self {
            schema: ARTIFACT_SCHEMA.to_owned(),
            generation: 1,
            feature_schema,
            parameter_ids,
            weights_q24,
            lineage: None,
        };
        artifact.validate()?;
        Ok(artifact)
    }

    pub fn validate(&self) -> Result<(), CellExecutionError> {
        if self.schema != ARTIFACT_SCHEMA
            || self.generation == 0
            || self.feature_schema == [0; 32]
            || !(1..=64).contains(&self.weights_q24.len())
            || self.parameter_ids.len() != self.weights_q24.len()
            || self.parameter_ids.iter().collect::<BTreeSet<_>>().len() != self.parameter_ids.len()
            || self
                .parameter_ids
                .iter()
                .any(|id| StableId::with_profile(id, IdProfileV1::Stable).is_err())
            || self
                .weights_q24
                .iter()
                .any(|v| !(-8 * Q..=8 * Q).contains(v))
            || (self.generation == 1) != self.lineage.is_none()
            || self.lineage.as_ref().is_some_and(|lineage| {
                [
                    lineage.parent,
                    lineage.dataset,
                    lineage.profile,
                    lineage.parameter_mask,
                ]
                .contains(&[0; 32])
            })
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }

    /// Exact immutable bytes for the existing artifacts owner; does not activate.
    pub fn to_bytes(&self) -> Result<Vec<u8>, CellExecutionError> {
        self.validate()?;
        encode(self)
    }

    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        Ok(Digest32::of_bytes(&self.to_bytes()?))
    }

    pub fn from_bytes(bytes: &[u8], expected: Digest32) -> Result<Self, CellExecutionError> {
        if bytes.len() > MAX_BYTES || Digest32::of_bytes(bytes) != expected {
            return Err(CellExecutionError::InvalidInput);
        }
        let artifact: Self =
            serde_json::from_slice(bytes).map_err(|_| CellExecutionError::InvalidInput)?;
        if artifact.to_bytes()? != bytes {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(artifact)
    }

    pub fn evaluate(&self, features_q24: &[i64]) -> Result<Vec<i64>, CellExecutionError> {
        self.validate()?;
        validate_vector(features_q24, self.weights_q24.len())?;
        features_q24
            .iter()
            .zip(&self.weights_q24)
            .map(|(x, w)| rounded(i128::from(*x) * i128::from(*w), i128::from(Q)))
            .collect()
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutSampleV1 {
    pub sample_id: String,
    pub features_q24: Vec<i64>,
    pub targets_q24: Vec<i64>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutProbeV1 {
    pub sample_id: String,
    pub features_q24: Vec<i64>,
}

/// Supplied by a host that has already admitted the numerical data. Digests
/// preserve that binding; this type cannot authenticate another user's consent.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellReadoutDatasetV1 {
    pub scope_digest: [u8; 32],
    pub source_frontier: [u8; 32],
    pub source_receipt_digest: [u8; 32],
    pub credit_profile_digest: [u8; 32],
    pub fit_profile_digest: [u8; 32],
    pub feature_schema: [u8; 32],
    pub base_artifact: [u8; 32],
    pub samples: Vec<CellReadoutSampleV1>,
    pub retention_probes: Vec<CellReadoutProbeV1>,
}

impl CellReadoutDatasetV1 {
    pub fn validate(&self, base: &CellReadoutArtifactV1) -> Result<(), CellExecutionError> {
        if self.feature_schema != base.feature_schema
            || self.base_artifact != base.digest()?.into_array()
            || self
                .samples
                .first()
                .is_none_or(|sample| sample.features_q24.len() != base.weights_q24.len())
        {
            return Err(CellExecutionError::InvalidInput);
        }
        self.to_bytes()?;
        Ok(())
    }

    pub fn to_bytes(&self) -> Result<Vec<u8>, CellExecutionError> {
        if [
            self.scope_digest,
            self.source_frontier,
            self.source_receipt_digest,
            self.credit_profile_digest,
            self.fit_profile_digest,
            self.feature_schema,
            self.base_artifact,
        ]
        .contains(&[0; 32])
            || !(1..=256).contains(&self.samples.len())
            || !(1..=256).contains(&self.retention_probes.len())
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let width = self.samples[0].features_q24.len();
        if !(1..=64).contains(&width) {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut ids = BTreeSet::new();
        for (id, values) in self
            .samples
            .iter()
            .map(|s| (&s.sample_id, &s.features_q24))
            .chain(
                self.retention_probes
                    .iter()
                    .map(|s| (&s.sample_id, &s.features_q24)),
            )
        {
            if StableId::with_profile(id, IdProfileV1::Stable).is_err() || !ids.insert(id) {
                return Err(CellExecutionError::InvalidInput);
            }
            validate_vector(values, width)?;
        }
        for sample in &self.samples {
            validate_vector(&sample.targets_q24, width)?;
        }
        encode(&(DATA_SCHEMA, self))
    }

    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        Ok(Digest32::of_bytes(&self.to_bytes()?))
    }
}

pub(crate) fn validate_vector(values: &[i64], width: usize) -> Result<(), CellExecutionError> {
    if values.len() != width || values.iter().any(|v| !(-8 * Q..=8 * Q).contains(v)) {
        return Err(CellExecutionError::InvalidInput);
    }
    Ok(())
}

pub(crate) fn encode(value: &impl Serialize) -> Result<Vec<u8>, CellExecutionError> {
    let bytes = serde_json::to_vec(value).map_err(|_| CellExecutionError::InvalidInput)?;
    if bytes.len() > MAX_BYTES {
        return Err(CellExecutionError::CapacityExceeded);
    }
    Ok(bytes)
}

/// Nearest integer, with exact half ties away from zero. All model operations
/// bound inputs before multiplication; checked arithmetic also guards this edge.
pub(crate) fn rounded(numerator: i128, denominator: i128) -> Result<i64, CellExecutionError> {
    if denominator <= 0 {
        return Err(CellExecutionError::InvalidInput);
    }
    let magnitude = numerator
        .checked_abs()
        .and_then(|v| v.checked_add(denominator / 2))
        .ok_or(CellExecutionError::InvalidInput)?
        / denominator;
    i64::try_from(if numerator < 0 { -magnitude } else { magnitude })
        .map_err(|_| CellExecutionError::InvalidInput)
}

#[cfg(test)]
#[path = "cell_readout_contract_tests.rs"]
mod tests;
