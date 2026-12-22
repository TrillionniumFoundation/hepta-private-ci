//! Independent full-row observations; no Memory grant or private batch decoder.

use super::CellHeadUpdateLearnerV1;
use super::TargetChannels;
use super::UpdateStatistics;
use crate::CellActionHeadBindingV1;
use crate::CellHeadSourceGrantRowKindV1;
use crate::CellHeadSourceGrantRowV1;
use crate::CellHeadTrainingErrorV1 as E;
use crate::cell_head_source_set_observations::Hash;
use crate::cell_head_source_set_observations::SourceSpec;
use crate::cell_head_source_set_observations::source_spec;
use codex_hepta_types::Digest32;
use serde::Deserialize;
use serde::Serialize;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "cell_head_source_rows_shards.rs"]
mod shards;
pub use shards::DecodedCellHeadSourceRowsV1;

const PROFILE: &str = "hepta.cell.action-only.source-rows.v1";
const MAX_PAYLOAD: usize = 1_048_576;

/// Descriptive row values. This type has no encoder, fit or permission ability.
#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CellHeadSourceRowObservationV1 {
    pub(crate) kind: u8,
    pub(crate) context: Hash,
    pub(crate) row: Hash,
    pub(crate) source: Hash,
    pub(crate) encoder: Hash,
    pub(crate) generations: Vec<u64>,
    pub(crate) input: Hash,
    pub(crate) features: Hash,
    pub(crate) values_q24: Vec<i64>,
    pub(crate) targets_q24: Vec<i64>,
}

impl CellHeadSourceRowObservationV1 {
    /// A directly deserialized description can be invalid; no role is invented.
    pub fn kind(&self) -> Option<CellHeadSourceGrantRowKindV1> {
        match self.kind {
            0 => Some(CellHeadSourceGrantRowKindV1::Training),
            1 => Some(CellHeadSourceGrantRowKindV1::Retention),
            _ => None,
        }
    }
    pub fn row_id(&self) -> Digest32 {
        Digest32::from_array(self.row)
    }
    pub fn source_digest(&self) -> Digest32 {
        Digest32::from_array(self.source)
    }
    pub fn context_digest(&self) -> Digest32 {
        Digest32::from_array(self.context)
    }
    pub fn encoder_digest(&self) -> Digest32 {
        Digest32::from_array(self.encoder)
    }
    pub fn generations(&self) -> &[u64] {
        &self.generations
    }
    pub fn input_digest(&self) -> Digest32 {
        Digest32::from_array(self.input)
    }
    pub fn feature_digest(&self) -> Digest32 {
        Digest32::from_array(self.features)
    }
    pub fn features_q24(&self) -> &[i64] {
        &self.values_q24
    }
    pub fn targets_q24(&self) -> &[i64] {
        &self.targets_q24
    }
}

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
struct Payload {
    profile: String,
    // artifact, action binding, head scope, encoder; all known before grants.
    target: [Hash; 4],
    generations: [u64; 2],
    contexts: Vec<(Hash, SourceSpec)>,
    rows: Vec<CellHeadSourceRowObservationV1>,
}

/// A view derived from an actual private learner or a fully checked strict use.
/// It is not Deserialize. Its bytes are independent of outer Memory policy,
/// source permission frontiers, union moments, final dataset and use digests.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct CellHeadSourceRowsViewV1 {
    payload: Payload,
}

pub(crate) struct SourceRowsParts {
    pub target: [Hash; 4],
    pub generations: [u64; 2],
    pub contexts: Vec<(Hash, SourceSpec)>,
    pub rows: Vec<CellHeadSourceRowObservationV1>,
}

impl CellHeadSourceRowsViewV1 {
    pub(crate) fn from_validated_parts(mut parts: SourceRowsParts) -> Result<Self, E> {
        parts.contexts.sort_by_key(|source| source.0);
        parts.rows.sort_by_key(|row| (row.kind, row.row));
        let result = Self {
            payload: Payload {
                profile: PROFILE.into(),
                target: parts.target,
                generations: parts.generations,
                contexts: parts.contexts,
                rows: parts.rows,
            },
        };
        result.payload.shape()?;
        Ok(result)
    }

    pub fn rows(&self) -> &[CellHeadSourceRowObservationV1] {
        &self.payload.rows
    }

    /// Select exact actual rows. This is a content projection, not a grant.
    pub fn select(&self, rows: &[CellHeadSourceGrantRowV1]) -> Result<Self, E> {
        if rows.is_empty() || rows.len() > 512 {
            return Err(E::CapacityExceeded);
        }
        let mut requested = BTreeMap::new();
        for row in rows {
            let kind = match row.kind {
                CellHeadSourceGrantRowKindV1::Training => 0,
                CellHeadSourceGrantRowKindV1::Retention => 1,
            };
            if requested
                .insert(
                    (kind, row.row_id.into_array()),
                    row.context_digest.into_array(),
                )
                .is_some()
            {
                return Err(E::ContextMismatch);
            }
        }
        let mut selected = Vec::with_capacity(requested.len());
        let mut contexts = BTreeSet::new();
        for row in &self.payload.rows {
            if let Some(context) = requested.remove(&(row.kind, row.row)) {
                if context != row.context {
                    return Err(E::ContextMismatch);
                }
                selected.push(row.clone());
                contexts.insert(context);
            }
        }
        if !requested.is_empty() {
            return Err(E::ContextMismatch);
        }
        Ok(Self {
            payload: Payload {
                profile: self.payload.profile.clone(),
                target: self.payload.target,
                generations: self.payload.generations,
                contexts: self
                    .payload
                    .contexts
                    .iter()
                    .filter(|source| contexts.contains(&source.0))
                    .cloned()
                    .collect(),
                rows: selected,
            },
        })
    }

