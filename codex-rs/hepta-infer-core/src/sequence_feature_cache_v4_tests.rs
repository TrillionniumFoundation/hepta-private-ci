use super::super::FeatureModalityV3;
use super::*;
use crate::shared_feature_v2::SharedFeatureIdentityV2;

fn identity(principal: &str) -> FeatureSequenceIdentityV3 {
    let pin = Digest32::of_bytes(b"synthetic cache fixture");
    FeatureSequenceIdentityV3 {
        base: SharedFeatureIdentityV2 {
            principal_id: StableId::new(principal).expect("principal"),
            purpose_id: StableId::new("read").expect("purpose"),
            scope_id: StableId::new("cache-test").expect("scope"),
            generation: Generation::new(1).expect("generation"),
            authority_epoch: 1,
            encoder_digest: pin,
            tokenizer_digest: pin,
            preprocessor_digest: pin,
            normalizer_digest: pin,
            quantization_digest: pin,
            source_frontier_digest: pin,
            input_digest: pin,
        },
        modality: FeatureModalityV3::Text,
        preprocessing_digest: pin,
        adapter_digest: pin,
    }
}

fn sample(
    id: FeatureSequenceIdentityV3,
    expires_at_ms: u64,
    value: i64,
) -> ImmutableFeatureSequenceV3 {
    ImmutableFeatureSequenceV3::build(
        id,
        expires_at_ms,
        1,
        1,
        Arc::from([value]),
        Arc::from([1_u8]),
        Arc::from([FeatureCoordinatesV3::default()]),
    )
    .expect("bounded sequence")
}

#[test]
fn revoked_borrow_and_owned_clone_keep_capacity_until_payloads_drop() {
    let id = identity("a");
    let item = sample(id.clone(), 100, 1);
    let bytes = item.payload_bytes();
    let mut cache = SequenceFeatureCacheV4::new(1, bytes).expect("cache");
    let borrowed = cache.insert(1, item).expect("insert");
    let detached_clone = borrowed.as_ref().clone();
    assert_eq!(
        cache.revoke_before_epoch(&id.base.principal_id, &id.base.purpose_id, 2),
        Ok(1)
    );
    assert_eq!(
        cache.get(2, &id, borrowed.content_digest()),
        Err(SequenceCacheErrorV4::Fenced)
    );
    drop(borrowed);
    assert_eq!((cache.len(), cache.resident_payload_bytes()), (0, bytes));
    let mut fresh = id;
    fresh.base.authority_epoch = 2;
    assert_eq!(
        cache.insert(2, sample(fresh.clone(), 100, 2)),
        Err(SequenceFeatureErrorV3::CapacityExceeded.into())
    );
    drop(detached_clone);
    let expected = sample(fresh, 100, 2);
    let inserted = cache
        .insert(2, expected.clone())
        .expect("reclaim retired loan");
    assert_eq!(inserted.as_ref(), &expected);
    assert_eq!((cache.len(), cache.resident_payload_bytes()), (1, bytes));
}

#[test]
fn expiry_replacement_charges_old_borrow_and_preserves_expected_hash() {
    let id = identity("a");
    let old = sample(id.clone(), 3, 1);
    let bytes = old.payload_bytes();
    let mut cache = SequenceFeatureCacheV4::new(2, 2 * bytes).expect("cache");
    let borrowed = cache.insert(1, old.clone()).expect("old");
    let current = cache
        .insert(3, sample(id.clone(), 100, 2))
        .expect("replacement");
    assert_eq!(borrowed.as_ref(), &old);
    assert_eq!(cache.resident_payload_bytes(), 2 * bytes);
    assert_eq!(
        cache.get(3, &id, borrowed.content_digest()),
        Err(SequenceFeatureErrorV3::ContentMismatch.into())
    );
    assert_eq!(
        cache.get(3, &id, current.content_digest()),
        Ok(Some(Arc::clone(&current)))
    );
    drop(borrowed);
    drop(old);
    cache.purge_expired(3);
    assert_eq!(cache.resident_payload_bytes(), bytes);
    let hit = cache
        .insert(4, current.as_ref().clone())
        .expect("same immutable entry");
    assert!(Arc::ptr_eq(&hit, &current));
    assert_eq!(cache.resident_payload_bytes(), bytes);
}

