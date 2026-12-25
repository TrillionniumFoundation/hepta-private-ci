use super::*;
use std::time::Instant;

fn id(s: &str) -> StableId {
    StableId::new(s).unwrap()
}
fn digest(s: &str) -> Digest32 {
    Digest32::of_bytes(s.as_bytes())
}
fn limits() -> MicrobatchLimitsV1 {
    MicrobatchLimitsV1 {
        max_pending: 16_384,
        max_batch_size: 4,
        max_lanes_per_poll: 64,
        max_wait_ms: 10,
    }
}
fn intent(
    request: &str,
    scope: &str,
    generation: u64,
    fence: u64,
    deadline: u64,
) -> InferenceIntentV1 {
    InferenceIntentV1 {
        request_id: id(request),
        key: MicrobatchKeyV1 {
            scope_id: id(scope),
            model_digest: digest("model"),
            generation: Generation::new(generation).unwrap(),
            route_fence: fence,
            authority_epoch: 1,
        },
        feature_digest: digest("feature"),
        shared_features: None,
        deadline_ms: deadline,
    }
}

#[test]
fn never_mix_scope_generation_or_fence() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "a", "scopeA", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "b", "scopeA", /*generation*/ 1, /*fence*/ 2, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "c", "scopeB", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "d", "scopeA", /*generation*/ 2, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    let mut got = BTreeSet::new();
    for _ in 0..4 {
        let batch = q.poll(/*now_ms*/ 11).unwrap().batch.unwrap();
        assert_eq!(batch.requests.len(), 1);
        assert_eq!(batch.requests[0].key, batch.key);
        assert_eq!(batch.authority, AuthorityPosture::DENY_ALL);
        got.insert(batch.requests[0].request_id.clone());
    }
    assert_eq!(got.len(), 4);
    assert_eq!(q.pending(), 0);
}

#[test]
fn immutable_payload_is_shared_without_vector_copy() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    let buffer = SharedFeatureBufferV1::from_vec(vec![0, 1 << 24]).unwrap();
    let mut request = intent(
        "payload", "scope", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
    );
    request.feature_digest = buffer.digest();
    request.shared_features = Some(buffer.clone());
    q.enqueue(/*now_ms*/ 1, request).unwrap();
    let plan = q.poll(/*now_ms*/ 11).unwrap().batch.unwrap();
    assert!(
        plan.requests[0]
            .shared_features
            .as_ref()
            .unwrap()
            .shares_allocation_with(&buffer)
    );
}

#[test]
fn rejected_future_admission_cannot_poison_scheduler_clock() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 10,
        intent(
            "original", "scope-a", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();

    let mut bad = intent(
        "bad", "scope-b", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 2_000,
    );
    bad.feature_digest = Digest32::ZERO;
    assert_eq!(
        q.enqueue(/*now_ms*/ 1_000, bad),
        Err(SchedulerErrorV1::EmptyDigest)
    );

    // A rejected far-future input must not block a legitimate timestamp.
    q.enqueue(
        /*now_ms*/ 11,
        intent(
            "accepted", "scope-b", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();

    // Duplicates and expiry also leave the last accepted clock intact.
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 999,
            intent(
                "accepted", "scope-b", /*generation*/ 1, /*fence*/ 1,
                /*deadline*/ 2_000
            )
        ),
        Err(SchedulerErrorV1::DuplicateRequest)
    );
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 200,
            intent(
                "expired", "scope-b", /*generation*/ 1, /*fence*/ 1,
                /*deadline*/ 100
            )
        ),
        Err(SchedulerErrorV1::Expired)
    );
    assert_eq!(q.pending(), 2);
    assert!(
        q.poll_physically_compatible(/*now_ms*/ 20)
            .unwrap()
            .batch
            .is_some()
    );
}

