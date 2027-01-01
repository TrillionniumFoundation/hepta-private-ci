use super::*;

fn snapshot_lease_validation_cases() -> [(u64, u64, u64, bool); 7] {
    [
        (10, 10 + MAX_V2_SNAPSHOT_LEASE_MS, 10, true),
        (10, 20, 9, false),
        (10, 11 + MAX_V2_SNAPSHOT_LEASE_MS, 10, false),
        (10, 20, 20, false),
        (0, 10, 1, false),
        (u64::MAX - 1, u64::MAX, u64::MAX - 1, true),
        (u64::MAX, 1, u64::MAX, false),
    ]
}

#[test]
fn full_snapshot_validation_requires_a_bounded_current_lease() {
    let store = store();
    let snapshot = store
        .open_snapshot(
            /*now_unix_ms*/ 10,
            SnapshotOpenRequestV2 {
                request_id: id("snapshot:lease-boundaries"),
                scope_id: id("scope:store"),
                purpose_id: id("purpose:memory"),
                minimum_memory_frontier: store.snapshot_key().vector.memory_ledger_frontier,
                minimum_tombstone_frontier: store.snapshot_key().vector.tombstone_frontier,
                authority_epoch: 1,
                deadline_unix_ms: 100,
                lease_duration_ms: 10,
            },
        )
        .expect("valid baseline snapshot");

    for (opened, expires, now, accepted) in snapshot_lease_validation_cases() {
        let mut candidate = snapshot.clone();
        candidate.opened_at_unix_ms = opened;
        candidate.lease_expires_unix_ms = expires;
        candidate.receipt_digest = candidate.compute_receipt_digest();
        let expected = if accepted {
            Ok(())
        } else {
            Err(CognitiveStoreV2Error::SnapshotLeaseExpired)
        };
        assert_eq!(
            candidate.validate(now),
            expected,
            "lease {opened}..{expires} at {now}"
        );
    }
}

#[test]
fn snapshot_page_validation_requires_a_bounded_current_lease() {
    let store = store();
    let page = store
        .open_snapshot_page(
            /*now_unix_ms*/ 10,
            page_request(
                &store,
                "page:lease-boundaries",
                /*after*/ None,
                /*maximum_records*/ 1,
            ),
        )
        .expect("valid baseline page");

    for (opened, expires, now, accepted) in snapshot_lease_validation_cases() {
        let mut candidate = page.clone();
        candidate.opened_at_unix_ms = opened;
        candidate.lease_expires_unix_ms = expires;
        candidate.page_digest = candidate.compute_page_digest();
        let expected = if accepted {
            Ok(())
        } else {
            Err(CognitiveStoreV2Error::SnapshotLeaseExpired)
        };
        assert_eq!(
            candidate.validate(now),
            expected,
            "lease {opened}..{expires} at {now}"
        );
    }
}
