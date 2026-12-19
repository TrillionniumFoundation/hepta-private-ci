//! Revalidate cache scope and content immediately before the existing V3 Reader.
//! The caller still supplies owner-admitted identity, source and FinalUse.
//! This numeric path never creates authorization or production completion.
use super::SequenceBatchObservationV3;
use super::SequenceCellHeadV3;
use super::SequenceReadErrorV3;
use super::SequenceReadFenceV3;
use super::evaluate_sequence_heads_v3;
use codex_hepta_infer_core::sequence_feature_v3::SequenceCacheErrorV4;
use codex_hepta_infer_core::sequence_feature_v3::SequenceFeatureCacheV4;
use codex_hepta_infer_core::sequence_feature_v3::SequenceFeatureErrorV3;
use std::sync::Arc;

pub fn evaluate_cached_sequence_heads_v4(
    cache: &SequenceFeatureCacheV4,
    fence: &SequenceReadFenceV3,
    heads: &[Arc<SequenceCellHeadV3>],
) -> Result<SequenceBatchObservationV3, SequenceReadErrorV3> {
    let snapshot = cache
        .get(
            fence.now_ms,
            &fence.expected_identity,
            fence.expected_content_digest,
        )
        .map_err(|error| match error {
            SequenceCacheErrorV4::Fenced => SequenceReadErrorV3::StaleFeature,
            SequenceCacheErrorV4::FenceCapacityExceeded => SequenceReadErrorV3::BudgetExceeded,
            SequenceCacheErrorV4::Feature(SequenceFeatureErrorV3::ContentMismatch) => {
                SequenceReadErrorV3::ContentMismatch
            }
            SequenceCacheErrorV4::Feature(_) => SequenceReadErrorV3::InvalidFeatureIdentity,
        })?
        .ok_or(SequenceReadErrorV3::StaleFeature)?;
    evaluate_sequence_heads_v3(fence, &snapshot, heads)
}
