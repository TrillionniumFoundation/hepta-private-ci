use super::*;
use pretty_assertions::assert_eq;

#[derive(Debug, Eq, PartialEq)]
struct CacheState {
    limits: (usize, usize),
    resident_bytes: usize,
    snapshots: Vec<SnapshotState>,
    retired: Vec<(usize, usize, usize, usize, usize)>,
    fences: Vec<(StableId, StableId, u64, Option<Generation>)>,
    fence_capacity_exhausted: bool,
}

#[derive(Debug, Eq, PartialEq)]
struct SnapshotState {
    key: String,
    address: usize,
    snapshot_readers: usize,
    feature_readers: usize,
    identity: SharedFeatureIdentityV2,
    content_digest: Digest32,
    expires_at_ms: u64,
    features: Vec<i64>,
}

fn state(cache: &SharedFeatureCacheV2) -> CacheState {
    CacheState {
        limits: (cache.maximum_entries, cache.maximum_bytes),
        resident_bytes: cache.resident_bytes,
        snapshots: cache
            .snapshots
            .iter()
            .map(|(key, snapshot)| SnapshotState {
                key: key.clone(),
                address: Arc::as_ptr(snapshot) as usize,
                snapshot_readers: Arc::strong_count(snapshot),
                feature_readers: Arc::strong_count(&snapshot.features_q24),
                identity: snapshot.identity.clone(),
                content_digest: snapshot.content_digest,
                expires_at_ms: snapshot.expires_at_ms,
                features: snapshot.features_q24.to_vec(),
            })
            .collect(),
        retired: cache
            .retired
            .iter()
            .map(|entry| {
                (
                    entry.snapshot.as_ptr() as usize,
                    entry.features.as_ptr() as *const () as usize,
                    entry.snapshot.strong_count(),
                    entry.features.strong_count(),
                    entry.bytes,
                )
            })
            .collect(),
        fences: cache
            .scope_fences
            .iter()
            .map(|((principal, purpose), fence)| {
                (
                    principal.clone(),
                    purpose.clone(),
                    fence.minimum_epoch,
                    fence.generation,
                )
            })
            .collect(),
        fence_capacity_exhausted: cache.fence_capacity_exhausted,
    }
}

fn identity(input: &str) -> SharedFeatureIdentityV2 {
    SharedFeatureIdentityV2 {
        principal_id: StableId::new("principal.batch").expect("principal"),
        purpose_id: StableId::new("purpose.batch").expect("purpose"),
        scope_id: StableId::new("scope.batch").expect("scope"),
        generation: Generation::new(/*value*/ 3).expect("generation"),
        authority_epoch: 2,
        encoder_digest: Digest32::of_bytes(b"encoder"),
        tokenizer_digest: Digest32::of_bytes(b"tokenizer"),
        preprocessor_digest: Digest32::of_bytes(b"preprocessor"),
        normalizer_digest: Digest32::of_bytes(b"normalizer"),
        quantization_digest: Digest32::of_bytes(b"quantization"),
        source_frontier_digest: Digest32::of_bytes(b"frontier"),
        input_digest: Digest32::of_bytes(input.as_bytes()),
    }
}

fn entry(input: &str, value: i64) -> SharedFeatureBatchEntryV2 {
    SharedFeatureBatchEntryV2 {
        identity: identity(input),
        expires_at_ms: 100,
        features_q24: Arc::from([value]),
    }
}

#[test]
fn late_conflict_keeps_full_state_and_releases_unpublished_buffers() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 128).expect("cache");
    let kept = cache
        .insert(
            /*now_ms*/ 1,
            identity("kept"),
            /*expires_at_ms*/ 100,
            Arc::from([7_i64]),
        )
        .expect("kept snapshot");
    let before = state(&cache);
    let first = entry("staged.first", /*value*/ 2);
    let first_buffer = Arc::downgrade(&first.features_q24);
    let second = entry("kept", /*value*/ 8);
    let second_buffer = Arc::downgrade(&second.features_q24);
    assert_eq!(
        cache.insert_batch_atomic(/*now_ms*/ 2, vec![first, second]),
        Err(SharedFeatureErrorV2::ConflictingSnapshot)
    );
    assert_eq!(state(&cache), before);
    assert!(first_buffer.upgrade().is_none());
    assert!(second_buffer.upgrade().is_none());
    assert_eq!(kept.features_q24.as_ref(), &[7]);
}

