use super::*;
use crate::fixture::FixtureValue;

fn id(value: &str) -> StableId {
    StableId::new(value).fixture_value("valid stable fixture ID")
}

fn generation(n: u64) -> Generation {
    Generation::new(n).fixture_value("valid generation")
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
            .fixture_value("valid fixture feature digest"),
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
            .fixture_value("valid Stem width"),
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
        .fixture_value("valid scoped feature");
    assert_eq!(result.request.feature_vector_q24, values);
    assert_eq!(
        stem_feature_vector_digest_v1(&values)
            .fixture_value("valid Q24 golden vector")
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
        stem_encoder_pipeline_digest_v1(&source).fixture_value("valid Stem width");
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

#[test]
fn borrowed_views_reuse_exact_q24_allocation_and_preserve_owned_v1_digest() {
    let (source, access, first_head, vector) = fixture();
    let first = borrow_stem_feature_request_v1(&source, &access, &first_head, &vector)
        .fixture_value("borrowed, non-authorizing view");
    let mut second_head = first_head.clone();
    second_head.request_id = id("req-2");
    second_head.head_model_id = id("cell-head-2");
    let second = borrow_stem_feature_request_v1(&source, &access, &second_head, &vector)
        .fixture_value("second Cell reuses exact feature vector");
    assert_eq!(first.feature_vector_q24().as_ptr(), vector.as_ptr());
    assert_eq!(second.feature_vector_q24().as_ptr(), vector.as_ptr());
    assert_eq!(first.feature_ref_digest(), second.feature_ref_digest());
    assert!(!first.authority().grants_any());
    assert!(!second.authority().grants_any());

    let owned = first
        .materialize_owned_v1()
        .fixture_value("owned replay boundary");
    let old_contract = bind_stem_feature_request_v1(&source, &access, first_head, &vector)
        .fixture_value("same existing V1 output");
    assert_eq!(owned, old_contract);
    assert_eq!(
        neuron_feature_request_digest_v1(&owned.request)
            .fixture_value("existing V1 semantic digest"),
        neuron_feature_request_digest_v1(&old_contract.request)
            .fixture_value("legacy semantic digest")
    );
    assert!(!owned.authority.grants_any());
}

#[test]
fn borrowed_view_still_rejects_principal_epoch_lease_and_revoke_mismatch() {
    let (source, mut access, head, vector) = fixture();
    access.principal_id = id("principal-B");
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &vector),
        Err(StemFeatureBindingError::PrincipalMismatch)
    );
    access.principal_id = id("principal-A");
    access.authority_epoch += 1;
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &vector),
        Err(StemFeatureBindingError::AuthorityEpochMismatch)
    );
    access.authority_epoch = 15;
    access.now_ms = source.lease_expires_at_ms;
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &vector),
        Err(StemFeatureBindingError::LeaseExpired)
    );
    access.now_ms = 900;
    access.revocation_observed = true;
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &vector),
        Err(StemFeatureBindingError::Revoked)
    );
}

#[test]
fn final_owned_conversion_refreshes_lease_epoch_and_head_identity() {
    let (source, access, selected_head, values) = fixture();
    let view = borrow_stem_feature_request_v1(&source, &access, &selected_head, &values)
        .fixture_value("initial view");
    assert_eq!(view.feature_vector_q24().as_ptr(), values.as_ptr());
    assert!(!view.feature_ref_digest().is_zero());
    assert!(!view.authority().grants_any());
    let mut refreshed = access.clone();
    refreshed.now_ms = 950;
    let ready = view
        .materialize_owned_after_refresh(&source, &refreshed, &selected_head)
        .fixture_value("within lease");
    assert_eq!(ready.request.feature_vector_q24, values);
    assert!(!ready.authority.grants_any());

    refreshed.now_ms = source.lease_expires_at_ms;
    assert_eq!(
        view.materialize_owned_after_refresh(&source, &refreshed, &selected_head),
        Err(StemFeatureBindingError::LeaseExpired)
    );
    refreshed.now_ms = 950;
    refreshed.authority_epoch += 1;
    assert_eq!(
        view.materialize_owned_after_refresh(&source, &refreshed, &selected_head),
        Err(StemFeatureBindingError::AuthorityEpochMismatch)
    );
    refreshed.authority_epoch = access.authority_epoch;
    refreshed.revocation_observed = true;
    assert_eq!(
        view.materialize_owned_after_refresh(&source, &refreshed, &selected_head),
        Err(StemFeatureBindingError::Revoked)
    );
    refreshed.revocation_observed = false;
    let mut other_head = selected_head.clone();
    other_head.head_model_id = id("different-cell-head");
    assert_eq!(
        view.materialize_owned_after_refresh(&source, &refreshed, &other_head),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
}

#[test]
fn borrowed_view_fails_closed_on_payload_or_selected_head_drift() {
    let (source, access, mut head, vector) = fixture();
    let mut tampered = vector.clone();
    tampered[0] += 1;
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &tampered),
        Err(StemFeatureBindingError::FeatureDigestMismatch)
    );
    head.required_projection_digest = digest(b"changed-projection");
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &vector),
        Err(StemFeatureBindingError::IncompatibleHead)
    );
}

