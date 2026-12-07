use super::*;
use codex_hepta_neuron::SharedEncoderOwnerV1;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;
use pretty_assertions::assert_eq;

fn fixture() -> Vec<(u64, Vec<i64>)> {
    (0..TRAINING_ROWS)
        .map(|index| {
            let mut pixels = vec![0; D];
            pixels[0] = (index % 17) as i64;
            pixels[1] = (index / 17) as i64;
            (index as u64, pixels)
        })
        .collect()
}

fn references(rows: &[(u64, Vec<i64>)]) -> Vec<(u64, &[i64])> {
    rows.iter()
        .map(|(index, pixels)| (*index, pixels.as_slice()))
        .collect()
}

#[test]
fn rational_integer_boundary_and_checked_overflow() {
    let squared = 1_u64 << 48;
    assert_eq!(
        [
            kernel_value(squared, /*squared_distance*/ 0).unwrap(),
            kernel_value(squared, squared).unwrap(),
            kernel_value(2 * squared, squared).unwrap(),
            kernel_value(squared, 2 * squared).unwrap()
        ],
        [Q, Q / 2, 2 * Q / 3, Q / 3],
    );
    let mut cost = Cost::default();
    assert_eq!(distance(&[Q; D], &[0; D], &mut cost).unwrap(), 64 * squared);
    assert!(distance(&[i64::MIN; D], &[i64::MAX; D], &mut cost).is_err());
    assert!(kernel_value(/*scale*/ 0, squared).is_err());
    assert!(kernel_value(64 * squared, 64 * squared + 1).is_err());
}

#[test]
fn canonical_input_and_center_binding_refuse_substitutions() {
    let mut rows = fixture();
    let (encoder, cost) = prepare(&references(&rows)).unwrap();
    let (cold, decoded) = Encoder::from_bytes(encoder.bytes()).unwrap();
    assert_eq!(
        (cold.bytes(), cold.digest()),
        (encoder.bytes(), encoder.digest())
    );
    assert_eq!(
        (cost.distance_terms, decoded.distance_terms),
        (645120, 129024)
    );
    let mut padded = encoder.bytes().to_vec();
    padded.push(b' ');
    assert!(Encoder::from_bytes(&padded).is_err());
    let mut changed = (*encoder.artifact).clone();
    changed.scale_squared_q48 += 1;
    assert!(Encoder::from_bytes(&serde_json::to_vec(&changed).unwrap()).is_err());
    let mut profile = (*encoder.artifact).clone();
    profile.profile.push_str(".unsupported");
    assert!(Encoder::from_bytes(&serde_json::to_vec(&profile).unwrap()).is_err());
    let mut center = (*encoder.artifact).clone();
    center.centers[0].features_q24[0] ^= Q / 16;
    assert!(Encoder::from_bytes(&serde_json::to_vec(&center).unwrap()).is_err());
    let mut width = rows.clone();
    width[0].1.pop();
    assert!(prepare(&references(&width)).is_err());
    for pixel in [-1, 17] {
        let mut invalid = rows.clone();
        invalid[0].1[0] = pixel;
        assert!(prepare(&references(&invalid)).is_err());
    }
    rows.reverse();
    let (reordered, _) = prepare(&references(&rows)).unwrap();
    assert_eq!(&reordered.artifact.centers, &encoder.artifact.centers);
    assert_ne!(
        reordered.training_input_digest(),
        encoder.training_input_digest()
    );
    rows[1].0 = rows[0].0;
    assert!(prepare(&references(&rows)).is_err());
    assert!(prepare(&references(&rows[..159])).is_err());
}

#[test]
fn real_shared_owner_binds_immutable_driver_and_counts_all_work() {
    let mut rows = fixture();
    let (encoder, _) = prepare(&references(&rows)).unwrap();
    let generation = Generation::new(/*value*/ 1).unwrap();
    let cell = StableId::new("kernel-control-cell").unwrap();
    let input = encoder.artifact.centers[0].features_q24.clone();
    let mut request = SharedEncoderRequestV1 {
        request_id: StableId::new("kernel-control-request").unwrap(),
        generation,
        encoder_digest: encoder.digest(),
        input_digest: canonical_shared_encoder_input_digest_v1(&input),
        input_features_q24: input,
    };
    let mut owner =
        SharedEncoderOwnerV1::new(encoder.digest(), generation, Driver::new(encoder.clone()))
            .unwrap();
    let features = owner
        .encode_for_cells(&request, std::slice::from_ref(&cell))
        .unwrap();
    assert_eq!(
        (
            features.feature_vector_q24().len(),
            features.feature_vector_q24()[0]
        ),
        (64, Q)
    );
    request.input_features_q24[0] = 1;
    request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_features_q24);
    assert!(
        owner
            .encode_for_cells(&request, std::slice::from_ref(&cell))
            .is_err()
    );
    for invalid in [vec![0; D - 1], vec![Q + Q / 16; D]] {
        request.input_features_q24 = invalid;
        request.input_digest =
            canonical_shared_encoder_input_digest_v1(&request.input_features_q24);
        assert!(
            owner
                .encode_for_cells(&request, std::slice::from_ref(&cell))
                .is_err()
        );
    }
    let cost = owner.into_driver().cost();
    assert_eq!(
        (
            cost.forward_calls,
            cost.distance_terms,
            cost.integer_divisions
        ),
        (1, 4096, 64)
    );
    for row in &mut rows {
        row.0 += 10_000_000;
    }
    let (other, _) = prepare(&references(&rows)).unwrap();
    assert_eq!(
        &other.artifact.centers[0].features_q24,
        &encoder.artifact.centers[0].features_q24
    );
    request.input_features_q24 = encoder.artifact.centers[0].features_q24.clone();
    request.input_digest = canonical_shared_encoder_input_digest_v1(&request.input_features_q24);
    let mut mismatched =
        SharedEncoderOwnerV1::new(encoder.digest(), generation, Driver::new(other)).unwrap();
    assert!(
        mismatched
            .encode_for_cells(&request, std::slice::from_ref(&cell))
            .is_err()
    );
    assert_eq!(mismatched.into_driver().cost().forward_calls, 0);
}
