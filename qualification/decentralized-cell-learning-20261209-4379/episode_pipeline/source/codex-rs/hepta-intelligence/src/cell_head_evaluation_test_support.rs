//! Explicit software fixtures: real Q24 heads and owner construction, synthetic
//! features/labels. These are not an external-user learning efficacy cohort.

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

use crate::CellHeadPolicyV1;

pub(super) type TestResult<T = ()> = Result<T, Box<dyn std::error::Error>>;
pub(super) const Q: i64 = 1 << 24;

pub(super) fn id(value: &str) -> StableId {
    StableId::new(value).expect("fixture identifier")
}

pub(super) fn digest(value: &str) -> Digest32 {
    Digest32::of_bytes(value.as_bytes())
}

pub(super) fn policy(
    action_weights: [i64; 4],
    uncertainty: i64,
    margin: i64,
) -> TestResult<CellHeadPolicyV1> {
    let generation = Generation::new(1)?;
    let mut weights = action_weights.to_vec();
    weights.extend_from_slice(&[0; 4]);
    let bias = vec![0, 0, 0, uncertainty];
    let cell = id("fixture-cell");
    let encoder = digest("fixture-identity-encoder");
    let head_digest = canonical_cell_head_digest_v1(
        &cell, generation, encoder, /*input_width*/ 2, /*action_width*/ 2, &weights,
        &bias, /*abstain_threshold_q24*/ Q,
    );
    let head = CellHeadV1::new(
        cell,
        generation,
        encoder,
        head_digest,
        /*input_width*/ 2,
        /*action_width*/ 2,
        weights,
        bias,
        /*abstain_threshold_q24*/ Q,
    )?;
    Ok(CellHeadPolicyV1::new(
        head,
        vec![id("a"), id("b")],
        id("abstain"),
        margin,
    )?)
}

struct IdentityFixture;
impl SharedEncoderDriver for IdentityFixture {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

pub(super) fn batch(name: &str, values: [i64; 2]) -> TestResult<SharedFeatureBatchV1> {
    let generation = Generation::new(1)?;
    let encoder = digest("fixture-identity-encoder");
    let mut owner = SharedEncoderOwnerV1::new(encoder, generation, IdentityFixture)?;
    Ok(owner.encode_for_cells(
        &SharedEncoderRequestV1 {
            request_id: id(name),
            generation,
            encoder_digest: encoder,
            input_digest: canonical_shared_encoder_input_digest_v1(&values),
            input_features_q24: values.to_vec(),
        },
        &[id("fixture-cell")],
    )?)
}
