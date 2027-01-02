use std::cell::Cell;
use std::time::Duration;

use futures::StreamExt;
use futures::future::BoxFuture;
use futures::stream;
use pretty_assertions::assert_eq;
use tokio::time::Instant;

use super::MemoryFederationHostProfile;
use crate::MAX_PRODUCT_FEDERATION_PER_OWNER_BUDGET;

#[test]
fn owner_budget_can_narrow_but_not_exceed_total_or_architectural_limits() {
    let profile = MemoryFederationHostProfile::try_new(
        Duration::from_millis(250),
        /*max_owner_candidates*/ 2,
        /*max_admitted_peers*/ 2,
        /*discovery_concurrency*/ 1,
        /*attempt_concurrency*/ 1,
        /*revalidation_concurrency*/ 1,
    )
    .expect("profile");
    let narrowed = profile
        .with_per_owner_budget(Duration::from_millis(25))
        .expect("narrow owner limit");
    assert_eq!(narrowed.per_owner_budget(), Duration::from_millis(25));
    assert_eq!(narrowed.total_budget(), profile.total_budget());
    assert_eq!(narrowed.discovery_budget(), profile.discovery_budget());
    assert_eq!(
        narrowed.attempt_budget_floor(),
        profile.attempt_budget_floor()
    );
    for invalid in [
        Duration::ZERO,
        Duration::from_nanos(1),
        Duration::from_millis(251),
        MAX_PRODUCT_FEDERATION_PER_OWNER_BUDGET + Duration::from_millis(1),
    ] {
        assert!(profile.with_per_owner_budget(invalid).is_err());
    }
    let long_profile = MemoryFederationHostProfile::try_new(
        Duration::from_secs(20),
        /*max_owner_candidates*/ 2,
        /*max_admitted_peers*/ 2,
        /*discovery_concurrency*/ 1,
        /*attempt_concurrency*/ 1,
        /*revalidation_concurrency*/ 1,
    )
    .expect("long common horizon");
    assert_eq!(
        long_profile.per_owner_budget(),
        MAX_PRODUCT_FEDERATION_PER_OWNER_BUDGET
    );
    assert!(
        long_profile
            .with_per_owner_budget(Duration::from_secs(6))
            .is_err()
    );
}

#[tokio::test]
async fn one_pending_owner_releases_its_slot_before_the_common_phase_deadline() {
    let profile = MemoryFederationHostProfile::try_new(
        Duration::from_secs(20),
        /*max_owner_candidates*/ 2,
        /*max_admitted_peers*/ 2,
        /*discovery_concurrency*/ 1,
        /*attempt_concurrency*/ 1,
        /*revalidation_concurrency*/ 1,
    )
    .expect("profile")
    .with_per_owner_budget(Duration::from_millis(20))
    .expect("owner cap");
    let deadline = Instant::now() + profile.discovery_budget();
    let operations: Vec<BoxFuture<'static, u8>> =
        vec![Box::pin(std::future::pending()), Box::pin(async { 7 })];
    let discovery = stream::iter(operations)
        .enumerate()
        .map(|(index, operation)| async move {
            (
                index,
                profile
                    .bound_owner_operation(deadline, operation)
                    .await
                    .ok(),
            )
        })
        .buffer_unordered(profile.discovery_concurrency());
    let actual =
        super::super::collect_discovery_outcomes(discovery, /*expected_outcomes*/ 2, deadline)
            .await;
    assert_eq!(actual, (vec![(0, None), (1, Some(7))], 0));
}

#[tokio::test]
async fn an_expired_common_deadline_does_not_reset_for_a_queued_owner() {
    let profile = MemoryFederationHostProfile::default();
    let deadline = Instant::now();
    let result = tokio::time::timeout(
        Duration::from_secs(1),
        profile.bound_owner_operation(deadline, std::future::pending::<()>()),
    )
    .await
    .expect("the expired parent deadline must dominate the owner duration");
    assert!(result.is_err());
}

#[tokio::test]
async fn an_expired_common_deadline_rejects_a_ready_operation_without_polling_it() {
    let profile = MemoryFederationHostProfile::default();
    let polled = Cell::new(false);
    let result = profile
        .bound_owner_operation(Instant::now(), async {
            polled.set(true);
            7
        })
        .await;
    assert!(result.is_err());
    assert!(!polled.get());
}

#[tokio::test]
async fn a_ready_result_observed_after_the_owner_deadline_is_rejected() {
    let profile = MemoryFederationHostProfile::default()
        .with_per_owner_budget(Duration::from_millis(250))
        .expect("bounded owner");
    let completed = Cell::new(false);
    let result = profile
        .bound_owner_operation(Instant::now() + Duration::from_secs(2), async {
            // Deliberately complete in one non-yielding poll after the cap.
            // This validates rejection on return, not preemption of blocking IO.
            std::thread::sleep(Duration::from_millis(300));
            completed.set(true);
            7
        })
        .await;
    assert!(
        completed.get(),
        "the fixture must reach the return boundary"
    );
    assert!(result.is_err());
}

#[tokio::test]
async fn discovery_does_not_accept_ready_items_after_its_common_deadline() {
    let polled = Cell::new(false);
    let discovery = stream::iter([7, 8]).inspect(|_| polled.set(true));
    let actual = super::super::collect_discovery_outcomes(
        discovery,
        /*expected_outcomes*/ 2,
        Instant::now(),
    )
    .await;
    assert_eq!(actual, (Vec::<i32>::new(), 2));
    assert!(!polled.get());
}