    /// Exact descriptive assignments, preserving training versus retention.
    pub fn row_bindings(&self) -> Vec<CellHeadSourceGrantRowV1> {
        self.payload
            .rows
            .iter()
            .map(|row| CellHeadSourceGrantRowV1 {
                kind: if row.kind == 0 {
                    CellHeadSourceGrantRowKindV1::Training
                } else {
                    CellHeadSourceGrantRowKindV1::Retention
                },
                row_id: Digest32::from_array(row.row),
                context_digest: Digest32::from_array(row.context),
            })
            .collect()
    }

    pub fn to_payload_bytes(&self, maximum_bytes: usize) -> Result<Vec<u8>, E> {
        if maximum_bytes == 0 || maximum_bytes > MAX_PAYLOAD {
            return Err(E::CapacityExceeded);
        }
        encode(&self.payload, maximum_bytes)
    }
}

impl Payload {
    // Bounded transport structure only. The original strict cold validator or
    // actual private learner still supplies numerical/provenance consistency.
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
                .any(|p| (p[0].kind, p[0].row) >= (p[1].kind, p[1].row))
        {
            return Err(E::ContextMismatch);
        }
        let contexts: BTreeSet<_> = self.contexts.iter().map(|source| source.0).collect();
        let used_contexts: BTreeSet<_> = self.rows.iter().map(|row| row.context).collect();
        if contexts != used_contexts
            || self.rows.iter().filter(|row| row.kind == 0).count() > 256
            || self.rows.iter().filter(|row| row.kind == 1).count() > 256
        {
            return Err(E::ContextMismatch);
        }
        for (_, spec) in &self.contexts {
            crate::cell_head_source_set_observations::decode_source_spec(spec)
                .map_err(E::Learner)?;
        }
        for row in &self.rows {
            if row.kind > 1
                || !contexts.contains(&row.context)
                || row.values_q24.is_empty()
                || row.values_q24.len() > 64
                || row.targets_q24.is_empty()
                || row.targets_q24.len() > 16
                || row.generations.as_slice()
                    != if row.kind == 0 {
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
    super::observations::encode_json(value, maximum).map_err(|error| match error {
        crate::CellExecutionError::CapacityExceeded => E::CapacityExceeded,
        other => E::Learner(other),
    })
}

impl CellHeadUpdateLearnerV1<'_> {
    /// Export actual strict rows before choosing any Memory grant or journal.
    /// Existing source/processing authority must already cover this projection.
    /// No raw/statistics-only fallback and no cold SharedFeatureBatch creation.
    pub fn source_rows_view(
        &self,
        binding: &CellActionHeadBindingV1,
    ) -> Result<CellHeadSourceRowsViewV1, E> {
        let Some(UpdateStatistics::SourceSet(sources)) = self.statistics else {
            return Err(E::InvalidInput);
        };
        let Some(partition) = &self.source_retention else {
            return Err(E::InvalidInput);
        };
        if self.target_channels != TargetChannels::ActionOnlyOneHot
            || partition.source_count != sources.contributions().len()
            || partition.row_sources.len() != self.data.retention.len()
        {
            return Err(E::InvalidInput);
        }
        sources
            .validate_update_inputs(binding, &self.data.scope, self.parent, &self.data.training)
            .map_err(|_| E::ContextMismatch)?;
        let row_contexts = sources.row_contexts();
        let mut rows = Vec::with_capacity(self.data.training.len() + self.data.retention.len());
        for row in &self.data.training {
            let feature = &row.features;
            rows.push(CellHeadSourceRowObservationV1 {
                kind: 0,
                context: row_contexts
                    .get(&row.row_id)
                    .ok_or(E::ContextMismatch)?
                    .into_array(),
                row: row.row_id.into_array(),
                source: row.source_digest.into_array(),
                encoder: feature.encoder_digest().into_array(),
                generations: vec![feature.generation().get()],
                input: feature.input_digest().into_array(),
                features: feature.feature_digest().into_array(),
                values_q24: feature.feature_vector_q24().to_vec(),
                targets_q24: row.targets_q24.clone(),
            });
        }
        for (row, &index) in self.data.retention.iter().zip(partition.row_sources.iter()) {
            let source = sources
                .contributions()
                .get(index as usize)
                .ok_or(E::ContextMismatch)?;
            let feature = &row.parent_features;
            rows.push(CellHeadSourceRowObservationV1 {
                kind: 1,
                context: source.context_digest().into_array(),
                row: row.row_id.into_array(),
                source: row.source_digest.into_array(),
                encoder: feature.encoder_digest().into_array(),
                generations: vec![
                    feature.generation().get(),
                    row.candidate_features.generation().get(),
                ],
                input: feature.input_digest().into_array(),
                features: feature.feature_digest().into_array(),
                values_q24: feature.feature_vector_q24().to_vec(),
                targets_q24: row.targets_q24.clone(),
            });
        }
        let head = self.parent.head();
        CellHeadSourceRowsViewV1::from_validated_parts(SourceRowsParts {
            target: [
                binding.spec.artifact_digest.into_array(),
                binding.binding_digest.into_array(),
                self.data.scope.digest().into_array(),
                head.encoder_digest().into_array(),
            ],
            generations: [
                head.generation().get(),
                head.generation().next().map_err(|_| E::InvalidInput)?.get(),
            ],
            contexts: sources
                .contributions()
                .iter()
                .zip(sources.source_contexts())
                .map(|(source, spec)| (source.context_digest().into_array(), source_spec(spec)))
                .collect(),
            rows,
        })
    }
}
