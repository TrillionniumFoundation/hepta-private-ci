use codex_hepta_neuron::*;
use codex_hepta_types::Digest32;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

use crate::*;

const Q: i64 = 1 << 24;

fn head(generation: u64, input: usize, action: usize, weights: Vec<i64>) -> CellHeadV1 {
    let id = StableId::new("cell.head.fixture").unwrap();
    let generation = Generation::new(generation).unwrap();
    let encoder = Digest32::of_bytes(b"fixed.identity.encoder.fixture.v1");
    let mut bias = vec![0; action + 2];
    bias[action] = Q / 2;
    bias[action + 1] = Q / 4;
    let digest = canonical_cell_head_digest_v1(
        &id,
        generation,
        encoder,
        input,
        action,
        &weights,
        &bias,
        Q / 2,
    );
    CellHeadV1::new(
        id,
        generation,
        encoder,
        digest,
        input,
        action,
        weights,
        bias,
        Q / 2,
    )
    .unwrap()
}

pub(super) fn source() -> CellHeadV1 {
    head(
        /*generation*/ 7,
        /*input*/ 2,
        /*action*/ 2,
        vec![Q, 2 * Q, -Q, 0, Q / 4, Q / 8, 0, 0],
    )
}

fn propose(
    source: &CellHeadV1,
    mask: &[ActionWeightV1],
    values: &[i64],
) -> Result<HeadConstructionV1, HeadAdapterError> {
    let bytes = encode_head_v1(source)?;
    construct_action_candidate_v1(
        &bytes,
        Digest32::of_bytes(&bytes),
        mask,
        action_mask_digest_v1(mask)?,
        values,
    )
}

#[test]
fn payload_round_trip_uses_real_type_and_canonical_digest() {
    let original = source();
    let bytes = encode_head_v1(&original).unwrap();
    let restored = decode_head_v1(&bytes, Digest32::of_bytes(&bytes)).unwrap();
    assert_eq!(restored, original);
    assert_eq!(encode_head_v1(&restored).unwrap(), bytes);
    assert_ne!(Digest32::of_bytes(&bytes), original.head_digest());
}

#[test]
fn only_actual_action_changes_survive_and_source_is_immutable() {
    let source = source();
    let before = source.clone();
    let bytes_before = encode_head_v1(&source).unwrap();
    let mask = [
        ActionWeightV1 {
            action: 0,
            feature: 1,
        },
        ActionWeightV1 {
            action: 1,
            feature: 0,
        },
    ];
    let HeadConstructionV1::Candidate(candidate) = propose(&source, &mask, &[3 * Q, -Q]).unwrap()
    else {
        panic!("expected candidate")
    };
    let expected = head(
        /*generation*/ 8,
        /*input*/ 2,
        /*action*/ 2,
        vec![Q, 3 * Q, -Q, 0, Q / 4, Q / 8, 0, 0],
    );
    assert_eq!(candidate.head(), &expected);
    assert_eq!(
        candidate.changed_parameters(),
        &[StableId::new("head.action-weight.r0.c1").unwrap()]
    );
    assert_eq!(
        candidate.source_payload_digest(),
        Digest32::of_bytes(&bytes_before)
    );
    assert_eq!(candidate.source_head_digest(), before.head_digest());
    assert_eq!(
        candidate.trainable_mask_digest(),
        action_mask_digest_v1(&mask).unwrap()
    );
    assert_eq!(
        decode_head_v1(candidate.payload(), candidate.payload_digest()).unwrap(),
        expected
    );
    assert_eq!(
        (source.clone(), encode_head_v1(&source).unwrap()),
        (before, bytes_before)
    );
}