#[test]
fn shared_stem_buffer_reuses_one_allocation_and_original_access_checks() {
    let (source, access, first_head, values) = fixture();
    let source_for_refresh = source.clone();
    let shared = SharedStemQ24BufferV1::from_unverified_source(source, values.clone())
        .fixture_value("same-source immutable feature buffer");
    let shared_copy = shared.clone();
    let mut second_head = first_head.clone();
    second_head.request_id = id("other-request");
    second_head.head_model_id = id("other-head");

    let first = shared
        .borrow_for_head(&access, &first_head)
        .fixture_value("validated first Cell view");
    let second = shared_copy
        .borrow_for_head(&access, &second_head)
        .fixture_value("validated second Cell view");
    assert_eq!(
        first.feature_vector_q24().as_ptr(),
        second.feature_vector_q24().as_ptr(),
    );
    assert_eq!(first.feature_vector_q24(), values.as_slice());
    assert!(!first.authority().grants_any());
    assert!(!second.authority().grants_any());
    let old =
        bind_stem_feature_request_v1(&source_for_refresh, &access, first_head.clone(), &values)
            .fixture_value("historical V1 representation");
    let new = first
        .materialize_owned_after_refresh(&source_for_refresh, &access, &first_head)
        .fixture_value("same V1 after fresh owner claim");
    assert_eq!(new, old);
}

#[test]
fn shared_buffer_fails_closed_on_digest_and_stale_owner_context() {
    let (mut source, mut access, head, values) = fixture();
    source.feature_digest = digest(b"wrong");
    assert!(matches!(
        SharedStemQ24BufferV1::from_unverified_source(source.clone(), values.clone()),
        Err(StemFeatureBindingError::FeatureDigestMismatch)
    ));
    source.feature_digest =
        stem_feature_vector_digest_v1(&values).fixture_value("known good content");
    source.feature_width += 1;
    assert!(matches!(
        SharedStemQ24BufferV1::from_unverified_source(source.clone(), values.clone()),
        Err(StemFeatureBindingError::InvalidFeatureWidth)
    ));
    source.feature_width = values.len();
    let shared = SharedStemQ24BufferV1::from_unverified_source(source, values)
        .fixture_value("same-source immutable feature");
    access.revocation_observed = true;
    assert!(matches!(
        shared.borrow_for_head(&access, &head),
        Err(StemFeatureBindingError::Revoked)
    ));
    access.revocation_observed = false;
    access.authority_epoch += 1;
    assert!(matches!(
        shared.borrow_for_head(&access, &head),
        Err(StemFeatureBindingError::AuthorityEpochMismatch)
    ));
}

#[test]
fn immutable_512d_buffer_and_mutable_slice_borrow_agree_on_v1_identity() {
    let (mut source, access, mut head, _) = fixture();
    let original = vec![Q24 / 8; 512];
    source.feature_width = original.len();
    source.feature_digest =
        stem_feature_vector_digest_v1(&original).fixture_value("bounded 512D vector");
    head.required_feature_width = original.len();
    head.required_encoder_digest =
        stem_encoder_pipeline_digest_v1(&source).fixture_value("valid Stem width");

    let shared = SharedStemQ24BufferV1::from_unverified_source(source.clone(), original.clone())
        .fixture_value("one content validation during immutable construction");
    let direct = borrow_stem_feature_request_v1(&source, &access, &head, &original)
        .fixture_value("direct caller-provided slice validates its digest");
    let fast = shared
        .borrow_for_head(&access, &head)
        .fixture_value("immutable Arc reuses validated digest");
    assert_eq!(fast.feature_vector_q24(), direct.feature_vector_q24());
    assert_eq!(fast.feature_ref_digest(), direct.feature_ref_digest());
    assert!(!fast.authority().grants_any());

    let direct_owned = direct
        .materialize_owned_after_refresh(&source, &access, &head)
        .fixture_value("legacy owned V1 conversion");
    let fast_owned = fast
        .materialize_owned_after_refresh(&source, &access, &head)
        .fixture_value("immutable borrowed V1 conversion");
    assert_eq!(direct_owned, fast_owned);

    let mut changed_original = original;
    changed_original[511] += 1;
    assert_eq!(
        borrow_stem_feature_request_v1(&source, &access, &head, &changed_original),
        Err(StemFeatureBindingError::FeatureDigestMismatch)
    );
    // Safe mutation of an unrelated Vec cannot poison immutable Arc bytes.
    assert_eq!(
        shared
            .borrow_for_head(&access, &head)
            .fixture_value("unchanged shared content")
            .feature_vector_q24(),
        direct_owned.request.feature_vector_q24.as_slice()
    );
}

