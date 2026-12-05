//! Cold scalar/moment validation; never reconstruct a trusted learner or batch.

use super::*;
use crate::CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1;
use crate::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1;
use crate::cell_head_ridge::TargetChannels;
use crate::cell_head_source_set_observations::*;
use codex_hepta_types::Digest32;
use std::collections::BTreeMap;
use std::collections::BTreeSet;

#[path = "cell_head_source_set_training_rows.rs"]
mod rows;
pub(super) type RowKey = (CellHeadSourceGrantRowKindV1, Hash);
pub(super) struct Facts {
    pub retention_rows: usize,
    pub coverage: BTreeMap<RowKey, Hash>,
}

pub(super) fn validate(i: &CellHeadSourceSetTrainingInputsV1) -> Result<Facts, E> {
    Ok(validate_parts(i)?.0)
}

fn validate_parts(
    i: &CellHeadSourceSetTrainingInputsV1,
) -> Result<(Facts, rows::Dataset, StrictMaterial<String>), E> {
    i.owner_budget.validate()?;
    let bytes = &i.material_observations;
    if bytes.is_empty()
        || bytes.len() as u64 > i.owner_budget.maximum_material_bytes
        || bytes.capacity() as u64 > i.owner_budget.maximum_material_bytes
    {
        return Err(E::CapacityExceeded);
    }
    let material: StrictMaterial<String> =
        serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if material.profile != CELL_HEAD_STRICT_SOURCE_SET_TRAINING_PROFILE_V1
        || super::encode(&material, i.owner_budget.maximum_material_bytes)? != *bytes
    {
        return Err(E::ContextMismatch);
    }
    let data = rows::validate(i, material.dataset.as_bytes())?;
    let sources = &material.sources;
    let count = sources.sources.len();
    let head = i.parent.head();
    let p = head.input_width() + 1;
    let a = head.action_width();
    if sources.profile != CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1
        || !(1..=16).contains(&count)
        || sources.gram_q48.len() != p * p
        || sources.rhs_q48.len() != a * p
        || sources.rows.len() != data.8.len()
        || material.groups.len() != count
        || sources
            .sources
            .windows(2)
            .any(|pair| pair[0].context >= pair[1].context)
    {
        return Err(E::ContextMismatch);
    }
    let training: BTreeMap<_, _> = data.8.iter().map(|row| (row.0, row)).collect();
    let retention: BTreeMap<_, _> = data.9.iter().map(|row| (row.0, row)).collect();
    let mut remaining: BTreeSet<_> = training.keys().copied().collect();
    let mut coverage = BTreeMap::new();
    let mut all_rows = Vec::new();
    let mut union_gram = vec![0_i128; p * p];
    let mut union_rhs = vec![0_i128; a * p];
    let mut context_bytes = (count as u64).to_be_bytes().to_vec();
    let mut common_interpretation = None;
    for source in &sources.sources {
        if source.rows.is_empty()
            || source.rows.len() > remaining.len()
            || source.gram_q48.len() != p * p
            || source.rhs_q48.len() != a * p
            || source.rows.windows(2).any(|pair| pair[0].0 >= pair[1].0)
        {
            return Err(E::ContextMismatch);
        }
        let spec = decode_source_spec(&source.supervision)?;
        let interpretation = (
            spec.route_policy_digest,
            spec.action_semantics_digest,
            spec.target_recipe_digest,
        );
        if common_interpretation.is_some_and(|old| old != interpretation) {
            return Err(E::ContextMismatch);
        }
        common_interpretation = Some(interpretation);
        if spec
            .context_digest(
                &i.binding,
                &i.request.scope,
                &i.parent,
                TargetChannels::ActionOnlyOneHot,
            )?
            .into_array()
            != source.context
        {
            return Err(E::ContextMismatch);
        }
        let mut gram = vec![0_i128; p * p];
        let mut rhs = vec![0_i128; a * p];
        for &(id, input, content) in &source.rows {
            if !remaining.remove(&id) {
                return Err(E::ContextMismatch);
            }
            let row = training.get(&id).ok_or(E::ContextMismatch)?;
            if row.4 != input || rows::commitment(row) != content {
                return Err(E::ContextMismatch);
            }
            let features: Vec<_> = row
                .6
                .iter()
                .copied()
                .map(i128::from)
                .chain(std::iter::once(1_i128 << 24))
                .collect();
            // All scalar bounds were validated first: <=256 terms of <=2^54.
            for x in 0..p {
                for y in 0..p {
                    gram[x * p + y] += features[x] * features[y];
                }
            }
            for action in 0..a {
                for x in 0..p {
                    rhs[action * p + x] += i128::from(row.7[action]) * features[x];
                }
            }
            coverage.insert((CellHeadSourceGrantRowKindV1::Training, id), source.context);
        }
        if gram != source.gram_q48
            || rhs != source.rhs_q48
            || moments_digest(
                CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1,
                source.context,
                head.head_digest(),
                &source.rows,
                &gram,
                &rhs,
            )
            .into_array()
                != source.digest
        {
            return Err(E::ContextMismatch);
        }
        for (total, value) in union_gram.iter_mut().zip(&gram) {
            *total += value;
        }
        for (total, value) in union_rhs.iter_mut().zip(&rhs) {
            *total += value;
        }
        all_rows.extend_from_slice(&source.rows);
        context_bytes.extend_from_slice(&source.context);
        context_bytes.extend_from_slice(&source.digest);
    }
    all_rows.sort_by_key(|row| row.0);
    if !remaining.is_empty()
        || all_rows != sources.rows
        || union_gram != sources.gram_q48
        || union_rhs != sources.rhs_q48
        || Digest32::of_parts(&[
            CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1.as_bytes(),
            &context_bytes,
        ])
        .into_array()
            != sources.context
        || moments_digest(
            CELL_HEAD_ACTION_ONLY_SOURCE_SET_PROFILE_V1,
            sources.context,
            head.head_digest(),
            &all_rows,
            &union_gram,
            &union_rhs,
        )
        .into_array()
            != sources.digest
    {
        return Err(E::ContextMismatch);
    }
    let mut remaining: BTreeSet<_> = retention.keys().copied().collect();
    for ((context, statistics, group), source) in material.groups.iter().zip(&sources.sources) {
        if *context != source.context
            || *statistics != source.digest
            || group.is_empty()
            || group.len() > remaining.len()
            || group.windows(2).any(|pair| pair[0].0 >= pair[1].0)
        {
            return Err(E::ContextMismatch);
        }
        for &(id, digest) in group {
            if !remaining.remove(&id) {
                return Err(E::ContextMismatch);
            }
            let row = retention.get(&id).ok_or(E::ContextMismatch)?;
            let features = row
                .3
                .map(|generation| (row.2, generation, row.4, row.5, row.6.as_slice()));
            if paired_row_digest(id, row.1, features, &row.7)?.into_array() != digest {
                return Err(E::ContextMismatch);
            }
            coverage.insert(
                (CellHeadSourceGrantRowKindV1::Retention, id),
                source.context,
            );
        }
    }
    if !remaining.is_empty()
        || strict_context(sources.context, sources.digest, &material.groups)?
            != i.request.base_bundle_digest
    {
        return Err(E::ContextMismatch);
    }
    // This is the actual moments-backed strict solver bound. Accumulation,
    // canonicalization and cold validation remain separate bounded host work.
    let (p, a, r) = (p as u64, a as u64, data.9.len() as u64);
    let payload = 8 * (2 * p * p + 2 * a * p + 4 * p);
    let solver = a * p + (p * p * p - p) / 6 + (p + a) * p * (2 * p - 1);
    let steps = solver + 2 * r * (a + 2) * (p - 1) + 2 * r + count as u64;
    if payload > data.7.2
        || solver > data.7.3
        || steps > i.request.budget.maximum_steps
        || 524_288 + payload + 768 > i.request.budget.maximum_working_bytes
    {
        return Err(E::CapacityExceeded);
    }
    Ok((
        Facts {
            retention_rows: data.9.len(),
            coverage,
        },
        data,
        material,
    ))
}