#[test]
fn rejected_future_capacity_does_not_advance_clock() {
    let mut conf = limits();
    conf.max_pending = 1;
    conf.max_batch_size = 1;
    let mut q = BoundedMicrobatchSchedulerV1::new(conf).unwrap();
    q.enqueue(
        /*now_ms*/ 4,
        intent(
            "first", "one", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 300,
            intent(
                "rejected", "two", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 500
            )
        ),
        Err(SchedulerErrorV1::Capacity)
    );
    // Drain at a normally increasing timestamp after rejected admission.
    assert!(q.poll(/*now_ms*/ 15).unwrap().batch.is_some());
    q.enqueue(
        /*now_ms*/ 16,
        intent(
            "later", "two", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
}

#[test]
fn capacity_duplicate_and_expired_fail_closed() {
    let mut conf = limits();
    conf.max_pending = 1;
    conf.max_batch_size = 1;
    let mut q = BoundedMicrobatchSchedulerV1::new(conf).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "a", "one", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 50,
        ),
    )
    .unwrap();
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 1,
            intent(
                "a", "one", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 50
            )
        ),
        Err(SchedulerErrorV1::DuplicateRequest)
    );
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 1,
            intent(
                "b", "two", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 50
            )
        ),
        Err(SchedulerErrorV1::Capacity)
    );
    let p = q.poll(/*now_ms*/ 51).unwrap();
    assert_eq!(p.expired_request_ids, vec![id("a")]);
    assert!(p.batch.is_none());
    assert_eq!(q.pending(), 0);
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 50,
            intent(
                "x", "s", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100
            )
        ),
        Err(SchedulerErrorV1::ClockRegressed)
    );
}

#[test]
fn cutover_drops_only_stale_scope() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "old", "scope", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "new", "scope", /*generation*/ 2, /*fence*/ 2, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "other", "another", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(
        q.retain_scope_binding(
            &id("scope"),
            Generation::new(/*value*/ 2).unwrap(),
            /*route_fence*/ 2,
            /*authority_epoch*/ 1
        ),
        vec![id("old")]
    );
    assert_eq!(q.pending(), 2);
    assert_eq!(q.active_lanes(), 2);
}

#[test]
fn scope_fence_cutover_preserves_unrelated_4096_cell_lanes() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    for cell in 0..4096 {
        q.enqueue(
            /*now_ms*/ 1,
            intent(
                &format!("other-request-{cell}"),
                &format!("other-scope-{cell}"),
                /*generation*/ 1,
                /*fence*/ 1,
                /*deadline*/ 100,
            ),
        )
        .unwrap();
    }
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "target-old",
            "target-scope",
            /*generation*/ 1,
            /*fence*/ 1,
            /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "target-new",
            "target-scope",
            /*generation*/ 2,
            /*fence*/ 2,
            /*deadline*/ 100,
        ),
    )
    .unwrap();

    assert_eq!(q.scope_lanes.len(), 4097);
    assert_eq!(q.scope_lanes.get(&id("target-scope")).unwrap().len(), 2);
    assert_eq!(
        q.retain_scope_binding(
            &id("target-scope"),
            Generation::new(/*value*/ 2).unwrap(),
            /*route_fence*/ 2,
            /*authority_epoch*/ 1
        ),
        vec![id("target-old")]
    );
    assert_eq!(q.scope_lanes.get(&id("target-scope")).unwrap().len(), 1);
    assert_eq!(q.scope_lanes.len(), 4097);
    assert_eq!(q.pending(), 4097);
    assert_eq!(q.active_lanes(), 4097);
    assert!(q.queued_ids.contains(&id("target-new")));
    assert!(!q.queued_ids.contains(&id("target-old")));

    // No inherited authority: the replacement lane retains its own key.
    let mut found_replacement = false;
    while q.pending() != 0 {
        let batch = q.poll(/*now_ms*/ 11).unwrap().batch.unwrap();
        for request in batch.requests {
            if request.request_id == id("target-new") {
                assert_eq!(
                    request.key.generation,
                    Generation::new(/*value*/ 2).unwrap()
                );
                assert_eq!(request.key.route_fence, 2);
                found_replacement = true;
            }
            assert_ne!(request.request_id, id("target-old"));
        }
    }
    assert!(found_replacement);
    assert!(q.scope_lanes.is_empty());
    assert!(q.physical_lanes.is_empty());
}

#[test]
fn cutover_only_churn_bounds_lazy_round_robin_tickets() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    for round in 0..512_u64 {
        let scope = format!("retired-scope-{round}");
        let now = 10 + round;
        q.enqueue(
            now,
            intent(
                &format!("retired-request-{round}"),
                &scope,
                /*generation*/ 1,
                /*fence*/ 1,
                now + 100,
            ),
        )
        .unwrap();
        assert_eq!(
            q.retain_scope_binding(
                &id(&scope),
                Generation::new(/*value*/ 2).unwrap(),
                /*route_fence*/ 2,
                /*authority_epoch*/ 1
            ),
            vec![id(&format!("retired-request-{round}"))]
        );
        assert_eq!(q.pending(), 0);
        assert!(q.scope_lanes.is_empty());
        assert!(q.physical_lanes.is_empty());
        assert!(q.round_robin.len() <= q.limits.max_batch_size);
        assert_eq!(q.round_robin.len(), q.round_robin_members.len());
    }

    q.enqueue(
        /*now_ms*/ 522,
        intent(
            "healthy",
            "active-scope",
            /*generation*/ 1,
            /*fence*/ 1,
            /*deadline*/ 600,
        ),
    )
    .unwrap();
    let result = q.poll(/*now_ms*/ 532).unwrap();
    assert_eq!(result.batch.unwrap().requests[0].request_id, id("healthy"));
    assert_eq!(q.pending(), 0);
}

