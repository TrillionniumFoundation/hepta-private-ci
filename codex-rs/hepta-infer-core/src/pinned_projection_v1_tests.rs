use super::*;
use crate::fixture::FixtureValue;
use codex_hepta_types::Generation;
use codex_hepta_types::StableId;

fn pins() -> ProjectionSourcePinsV1 {
    ProjectionSourcePinsV1 {
        encoder_digest: Digest32::of_bytes(b"pinned-modernbert-weights"),
        tokenizer_digest: Digest32::of_bytes(b"pinned-tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"pinned-preprocessor"),
        normalizer_digest: Digest32::of_bytes(b"source-normalizer"),
        quantization_digest: Digest32::of_bytes(b"source-q24"),
    }
}

fn identity(input: &str) -> SharedFeatureIdentityV2 {
    let p = pins();
    SharedFeatureIdentityV2 {
        principal_id: StableId::new("principal.one".to_string()).fixture_value("principal"),
        purpose_id: StableId::new("purpose.prediction".to_string()).fixture_value("purpose"),
        scope_id: StableId::new("scope.prediction".to_string()).fixture_value("scope"),
        generation: Generation::new(/*value*/ 3).fixture_value("generation"),
        authority_epoch: 4,
        encoder_digest: p.encoder_digest,
        tokenizer_digest: p.tokenizer_digest,
        preprocessor_digest: p.preprocessor_digest,
        normalizer_digest: p.normalizer_digest,
        quantization_digest: p.quantization_digest,
        source_frontier_digest: Digest32::of_bytes(b"owner-source-frontier"),
        input_digest: Digest32::of_bytes(input.as_bytes()),
    }
}

fn config(
    source_width: usize,
    cell_width: usize,
    weights: Vec<i64>,
) -> PinnedQ24ProjectionConfigV1 {
    PinnedQ24ProjectionConfigV1 {
        source: pins(),
        source_width,
        cell_width,
        weights_q24: Arc::from(weights),
        bias_q24: Arc::from(vec![0_i64; cell_width]),
    }
}

#[test]
fn full_768_wide_source_is_explicitly_projected_and_reused() {
    let mut weights = vec![0_i64; 768 * 2];
    weights[0] = Q24;
    weights[768 + 767] = Q24;
    let projector = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 768, /*cell_width*/ 2, weights,
    ))
    .fixture_value("projector");
    let mut input = vec![0_i64; 768];
    input[0] = Q24 / 2;
    input[767] = -(Q24 / 4);
    let source = identity("admitted complete state, question and options");
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 4096)
            .fixture_value("cache");

    let snapshot = projector
        .project_into_cache(
            &mut cache, /*now_ms*/ 1, /*expires_at_ms*/ 100, &source, &input,
        )
        .fixture_value("project");
    assert_eq!(snapshot.features_q24.as_ref(), &[Q24 / 2, -(Q24 / 4)]);
    assert_eq!(snapshot.identity.input_digest, source.input_digest);
    assert_eq!(snapshot.identity.principal_id, source.principal_id);
    assert_eq!(snapshot.identity.scope_id, source.scope_id);
    assert_eq!(snapshot.identity.generation, source.generation);
    assert_eq!(snapshot.identity.authority_epoch, source.authority_epoch);
    assert_eq!(
        snapshot.identity.preprocessor_digest,
        source.preprocessor_digest
    );
    assert_eq!(
        snapshot.identity.source_frontier_digest,
        source.source_frontier_digest
    );
    assert_ne!(
        snapshot.identity.normalizer_digest,
        source.normalizer_digest
    );
    assert_eq!(
        snapshot.identity.normalizer_digest,
        projector.projected_normalizer_digest()
    );
    let reused = projector
        .project_into_cache(
            &mut cache, /*now_ms*/ 2, /*expires_at_ms*/ 100, &source, &input,
        )
        .fixture_value("reused");
    assert!(Arc::ptr_eq(&snapshot, &reused));

    let changed_input = identity("a different admitted joint input");
    let distinct = projector
        .project_into_cache(
            &mut cache,
            /*now_ms*/ 3,
            /*expires_at_ms*/ 100,
            &changed_input,
            &input,
        )
        .fixture_value("new identity");
    assert!(!Arc::ptr_eq(&snapshot, &distinct));
    assert_eq!(cache.len(), 2);
}