fn source_rows_view(
    i: &CellHeadSourceSetTrainingInputsV1,
) -> Result<crate::CellHeadSourceRowsViewV1, E> {
    use crate::CellHeadSourceRowObservationV1;
    use crate::cell_head_update::source_rows::SourceRowsParts;
    let (facts, data, material) = validate_parts(i)?;
    let mut observed = Vec::with_capacity(data.8.len() + data.9.len());
    for row in data.8 {
        let context = *facts
            .coverage
            .get(&(CellHeadSourceGrantRowKindV1::Training, row.0))
            .ok_or(E::ContextMismatch)?;
        observed.push(CellHeadSourceRowObservationV1 {
            kind: 0,
            context,
            row: row.0,
            source: row.1,
            encoder: row.2,
            generations: vec![row.3],
            input: row.4,
            features: row.5,
            values_q24: row.6,
            targets_q24: row.7,
        });
    }
    for row in data.9 {
        let context = *facts
            .coverage
            .get(&(CellHeadSourceGrantRowKindV1::Retention, row.0))
            .ok_or(E::ContextMismatch)?;
        observed.push(CellHeadSourceRowObservationV1 {
            kind: 1,
            context,
            row: row.0,
            source: row.1,
            encoder: row.2,
            generations: row.3.to_vec(),
            input: row.4,
            features: row.5,
            values_q24: row.6,
            targets_q24: row.7,
        });
    }
    crate::CellHeadSourceRowsViewV1::from_validated_parts(SourceRowsParts {
        target: [
            i.binding.spec.artifact_digest.into_array(),
            i.binding.binding_digest.into_array(),
            i.request.scope.digest().into_array(),
            i.parent.head().encoder_digest().into_array(),
        ],
        generations: [
            i.request.from_generation.get(),
            i.request.candidate_generation.get(),
        ],
        contexts: material
            .sources
            .sources
            .into_iter()
            .map(|source| (source.context, source.supervision))
            .collect(),
        rows: observed,
    })
}

impl CellHeadSourceSetTrainingUseV1<'_> {
    /// Full original strict cold checks precede this read-only observation.
    /// The result does not create an Encoder batch or revive a consumed attempt.
    pub fn source_rows_view(&self) -> Result<crate::CellHeadSourceRowsViewV1, E> {
        source_rows_view(self.inputs())
    }
}

impl CellHeadSourceSetTrainingPreviewV1 {
    /// Exact row facts without embedding this preview's outer grants/use digest.
    pub fn source_rows_view(&self) -> Result<crate::CellHeadSourceRowsViewV1, E> {
        source_rows_view(self.inputs())
    }
}
