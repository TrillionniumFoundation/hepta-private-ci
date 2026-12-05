//! Descriptive scalar commitments only, never trusted Statistics/Encoder objects.

use codex_hepta_types::Digest32;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use crate::CellActionHeadTrainingSpecV1;
use crate::CellExecutionError;
use crate::CellScopeV1;

pub(crate) type Hash = [u8; 32];
pub(crate) type RowCommitment = (Hash, Hash, Hash);
pub(crate) type SourceSpec = ([String; 3], Hash, Hash, Hash, Hash);
pub(crate) type CanonicalGroup = (Hash, Hash, Vec<(Hash, Hash)>);
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct StrictMaterial<S> {
    pub profile: String,
    pub dataset: S,
    pub sources: SourceSetObservation,
    pub groups: Vec<CanonicalGroup>,
}

pub(crate) type FeatureObservation<'a> = (Hash, u64, Hash, Hash, &'a [i64]);

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SourceObservation {
    pub context: Hash,
    pub digest: Hash,
    pub supervision: SourceSpec,
    pub rows: Vec<RowCommitment>,
    pub gram_q48: Vec<i128>,
    pub rhs_q48: Vec<i128>,
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(crate) struct SourceSetObservation {
    pub profile: String,
    pub context: Hash,
    pub digest: Hash,
    pub sources: Vec<SourceObservation>,
    pub rows: Vec<RowCommitment>,
    pub gram_q48: Vec<i128>,
    pub rhs_q48: Vec<i128>,
}

pub(crate) fn source_spec(spec: &CellActionHeadTrainingSpecV1) -> SourceSpec {
    (
        [
            spec.source_scope.agent_id.as_str().to_owned(),
            spec.source_scope.cell_id.as_str().to_owned(),
            spec.source_scope.run_id.as_str().to_owned(),
        ],
        spec.source_scope.principal_digest.into_array(),
        spec.route_policy_digest.into_array(),
        spec.action_semantics_digest.into_array(),
        spec.target_recipe_digest.into_array(),
    )
}

pub(crate) fn decode_source_spec(
    spec: &SourceSpec,
) -> Result<CellActionHeadTrainingSpecV1, CellExecutionError> {
    let [agent, cell, run] = &spec.0;
    let id =
        |value: &String| StableId::new(value.clone()).map_err(|_| CellExecutionError::InvalidInput);
    Ok(CellActionHeadTrainingSpecV1 {
        source_scope: CellScopeV1 {
            agent_id: id(agent)?,
            cell_id: id(cell)?,
            run_id: id(run)?,
            principal_digest: Digest32::from_array(spec.1),
        },
        route_policy_digest: Digest32::from_array(spec.2),
        action_semantics_digest: Digest32::from_array(spec.3),
        target_recipe_digest: Digest32::from_array(spec.4),
    })
}

/// Shared canonical serializer for the constructor, actual exporter and cold
/// consistency validator. Cold descriptions confer no construction capability.
pub(crate) fn strict_context(
    context: Hash,
    digest: Hash,
    groups: &[CanonicalGroup],
) -> Result<Digest32, CellExecutionError> {
    let bytes = serde_json::to_vec(&(
        crate::CELL_HEAD_ACTION_ONLY_SOURCE_RETENTION_UPDATE_PROFILE_V1,
        context,
        digest,
        groups,
    ))
    .map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(Digest32::of_bytes(&bytes))
}

pub(crate) fn paired_row_digest(
    row: Hash,
    source: Hash,
    features: [FeatureObservation<'_>; 2],
    targets: &[i64],
) -> Result<Digest32, CellExecutionError> {
    let bytes = serde_json::to_vec(&(
        "hepta.cell.source-retention.paired-row.v1",
        row,
        source,
        features,
        targets,
    ))
    .map_err(|_| CellExecutionError::InvalidInput)?;
    Ok(Digest32::of_bytes(&bytes))
}

/// Recompute a descriptive commitment; this does not construct trusted moments.
pub(crate) fn moments_digest(
    profile: &str,
    context: Hash,
    parent: Digest32,
    rows: &[RowCommitment],
    gram: &[i128],
    rhs: &[i128],
) -> Digest32 {
    let mut bytes = Vec::with_capacity(40 + rows.len() * 96 + 16 * (gram.len() + rhs.len()));
    bytes.extend_from_slice(parent.as_array());
    bytes.extend_from_slice(&(rows.len() as u64).to_be_bytes());
    for (row, input, content) in rows {
        bytes.extend_from_slice(row);
        bytes.extend_from_slice(input);
        bytes.extend_from_slice(content);
    }
    for value in gram.iter().chain(rhs) {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Digest32::of_parts(&[profile.as_bytes(), &context, &bytes])
}
