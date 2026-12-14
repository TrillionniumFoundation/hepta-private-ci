use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value).expect("valid stable fixture ID")
}

fn generation(n: u64) -> Generation {
    Generation::new(n).expect("valid generation")
}

fn digest(value: &[u8]) -> Digest32 {
    Digest32::of_bytes(value)
}

fn fixture() -> (
    StemFeatureRefV1,
    StemAccessContextV1,
    StemHeadBindingV1,
    Vec<i64>,
) {
    let features = vec![Q24 / 2, -Q24 / 4];
    let source = StemFeatureRefV1 {
        scope_id: id("scope-A"),
        principal_id: id("principal-A"),
        stem_model_id: id("jina-v5-text-nano"),
        stem_generation: generation(/*n*/ 7),
        authority_epoch: 15,
        lease_expires_at_ms: 1000,
        stem_weights_digest: digest(b"stem"),
        tokenizer_digest: digest(b"tokenizer"),
        preprocessor_digest: digest(b"preprocessor"),
        projection_digest: digest(b"matryoshka256-q24"),
        input_digest: digest(b"scoped-input"),
        feature_digest: stem_feature_vector_digest_v1(&features)
            .expect("valid fixture feature digest"),
        feature_width: features.len(),
    };
    let access = StemAccessContextV1 {
        scope_id: id("scope-A"),
        principal_id: id("principal-A"),
        stem_generation: generation(/*n*/ 7),
        authority_epoch: 15,
        now_ms: 900,
        revocation_observed: false,
    };
    let selected = StemHeadBindingV1 {
        request_id: id("req-1"),
        head_model_id: id("cell-head-1"),
        head_digest: digest(b"head-config"),
        head_weights_digest: digest(b"head-weights"),
        required_stem_model_id: id("jina-v5-text-nano"),
        required_stem_generation: generation(/*n*/ 7),
        required_encoder_digest: stem_encoder_pipeline_digest_v1(&source)
            .expect("valid Stem width"),
        required_tokenizer_digest: digest(b"tokenizer"),
        required_preprocessor_digest: digest(b"preprocessor"),
        required_projection_digest: digest(b"matryoshka256-q24"),
        required_feature_width: features.len(),
        expected_output_width: 5,
    };
    (source, access, selected, features)
}

#[test]
fn builds_only_denied_authority_and_exact_existing_neuron_request() {
    let (source, access, selected, values) = fixture();
    let result = bind_stem_feature_request_v1(&source, &access, selected, &values)
        .expect("valid scoped feature");
    assert_eq!(result.request.feature_vector_q24, values);
    assert_eq!(
        stem_feature_vector_digest_v1(&values)
            .expect("valid Q24 golden vector")
            .to_string(),
        "148ae0b91ab97729f72d745e989ac7b03614438cc6030edb2f79748049c70b59"
    );
    assert_eq!(result.request.generation, generation(/*n*/ 7));
    assert_eq!(
        result.request.encoder_digest.to_string(),
        "67d4c68e2092bcde7fdccca0386fb39442deac2a0ecb8ff8d98a5510067f5504"
    );
    assert!(!result.feature_ref_digest.is_zero());
    assert!(!result.authority.grants_any());
}

#[test]
fn stale_scope_principal_generation_epoch_or_lease_fails_closed() {
    let (source, mut access, head, values) = fixture();
    access.scope_id = id("another-scope");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::ScopeMismatch)
    );
    access.scope_id = id("scope-A");
    access.principal_id = id("another-principal");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::PrincipalMismatch)
    );
    access.principal_id = id("principal-A");
    access.stem_generation = generation(/*n*/ 8);
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::GenerationMismatch)
    );
    access.stem_generation = generation(/*n*/ 7);
    access.authority_epoch += 1;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::AuthorityEpochMismatch)
    );
    access.authority_epoch = 15;
    access.now_ms = 1000;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::LeaseExpired)
    );
    access.now_ms = 900;
    access.revocation_observed = true;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head, &values),
        Err(StemFeatureBindingError::Revoked)
    );
}

#[test]
fn head_cannot_rebind_to_another_stem_or_feature_projection() {
    let (source, access, mut selected, values) = fixture();
    selected.required_stem_model_id = id("unrelated-encoder");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, selected.clone(), &values),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
    selected.required_stem_model_id = id("jina-v5-text-nano");
    selected.required_encoder_digest = digest(b"raw-stem-weights-only");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, selected.clone(), &values),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
    selected.required_encoder_digest =
        stem_encoder_pipeline_digest_v1(&source).expect("valid Stem width");
    selected.required_projection_digest = digest(b"other-projection");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, selected.clone(), &values),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
    selected.required_projection_digest = digest(b"matryoshka256-q24");
    selected.required_tokenizer_digest = digest(b"other-tokenizer");
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, selected.clone(), &values),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
    selected.required_tokenizer_digest = digest(b"tokenizer");
    selected.required_feature_width = 512;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, selected, &values),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
}

#[test]
fn exact_q24_width_and_bytes_must_match_feature_ref() {
    let (mut source, access, head, values) = fixture();
    let mut changed = values.clone();
    changed[0] += 1;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &changed),
        Err(StemFeatureBindingError::FeatureDigestMismatch)
    );
    source.feature_width = 3;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head.clone(), &values),
        Err(StemFeatureBindingError::InvalidFeatureWidth)
    );
    source.feature_width = values.len();
    source.feature_digest = Digest32::ZERO;
    assert_eq!(
        bind_stem_feature_request_v1(&source, &access, head, &values),
        Err(StemFeatureBindingError::EmptyDigest)
    );
    assert_eq!(
        stem_feature_vector_digest_v1(&vec![0; 513]),
        Err(StemFeatureBindingError::InvalidFeatureWidth)
    );
    assert_eq!(
        stem_feature_vector_digest_v1(&[MAX_Q24 + 1]),
        Err(StemFeatureBindingError::InvalidFeatureValue)
    );
}

#[test]
fn rejects_invalid_width_before_serializing_the_pipeline_digest() {
    let (mut source, _, _, _) = fixture();
    for width in [0, MAX_FEATURE_WIDTH + 1, usize::MAX] {
        source.feature_width = width;
        assert_eq!(
            stem_encoder_pipeline_digest_v1(&source),
            Err(StemFeatureBindingError::InvalidFeatureWidth)
        );
    }
}
