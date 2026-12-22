use std::sync::Arc;
use std::sync::atomic::AtomicU64;
use std::sync::atomic::Ordering;

use codex_hepta_contracts::AuthorityClock;
use codex_hepta_contracts::AuthorityTrustError;
use pretty_assertions::assert_eq;

use super::*;

#[derive(Debug)]
struct ManualClock(AtomicU64);

impl ManualClock {
    fn new(now_ms: u64) -> Self {
        Self(AtomicU64::new(now_ms))
    }

    fn set(&self, now_ms: u64) {
        self.0.store(now_ms, Ordering::SeqCst);
    }
}

impl AuthorityClock for ManualClock {
    fn now_unix_ms(&self) -> Result<u64, AuthorityTrustError> {
        Ok(self.0.load(Ordering::SeqCst))
    }
}

fn host(generation: u64) -> HostObservation {
    HostObservation {
        host_id: "host.1".to_string(),
        failure_domain_id: "rack.1".to_string(),
        generation,
        observed_at_ms: 100,
        valid_until_ms: 1_000_000,
        capacity: ResourceVectorV1::physical(
            /*cpu_millis*/ 20_000_000,
            /*memory_bytes*/ 1 << 40,
            /*accelerator_millis*/ 0,
        ),
    }
}

fn grant(id: &str, cpu_millis: u64, expires_at_ms: u64) -> AllocationGrant {
    AllocationGrant {
        allocation_id: id.to_string(),
        request_id: format!("request.{id}"),
        principal_id: "principal.1".to_string(),
        host_id: "host.1".to_string(),
        failure_domain_id: "rack.1".to_string(),
        host_generation: 1,
        authority_epoch: 3,
        lease_generation: 1,
        expires_at_ms,
        resources: ResourceVectorV1::physical(
            cpu_millis, /*memory_bytes*/ 1_024, /*accelerator_millis*/ 0,
        ),
        semantic_digest: "1".repeat(64),
        revoked: false,
    }
}

fn ledger(now_ms: u64) -> (LeaseLedger, Arc<ManualClock>) {
    let clock = Arc::new(ManualClock::new(now_ms));
    (LeaseLedger::with_clock(clock.clone()), clock)
}

#[test]
fn conserves_capacity_and_reuses_identical_grant() {
    let (mut ledger, _) = ledger(/*now_ms*/ 200);
    ledger.admit_host(host(/*generation*/ 1)).expect("host");
    let first = grant("one", /*cpu_millis*/ 600, /*expires_at_ms*/ 800);
    let receipt = ledger.issue(first.clone()).expect("grant");
    assert_eq!(receipt.outcome, LeaseOutcome::Issued);
    assert_eq!(
        ledger.issue(first).expect("identical").outcome,
        LeaseOutcome::Unchanged
    );
    let mut constrained = host(/*generation*/ 2);
    constrained.capacity = ResourceVectorV1::physical(
        /*cpu_millis*/ 1_000, /*memory_bytes*/ 4_096, /*accelerator_millis*/ 0,
    );
    constrained.observed_at_ms = 200;
    ledger.admit_host(constrained).expect("new generation");
    let mut second = grant("two", /*cpu_millis*/ 1_001, /*expires_at_ms*/ 900);
    second.host_generation = 2;
    assert_eq!(ledger.issue(second), Err(Error::CapacityExceeded));
}

#[test]
fn renewal_and_revocation_are_generation_fenced() {
    let (mut ledger, _) = ledger(/*now_ms*/ 200);
    ledger.admit_host(host(/*generation*/ 1)).expect("host");
    ledger
        .issue(grant(
            "one", /*cpu_millis*/ 500, /*expires_at_ms*/ 800,
        ))
        .expect("grant");
    assert_eq!(
        ledger.renew_or_revoke(
            "one",
            /*expected_lease_generation*/ 2,
            /*authority_epoch*/ 3,
            &"1".repeat(64),
            LeaseDisposition::Revoke,
        ),
        Err(Error::StaleLease)
    );
    let revoked = ledger
        .renew_or_revoke(
            "one",
            /*expected_lease_generation*/ 1,
            /*authority_epoch*/ 3,
            &"1".repeat(64),
            LeaseDisposition::Revoke,
        )
        .expect("revoke");
    assert_eq!(
        revoked,
        LeaseReceipt {
            allocation_id: "one".to_string(),
            lease_generation: 2,
            expires_at_ms: 800,
            revoked: true,
            outcome: LeaseOutcome::Revoked,
            semantic_digest: "1".repeat(64),
        }
    );
    assert_eq!(
        ledger
            .renew_or_revoke(
                "one",
                /*expected_lease_generation*/ 2,
                /*authority_epoch*/ 3,
                &"1".repeat(64),
                LeaseDisposition::Revoke,
            )
            .expect("idempotent revoke")
            .outcome,
        LeaseOutcome::Unchanged
    );
}