#[test]
fn epoch_generation_fences_and_retired_readers_survive_rollback() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 128).expect("cache");
    let id = identity("retired");
    let reader = cache
        .insert(
            /*now_ms*/ 1,
            id.clone(),
            /*expires_at_ms*/ 100,
            Arc::from([7_i64]),
        )
        .expect("old reader");
    let buffer_reader = Arc::clone(&reader.features_q24);
    cache.revoke_before_epoch(&id.principal_id, &id.purpose_id, /*minimum_epoch*/ 3);
    cache.invalidate_other_generations(&id.principal_id, &id.purpose_id, id.generation);
    let before = state(&cache);
    for wrong_generation in [false, true] {
        let mut first = entry("staged.first", /*value*/ 2);
        first.identity.authority_epoch = 3;
        let first_buffer = Arc::downgrade(&first.features_q24);
        let mut second = entry("fenced.second", /*value*/ 3);
        if wrong_generation {
            second.identity.authority_epoch = 3;
            second.identity.generation =
                Generation::new(/*value*/ 4).expect("different generation");
        }
        assert_eq!(
            cache.insert_batch_atomic(/*now_ms*/ 2, vec![first, second]),
            Err(SharedFeatureErrorV2::Fenced)
        );
        assert_eq!(state(&cache), before);
        assert!(first_buffer.upgrade().is_none());
        assert_eq!(reader.features_q24.as_ref(), &[7]);
    }
    let mut valid = entry("current", /*value*/ 4);
    valid.identity.authority_epoch = 3;
    let rows = cache
        .insert_batch_atomic(/*now_ms*/ 2, vec![valid])
        .expect("current epoch");
    assert_eq!(rows.len(), 1);
    assert_eq!(cache.resident_bytes(), 16);
    assert_eq!(cache.retired.len(), 1);
    drop(reader);
    cache.purge_expired(/*now_ms*/ 3);
    assert_eq!(cache.resident_bytes(), 16);
    drop(buffer_reader);
    cache.purge_expired(/*now_ms*/ 3);
    assert_eq!(cache.resident_bytes(), 8);
    assert!(cache.retired.is_empty());
}

#[test]
fn original_map_ownership_is_charged_until_atomic_commit() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 8).expect("cache");
    let id = identity("replacement");
    drop(
        cache
            .insert(
                /*now_ms*/ 1,
                id.clone(),
                /*expires_at_ms*/ 3,
                Arc::from([1_i64]),
            )
            .expect("old"),
    );
    let old = Arc::downgrade(cache.snapshots.values().next().expect("owned entry"));
    let before = state(&cache);
    let mut replacement = entry("replacement", /*value*/ 2);
    replacement.expires_at_ms = 10;
    assert_eq!(
        cache.insert_batch_atomic(/*now_ms*/ 3, vec![replacement]),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert_eq!(state(&cache), before);
    assert!(old.upgrade().is_some());

    // The existing single insert still releases its old owner before admission.
    // The batch's stricter peak capacity is an explicit new API behavior.
    let mut single =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 8).expect("single");
    drop(
        single
            .insert(
                /*now_ms*/ 1,
                id.clone(),
                /*expires_at_ms*/ 3,
                Arc::from([1_i64]),
            )
            .expect("old single"),
    );
    assert!(
        single
            .insert(
                /*now_ms*/ 3,
                id,
                /*expires_at_ms*/ 10,
                Arc::from([2_i64])
            )
            .is_ok()
    );

    cache.purge_expired(/*now_ms*/ 3);
    assert!(old.upgrade().is_none());
    assert_eq!(cache.resident_bytes(), 0);
    let mut replacement = entry("replacement", /*value*/ 2);
    replacement.expires_at_ms = 10;
    assert_eq!(
        cache
            .insert_batch_atomic(/*now_ms*/ 3, vec![replacement])
            .expect("explicit purge before batch")
            .len(),
        1
    );
    assert_eq!(cache.resident_bytes(), 8);
}

#[test]
fn successful_commit_releases_only_owned_map_and_keeps_external_reader_charges() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 2, /*maximum_bytes*/ 16).expect("cache");
    let old = cache
        .insert(
            /*now_ms*/ 1,
            identity("replacement"),
            /*expires_at_ms*/ 3,
            Arc::from([1_i64]),
        )
        .expect("old snapshot");
    let old_buffer = Arc::clone(&old.features_q24);
    let mut replacement = entry("replacement", /*value*/ 2);
    replacement.expires_at_ms = 10;
    let rows = cache
        .insert_batch_atomic(/*now_ms*/ 3, vec![replacement])
        .expect("peak capacity");
    assert_eq!(old.features_q24.as_ref(), &[1]);
    assert_eq!(rows[0].features_q24.as_ref(), &[2]);
    assert!(!Arc::ptr_eq(&old, &rows[0]));
    assert_eq!(cache.resident_bytes(), 16);
    assert_eq!(cache.retired.len(), 1);
    drop(old);
    cache.purge_expired(/*now_ms*/ 4);
    assert_eq!(cache.resident_bytes(), 16);
    drop(old_buffer);
    cache.purge_expired(/*now_ms*/ 4);
    assert_eq!(cache.resident_bytes(), 8);
    assert!(cache.retired.is_empty());
    let previous = Arc::downgrade(&rows[0]);
    drop(rows);
    let mut replacement = entry("replacement", /*value*/ 3);
    replacement.expires_at_ms = 20;
    let latest = cache
        .insert_batch_atomic(/*now_ms*/ 10, vec![replacement])
        .expect("replace map-only owner");
    assert!(previous.upgrade().is_none());
    assert_eq!(latest[0].features_q24.as_ref(), &[3]);
    assert_eq!(cache.resident_bytes(), 8);
    assert!(cache.retired.is_empty());
}