#[test]
fn no_update_retains_generation_even_when_successor_would_overflow() {
    let source = head(u64::MAX, /*input*/ 1, /*action*/ 1, vec![Q, 0, 0]);
    let mask = [ActionWeightV1 {
        action: 0,
        feature: 0,
    }];
    let bytes = encode_head_v1(&source).unwrap();
    let attempt = measure_action_candidate_v1(
        &bytes,
        Digest32::of_bytes(&bytes),
        &mask,
        action_mask_digest_v1(&mask).unwrap(),
        &[Q],
    );
    println!("NO_UPDATE_ATTEMPT {attempt:?}");
    assert_eq!(
        attempt.result.unwrap(),
        HeadConstructionV1::NoUpdate {
            source_payload_digest: Digest32::of_bytes(&bytes),
            source_head_digest: source.head_digest(),
            generation: source.generation(),
        }
    );
    assert_eq!(
        propose(&source, &mask, &[Q + 1]),
        Err(HeadAdapterError::GenerationOverflow)
    );
}

#[test]
fn ordered_mask_binding_is_not_silently_sorted() {
    let a = ActionWeightV1 {
        action: 0,
        feature: 1,
    };
    let b = ActionWeightV1 {
        action: 1,
        feature: 0,
    };
    let ordered = action_mask_digest_v1(&[a, b]).unwrap();
    assert_ne!(ordered, action_mask_digest_v1(&[b, a]).unwrap());
    let bytes = encode_head_v1(&source()).unwrap();
    assert_eq!(
        construct_action_candidate_v1(
            &bytes,
            Digest32::of_bytes(&bytes),
            &[b, a],
            ordered,
            &[0, 0]
        ),
        Err(HeadAdapterError::Mask)
    );
    assert_eq!(action_mask_digest_v1(&[a, a]), Err(HeadAdapterError::Mask));
    assert_eq!(action_mask_digest_v1(&[]), Err(HeadAdapterError::Mask));
}

#[test]
fn pins_and_semantic_digest_both_reject_corruption() {
    let source = source();
    let bytes = encode_head_v1(&source).unwrap();
    assert_eq!(
        decode_head_v1(&bytes, Digest32::ZERO),
        Err(HeadAdapterError::PayloadPin)
    );
    let mut corrupt = bytes.clone();
    let weight_offset = 8 + 2 + 2 + source.cell_id().as_str().len() + 8 + 32 + 32 + 2 + 2 + 4;
    corrupt[weight_offset + 7] ^= 1;
    assert_eq!(
        decode_head_v1(&corrupt, Digest32::of_bytes(&bytes)),
        Err(HeadAdapterError::PayloadPin)
    );
    assert_eq!(
        decode_head_v1(&corrupt, Digest32::of_bytes(&corrupt)),
        Err(HeadAdapterError::Head(
            CellHeadError::ParameterDigestMismatch
        ))
    );
}

#[test]
fn malformed_payloads_are_rejected_without_unbounded_allocation() {
    let bytes = encode_head_v1(&source()).unwrap();
    for end in 0..bytes.len() {
        let truncated = &bytes[..end];
        assert!(decode_head_v1(truncated, Digest32::of_bytes(truncated)).is_err());
    }
    let mut trailing = bytes.clone();
    trailing.push(0);
    assert_eq!(
        decode_head_v1(&trailing, Digest32::of_bytes(&trailing)),
        Err(HeadAdapterError::TrailingBytes)
    );
    let mut version = bytes.clone();
    version[9] = 2;
    assert_eq!(
        decode_head_v1(&version, Digest32::of_bytes(&version)),
        Err(HeadAdapterError::PayloadVersion)
    );
    let huge = vec![0; 16_385];
    assert_eq!(
        decode_head_v1(&huge, Digest32::of_bytes(&huge)),
        Err(HeadAdapterError::PayloadLimit)
    );
}