#[test]
fn compatible_scope_lanes_coalesce_without_erasing_original_authority() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "a", "scopeA", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "b", "scopeB", /*generation*/ 1, /*fence*/ 8, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "c", "scopeC", /*generation*/ 1, /*fence*/ 19, /*deadline*/ 100,
        ),
    )
    .unwrap();
    let batch = q
        .poll_physically_compatible(/*now_ms*/ 11)
        .unwrap()
        .batch
        .unwrap();
    assert_eq!(batch.requests.len(), 3);
    assert_eq!(batch.requests[0].key.scope_id, id("scopeA"));
    assert_eq!(batch.requests[1].key.scope_id, id("scopeB"));
    assert_eq!(batch.requests[2].key.scope_id, id("scopeC"));
    assert_eq!(batch.requests[1].key.route_fence, 8);
    assert_eq!(batch.requests[2].key.route_fence, 19);
    assert_eq!(batch.authority, AuthorityPosture::DENY_ALL);
    assert_eq!(q.pending(), 0);
}

#[test]
fn coalescing_cannot_mix_backend_generation_or_epoch() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "a", "scopeA", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "generation",
            "scopeB",
            /*generation*/ 2,
            /*fence*/ 1,
            /*deadline*/ 100,
        ),
    )
    .unwrap();
    let mut changed_epoch = intent(
        "epoch", "scopeC", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
    );
    changed_epoch.key.authority_epoch = 2;
    q.enqueue(/*now_ms*/ 1, changed_epoch).unwrap();
    let mut changed_model = intent(
        "model", "scopeD", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
    );
    changed_model.key.model_digest = digest("different-model");
    q.enqueue(/*now_ms*/ 1, changed_model).unwrap();
    let batch = q
        .poll_physically_compatible(/*now_ms*/ 11)
        .unwrap()
        .batch
        .unwrap();
    assert_eq!(batch.requests.len(), 1);
    assert_eq!(q.pending(), 3);
    for _ in 0..3 {
        let next = q
            .poll_physically_compatible(/*now_ms*/ 11)
            .unwrap()
            .batch
            .unwrap();
        assert_eq!(next.requests.len(), 1);
    }
    assert_eq!(q.pending(), 0);
}

#[test]
fn compatible_coalescing_respects_global_scan_and_batch_limits() {
    let mut config = limits();
    config.max_lanes_per_poll = 2;
    config.max_batch_size = 2;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();
    for number in 0..4 {
        q.enqueue(
            /*now_ms*/ 1,
            intent(
                &format!("request-{number}"),
                &format!("scope-{number}"),
                /*generation*/ 1,
                /*fence*/ 1,
                /*deadline*/ 100,
            ),
        )
        .unwrap();
    }
    let first = q.poll_physically_compatible(/*now_ms*/ 11).unwrap();
    assert_eq!(first.scanned_lanes, 2);
    assert_eq!(first.batch.unwrap().requests.len(), 2);
    assert_eq!(first.pending, 2);
    let second = q.poll_physically_compatible(/*now_ms*/ 11).unwrap();
    assert_eq!(second.batch.unwrap().requests.len(), 2);
    assert_eq!(second.pending, 0);
}

#[test]
fn affinity_index_fills_batch_without_scanning_unrelated_scopes() {
    let mut config = limits();
    config.max_lanes_per_poll = 2;
    config.max_batch_size = 2;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "first", "a-first", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    let mut unrelated = intent(
        "other",
        "b-unrelated",
        /*generation*/ 1,
        /*fence*/ 1,
        /*deadline*/ 100,
    );
    unrelated.key.model_digest = digest("different-model");
    q.enqueue(/*now_ms*/ 1, unrelated).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "compatible",
            "z-compatible",
            /*generation*/ 1,
            /*fence*/ 99,
            /*deadline*/ 100,
        ),
    )
    .unwrap();

    let result = q.poll_physically_compatible(/*now_ms*/ 11).unwrap();
    assert_eq!(result.scanned_lanes, 2);
    assert_eq!(result.pending, 1);
    let batch = result.batch.unwrap();
    assert_eq!(batch.requests.len(), 2);
    assert_eq!(batch.requests[0].request_id, id("first"));
    assert_eq!(batch.requests[1].request_id, id("compatible"));
    assert_eq!(batch.requests[1].key.route_fence, 99);
    let other = q
        .poll_physically_compatible(/*now_ms*/ 11)
        .unwrap()
        .batch
        .unwrap();
    assert_eq!(other.requests[0].request_id, id("other"));
    assert_eq!(q.pending(), 0);
    assert_eq!(q.active_lanes(), 0);
    assert!(q.physical_lanes.is_empty());
    assert!(q.scope_lanes.is_empty());
}

