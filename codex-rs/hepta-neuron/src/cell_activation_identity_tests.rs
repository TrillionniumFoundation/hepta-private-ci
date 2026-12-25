use super::*;
use crate::CellActionHeadBindingV1;
use crate::CellActionHeadPortV1;
use crate::CellActionHeadRequestV1;
use crate::CellHeadError;
use crate::CellHeadV1;
use crate::canonical_cell_head_digest_v1;
use codex_hepta_types::AuthorityPosture;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

const Q: i64 = 1 << 24;

fn profile() -> Digest32 {
    Digest32::of_bytes(b"admitted-cell-sparse-activation-source-v1")
}

fn identity(generation: Generation, width: usize) -> CellActivationIdentityEncoderV1 {
    CellActivationIdentityEncoderV1::new(profile(), generation, width).unwrap()
}

fn artifact(generation: Generation, encoder: Digest32) -> (Vec<u8>, CellActionHeadSpecV1) {
    let cell = StableId::new("identity-decide-cell").unwrap();
    let weights = vec![
        Q / 2,
        0,
        0,
        0,
        Q / 4, // action A uses coordinates 0 and 4
        0,
        Q,
        0,
        0,
        0, // action B
        0,
        0,
        Q,
        0,
        0, // value
        0,
        0,
        0,
        Q / 8,
        0, // uncertainty
    ];
    let bias = vec![0, -Q / 2, Q / 4, 0];
    let digest = canonical_cell_head_digest_v1(
        &cell,
        generation,
        encoder,
        /*input_width*/ 5,
        /*action_width*/ 2,
        &weights,
        &bias,
        3 * Q / 4,
    );
    let head = CellHeadV1::new(
        cell,
        generation,
        encoder,
        digest,
        /*input_width*/ 5,
        /*action_width*/ 2,
        weights,
        bias,
        3 * Q / 4,
    )
    .unwrap();
    let bytes = CellHeadArtifactV1::from_head(head).to_bytes().unwrap();
    let spec = CellActionHeadSpecV1 {
        artifact_digest: Digest32::of_bytes(&bytes),
        source_profile_digest: profile(),
        source_input_width: 5,
        candidate_ids: vec![
            StableId::new("edge-a").unwrap(),
            StableId::new("edge-b").unwrap(),
        ],
    };
    (bytes, spec)
}

fn request(binding: &CellActionHeadBindingV1) -> CellActionHeadRequestV1 {
    let input_q24 = vec![Q, 2 * Q, 3 * Q, 4 * Q, 5 * Q];
    CellActionHeadRequestV1 {
        request_id: StableId::new("admitted-identity-request").unwrap(),
        binding_digest: binding.binding_digest,
        source_cell_id: StableId::new("actual-observe-cell").unwrap(),
        source_evidence_digest: Digest32::of_bytes(b"owner-frozen-observation-evidence"),
        source_profile_digest: profile(),
        input_digest: canonical_shared_encoder_input_digest_v1(&input_q24),
        input_q24,
    }
}

#[test]
fn nonzero_identity_owner_preserves_every_coordinate_including_fraction_and_boundary() {
    let generation = Generation::new(/*value*/ 7).unwrap();
    let encoder = identity(generation, /*width*/ 5);
    let values = vec![1, Q / 3, Q, 7 * Q, 8 * Q];
    let input = SharedEncoderRequestV1 {
        request_id: StableId::new("identity-boundary-input").unwrap(),
        generation,
        encoder_digest: encoder.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_features_q24: values.clone(),
    };
    let mut owner = encoder.clone().into_owner().unwrap();
    let cells = vec![StableId::new("decide-cell").unwrap()];
    let batch = owner.encode_for_cells(&input, &cells).unwrap();
    assert_eq!(batch.feature_vector_q24(), values);
    assert_eq!(batch.features_for_cell(&cells[0]), Some(values.as_slice()));
    assert_eq!(batch.encoder_digest(), encoder.encoder_digest());
    assert_eq!(batch.generation(), generation);
    assert_eq!(batch.input_digest(), input.input_digest);
    assert_eq!(
        batch.feature_digest(),
        canonical_shared_encoder_feature_digest_v1(&values)
    );
    assert_eq!(owner.into_driver(), encoder);
}