#[test]
fn empty_cache_fences_persist_and_never_roll_back_or_admit_future_generation() {
    let mut id = identity("a");
    let principal = id.base.principal_id.clone();
    let purpose = id.base.purpose_id.clone();
    let mut cache = SequenceFeatureCacheV4::new(2, 128).expect("cache");
    cache
        .revoke_before_epoch(&principal, &purpose, 3)
        .expect("epoch");
    cache
        .revoke_before_epoch(&principal, &purpose, 2)
        .expect("no rollback");
    id.base.authority_epoch = 2;
    assert_eq!(
        cache.insert(1, sample(id.clone(), 100, 1)),
        Err(SequenceCacheErrorV4::Fenced)
    );
    id.base.authority_epoch = 3;
    cache
        .advance_generation(&principal, &purpose, Generation::new(5).expect("five"))
        .expect("generation");
    for generation in [1, 4, 6] {
        id.base.generation = Generation::new(generation).expect("generation");
        assert_eq!(
            cache.insert(1, sample(id.clone(), 100, 1)),
            Err(SequenceCacheErrorV4::Fenced)
        );
    }
    cache
        .advance_generation(&principal, &purpose, Generation::new(6).expect("six"))
        .expect("advance");
    cache
        .advance_generation(&principal, &purpose, Generation::new(5).expect("five"))
        .expect("no rollback");
    id.base.generation = Generation::new(6).expect("six");
    let current = cache
        .insert(1, sample(id.clone(), 100, 1))
        .expect("selected generation");
    assert_eq!(
        cache.get(1, &id, current.content_digest()),
        Ok(Some(current))
    );
    cache
        .insert(1, sample(identity("b"), 100, 1))
        .expect("other principal unaffected");
}

#[test]
fn fence_capacity_seals_reuse_and_keeps_outstanding_loan_charge() {
    let id = identity("a");
    let other = identity("b");
    let mut cache = SequenceFeatureCacheV4::new(1, 64).expect("cache");
    let loan = cache.insert(1, sample(id.clone(), 100, 1)).expect("loan");
    let hash = loan.content_digest();
    let bytes = loan.payload_bytes();
    cache
        .revoke_before_epoch(&id.base.principal_id, &id.base.purpose_id, 1)
        .expect("first fence");
    assert_eq!(
        cache.revoke_before_epoch(&other.base.principal_id, &other.base.purpose_id, 2),
        Err(SequenceCacheErrorV4::FenceCapacityExceeded)
    );
    assert_eq!((cache.len(), cache.resident_payload_bytes()), (0, bytes));
    assert_eq!(
        cache.get(1, &id, hash),
        Err(SequenceCacheErrorV4::FenceCapacityExceeded)
    );
    drop(loan);
    cache.purge_expired(1);
    assert_eq!(cache.resident_payload_bytes(), 0);
    assert_eq!(
        cache.insert(1, sample(id, 100, 1)),
        Err(SequenceCacheErrorV4::FenceCapacityExceeded)
    );
}

#[test]
fn a_separately_borrowed_mask_keeps_the_retired_entry_charged() {
    let id = identity("a");
    let mask: Arc<[u8]> = Arc::from([1_u8]);
    let item = ImmutableFeatureSequenceV3::build(
        id.clone(),
        3,
        1,
        1,
        Arc::from([1_i64]),
        Arc::clone(&mask),
        Arc::from([FeatureCoordinatesV3::default()]),
    )
    .expect("bounded sequence");
    let bytes = item.payload_bytes();
    let mut cache = SequenceFeatureCacheV4::new(1, bytes).expect("cache");
    let loan = cache.insert(1, item).expect("insert");
    cache.purge_expired(3);
    drop(loan);
    assert_eq!(
        cache.insert(3, sample(id.clone(), 100, 2)),
        Err(SequenceFeatureErrorV3::CapacityExceeded.into())
    );
    assert_eq!(cache.resident_payload_bytes(), bytes);
    drop(mask);
    cache
        .insert(3, sample(id, 100, 2))
        .expect("last payload loan dropped");
    assert_eq!(cache.resident_payload_bytes(), bytes);
}
