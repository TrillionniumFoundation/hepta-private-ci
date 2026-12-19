//! Real F32/Q24 layout arithmetic with declared fixture labels, no owner claims.
use std::sync::Arc;
use pretty_assertions::assert_eq;
use crate::*;
use super::*;

struct IdentityFeatures;
impl SharedEncoderDriver for IdentityFeatures {
    fn encode(&mut self, request: &SharedEncoderRequestV1)
        -> Result<SharedEncoderOutputV1, SharedEncoderDriverError>
    {
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(), generation: request.generation,
            encoder_digest: request.encoder_digest, input_digest: request.input_digest,
            feature_digest: canonical_shared_encoder_feature_digest_v1(&request.input_features_q24),
            feature_vector_q24: request.input_features_q24.clone(),
        })
    }
}

fn stem() -> F32WordStemProfileV1 {
    let generation = checked(Generation::new(/*value*/ 1));
    let projectors = ["text", "image", "audio", "video"].into_iter().map(|name| {
        let modality = id(name);
        let mut weights = vec![0; 4 * 768]; weights[0] = Q24;
        let bias = vec![0; 4];
        let digest = canonical_modality_projector_digest_v1(&modality, generation,
            /*input_width*/ 768, /*output_width*/ 4, &weights, &bias);
        checked(ModalityProjectorV1::new(modality, generation, digest,
            /*input_width*/ 768, /*output_width*/ 4, weights, bias))
    }).collect();
    checked(F32WordStemProfileV1::new(checked(MultimodalStemProjectionV1::new(generation, projectors))))
}

fn projected(stem: &F32WordStemProfileV1, word: u32) -> F32WordStemOutputV1 {
    let mut words = [0; 768]; words[0] = word;
    checked(stem.project(&[F32WordSlotV1::Present {
        modality_id: id("text"), kind: F32WordKindV1::Raw,
        source_digest: d("fixture raw bytes"), producer_digest: d("declared numeric fixture"),
        words: Arc::new(words),
    }, F32WordSlotV1::Missing, F32WordSlotV1::Missing, F32WordSlotV1::Missing]))
}

#[test]
fn existing_43_feature_layout_fits_actual_cell_head_while_512_features_reject() {
    let stem = stem();
    let candidates = vec![id("a"), id("b"), id("abstain")];
    // Existing f32_word_cell_tests uses [3,4,5]: 20 stem + 9 time fields
    // + 3 candidate bits + (3+4+4) byte-field coordinates = 43.
    let profile = checked(F32WordCellProfileV1::new(stem.clone(), [3, 4, 5], candidates.clone()));
    let mut input = crate::cell_test_support::input("masked-head-layout");
    input.observation.clear();
    let state = F32WordCellStateV1 {
        remaining_micros: 90, decoder: Some(vec![1, 2, 3]), context: None, generated_prefix: Some(vec![]),
    };
    let base = base(profile.feature_width(), profile.encoder_digest());
    let mut semantic = contract(&base);
    semantic.feature_schema_digest = profile.state_schema_digest();
    let mut rows = Vec::new();
    for (number, word) in [0.5_f32, 1.0_f32].into_iter().enumerate() {
        let bound = checked(profile.bind(&projected(&stem, word.to_bits()), &input, &state));
        assert_eq!(bound.feature_vector_q24().len(), 43);
        for (action, sign) in [("a", 1), ("b", -1)] {
            rows.push(MaskedHeadTrainingRowV1 {
                sample_id: d(&format!("declared-{number}-{action}")), action_id: id(action),
                features_q24: bound.feature_vector_q24().to_vec(),
                target_q24: sign * (number as i64 + 1) * Q24 / 2,
            });
        }
    }
    let stats = checked(MaskedHeadStatisticsV1::from_rows(semantic, &rows));
    let fit = checked(solve_masked_head_ridge_v1(&stats, &base, MaskedHeadRidgeConfigV1 {
        lambda_q24: Q24 as u32, maximum_parameter_error_q24: 65_536,
    }));
    assert_ne!(fit.candidate.weights_q24(), base.weights_q24());
    let mut encoder = checked(SharedEncoderOwnerV1::new(
        fit.candidate.encoder_digest(), fit.candidate.generation(), IdentityFeatures));
    for row in &rows {
        let request = SharedEncoderRequestV1 {
            request_id: id("numerical-layout-readback"), generation: fit.candidate.generation(),
            encoder_digest: fit.candidate.encoder_digest(),
            input_digest: canonical_shared_encoder_input_digest_v1(&row.features_q24),
            input_features_q24: row.features_q24.clone(),
        };
        let batch = checked(encoder.encode_for_cells(&request, std::slice::from_ref(base.cell_id())));
        let output = checked(fit.candidate.evaluate(&batch));
        assert_eq!((output.value_q24, output.uncertainty_q24, output.abstain), (Q24 / 8, Q24 / 4, false));
        assert_eq!(output.action_logits_q24.len(), 3);
    }
    let wide = checked(F32WordCellProfileV1::new(stem.clone(), [474; 3], candidates));
    let bound = checked(wide.bind(&projected(&stem, 1.0_f32.to_bits()), &input, &state));
    assert_eq!(bound.feature_vector_q24().len(), 512);
    let wide_base = super::base(wide.feature_width(), wide.encoder_digest());
    let wide_row = MaskedHeadTrainingRowV1 { sample_id: d("wide"), action_id: id("a"),
        features_q24: bound.feature_vector_q24().to_vec(), target_q24: Q24 };
    assert_eq!(MaskedHeadStatisticsV1::from_rows(contract(&wide_base), &[wide_row]),
        Err(MaskedHeadLearningErrorV1::Contract(HeadLearningErrorV1::InvalidContract)));
}
