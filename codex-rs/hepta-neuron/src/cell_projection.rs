//! Explicit lossy projections of both Cell channels into a bounded coordinate
//! space. Basis digests bind declarations; they do not prove semantic alignment.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;
use codex_hepta_types::IdProfileV1;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellExecutionError;
use crate::CellRepresentationV1;
use crate::cell_readout::Q;
use crate::cell_readout::rounded;

const SCHEMA: &str = "hepta.cell.representation-projection.q24.row-sum.ties-away.v1";
const MAX_BYTES: usize = 131_072;

/// Ordered coordinates under an explicitly named basis. Matching dimensions
/// or labels alone is insufficient: the basis participates in the schema hash.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellProjectionCoordinatesV1 {
    pub basis_digest: [u8; 32],
    pub coordinate_ids: Vec<String>,
}

impl CellProjectionCoordinatesV1 {
    fn validate(&self) -> Result<(), CellExecutionError> {
        if self.basis_digest == [0; 32]
            || !(1..=256).contains(&self.coordinate_ids.len())
            || self.coordinate_ids.iter().collect::<BTreeSet<_>>().len()
                != self.coordinate_ids.len()
            || self.coordinate_ids.iter().any(|id| {
                StableId::with_profile(id, IdProfileV1::Stable).is_err()
            })
        {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }

    /// Declares the ordered coordinates of both equal-width Q24 channels. A
    /// producer and consumer must pin this schema through their Cell owners.
    pub fn state_schema_digest(&self) -> Result<Digest32, CellExecutionError> {
        self.validate()?;
        let bytes = serde_json::to_vec(&(
            "hepta.cell.representation-coordinates.drive-prediction.q24.v1",
            self,
        ))
        .map_err(|_| CellExecutionError::InvalidInput)?;
        Ok(Digest32::of_bytes(&bytes))
    }
}

/// Column indices address [all drive coordinates, all prediction coordinates].
/// Rows contain strictly increasing, unique indices; weights are signed Q24.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellProjectionTermV1 {
    pub column: u16,
    pub weight_q24: i64,
}

/// Immutable bytes may be admitted as an encoder artifact. The explicit matrix
/// may lose information even though every source coordinate must participate.
/// This type neither fits the matrix nor approves retention or owner adoption.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellProjectionArtifactV1 {
    pub schema: String,
    pub producer_cell_id: String,
    pub producer_bundle_digest: [u8; 32],
    pub input_coordinates: CellProjectionCoordinatesV1,
    pub consumer_cell_id: String,
    pub output_coordinates: CellProjectionCoordinatesV1,
    pub rows: Vec<Vec<CellProjectionTermV1>>,
}

impl CellProjectionArtifactV1 {
    pub fn new(
        producer_cell_id: String,
        producer_bundle_digest: [u8; 32],
        input_coordinates: CellProjectionCoordinatesV1,
        consumer_cell_id: String,
        output_coordinates: CellProjectionCoordinatesV1,
        rows: Vec<Vec<CellProjectionTermV1>>,
    ) -> Result<Self, CellExecutionError> {
        let artifact = Self {
            schema: SCHEMA.to_owned(),
            producer_cell_id,
            producer_bundle_digest,
            input_coordinates,
            consumer_cell_id,
            output_coordinates,
            rows,
        };
        artifact.validate()?;
        Ok(artifact)
    }

    pub fn validate(&self) -> Result<(), CellExecutionError> {
        self.input_coordinates.validate()?;
        self.output_coordinates.validate()?;
        if self.schema != SCHEMA
            || self.producer_bundle_digest == [0; 32]
            || StableId::with_profile(&self.producer_cell_id, IdProfileV1::Stable).is_err()
            || StableId::with_profile(&self.consumer_cell_id, IdProfileV1::Stable).is_err()
            || self.output_coordinates.coordinate_ids.len() > 64
            || self.rows.len() != self.output_coordinates.coordinate_ids.len()
        {
            return Err(CellExecutionError::InvalidInput);
        }
        let mut covered = vec![false; 2 * self.input_coordinates.coordinate_ids.len()];
        for row in &self.rows {
            if !(1..=8).contains(&row.len())
                || row.windows(2).any(|pair| pair[0].column >= pair[1].column)
            {
                return Err(CellExecutionError::InvalidInput);
            }
            let mut absolute_sum = 0_u64;
            for term in row {
                let column = usize::from(term.column);
                if column >= covered.len()
                    || term.weight_q24 == 0
                    || term.weight_q24.unsigned_abs() > Q as u64
                {
                    return Err(CellExecutionError::InvalidInput);
                }
                absolute_sum += term.weight_q24.unsigned_abs();
                covered[column] = true;
            }
            // This proves the 8Q output bound for every legal input; no clamp.
            if absolute_sum > Q as u64 {
                return Err(CellExecutionError::InvalidInput);
            }
        }
        if covered.contains(&false) {
            return Err(CellExecutionError::InvalidInput);
        }
        Ok(())
    }

    pub fn to_bytes(&self) -> Result<Vec<u8>, CellExecutionError> {
        self.validate()?;
        let bytes = serde_json::to_vec(self).map_err(|_| CellExecutionError::InvalidInput)?;
        if bytes.len() > MAX_BYTES {
            return Err(CellExecutionError::CapacityExceeded);
        }
        Ok(bytes)
    }

    pub fn digest(&self) -> Result<Digest32, CellExecutionError> {
        Ok(Digest32::of_bytes(&self.to_bytes()?))
    }

    /// Cold construction accepts only exact bounded canonical bytes. Encoders
    /// use this entry instead of retaining caller-owned, over-reserved vectors.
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

    /// At most 64 rows of eight products each. Accumulate each entire row in
    /// i128, then round once to nearest with half ties away from zero. This is
    /// bounded work, not an independently metered host deadline or memory cost.
    pub fn project(
        &self,
        representation: &CellRepresentationV1,
    ) -> Result<Vec<i64>, CellExecutionError> {
        self.validate()?;
        representation.validate()?;
        let width = self.input_coordinates.coordinate_ids.len();
        if representation.drive_q24.len() != width {
            return Err(CellExecutionError::EncodingMismatch);
        }
        self.rows
            .iter()
            .map(|row| {
                let sum = row.iter().try_fold(0_i128, |sum, term| {
                    let column = usize::from(term.column);
                    let value = if column < width {
                        representation.drive_q24[column]
                    } else {
                        representation.prediction_q24[column - width]
                    };
                    sum.checked_add(i128::from(value) * i128::from(term.weight_q24))
                        .ok_or(CellExecutionError::EncodingMismatch)
                })?;
                rounded(sum, i128::from(Q))
            })
            .collect()
    }
}

#[cfg(test)]
#[path = "cell_projection_tests.rs"]
mod tests;
