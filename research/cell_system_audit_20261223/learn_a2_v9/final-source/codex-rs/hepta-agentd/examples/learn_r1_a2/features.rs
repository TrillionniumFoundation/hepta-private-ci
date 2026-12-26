//! Actual admitted preprocessed window bytes, fixed shared encodings and shape.
use super::contract::Invocation;
use super::contract::ROW_TIME_STEP_MICROS;
use super::contract::ROWS;
use super::contract::SharedProfile;
use super::contract::WIDTH;
use super::contract::Window;
use anyhow::Result;
use codex_hepta_infer_core::sequence_feature_v3::FeatureCoordinatesV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureModalityV3;
use codex_hepta_infer_core::sequence_feature_v3::FeatureSequenceIdentityV3;
use codex_hepta_infer_core::sequence_feature_v3::ImmutableFeatureSequenceV3;
use codex_hepta_infer_core::shared_feature_v2::SharedFeatureIdentityV2;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use std::sync::Arc;

pub fn source_frontier(input: &Invocation, profile: &SharedProfile) -> Result<Digest32> {
    Ok(Digest32::of_parts(&[
        b"hepta.research.har.source-frontier.v1\0",
        input.profile.digest()?.as_array(),
        profile
            .source_archive_sha256
            .parse::<Digest32>()?
            .as_array(),
        input.scope_id.as_bytes(),
        input.run_id.as_bytes(),
    ]))
}
pub fn build(
    input: &Invocation,
    profile: &SharedProfile,
    row: &Window,
    expiry_ms: u64,
) -> Result<Arc<ImmutableFeatureSequenceV3>> {
    row.validate()?;
    let [
        encoder,
        tokenizer,
        normalizer,
        quantization,
        preprocessing,
        adapter,
    ] = profile.encodings.digests()?;
    let identity = FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: StableId::new("research.har.subject")?,
            purpose_id: StableId::new("research.har.reader")?,
            scope_id: StableId::new(input.scope_id.clone())?,
            generation: Generation::new(1)?,
            authority_epoch: 1,
            encoder_digest: encoder,
            tokenizer_digest: tokenizer,
            preprocessor_digest: preprocessing,
            normalizer_digest: normalizer,
            quantization_digest: quantization,
            source_frontier_digest: source_frontier(input, profile)?,
            input_digest: row.binding()?,
        },
        modality: FeatureModalityV3::Multimodal,
        preprocessing_digest: preprocessing,
        adapter_digest: adapter,
    };
    Ok(Arc::new(ImmutableFeatureSequenceV3::build(
        identity,
        expiry_ms,
        ROWS,
        WIDTH,
        Arc::from(row.values_q24.clone()),
        Arc::from(vec![1_u8; ROWS]),
        Arc::from(
            (0..ROWS)
                .map(|index| FeatureCoordinatesV3 {
                    x: 0,
                    y: 0,
                    time_micros: index as u64 * ROW_TIME_STEP_MICROS,
                })
                .collect::<Vec<_>>(),
        ),
    )?))
}
