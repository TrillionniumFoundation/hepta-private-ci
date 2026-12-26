use codex_hepta_types::{AuthorityPosture, Digest32, FixedQ32, Generation, StableId};
use std::error::Error;
use std::fmt;
const MAGIC: &[u8; 8] = b"HEPTTB01";
const MAX_BYTES: usize = 64 * 1024 * 1024;
const MAX_CELLS: usize = 262_144;
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TabularOperatorCellV1 {
    pub sensor_id: StableId,
    pub action_id: StableId,
    pub sample_count: u32,
    pub mean_target: FixedQ32,
    pub minimum_target: FixedQ32,
    pub maximum_target: FixedQ32,
    pub evidence_digest: Digest32,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TabularOperatorArtifactV1 {
    pub artifact_id: StableId,
    pub producer_id: StableId,
    pub generation: Generation,
    pub objective_digest: Digest32,
    pub dataset_digest: Digest32,
    pub sensor_core_digest: Digest32,
    pub training_profile_digest: Digest32,
    pub cells: Vec<TabularOperatorCellV1>,
    pub artifact_digest: Digest32,
    pub authority: AuthorityPosture,
}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct TabularOperatorPredictionV1 {
    pub artifact_id: StableId,
    pub sensor_id: StableId,
    pub action_id: StableId,
    pub value: FixedQ32,
    pub cell_evidence_digest: Digest32,
    pub learned: bool,
    pub synthetic: bool,
    pub authority: AuthorityPosture,
}
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum TabularPayloadError {
    Bounds,
    Encoding,
    Binding,
    Grid,
    Authority,
    UnsupportedCell,
    NativeBoundary,
}
impl fmt::Display for TabularPayloadError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{self:?}")
    }
}
impl Error for TabularPayloadError {}
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct LoadedTabularOperatorV1 {
    artifact: TabularOperatorArtifactV1,
}
impl LoadedTabularOperatorV1 {
pub fn predict_original(
        &self,
        sensor: &StableId,
        action: &StableId,
    ) -> Result<TabularOperatorPredictionV1, TabularPayloadError> {
        let index = self
            .artifact
            .cells
            .binary_search_by(|cell| (&cell.sensor_id, &cell.action_id).cmp(&(sensor, action)))
            .map_err(|_| TabularPayloadError::UnsupportedCell)?;
        let cell = &self.artifact.cells[index];
        Ok(TabularOperatorPredictionV1 {
            artifact_id: self.artifact.artifact_id.clone(),
            sensor_id: cell.sensor_id.clone(),
            action_id: cell.action_id.clone(),
            value: cell.mean_target,
            cell_evidence_digest: cell.evidence_digest,
            learned: true,
            synthetic: true,
            authority: AuthorityPosture::DENY_ALL,
        })
    }
}
mod learned {
use super::*;
use std::collections::{BTreeMap, BTreeSet};
const MAX_ACTIONS: usize = 128;
const MAX_SENSORS: usize = 4_096;
const MAX_QUALIFIED_SAMPLES: usize = 1_000_000;
#[derive(Debug)]
enum LearnedOperatorError { Arithmetic }
pub(crate) fn validate_tabular_artifact(
    artifact: &TabularOperatorArtifactV1,
) -> Result<(), crate::TabularPayloadError> {
    use crate::TabularPayloadError;

    if artifact.authority.grants_any() {
        return Err(TabularPayloadError::Authority);
    }
    if [
        artifact.artifact_digest,
        artifact.objective_digest,
        artifact.dataset_digest,
        artifact.sensor_core_digest,
        artifact.training_profile_digest,
    ]
    .into_iter()
    .any(Digest32::is_zero)
    {
        return Err(TabularPayloadError::Binding);
    }
    if artifact.cells.is_empty() || artifact.cells.len() > MAX_CELLS {
        return Err(TabularPayloadError::Bounds);
    }
    if artifact.cells.windows(2).any(|pair| {
        (&pair[0].sensor_id, &pair[0].action_id) >= (&pair[1].sensor_id, &pair[1].action_id)
    }) {
        return Err(TabularPayloadError::Grid);
    }
    let mut sensors = BTreeMap::<&StableId, usize>::new();
    let mut actions = BTreeSet::new();
    let mut evidence = BTreeSet::new();
    let mut samples = 0_u64;
    for cell in &artifact.cells {
        if cell.sample_count == 0
            || cell.evidence_digest.is_zero()
            || !evidence.insert(cell.evidence_digest)
            || cell.minimum_target > cell.mean_target
            || cell.mean_target > cell.maximum_target
        {
            return Err(TabularPayloadError::Grid);
        }
        #[cfg(not(feature = "hia-native"))]
        {
            let count = i128::from(cell.sample_count);
            let minimum = i128::from(cell.minimum_target.raw());
            let maximum = i128::from(cell.maximum_target.raw());
            let attainable_minimum = round_ratio((count - 1) * minimum + maximum, count)
                .map_err(|_| TabularPayloadError::Grid)?;
            let attainable_maximum = round_ratio(minimum + (count - 1) * maximum, count)
                .map_err(|_| TabularPayloadError::Grid)?;
            if !(attainable_minimum..=attainable_maximum)
                .contains(&i128::from(cell.mean_target.raw()))
            {
                return Err(TabularPayloadError::Grid);
            }
        }
        #[cfg(feature = "hia-native")]
        if !cell_bounds_native::feasible(
            cell.sample_count,
            cell.minimum_target,
            cell.maximum_target,
            cell.mean_target,
        )? {
            return Err(TabularPayloadError::Grid);
        }
        *sensors.entry(&cell.sensor_id).or_default() += 1;
        actions.insert(&cell.action_id);
        samples += u64::from(cell.sample_count);
    }
    if sensors.len() > MAX_SENSORS
        || actions.len() > MAX_ACTIONS
        || samples > MAX_QUALIFIED_SAMPLES as u64
        || sensors.values().any(|count| *count != actions.len())
    {
        return Err(TabularPayloadError::Grid);
    }
    Ok(())
}
fn round_ratio(numerator: i128, denominator: i128) -> Result<i128, LearnedOperatorError> {
    if denominator <= 0 {
        return Err(LearnedOperatorError::Arithmetic);
    }
    let quotient = numerator / denominator;
    let remainder = numerator % denominator;
    let twice = remainder
        .checked_abs()
        .and_then(|value| value.checked_mul(2))
        .ok_or(LearnedOperatorError::Arithmetic)?;
    if twice > denominator || (twice == denominator && quotient % 2 != 0) {
        quotient
            .checked_add(numerator.signum())
            .ok_or(LearnedOperatorError::Arithmetic)
    } else {
        Ok(quotient)
    }
}
}
use learned::validate_tabular_artifact;
pub fn encode_tabular_payload_v1(
    artifact: &TabularOperatorArtifactV1,
) -> Result<Vec<u8>, TabularPayloadError> {
    validate_tabular_artifact(artifact)?;
    let size = 8
        + 2
        + artifact.artifact_id.as_str().len()
        + 2
        + artifact.producer_id.as_str().len()
        + 8
        + 5 * 32
        + 4
        + artifact
            .cells
            .iter()
            .map(|cell| {
                2 + cell.sensor_id.as_str().len()
                    + 2
                    + cell.action_id.as_str().len()
                    + 4
                    + 3 * 8
                    + 32
            })
            .sum::<usize>();
    if size > MAX_BYTES {
        return Err(TabularPayloadError::Bounds);
    }
    let mut bytes = Vec::with_capacity(size);
    bytes.extend_from_slice(MAGIC);
    put_id(&mut bytes, &artifact.artifact_id);
    put_id(&mut bytes, &artifact.producer_id);
    bytes.extend_from_slice(&artifact.generation.get().to_be_bytes());
    for digest in [
        artifact.artifact_digest,
        artifact.objective_digest,
        artifact.dataset_digest,
        artifact.sensor_core_digest,
        artifact.training_profile_digest,
    ] {
        bytes.extend_from_slice(digest.as_array());
    }
    bytes.extend_from_slice(&(artifact.cells.len() as u32).to_be_bytes());
    for cell in &artifact.cells {
        put_id(&mut bytes, &cell.sensor_id);
        put_id(&mut bytes, &cell.action_id);
        bytes.extend_from_slice(&cell.sample_count.to_be_bytes());
        for number in [cell.mean_target, cell.minimum_target, cell.maximum_target] {
            bytes.extend_from_slice(&number.raw().to_be_bytes());
        }
        bytes.extend_from_slice(cell.evidence_digest.as_array());
    }
    Ok(bytes)
}
fn put_id(bytes: &mut Vec<u8>, id: &StableId) {
    bytes.extend_from_slice(&(id.as_str().len() as u16).to_be_bytes());
    bytes.extend_from_slice(id.as_str().as_bytes());
}