#[test]
fn static_coordinates_survive_generation_but_instance_recipe_and_requests_do_not() {
    let generation = Generation::new(/*value*/ 7).unwrap();
    let mut encoder = identity(generation, /*width*/ 5);
    assert_eq!(
        encoder.encoder_digest().to_string(),
        "ebca8fecbaccf82118cf7793abca8ecea5747348b617938398de7960bc1cc32a"
    );
    assert_eq!(
        encoder.recipe_digest().to_string(),
        "8156ec8f3c7ad8afda635cdf057435be104fefd2cbd50def5199cba1022d7f63"
    );
    let next = identity(generation.next().unwrap(), /*width*/ 5);
    assert_eq!(encoder.encoder_digest(), next.encoder_digest());
    assert_ne!(encoder.recipe_digest(), next.recipe_digest());
    for other in [
        identity(generation, /*width*/ 6),
        CellActivationIdentityEncoderV1::new(
            Digest32::of_bytes(b"another-source-semantics"),
            generation,
            /*input_width*/ 5,
        )
        .unwrap(),
    ] {
        assert_ne!(encoder.encoder_digest(), other.encoder_digest());
        assert_ne!(encoder.recipe_digest(), other.recipe_digest());
    }
    assert!(
        CellActivationIdentityEncoderV1::new(Digest32::ZERO, generation, /*input_width*/ 5)
            .is_err()
    );
    for width in [4, 257] {
        assert_eq!(
            CellActivationIdentityEncoderV1::new(profile(), generation, width),
            Err(SharedEncoderError::InvalidFeatureWidth(width))
        );
    }
    let values = vec![Q, 2 * Q, 3 * Q, 4 * Q, 5 * Q];
    let input = SharedEncoderRequestV1 {
        request_id: StableId::new("identity-direct-driver-input").unwrap(),
        generation,
        encoder_digest: encoder.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&values),
        input_features_q24: values,
    };
    for mutation in 0..6 {
        let mut wrong = input.clone();
        match mutation {
            0 => wrong.encoder_digest = Digest32::of_bytes(b"another-encoder"),
            1 => wrong.generation = generation.next().unwrap(),
            2 => wrong.input_digest = Digest32::of_bytes(b"another-input"),
            3 => wrong.input_features_q24.push(Q),
            4 => wrong.input_features_q24[0] = -1,
            5 => wrong.input_features_q24[0] = 8 * Q + 1,
            _ => unreachable!(),
        }
        if mutation >= 3 {
            wrong.input_digest =
                canonical_shared_encoder_input_digest_v1(&wrong.input_features_q24);
        }
        assert_eq!(
            encoder.encode(&wrong),
            Err(SharedEncoderDriverError::Rejected)
        );
    }
    assert_eq!(
        encoder.encode(&input).unwrap().feature_vector_q24,
        input.input_features_q24
    );
}