#[test]
fn forbidden_coordinates_ranges_and_profile_are_rejected() {
    for coordinate in [
        ActionWeightV1 {
            action: 2,
            feature: 0,
        },
        ActionWeightV1 {
            action: 0,
            feature: 2,
        },
    ] {
        assert_eq!(
            propose(&source(), &[coordinate], &[0]),
            Err(HeadAdapterError::Mask)
        );
    }
    let mask = [ActionWeightV1 {
        action: 0,
        feature: 0,
    }];
    for bad in [i64::MIN, i64::MAX, 8 * Q + 1, -8 * Q - 1] {
        assert_eq!(
            propose(&source(), &mask, &[bad]),
            Err(HeadAdapterError::ParameterRange)
        );
    }
    assert_eq!(propose(&source(), &mask, &[]), Err(HeadAdapterError::Mask));
    let too_wide = head(
        /*generation*/ 1,
        /*input*/ 65,
        /*action*/ 1,
        vec![0; 195],
    );
    assert_eq!(encode_head_v1(&too_wide), Err(HeadAdapterError::Profile));
}

#[test]
fn maximum_profile_has_a_bounded_exact_change_set() {
    let source = head(
        /*generation*/ 1,
        /*input*/ 64,
        /*action*/ 16,
        vec![0; 18 * 64],
    );
    let mask: Vec<_> = (0..256)
        .map(|i| ActionWeightV1 {
            action: i / 64,
            feature: i % 64,
        })
        .collect();
    let values: Vec<_> = (0..256)
        .map(|i| if i % 2 == 0 { 8 * Q } else { -8 * Q })
        .collect();
    let HeadConstructionV1::Candidate(candidate) = propose(&source, &mask, &values).unwrap() else {
        panic!("expected candidate")
    };
    assert_eq!(candidate.changed_parameters().len(), 256);
    assert_eq!(&candidate.head().weights_q24()[..256], &values);
    assert_eq!(
        &candidate.head().weights_q24()[256..],
        &source.weights_q24()[256..]
    );
    let mut excess = mask;
    excess.push(ActionWeightV1 {
        action: 4,
        feature: 0,
    });
    assert_eq!(action_mask_digest_v1(&excess), Err(HeadAdapterError::Mask));
}

struct IdentityEncoder;
impl SharedEncoderDriver for IdentityEncoder {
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

pub(super) fn batch(head: &CellHeadV1) -> SharedFeatureBatchV1 {
    let features = vec![Q / 2, Q / 4];
    let request = SharedEncoderRequestV1 {
        request_id: StableId::new("request.fixture").unwrap(),
        generation: head.generation(),
        encoder_digest: head.encoder_digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&features),
        input_features_q24: features,
    };
    SharedEncoderOwnerV1::new(head.encoder_digest(), head.generation(), IdentityEncoder)
        .unwrap()
        .encode_for_cells(&request, &[head.cell_id().clone()])
        .unwrap()
}

#[test]
fn actual_product_forward_preserves_readouts_and_rejects_old_generation() {
    let source = source();
    let mask = [ActionWeightV1 {
        action: 0,
        feature: 1,
    }];
    let HeadConstructionV1::Candidate(candidate) = propose(&source, &mask, &[3 * Q]).unwrap()
    else {
        panic!("expected candidate")
    };
    let old_batch = batch(&source);
    let old = source.evaluate(&old_batch).unwrap();
    let new = candidate.head().evaluate(&batch(candidate.head())).unwrap();
    assert_eq!(
        (
            old.action_logits_q24.as_ref(),
            new.action_logits_q24.as_ref()
        ),
        (&[Q, -Q / 2][..], &[5 * Q / 4, -Q / 2][..])
    );
    assert_eq!(
        (old.value_q24, old.uncertainty_q24, old.abstain),
        (21 * Q / 32, Q / 4, false)
    );
    assert_eq!(
        (new.value_q24, new.uncertainty_q24, new.abstain),
        (old.value_q24, old.uncertainty_q24, old.abstain)
    );
    assert_eq!(
        candidate.head().evaluate(&old_batch),
        Err(CellHeadError::GenerationMismatch)
    );
}
