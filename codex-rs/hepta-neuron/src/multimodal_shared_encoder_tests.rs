use std::fmt::Debug;

use codex_hepta_types::Generation;
use pretty_assertions::assert_eq;

use super::*;
use crate::CellHeadV1;
use crate::ModalityInputV1;
use crate::ModalityProjectorV1;
use crate::MultimodalStemProjectionV1;
use crate::MultimodalStemRequestV1;
use crate::SharedEncoderDriverError;
use crate::SharedEncoderOutputV1;
use crate::canonical_cell_head_digest_v1;
use crate::canonical_modality_projector_digest_v1;
use crate::canonical_multimodal_source_digest_v1;
use crate::canonical_shared_encoder_feature_digest_v1;

const Q24: i64 = 1_i64 << 24;

fn must<T, E: Debug>(result: Result<T, E>) -> T {
    match result {
        Ok(value) => value,
        Err(error) => panic!("unexpected fixture error: {error:?}"),
    }
}

fn id(value: &str) -> StableId {
    must(StableId::new(value))
}

fn generation(value: u64) -> Generation {
    must(Generation::new(value))
}

fn projector(modality: &str, weight: i64) -> ModalityProjectorV1 {
    let modality_id = id(modality);
    let weights = vec![weight, 0];
    let bias = vec![0];
    let digest = canonical_modality_projector_digest_v1(
        &modality_id,
        generation(/*value*/ 1),
        /*input_width*/ 2,
        /*output_width*/ 1,
        &weights,
        &bias,
    );
    must(ModalityProjectorV1::new(
        modality_id,
        generation(/*value*/ 1),
        digest,
        /*input_width*/ 2,
        /*output_width*/ 1,
        weights,
        bias,
    ))
}

fn stem_output(modality: &str, first: i64, ignored: i64) -> MultimodalStemOutputV1 {
    let stem = must(MultimodalStemProjectionV1::new(
        generation(/*value*/ 1),
        vec![
            projector("modality:text", Q24),
            projector("modality:image", Q24 / 2),
        ],
    ));
    let inputs = vec![ModalityInputV1 {
        modality_id: id(modality),
        features_q24: vec![first, ignored],
    }];
    must(stem.project(&MultimodalStemRequestV1 {
        generation: generation(/*value*/ 1),
        source_digest: canonical_multimodal_source_digest_v1(&inputs),
        modality_manifest_digest: stem.manifest_digest(),
        inputs,
    }))
}

// Only a test double. It makes no claim about a trained Encoder forward.
#[derive(Default)]
struct EchoDriver {
    calls: usize,
    last_request: Option<SharedEncoderRequestV1>,
    wrong_output_digest: bool,
}

impl SharedEncoderDriver for EchoDriver {
    fn encode(
        &mut self,
        request: &SharedEncoderRequestV1,
    ) -> Result<SharedEncoderOutputV1, SharedEncoderDriverError> {
        self.calls += 1;
        self.last_request = Some(request.clone());
        let values = request.input_features_q24.clone();
        Ok(SharedEncoderOutputV1 {
            request_id: request.request_id.clone(),
            generation: request.generation,
            encoder_digest: request.encoder_digest,
            input_digest: request.input_digest,
            feature_digest: if self.wrong_output_digest {
                Digest32::of_bytes(b"wrong-output")
            } else {
                canonical_shared_encoder_feature_digest_v1(&values)
            },
            feature_vector_q24: values,
        })
    }
}

fn owner(generation: Generation, driver: EchoDriver) -> SharedEncoderOwnerV1<EchoDriver> {
    must(SharedEncoderOwnerV1::new(
        Digest32::of_bytes(b"explicit-fixture-encoder"),
        generation,
        driver,
    ))
}