#[test]
fn rejects_implicit_truncation_and_wrong_model_pins() {
    let projector = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 3,
        /*cell_width*/ 1,
        vec![Q24, 0, Q24],
    ))
    .fixture_value("projector");
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 128)
            .fixture_value("cache");
    let source = identity("full input");
    assert_eq!(
        projector.project_into_cache(
            &mut cache,
            /*now_ms*/ 1,
            /*expires_at_ms*/ 10,
            &source,
            &[Q24, 0]
        ),
        Err(ProjectionErrorV1::InvalidSource)
    );
    let mut wrong = source.clone();
    wrong.tokenizer_digest = Digest32::of_bytes(b"different-tokenizer");
    assert_eq!(
        projector.project_into_cache(
            &mut cache,
            /*now_ms*/ 1,
            /*expires_at_ms*/ 10,
            &wrong,
            &[Q24, 0, Q24]
        ),
        Err(ProjectionErrorV1::InvalidPins)
    );
    let mut wrong_preprocessor = source.clone();
    wrong_preprocessor.preprocessor_digest = Digest32::of_bytes(b"different-preprocessor");
    assert_eq!(
        projector.project_into_cache(
            &mut cache,
            /*now_ms*/ 1,
            /*expires_at_ms*/ 10,
            &wrong_preprocessor,
            &[Q24, 0, Q24],
        ),
        Err(ProjectionErrorV1::InvalidPins)
    );
    assert!(cache.is_empty());
}

#[test]
fn rounding_is_ties_to_even_for_both_signs() {
    let projector = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 1,
        /*cell_width*/ 1,
        vec![1],
    ))
    .fixture_value("projector");
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 128)
            .fixture_value("cache");
    for (label, feature, expected) in [
        ("positive even", Q24 / 2, 0),
        ("positive odd", 3 * Q24 / 2, 2),
        ("negative even", -(Q24 / 2), 0),
        ("negative odd", -(3 * Q24 / 2), -2),
    ] {
        let snapshot = projector
            .project_into_cache(
                &mut cache,
                /*now_ms*/ 1,
                /*expires_at_ms*/ 20,
                &identity(label),
                &[feature],
            )
            .fixture_value("rounded");
        assert_eq!(snapshot.features_q24[0], expected);
    }
}

#[test]
fn rejects_saturation_and_invalid_tensors_before_cache_mutation() {
    let projector = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 2,
        /*cell_width*/ 1,
        vec![8 * Q24, 8 * Q24],
    ))
    .fixture_value("projector");
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 128)
            .fixture_value("cache");
    assert_eq!(
        projector.project_into_cache(
            &mut cache,
            /*now_ms*/ 1,
            /*expires_at_ms*/ 20,
            &identity("overflow"),
            &[8 * Q24, 8 * Q24],
        ),
        Err(ProjectionErrorV1::InvalidOutput)
    );
    assert!(cache.is_empty());
    assert_eq!(
        PinnedQ24ProjectionV1::new(config(
            /*source_width*/ 3,
            /*cell_width*/ 1,
            vec![Q24; 2]
        ))
        .err(),
        Some(ProjectionErrorV1::InvalidWeights)
    );
    let mut invalid = config(/*source_width*/ 1, /*cell_width*/ 1, vec![Q24]);
    invalid.source.encoder_digest = Digest32::ZERO;
    assert_eq!(
        PinnedQ24ProjectionV1::new(invalid).err(),
        Some(ProjectionErrorV1::InvalidPins)
    );
}

#[test]
fn projection_weights_change_the_selected_preprocessor_identity() {
    let first = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 2,
        /*cell_width*/ 1,
        vec![Q24, 0],
    ))
    .fixture_value("first");
    let second = PinnedQ24ProjectionV1::new(config(
        /*source_width*/ 2,
        /*cell_width*/ 1,
        vec![0, Q24],
    ))
    .fixture_value("second");
    assert_ne!(first.projection_digest(), second.projection_digest());
    assert_ne!(
        first.projected_normalizer_digest(),
        second.projected_normalizer_digest()
    );
}