#[test]
fn immutable_buffer_does_not_bypass_fresh_principal_or_lease() {
    let (source, access, head, original) = fixture();
    let shared = SharedStemQ24BufferV1::from_unverified_source(source.clone(), original)
        .fixture_value("immutable source");
    let mut future = access.clone();
    future.principal_id = id("another-principal");
    assert!(matches!(
        shared.borrow_for_head(&future, &head),
        Err(StemFeatureBindingError::PrincipalMismatch)
    ));
    future.principal_id = access.principal_id;
    future.now_ms = source.lease_expires_at_ms;
    assert!(matches!(
        shared.borrow_for_head(&future, &head),
        Err(StemFeatureBindingError::LeaseExpired)
    ));
    future.now_ms = 900;
    future.revocation_observed = true;
    assert!(matches!(
        shared.borrow_for_head(&future, &head),
        Err(StemFeatureBindingError::Revoked)
    ));
}

#[test]
fn immutable_owned_boundary_keeps_same_v1_digest_after_fresh_claim() {
    let (source, access, head, values) = fixture();
    let shared = SharedStemQ24BufferV1::from_unverified_source(source.clone(), values.clone())
        .fixture_value("buffer initialized from exact Q24 bytes");
    let old = bind_stem_feature_request_v1(&source, &access, head.clone(), &values)
        .fixture_value("existing owned V1 request");
    let actual = shared
        .materialize_owned_for_head(&access, &head)
        .fixture_value("current owner claim passes");
    assert_eq!(old, actual);
    assert!(!actual.authority.grants_any());

    let mut expired = access.clone();
    expired.now_ms = source.lease_expires_at_ms;
    assert_eq!(
        shared.materialize_owned_for_head(&expired, &head),
        Err(StemFeatureBindingError::LeaseExpired)
    );
    expired.now_ms = access.now_ms;
    expired.revocation_observed = true;
    assert_eq!(
        shared.materialize_owned_for_head(&expired, &head),
        Err(StemFeatureBindingError::Revoked)
    );
}

#[test]
fn cached_source_and_pipeline_digests_match_direct_for_4096_logical_heads() {
    let (source, access, mut head, features) = fixture();
    let immutable = SharedStemQ24BufferV1::from_unverified_source(source.clone(), features.clone())
        .fixture_value("bounded immutable feature allocated once");
    let shared_pointer = immutable
        .borrow_for_head(&access, &head)
        .fixture_value("borrow same immutable allocation")
        .feature_vector_q24()
        .as_ptr();
    let direct_ref = borrow_stem_feature_request_v1(&source, &access, &head, &features)
        .fixture_value("direct-source reference")
        .feature_ref_digest();
    for index in 0..4096 {
        // Logical Heads only; NOT 4096 model executions or a host SLO.
        head.request_id = id(&format!("request:cell:{index}"));
        head.head_model_id = id(&format!("cell-head:{index}"));
        let borrow = immutable
            .borrow_for_head(&access, &head)
            .fixture_value("each Cell checks owner and Head claims");
        assert_eq!(borrow.feature_vector_q24().as_ptr(), shared_pointer);
        assert_eq!(borrow.feature_ref_digest(), direct_ref);
        assert!(!borrow.authority().grants_any());
    }
}

#[test]
fn cached_source_identity_cannot_make_changed_head_or_epoch_valid() {
    let (source, mut access, mut head, features) = fixture();
    let cached = SharedStemQ24BufferV1::from_unverified_source(source, features)
        .fixture_value("immutability source");
    head.required_encoder_digest = digest(b"changed-encoder");
    assert!(matches!(
        cached.borrow_for_head(&access, &head),
        Err(StemFeatureBindingError::IncompatibleHead)
    ));
    access.authority_epoch += 1;
    assert!(matches!(
        cached.borrow_for_head(&access, &head),
        Err(StemFeatureBindingError::AuthorityEpochMismatch)
    ));
}