#[test]
fn stem_mask_and_order_reach_one_driver_and_the_existing_cell_head() {
    let stem = stem_output("modality:image", 2 * Q24, /*ignored*/ 7);
    let cells = vec![id("cell:image"), id("cell:other")];
    let mut owner = owner(generation(/*value*/ 1), EchoDriver::default());
    let linked = must(encode_multimodal_for_cells_v1(
        &mut owner,
        id("request:stem"),
        &stem,
        &cells,
    ));
    assert_eq!(linked.stem(), &stem);
    assert_eq!(linked.stem().missing_mask(), 1);
    assert_eq!(linked.features().feature_vector_q24(), &[0, Q24, Q24, 0]);
    assert_eq!(linked.features().cell_ids(), cells.as_slice());
    let Some(left_features) = linked.features().features_for_cell(&cells[0]) else {
        panic!("first Cell missing from the accepted batch");
    };
    let Some(right_features) = linked.features().features_for_cell(&cells[1]) else {
        panic!("second Cell missing from the accepted batch");
    };
    assert!(std::ptr::eq(left_features, right_features));

    let weights = vec![0, Q24, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0];
    let bias = vec![0; 3];
    let head_digest = canonical_cell_head_digest_v1(
        &cells[0],
        generation(/*value*/ 1),
        owner.encoder_digest(),
        /*input_width*/ 4,
        /*action_width*/ 1,
        &weights,
        &bias,
        Q24,
    );
    let head = must(CellHeadV1::new(
        cells[0].clone(),
        generation(/*value*/ 1),
        owner.encoder_digest(),
        head_digest,
        /*input_width*/ 4,
        /*action_width*/ 1,
        weights,
        bias,
        Q24,
    ));
    let readout = must(head.evaluate(linked.features()));
    assert_eq!(readout.action_logits_q24.as_ref(), &[Q24]);
    assert_eq!(readout.value_q24, 0);
    assert_eq!(readout.uncertainty_q24, 0);
    assert!(!readout.abstain);

    let driver = owner.into_driver();
    assert_eq!(driver.calls, 1);
    let Some(seen) = driver.last_request else {
        panic!("accepted invocation did not reach the driver");
    };
    assert_eq!(
        seen.input_features_q24.as_slice(),
        stem.feature_vector_q24()
    );
    assert_eq!(seen.input_digest, linked.features().input_digest());
}

#[test]
fn generation_and_cell_rejections_happen_before_the_driver() {
    let stem = stem_output("modality:text", Q24, /*ignored*/ 0);
    let cells = vec![id("cell:0")];
    let mut stale = owner(generation(/*value*/ 2), EchoDriver::default());
    assert_eq!(
        encode_multimodal_for_cells_v1(&mut stale, id("request:stale"), &stem, &cells),
        Err(SharedEncoderError::GenerationMismatch),
    );
    assert_eq!(stale.into_driver().calls, 0);

    let mut duplicate = owner(generation(/*value*/ 1), EchoDriver::default());
    assert_eq!(
        encode_multimodal_for_cells_v1(
            &mut duplicate,
            id("request:duplicate"),
            &stem,
            &[cells[0].clone(), cells[0].clone()],
        ),
        Err(SharedEncoderError::DuplicateCellId(cells[0].to_string())),
    );
    assert_eq!(duplicate.into_driver().calls, 0);
}

#[test]
fn equal_feature_vectors_keep_distinct_source_provenance() {
    let first = stem_output("modality:text", Q24, /*ignored*/ 0);
    let second = stem_output("modality:text", Q24, /*ignored*/ 1);
    assert_eq!(first.feature_vector_q24(), second.feature_vector_q24());
    assert_ne!(first.source_digest(), second.source_digest());
    let cells = vec![id("cell:0")];
    let mut owner = owner(generation(/*value*/ 1), EchoDriver::default());
    let left = must(encode_multimodal_for_cells_v1(
        &mut owner,
        id("request:equal"),
        &first,
        &cells,
    ));
    let right = must(encode_multimodal_for_cells_v1(
        &mut owner,
        id("request:equal"),
        &second,
        &cells,
    ));
    assert_eq!(left.features(), right.features());
    assert_ne!(left.binding_digest(), right.binding_digest());
    assert_eq!(owner.into_driver().calls, 2);
}

#[test]
fn returned_output_failure_is_propagated_without_retry() {
    let stem = stem_output("modality:text", Q24, /*ignored*/ 0);
    let driver = EchoDriver {
        wrong_output_digest: true,
        ..EchoDriver::default()
    };
    let mut owner = owner(generation(/*value*/ 1), driver);
    assert_eq!(
        encode_multimodal_for_cells_v1(
            &mut owner,
            id("request:bad-output"),
            &stem,
            &[id("cell:0")],
        ),
        Err(SharedEncoderError::OutputDigestMismatch),
    );
    assert_eq!(owner.into_driver().calls, 1);
}
