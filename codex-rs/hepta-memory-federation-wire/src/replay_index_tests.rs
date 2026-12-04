use super::*;

fn id(value: &str) -> StableId {
    StableId::new(value.to_string()).expect("stable identity")
}

fn nonce(peer: &str, slot: u64) -> [u8; 32] {
    let mut bytes = Vec::new();
    bytes.extend_from_slice(b"hepta.memory-federation.replay-index-test-nonce.v1");
    bytes.extend_from_slice(
        &u32::try_from(peer.len())
            .expect("test peer length")
            .to_be_bytes(),
    );
    bytes.extend_from_slice(peer.as_bytes());
    bytes.extend_from_slice(&slot.to_be_bytes());
    *Digest32::of_bytes(&bytes).as_array()
}

fn admit(cache: &mut ReplayCacheV1, peer: &str, slot: u64, expiry: u64, now: u64) {
    let nonce = nonce(peer, slot);
    cache
        .admit(
            FederationReplayKeyV1 {
                sender_peer_id: &id(peer),
                receiver_peer_id: &id("local"),
                key_id: &id("key"),
                generation: 1,
                nonce: &nonce,
            },
            expiry,
            now,
        )
        .expect("admission");
}

fn check_indexes(cache: &ReplayCacheV1) {
    let mut counts = BTreeMap::new();
    let mut expiries = BTreeSet::new();
    for (key, entry) in &cache.entries {
        *counts
            .entry(entry.credential_scope)
            .or_insert(/*default*/ 0) += 1;
        expiries.insert((entry.expires_unix_ms, *key));
    }
    assert_eq!(cache.credential_counts, counts);
    assert_eq!(cache.expiries, expiries);
}

#[test]
fn bounded_cleanup_reclaims_only_expired_entries_and_exact_partition_counts() {
    let mut cache =
        ReplayCacheV1::with_limits(/*capacity*/ 256, /*per_credential_capacity*/ 128)
            .expect("cache");
    for slot in 0..128 {
        admit(
            &mut cache, "expired", slot, /*expiry*/ 20, /*now*/ 10,
        );
    }
    admit(
        &mut cache, "live", /*slot*/ 0, /*expiry*/ 100, /*now*/ 10,
    );
    let mut removed = 0;
    loop {
        let count = cache
            .purge_expired_bounded(/*now_unix_ms*/ 20, /*maximum_entries*/ 7)
            .expect("bounded cleanup");
        assert!(count <= 7);
        removed += count;
        check_indexes(&cache);
        if count == 0 {
            break;
        }
    }
    assert_eq!(removed, 128);
    assert_eq!(cache.len(), 1);
    assert_eq!(cache.credential_counts.len(), 1);
    admit(
        &mut cache, "expired", /*slot*/ 200, /*expiry*/ 50, /*now*/ 21,
    );
    check_indexes(&cache);
}

#[test]
fn admission_cleanup_is_bounded_and_does_not_scan_away_the_whole_backlog() {
    let mut cache =
        ReplayCacheV1::with_limits(/*capacity*/ 512, /*per_credential_capacity*/ 256)
            .expect("cache");
    for slot in 0..200 {
        admit(&mut cache, "old", slot, /*expiry*/ 20, /*now*/ 10);
    }
    admit(
        &mut cache, "live", /*slot*/ 0, /*expiry*/ 100, /*now*/ 10,
    );
    admit(
        &mut cache, "new", /*slot*/ 0, /*expiry*/ 100, /*now*/ 20,
    );
    assert_eq!(cache.len(), 202 - FEDERATION_REPLAY_CLEANUP_BATCH);
    check_indexes(&cache);
}

#[test]
fn cloned_transaction_and_zero_budget_do_not_drop_live_fences() {
    let mut cache =
        ReplayCacheV1::with_limits(/*capacity*/ 8, /*per_credential_capacity*/ 4).expect("cache");
    admit(
        &mut cache, "peer", /*slot*/ 0, /*expiry*/ 20, /*now*/ 10,
    );
    let mut staged = cache.clone();
    assert_eq!(
        staged
            .purge_expired_bounded(/*now_unix_ms*/ 20, /*maximum_entries*/ 0)
            .expect("zero budget"),
        0
    );
    assert_eq!(
        staged
            .purge_expired_bounded(/*now_unix_ms*/ 20, /*maximum_entries*/ 1)
            .expect("one record"),
        1
    );
    assert_eq!(cache.len(), 1);
    assert_eq!(cache.last_observed_unix_ms(), 10);
    assert!(matches!(
        staged.purge_expired_bounded(/*now_unix_ms*/ 19, /*maximum_entries*/ 1),
        Err(ReplayError::ClockRegression)
    ));
    check_indexes(&cache);
    check_indexes(&staged);
}

#[test]
fn architecture_capacity_keeps_all_unexpired_nonces() {
    let mut cache = ReplayCacheV1::with_limits(
        MAX_FEDERATION_REPLAY_ENTRIES,
        MAX_FEDERATION_REPLAY_ENTRIES_PER_CREDENTIAL,
    )
    .expect("architecture limits");
    for peer in 0..16 {
        for slot in 0..1_024 {
            admit(
                &mut cache,
                &format!("peer-{peer}"),
                slot,
                /*expiry*/ 100,
                /*now*/ 10,
            );
        }
    }
    assert_eq!(cache.len(), MAX_FEDERATION_REPLAY_ENTRIES);
    let nonce = nonce("extra", u64::MAX);
    assert!(matches!(
        cache.admit(
            FederationReplayKeyV1 {
                sender_peer_id: &id("extra"),
                receiver_peer_id: &id("local"),
                key_id: &id("key"),
                generation: 1,
                nonce: &nonce,
            },
            /*expires_unix_ms*/ 100,
            /*now_unix_ms*/ 10
        ),
        Err(ReplayError::CapacityExhausted)
    ));
    assert_eq!(
        cache
            .purge_expired_bounded(/*now_unix_ms*/ 99, usize::MAX)
            .expect("no expired records"),
        0
    );
    assert_eq!(cache.len(), MAX_FEDERATION_REPLAY_ENTRIES);
    check_indexes(&cache);
}