#[test]
fn duplicate_rows_reuse_arc_and_independent_domains_keep_distinct_keys() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 8, /*maximum_bytes*/ 128).expect("cache");
    let rows = cache
        .insert_batch_atomic(
            /*now_ms*/ 1,
            vec![entry("input", /*value*/ 1), entry("input", /*value*/ 1)],
        )
        .expect("idempotent batch");
    assert!(Arc::ptr_eq(&rows[0], &rows[1]));
    assert_eq!(cache.len(), 1);
    for domain in 0..3 {
        let mut changed = entry("input", /*value*/ 1);
        match domain {
            0 => changed.identity.scope_id = StableId::new("scope.other").expect("scope"),
            1 => changed.identity.preprocessor_digest = Digest32::of_bytes(b"other preprocessor"),
            _ => changed.identity.source_frontier_digest = Digest32::of_bytes(b"other frontier"),
        }
        let separate = cache
            .insert_batch_atomic(/*now_ms*/ 1, vec![changed])
            .expect("separate domain");
        assert!(!Arc::ptr_eq(&rows[0], &separate[0]));
        assert_eq!(
            separate[0].features_q24.as_ref(),
            rows[0].features_q24.as_ref()
        );
    }
    assert_eq!(cache.len(), 4);
}

#[test]
fn invalid_batch_size_and_exhausted_fences_never_change_state() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 1, /*maximum_bytes*/ 8).expect("cache");
    let before = state(&cache);
    assert_eq!(
        cache.insert_batch_atomic(/*now_ms*/ 1, Vec::new()),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    let entries = (0..33)
        .map(|n| entry(&format!("input.{n}"), /*value*/ 1))
        .collect();
    assert_eq!(
        cache.insert_batch_atomic(/*now_ms*/ 1, entries),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert_eq!(state(&cache), before);
    let id = identity("fence");
    cache.revoke_before_epoch(&id.principal_id, &id.purpose_id, /*minimum_epoch*/ 2);
    cache.revoke_before_epoch(
        &StableId::new("principal.other").expect("principal"),
        &id.purpose_id,
        /*minimum_epoch*/ 2,
    );
    assert!(cache.fence_capacity_exhausted);
    let sealed = state(&cache);
    assert_eq!(
        cache.insert_batch_atomic(/*now_ms*/ 1, vec![entry("input", /*value*/ 1)]),
        Err(SharedFeatureErrorV2::CapacityExceeded)
    );
    assert_eq!(state(&cache), sealed);
}

#[test]
fn late_identity_expiry_and_feature_failures_rollback_the_complete_transaction() {
    let mut cache =
        SharedFeatureCacheV2::new(/*maximum_entries*/ 4, /*maximum_bytes*/ 128).expect("cache");
    let kept_id = identity("kept");
    drop(
        cache
            .insert(
                /*now_ms*/ 1,
                kept_id.clone(),
                /*expires_at_ms*/ 100,
                Arc::from([7_i64]),
            )
            .expect("kept"),
    );
    cache.revoke_before_epoch(
        &kept_id.principal_id,
        &kept_id.purpose_id,
        /*minimum_epoch*/ 2,
    );
    cache.invalidate_other_generations(
        &kept_id.principal_id,
        &kept_id.purpose_id,
        kept_id.generation,
    );
    let before = state(&cache);
    for invalid_case in 0..5 {
        let first = entry("staged.first", /*value*/ 2);
        let first_buffer = Arc::downgrade(&first.features_q24);
        let mut second = entry("rejected.second", /*value*/ 3);
        let expected = match invalid_case {
            0 => {
                second.identity.preprocessor_digest = Digest32::ZERO;
                SharedFeatureErrorV2::InvalidIdentity
            }
            1 => {
                second.identity.source_frontier_digest = Digest32::ZERO;
                SharedFeatureErrorV2::InvalidIdentity
            }
            2 => {
                second.expires_at_ms = 2;
                SharedFeatureErrorV2::Expired
            }
            3 => {
                second.features_q24 = Arc::from(vec![0_i64; 513]);
                SharedFeatureErrorV2::InvalidFeature
            }
            _ => {
                second.features_q24 = Arc::from([8_i64 * (1 << 24) + 1]);
                SharedFeatureErrorV2::InvalidFeature
            }
        };
        let second_buffer = Arc::downgrade(&second.features_q24);
        assert_eq!(
            cache.insert_batch_atomic(/*now_ms*/ 2, vec![first, second]),
            Err(expected)
        );
        assert_eq!(state(&cache), before);
        assert!(first_buffer.upgrade().is_none());
        assert!(second_buffer.upgrade().is_none());
    }
}
