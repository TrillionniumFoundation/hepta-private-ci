use std::fmt::Debug;

use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

pub fn must<T, E: Debug>(value: Result<T, E>) -> T {
    value.unwrap_or_else(|error| panic!("unexpected fixture error: {error:?}"))
}

pub fn cell_id() -> StableId {
    must(StableId::new("cell:q24-bridge-fixture"))
}

pub fn encoder() -> Digest32 {
    Digest32::of_bytes(b"q24-bridge-fixed-feature-fixture-v1")
}

pub fn generation() -> Generation {
    must(Generation::new(7))
}

struct IdentityDriver;

impl SharedEncoderDriver for IdentityDriver {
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

pub fn batch(features: &[i64]) -> SharedFeatureBatchV1 {
    let request = SharedEncoderRequestV1 {
        request_id: must(StableId::new("request:q24-bridge-fixture")),
        generation: generation(),
        encoder_digest: encoder(),
        input_digest: canonical_shared_encoder_input_digest_v1(features),
        input_features_q24: features.to_vec(),
    };
    let mut owner = must(SharedEncoderOwnerV1::new(
        encoder(),
        generation(),
        IdentityDriver,
    ));
    must(owner.encode_for_cells(&request, &[cell_id()]))
}

pub struct HeadFixture {
    pub input_width: usize,
    pub action_width: usize,
    pub weights: Vec<i64>,
    pub biases: Vec<i64>,
    pub threshold: i64,
}

impl HeadFixture {
    pub fn build(self) -> CellHeadV1 {
        let digest = canonical_cell_head_digest_v1(
            &cell_id(),
            generation(),
            encoder(),
            self.input_width,
            self.action_width,
            &self.weights,
            &self.biases,
            self.threshold,
        );
        must(CellHeadV1::new(
            cell_id(),
            generation(),
            encoder(),
            digest,
            self.input_width,
            self.action_width,
            self.weights,
            self.biases,
            self.threshold,
        ))
    }
}

pub fn zero_head() -> CellHeadV1 {
    HeadFixture {
        input_width: 1,
        action_width: 2,
        weights: vec![0; 4],
        biases: vec![0; 4],
        threshold: 0,
    }
    .build()
}

/// This fixture declares its edited row to be an affine action Q estimate.
/// That declaration does not authenticate a model checkpoint or semantic units.
pub fn float_proposal(
    source: &CellHeadV1,
    protected: i64,
    target_feature: i64,
    target_output: i64,
) -> CompiledAffineEditV1 {
    let scale = (1_i64 << 24) as f64;
    let binding = WeightEditBindingV1 {
        checkpoint: source.head_digest(),
        encoder: source.encoder_digest(),
        state_schema: Digest32::of_bytes(b"one-q24-feature-fixture"),
        decoder: Digest32::of_bytes(b"affine-before-q24-truncation"),
        objective: Digest32::of_bytes(b"declared-action-q-fixture"),
    };
    let frozen = FrozenAffineHeadV1 {
        binding: binding.clone(),
        feature_width: 1,
        groups: vec![WeightOutputGroupV1 {
            target: WeightTargetV1::ContinuationQ,
            decoder: WeightDecoderV1::Affine,
            width: 1,
        }],
        parameters: vec![
            source.weights_q24()[0] as f64 / scale,
            source.bias_q24()[0] as f64 / scale,
        ],
    };
    let constraints = [
        AffineEditConstraintV1 {
            binding: binding.clone(),
            features: vec![protected as f64 / scale],
            goal: AffineEditGoalV1::PreserveOutputs,
        },
        AffineEditConstraintV1 {
            binding,
            features: vec![target_feature as f64 / scale],
            goal: AffineEditGoalV1::ReplaceOutputs(vec![target_output as f64 / scale]),
        },
    ];
    must(compile_affine_weight_edit_v1(
        &frozen,
        &constraints,
        4.0 / scale,
    ))
}