#[test]
fn cold_identity_head_evaluates_all_nonzero_coordinates_in_each_real_generation() {
    for raw_generation in [3, 4] {
        let generation = Generation::new(raw_generation).unwrap();
        let (bytes, spec) = artifact(
            generation,
            identity(generation, /*width*/ 5).encoder_digest(),
        );
        let mut port =
            FrozenCellActionHeadV1::from_activation_identity_bytes(&bytes, spec).unwrap();
        assert_eq!(port.binding().feature_generation, generation);
        assert_eq!(port.binding().head_generation, generation);
        assert_eq!(port.last_attempt(), None);
        let input = request(port.binding());
        assert_ne!(input.source_cell_id, port.binding().head_cell_id);
        let attempt = port.execute(&input);
        let features = attempt.features.as_ref().unwrap();
        assert_eq!(&*features.values_q24, input.input_q24);
        assert_eq!(
            features.feature_digest,
            canonical_shared_encoder_feature_digest_v1(&input.input_q24)
        );
        let output = attempt.outcome.as_ref().unwrap();
        assert_eq!(&*output.action_logits_q24, &[7 * Q / 4, 3 * Q / 2]);
        assert_eq!(output.value_q24, 13 * Q / 4);
        assert_eq!(output.uncertainty_q24, Q / 2);
        assert!(!output.abstain);
        assert!(!output.action_digest.is_zero());
        assert_eq!(
            (
                attempt.cost.encoder_owner_attempts,
                attempt.cost.head_attempts
            ),
            (1, 1)
        );
        assert_eq!(attempt.authority, AuthorityPosture::DENY_ALL);
        assert_eq!(port.last_attempt(), Some(&attempt));
        // Identity does no learned base forward; this owner call copies values,
        // and the distinct nonzero result above requires actual affine work.
        let mut wrong = input.clone();
        wrong.source_profile_digest = Digest32::of_bytes(b"wrong-source-profile");
        let rejected = port.execute(&wrong);
        assert_eq!(rejected.outcome, Err(CellActionHeadErrorV1::Request));
        assert_eq!(
            (
                rejected.cost.encoder_owner_attempts,
                rejected.cost.head_attempts
            ),
            (0, 0)
        );
    }
}

#[test]
fn cold_factory_refuses_relabelled_source_width_abi_and_oversized_artifacts() {
    let generation = Generation::new(/*value*/ 3).unwrap();
    for mutation in 0..7 {
        let (mut bytes, mut spec) = artifact(
            generation,
            identity(generation, /*width*/ 5).encoder_digest(),
        );
        match mutation {
            0 => spec.source_profile_digest = Digest32::of_bytes(b"wrong-source-profile"),
            1 => spec.source_input_width = 6,
            2 => spec.artifact_digest = Digest32::of_bytes(b"wrong-artifact"),
            3 => spec.candidate_ids.clear(),
            4 => spec.source_profile_digest = Digest32::ZERO,
            5 => {
                bytes = vec![b'['; MAX_CELL_HEAD_ARTIFACT_BYTES_V1 + 1];
                spec.artifact_digest = Digest32::of_bytes(&bytes);
            }
            6 => {
                (bytes, spec) = artifact(generation, Digest32::of_bytes(b"different-feature-ABI"));
            }
            _ => unreachable!(),
        }
        assert!(matches!(
            FrozenCellActionHeadV1::from_activation_identity_bytes(&bytes, spec),
            Err(CellActionHeadErrorV1::Binding)
        ));
    }
}

#[test]
fn identity_success_does_not_bypass_actual_dense_output_bounds() {
    let generation = Generation::new(/*value*/ 3).unwrap();
    let (bytes, spec) = artifact(
        generation,
        identity(generation, /*width*/ 5).encoder_digest(),
    );
    let mut port = FrozenCellActionHeadV1::from_activation_identity_bytes(&bytes, spec).unwrap();
    let mut input = request(port.binding());
    input.input_q24[2] = 8 * Q; // Value becomes 8Q + Q/4, outside head bounds.
    input.input_digest = canonical_shared_encoder_input_digest_v1(&input.input_q24);
    let attempt = port.execute(&input);
    assert_eq!(
        attempt.outcome,
        Err(CellActionHeadErrorV1::Head(
            CellHeadError::OutputRangeViolation
        ))
    );
    assert_eq!(
        &*attempt.features.as_ref().unwrap().values_q24,
        input.input_q24
    );
    assert_eq!(
        (
            attempt.cost.encoder_owner_attempts,
            attempt.cost.head_attempts
        ),
        (1, 1)
    );
    assert_eq!(port.last_attempt(), Some(&attempt));
}
