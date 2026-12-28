//! Validate the original ordered dataset scalar encoding under the strict domain.

use super::super::*;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_feature_digest_v1;
use crate::cell_head_source_set_observations::Hash;
use codex_hepta_types::Digest32;
use std::collections::BTreeSet;

type TrainingRow = (Hash, Hash, Hash, u64, Hash, Hash, Vec<i64>, Vec<i64>);
type RetentionRow = (Hash, Hash, Hash, [u64; 2], Hash, Hash, Vec<i64>, Vec<i64>);
pub(super) type Dataset = (
    String,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    (u64, i64, u64, u64, u128, u64),
    Vec<TrainingRow>,
    Vec<RetentionRow>,
);

pub(super) fn commitment(row: &TrainingRow) -> Hash {
    let targets: Vec<_> = row.7.iter().flat_map(|value| value.to_be_bytes()).collect();
    Digest32::of_parts(&[
        crate::CELL_HEAD_ACTION_ONLY_STATISTICS_PROFILE_V1.as_bytes(),
        &row.0,
        &row.1,
        &row.4,
        &row.5,
        &(row.7.len() as u64).to_be_bytes(),
        &targets,
    ])
    .into_array()
}

pub(super) fn validate(i: &CellHeadSourceSetTrainingInputsV1, bytes: &[u8]) -> Result<Dataset, E> {
    let r = &i.request;
    let head = i.parent.head();
    if bytes.is_empty()
        || bytes.len() > 1_048_576
        || bytes.len() as u64 != r.dataset_bytes
        || Digest32::of_bytes(bytes) != r.dataset_digest
        || r.dataset_bytes > r.budget.maximum_dataset_bytes
    {
        return Err(E::ContextMismatch);
    }
    let data: Dataset = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if super::super::encode(&data, /*maximum*/ 1_048_576)? != bytes {
        return Err(E::JournalCorrupt);
    }
    if data.0 != "hepta.cell.action-only-onehot.source-retention-dataset.v1"
        || data.1 != r.base_bundle_digest.into_array()
        || data.2 != i.binding.spec.artifact_digest.into_array()
        || data.3 != r.scope.digest().into_array()
        || data.4 != r.source_frontier.into_array()
        || data.5 == [0; 32]
        || data.6 != r.credit_profile_digest.into_array()
        || !(1..=256).contains(&data.8.len())
        || !(1..=256).contains(&data.9.len())
        || head.input_width() > 64
        || !(1..=16).contains(&head.action_width())
        || (head.input_width() + 1) * head.action_width() > 1024
    {
        return Err(E::ContextMismatch);
    }
    let ridge = f64::from_bits(data.7.0);
    if !ridge.is_finite()
        || ridge <= 0.0
        || ridge > 1e6
        || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&data.7.1)
        || data.7.5 > 2 * MAX_CELL_HEAD_Q24_V1 as u64
    {
        return Err(E::ContextMismatch);
    }
    let mut ids = BTreeSet::new();
    let mut inputs = BTreeSet::new();
    let mut row = |id: Hash,
                   source: Hash,
                   encoder: Hash,
                   input: Hash,
                   feature: Hash,
                   values: &[i64],
                   targets: &[i64],
                   kind: CellHeadSourceGrantRowKindV1|
     -> Result<(), E> {
        let fresh = inputs.insert(input);
        if id == [0; 32]
            || source == [0; 32]
            || input == [0; 32]
            || !ids.insert(id)
            || (kind == CellHeadSourceGrantRowKindV1::Retention && !fresh)
            || encoder != head.encoder_digest().into_array()
            || values.len() != head.input_width()
            || values
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || canonical_shared_encoder_feature_digest_v1(values).into_array() != feature
            || targets.len() != head.action_width()
            || targets.iter().filter(|v| **v == 1 << 24).count() != 1
            || targets.iter().any(|v| *v != 0 && *v != 1 << 24)
        {
            return Err(E::ContextMismatch);
        }
        Ok(())
    };
    for (id, source, encoder, generation, input, feature, values, targets) in &data.8 {
        if *generation != r.from_generation.get() {
            return Err(E::ContextMismatch);
        }
        row(
            *id,
            *source,
            *encoder,
            *input,
            *feature,
            values,
            targets,
            CellHeadSourceGrantRowKindV1::Training,
        )?;
    }
    for (id, source, encoder, generations, input, feature, values, targets) in &data.9 {
        if *generations != [r.from_generation.get(), r.candidate_generation.get()] {
            return Err(E::ContextMismatch);
        }
        row(
            *id,
            *source,
            *encoder,
            *input,
            *feature,
            values,
            targets,
            CellHeadSourceGrantRowKindV1::Retention,
        )?;
    }
    Ok(data)
}
