//! Validate retained scalar observations without minting feature capabilities.

use std::collections::BTreeSet;

use codex_hepta_types::Digest32;

use super::CellHeadTrainingErrorV1 as E;
use super::CellHeadTrainingInputsV1;
use crate::MAX_CELL_HEAD_Q24_V1;
use crate::canonical_shared_encoder_feature_digest_v1;

#[derive(Clone, Copy, Eq, PartialEq)]
enum RowKind {
    Training,
    Retention,
}

type Hash = [u8; 32];
type TrainingRow = (Hash, Hash, Hash, u64, Hash, Hash, Vec<i64>, Vec<i64>);
type RetentionRow = (Hash, Hash, Hash, [u64; 2], Hash, Hash, Vec<i64>, Vec<i64>);
type Plan = (u64, i64, u64, u64, u128, u64);
type Material = (
    String,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    Hash,
    Plan,
    Vec<TrainingRow>,
    Vec<RetentionRow>,
);

pub(super) fn validate(i: &CellHeadTrainingInputsV1) -> Result<usize, E> {
    if super::dual_material::is_dual(i) {
        return Ok(super::dual_material::validate(i)?.retention_rows);
    }
    validate_legacy(i)
}

fn validate_legacy(i: &CellHeadTrainingInputsV1) -> Result<usize, E> {
    let bytes = &i.dataset_observations;
    if bytes.is_empty() || bytes.len() > 1_048_576 {
        return Err(E::CapacityExceeded);
    }
    let material: Material = serde_json::from_slice(bytes).map_err(|_| E::JournalCorrupt)?;
    if serde_json::to_vec(&material).map_err(|_| E::JournalCorrupt)? != *bytes {
        return Err(E::JournalCorrupt);
    }
    let (
        domain,
        context,
        parent,
        scope,
        frontier,
        source_receipt,
        credit,
        plan,
        training,
        retention,
    ) = material;
    let r = &i.request;
    let head = i.parent.head();
    if domain != "hepta.cell.action-only-onehot.update-dataset.v1"
        || context != r.base_bundle_digest.into_array()
        || parent != i.binding.spec.artifact_digest.into_array()
        || scope != r.scope.digest().into_array()
        || frontier != r.source_frontier.into_array()
        || credit != r.credit_profile_digest.into_array()
        || source_receipt == [0; 32]
        || !(1..=256).contains(&training.len())
        || !(1..=256).contains(&retention.len())
        || head.input_width() > 64
    {
        return Err(E::ContextMismatch);
    }
    let (ridge_bits, delta, payload_limit, products_limit, _retention_error, retention_delta) =
        plan;
    let ridge = f64::from_bits(ridge_bits);
    if !ridge.is_finite()
        || ridge <= 0.0
        || ridge > 1e6
        || !(0..=2 * MAX_CELL_HEAD_Q24_V1).contains(&delta)
        || retention_delta > 2 * MAX_CELL_HEAD_Q24_V1 as u64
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
                   kind: RowKind|
     -> Result<(), E> {
        let new_input = inputs.insert(input);
        if id == [0; 32]
            || source == [0; 32]
            || input == [0; 32]
            || !ids.insert(id)
            || (kind == RowKind::Retention && !new_input)
            || encoder != head.encoder_digest().into_array()
            || values.len() != head.input_width()
            || values
                .iter()
                .any(|v| !(-MAX_CELL_HEAD_Q24_V1..=MAX_CELL_HEAD_Q24_V1).contains(v))
            || Digest32::from_array(feature) != canonical_shared_encoder_feature_digest_v1(values)
            || targets.len() != head.action_width()
            || targets.iter().filter(|v| **v == 1 << 24).count() != 1
            || targets.iter().any(|v| *v != 0 && *v != 1 << 24)
        {
            return Err(E::ContextMismatch);
        }
        Ok(())
    };
    for (id, source, encoder, generation, input, feature, values, targets) in &training {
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
            RowKind::Training,
        )?;
    }
    for (id, source, encoder, generations, input, feature, values, targets) in &retention {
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
            RowKind::Retention,
        )?;
    }
    let d = head.input_width() as u64;
    let p = d + 1;
    let k = head.action_width() as u64;
    let payload = 8 * (2 * p * p + 2 * k * p + 4 * p);
    let solver = training.len() as u64 * p * (p + k)
        + k * p
        + (p * p * p - p) / 6
        + (p + k) * p * (2 * p - 1);
    let steps = solver + 2 * retention.len() as u64 * (k + 2) * d;
    if payload > payload_limit
        || solver > products_limit
        || steps > r.budget.maximum_steps
        || 524_288 + payload > r.budget.maximum_working_bytes
    {
        return Err(E::CapacityExceeded);
    }
    Ok(retention.len())
}