#[test]
fn expired_history_never_consumes_active_grant_capacity() {
    let (mut ledger, clock) = ledger(/*now_ms*/ 200);
    ledger.admit_host(host(/*generation*/ 1)).expect("host");
    for index in 0..MAX_ACTIVE_GRANTS {
        ledger
            .issue(grant(
                &format!("lease-{index}"),
                /*cpu_millis*/ 1,
                /*expires_at_ms*/ 500,
            ))
            .expect("bounded active grant");
    }
    assert_eq!(ledger.metrics().active_grants, MAX_ACTIVE_GRANTS);
    clock.set(/*now_ms*/ 501);
    while ledger.metrics().active_grants > 0 {
        assert!(ledger.collect_expired().expect("expiry sweep") > 0);
    }
    assert_eq!(
        ledger.reserved_for_host("host.1"),
        ResourceVectorV1::default()
    );
    assert_eq!(
        ledger
            .issue(grant(
                "after-churn",
                /*cpu_millis*/ 1,
                /*expires_at_ms*/ 900
            ))
            .expect("new grant")
            .outcome,
        LeaseOutcome::Issued
    );
}

#[test]
fn newer_host_generation_fences_old_reservations() {
    let (mut ledger, clock) = ledger(/*now_ms*/ 200);
    ledger.admit_host(host(/*generation*/ 1)).expect("host");
    ledger
        .issue(grant(
            "old", /*cpu_millis*/ 500, /*expires_at_ms*/ 800,
        ))
        .expect("grant");
    clock.set(/*now_ms*/ 300);
    let mut next = host(/*generation*/ 2);
    next.observed_at_ms = 300;
    ledger.admit_host(next).expect("generation replacement");
    assert_eq!(ledger.get("old"), None);
    assert_eq!(
        ledger.history("old").map(|record| record.state),
        Some(LeaseHistoryState::HostGenerationFenced)
    );
    assert_eq!(
        ledger.reserved_for_host("host.1"),
        ResourceVectorV1::default()
    );
}

#[test]
fn owner_clock_rollback_fails_closed() {
    let (mut ledger, clock) = ledger(/*now_ms*/ 200);
    ledger.admit_host(host(/*generation*/ 1)).expect("host");
    clock.set(/*now_ms*/ 199);
    assert_eq!(ledger.collect_expired(), Err(Error::ClockRollback));
}

#[test]
fn generation_overflow_keeps_grant_capacity_and_original_expiry() {
    for (disposition, expected_error) in [
        (LeaseDisposition::Revoke, Error::ArithmeticOverflow),
        (
            LeaseDisposition::Renew { expires_at_ms: 900 },
            Error::InvalidGeneration,
        ),
    ] {
        let (mut ledger, clock) = ledger(/*now_ms*/ 200);
        ledger.admit_host(host(/*generation*/ 1)).expect("host");
        let mut original = grant(
            "max-generation",
            /*cpu_millis*/ 500,
            /*expires_at_ms*/ 800,
        );
        original.lease_generation = u64::MAX;
        ledger
            .issue(original.clone())
            .expect("accepted boundary grant");
        let before = ledger.metrics();
        assert_eq!(
            ledger
                .renew_or_revoke(
                    &original.allocation_id,
                    original.lease_generation,
                    original.authority_epoch,
                    &original.semantic_digest,
                    LeaseDisposition::Renew {
                        expires_at_ms: original.expires_at_ms
                    },
                )
                .expect("unchanged renewal remains idempotent")
                .outcome,
            LeaseOutcome::Unchanged,
        );
        assert_eq!(
            ledger.renew_or_revoke(
                &original.allocation_id,
                original.lease_generation,
                original.authority_epoch,
                &original.semantic_digest,
                disposition,
            ),
            Err(expected_error),
        );
        assert_eq!(ledger.get(&original.allocation_id), Some(&original));
        assert_eq!(
            ledger.reserved_for_host(&original.host_id),
            original.resources
        );
        assert_eq!(ledger.metrics(), before);
        assert_eq!(ledger.history(&original.allocation_id), None);
        clock.set(/*now_ms*/ 800);
        assert_eq!(ledger.collect_expired(), Ok(1));
        assert_eq!(ledger.get(&original.allocation_id), None);
        assert_eq!(
            ledger.reserved_for_host(&original.host_id),
            ResourceVectorV1::default()
        );
        assert_eq!(
            ledger
                .history(&original.allocation_id)
                .map(|record| record.state),
            Some(LeaseHistoryState::Expired),
        );
        assert_eq!(
            ledger
                .history(&original.allocation_id)
                .map(|record| &record.grant),
            Some(&original),
        );
    }
}
