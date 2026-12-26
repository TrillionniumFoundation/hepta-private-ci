//! Complete signed feature descriptions under a distinct Replay transport.
//! Only a live original Memory owner can authorize these descriptive bytes.
use crate::CellHeadDualTrainingPreviewV1;
use crate::CellHeadDualTrainingUseV1;
use crate::CellHeadDualUpdateLearnerV1;
use crate::CellHeadSourceGrantRowKindV1;
use crate::CellHeadSourceGrantRowV1;
use crate::CellHeadTrainingErrorV1 as E;
use crate::cell_head_dual_update::material;
use crate::cell_head_source_set_observations::Hash;
use crate::cell_head_source_set_observations::SourceSpec;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

const PROFILE: &str = "hepta.cell.dual-action-only.source-rows.v1";
const MAX_PAYLOAD: usize = 1_048_576;
#[path = "cell_head_dual_source_rows_shards.rs"]
mod shards;
pub use shards::DecodedCellHeadDualSourceRowsV1;

/// Descriptive complete values. Deserialize never constructs a feature batch.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(transparent)]
pub struct CellHeadDualSourceRowObservationV1 {
    row: material::Row,
}
impl CellHeadDualSourceRowObservationV1 {
    pub fn kind(&self) -> Option<CellHeadSourceGrantRowKindV1> {
        match self.row.kind {
            0 => Some(CellHeadSourceGrantRowKindV1::Training),
            1 => Some(CellHeadSourceGrantRowKindV1::Retention),
            _ => None,
        }
    }
    pub fn row_id(&self) -> Digest32 {
        Digest32::from_array(self.row.row)
    }
    pub fn source_digest(&self) -> Digest32 {
        Digest32::from_array(self.row.source)
    }
    pub fn context_digest(&self) -> Digest32 {
        Digest32::from_array(self.row.context)
    }
    pub fn encoder_digest(&self) -> Digest32 {
        Digest32::from_array(self.row.encoder)
    }
    pub fn generations(&self) -> &[u64] {
        &self.row.generations
    }
    pub fn input_digest(&self) -> Digest32 {
        Digest32::from_array(self.row.input)
    }
    pub fn feature_digest(&self) -> Digest32 {
        Digest32::from_array(self.row.features)
    }
    pub fn features_q24(&self) -> &[i64] {
        &self.row.values_q24
    }
    pub fn targets_q24(&self) -> &[i64] {
        &self.row.targets_q24
    }
}
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Payload {
    profile: String,
    target: [Hash; 4],
    generations: [u64; 2],
    contexts: Vec<(Hash, SourceSpec)>,
    rows: Vec<CellHeadDualSourceRowObservationV1>,
}
/// Derived only from actual learner inputs or the complete cold-checked strict
/// dual use. Its contents do not depend on subsequently chosen Memory policies.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadDualSourceRowsViewV1 {
    payload: Payload,
}
impl CellHeadDualSourceRowsViewV1 {
    pub(crate) fn from_material(m: &material::Material, scope: Digest32) -> Result<Self, E> {
        let view = Self {
            payload: Payload {
                profile: PROFILE.into(),
                target: [m.target[0], m.target[2], scope.into_array(), m.target[3]],
                generations: m.generations,
                contexts: m
                    .groups
                    .iter()
                    .map(|g| (g.context, g.supervision.clone()))
                    .collect(),
                rows: m
                    .rows
                    .iter()
                    .map(|row| CellHeadDualSourceRowObservationV1 { row: row.clone() })
                    .collect(),
            },
        };
        view.payload.shape()?;
        Ok(view)
    }
    pub fn rows(&self) -> &[CellHeadDualSourceRowObservationV1] {
        &self.payload.rows
    }
    pub fn row_bindings(&self) -> Vec<CellHeadSourceGrantRowV1> {
        self.payload
            .rows
            .iter()
            .map(|r| CellHeadSourceGrantRowV1 {
                kind: if r.row.kind == 0 {
                    CellHeadSourceGrantRowKindV1::Training
                } else {
                    CellHeadSourceGrantRowKindV1::Retention
                },
                row_id: r.row_id(),
                context_digest: r.context_digest(),
            })
            .collect()
    }
    /// A subset of actual rows, not a new source owner or grant.
    pub fn select(&self, rows: &[CellHeadSourceGrantRowV1]) -> Result<Self, E> {
        if !(1..=512).contains(&rows.len()) {
            return Err(E::CapacityExceeded);
        }
        let mut selected = BTreeMap::new();
        for row in rows {
            let kind = match row.kind {
                CellHeadSourceGrantRowKindV1::Training => 0,
                CellHeadSourceGrantRowKindV1::Retention => 1,
            };
            if selected
                .insert(
                    (kind, row.row_id.into_array()),
                    row.context_digest.into_array(),
                )
                .is_some()
            {
                return Err(E::ContextMismatch);
            }
        }
        let mut rows = Vec::new();
        let mut contexts = BTreeSet::new();
        for row in &self.payload.rows {
            if let Some(context) = selected.remove(&(row.row.kind, row.row.row)) {
                if context != row.row.context {
                    return Err(E::ContextMismatch);
                }
                rows.push(row.clone());
                contexts.insert(context);
            }
        }
        if !selected.is_empty() {
            return Err(E::ContextMismatch);
        }
        let result = Self {
            payload: Payload {
                profile: self.payload.profile.clone(),
                target: self.payload.target,
                generations: self.payload.generations,
                contexts: self
                    .payload
                    .contexts
                    .iter()
                    .filter(|c| contexts.contains(&c.0))
                    .cloned()
                    .collect(),
                rows,
            },
        };
        result.payload.shape()?;
        Ok(result)
    }
    pub fn to_payload_bytes(&self, maximum_bytes: usize) -> Result<Vec<u8>, E> {
        if !(1..=MAX_PAYLOAD).contains(&maximum_bytes) {
            return Err(E::CapacityExceeded);
        }
        encode(&self.payload, maximum_bytes)
    }
}
impl Payload {
    fn shape(&self) -> Result<(), E> {
        if self.profile != PROFILE
            || self.target.contains(&[0; 32])
            || !(1..=16).contains(&self.contexts.len())
            || !(1..=512).contains(&self.rows.len())
            || self.generations[0].checked_add(1) != Some(self.generations[1])
            || self.contexts.windows(2).any(|p| p[0].0 >= p[1].0)
            || self
                .rows
                .windows(2)
                .any(|p| (p[0].row.kind, p[0].row.row) >= (p[1].row.kind, p[1].row.row))
        {
            return Err(E::ContextMismatch);
        }
        let contexts: BTreeSet<_> = self.contexts.iter().map(|c| c.0).collect();
        if contexts.contains(&[0; 32])
            || contexts != self.rows.iter().map(|r| r.row.context).collect()
            || self.rows.iter().filter(|r| r.row.kind == 0).count() > 256
            || self.rows.iter().filter(|r| r.row.kind == 1).count() > 256
        {
            return Err(E::ContextMismatch);
        }
        for (_, spec) in &self.contexts {
            crate::cell_head_source_set_observations::decode_source_spec(spec)?;
        }
        let first = &self.rows[0].row;
        let d = first.values_q24.len();
        let k = first.targets_q24.len();
        if !(1..=4096).contains(&d) || !(1..=16).contains(&k) {
            return Err(E::ContextMismatch);
        }
        let mut ids = BTreeSet::new();
        let mut inputs = BTreeSet::new();
        for value in &self.rows {
            let r = &value.row;
            if r.kind > 1
                || [r.row, r.source, r.input, r.features].contains(&[0; 32])
                || r.encoder != self.target[3]
                || !ids.insert(r.row)
                || !inputs.insert(r.input)
                || r.values_q24.len() != d
                || r.targets_q24.len() != k
                || r.values_q24.iter().any(|v| {
                    !(-crate::MAX_CELL_HEAD_Q24_V1..=crate::MAX_CELL_HEAD_Q24_V1).contains(v)
                })
                || crate::canonical_shared_encoder_feature_digest_v1(&r.values_q24).into_array()
                    != r.features
                || crate::canonical_shared_encoder_input_digest_v1(&r.values_q24).into_array()
                    != r.input
                || !crate::cell_head_ridge::TargetChannels::ActionOnlyOneHot
                    .accepts(k, &r.targets_q24)
                || r.generations.as_slice()
                    != if r.kind == 0 {
                        &self.generations[..1]
                    } else {
                        &self.generations[..]
                    }
            {
                return Err(E::ContextMismatch);
            }
        }
        Ok(())
    }
}
fn encode<T: Serialize>(value: &T, maximum: usize) -> Result<Vec<u8>, E> {
    material::encode(value, maximum).map_err(|e| match e {
        crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
        other => E::Learner(other),
    })
}
impl CellHeadDualUpdateLearnerV1<'_> {
    pub fn source_rows_view(&self) -> Result<CellHeadDualSourceRowsViewV1, E> {
        let (parent, binding, bytes) = self.admission_parts();
        let m: material::Material = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
        let facts = material::validate(&m, parent, binding)?;
        CellHeadDualSourceRowsViewV1::from_material(&m, facts.scope.digest())
    }
}
impl CellHeadDualTrainingUseV1<'_> {
    pub fn source_rows_view(&self) -> Result<CellHeadDualSourceRowsViewV1, E> {
        self.validated_source_rows()
    }
}
impl CellHeadDualTrainingPreviewV1 {
    pub fn source_rows_view(&self) -> Result<CellHeadDualSourceRowsViewV1, E> {
        self.validated_source_rows()
    }
}

#[cfg(test)]
#[path = "cell_head_dual_source_rows_tests.rs"]
mod tests;