#[test]
fn physical_affinity_index_cleans_up_after_expiry_and_cutover() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "expired", "scope-a", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 5,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "fenced", "scope-b", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "live", "scope-c", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(
        q.retain_scope_binding(
            &id("scope-b"),
            Generation::new(/*value*/ 2).unwrap(),
            /*route_fence*/ 1,
            /*authority_epoch*/ 1
        ),
        vec![id("fenced")]
    );
    let result = q.poll_physically_compatible(/*now_ms*/ 11).unwrap();
    assert_eq!(result.expired_request_ids, vec![id("expired")]);
    assert_eq!(result.batch.unwrap().requests[0].request_id, id("live"));
    assert_eq!(q.pending(), 0);
    assert!(q.physical_lanes.is_empty());
    assert!(q.scope_lanes.is_empty());
}

#[test]
fn stale_coalesced_slots_do_not_defer_a_ready_scope_behind_a_cold_scope() {
    let mut config = limits();
    config.max_batch_size = 4;
    config.max_lanes_per_poll = 4;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();

    // One native batch consumes four compatible scopes but leaves three
    // round-robin slots. The next poll must skip those without charging its
    // active-lane scan budget or skipping a later deadline-due request.
    for (request, scope) in [
        ("first", "scope-a"),
        ("coalesced-b", "scope-b"),
        ("coalesced-c", "scope-c"),
        ("coalesced-d", "scope-d"),
    ] {
        q.enqueue(
            /*now_ms*/ 1,
            intent(
                request, scope, /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
            ),
        )
        .unwrap();
    }
    let first = q.poll_physically_compatible(/*now_ms*/ 11).unwrap();
    assert_eq!(first.batch.unwrap().requests.len(), 4);
    assert_eq!(q.pending(), 0);
    assert_eq!(q.round_robin.len(), 3);

    // The first live scope is not ready; the second is deadline-due.
    q.enqueue(
        /*now_ms*/ 12,
        intent(
            "not-due", "scope-e", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 500,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 12,
        intent(
            "due", "scope-f", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 20,
        ),
    )
    .unwrap();
    let next = q.poll(/*now_ms*/ 13).unwrap();
    assert_eq!(next.scanned_lanes, 2);
    let batch = next.batch.expect("ready scope behind stale slots");
    assert_eq!(batch.requests.len(), 1);
    assert_eq!(batch.requests[0].request_id, id("due"));
    assert_eq!(next.pending, 1);
    assert_eq!(q.pending(), 1);
}

#[test]
fn coalesced_scope_reuses_its_stale_round_robin_slot_on_readmission() {
    let mut config = limits();
    config.max_batch_size = 2;
    config.max_lanes_per_poll = 2;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();

    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "first", "scope-a", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    q.enqueue(
        /*now_ms*/ 1,
        intent(
            "coalesced",
            "scope-b",
            /*generation*/ 1,
            /*fence*/ 2,
            /*deadline*/ 100,
        ),
    )
    .unwrap();
    let first = q
        .poll_physically_compatible(/*now_ms*/ 11)
        .unwrap()
        .batch
        .unwrap();
    assert_eq!(first.requests.len(), 2);
    assert_eq!(q.pending(), 0);
    // scope-b was consumed by the affinity index, so it still has exactly
    // one unvisited round-robin slot until the next ordinary poll.
    assert_eq!(q.round_robin.len(), 1);
    assert_eq!(q.round_robin_members.len(), 1);

    q.enqueue(
        /*now_ms*/ 12,
        intent(
            "readmitted",
            "scope-b",
            /*generation*/ 1,
            /*fence*/ 2,
            /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(q.active_lanes(), 1);
    assert_eq!(q.round_robin.len(), 1);
    assert_eq!(q.round_robin_members.len(), 1);
    let second = q
        .poll_physically_compatible(/*now_ms*/ 22)
        .unwrap()
        .batch
        .unwrap();
    assert_eq!(second.requests.len(), 1);
    assert_eq!(second.requests[0].request_id, id("readmitted"));
    assert_eq!(q.pending(), 0);
    assert!(q.round_robin_members.is_empty());
}

#[test]
fn repeated_cross_scope_coalescing_never_accumulates_duplicate_queue_slots() {
    let mut config = limits();
    config.max_batch_size = 2;
    config.max_lanes_per_poll = 2;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();

    for round in 0..128_u64 {
        let now = 1 + round * 20;
        q.enqueue(
            now,
            intent(
                &format!("a-{round}"),
                "scope-a",
                /*generation*/ 1,
                /*fence*/ 1,
                now + 100,
            ),
        )
        .unwrap();
        q.enqueue(
            now,
            intent(
                &format!("b-{round}"),
                "scope-b",
                /*generation*/ 1,
                /*fence*/ 2,
                now + 100,
            ),
        )
        .unwrap();
        let result = q.poll_physically_compatible(now + 10).unwrap();
        assert_eq!(result.batch.unwrap().requests.len(), 2);
        assert_eq!(q.pending(), 0);
        assert!(q.round_robin.len() <= 1);
        assert_eq!(q.round_robin_members.len(), q.round_robin.len());
        assert!(q.scope_lanes.is_empty());
    }
}

// Opt-in source benchmark: not hardware acceptance, report raw durations.
#[test]
#[ignore = "run with --ignored --nocapture on deployment hardware"]
fn benchmark_64_256_1024_4096_scopes() {
    for scopes in [64, 256, 1024, 4096] {
        let conf = MicrobatchLimitsV1 {
            max_pending: 16_384,
            max_batch_size: 4,
            max_lanes_per_poll: 64,
            max_wait_ms: 10,
        };
        let mut q = BoundedMicrobatchSchedulerV1::new(conf).unwrap();
        let start = Instant::now();
        for i in 0..scopes {
            let name = format!("scope{i}");
            q.enqueue(
                /*now_ms*/ 1,
                intent(
                    &format!("req{i}"),
                    &name,
                    /*generation*/ 1,
                    /*fence*/ 1,
                    /*deadline*/ 1000,
                ),
            )
            .unwrap();
        }
        let admission = start.elapsed();
        let start = Instant::now();
        let mut count = 0;
        while q.pending() != 0 {
            if let Some(batch) = q.poll(/*now_ms*/ 20).unwrap().batch {
                count += batch.requests.len();
            }
        }
        assert_eq!(count, scopes);
        eprintln!(
            "scopes={scopes} admission_us={} drain_us={}",
            admission.as_micros(),
            start.elapsed().as_micros()
        );
    }
}

#[path = "microbatch_original_clock_tests.rs"]
mod original_clock;

#[test]
fn stale_coalesced_slots_cannot_hide_an_urgent_request() {
    let mut config = limits();
    config.max_batch_size = 4;
    config.max_lanes_per_poll = 4;
    config.max_wait_ms = 100;
    let mut q = BoundedMicrobatchSchedulerV1::new(config).unwrap();

    // The first native batch consumes four physical lanes, leaving three
    // stale round-robin slots ahead of two still-live scopes.
    for number in 0..4 {
        q.enqueue(
            1,
            intent(
                &format!("coalesced-{number}"),
                &format!("a-{number}"),
                1,
                1,
                50,
            ),
        )
        .unwrap();
    }
    let mut waiting = intent("waiting", "b-waiting", 1, 1, 1_000);
    waiting.key.model_digest = digest("unrelated-model");
    q.enqueue(1, waiting).unwrap();
    q.enqueue(1, intent("urgent", "c-urgent", 1, 1, 2)).unwrap();

    let first = q.poll_physically_compatible(1).unwrap();
    assert_eq!(first.scanned_lanes, 4);
    assert_eq!(first.batch.unwrap().requests.len(), 4);
    assert_eq!(q.round_robin.len(), 5);

    // Three stale slots do not use up the four-live-lane scan budget.
    // The not-yet-ready scope must not hide an urgent later scope.
    let second = q.poll_physically_compatible(1).unwrap();
    assert_eq!(second.scanned_lanes, 2);
    let ready = second.batch.expect("urgent request must be observed");
    assert_eq!(ready.requests[0].request_id, id("urgent"));
    assert_eq!(q.pending(), 1);

    let last = q.poll(101).unwrap().batch.unwrap();
    assert_eq!(last.requests[0].request_id, id("waiting"));
    assert_eq!(q.pending(), 0);
}
