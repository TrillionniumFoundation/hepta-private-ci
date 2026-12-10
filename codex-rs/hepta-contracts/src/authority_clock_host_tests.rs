use super::*;
use pretty_assertions::assert_eq;
use std::sync::atomic::AtomicBool;
use std::sync::atomic::Ordering;

const OWNER: &str = "operator-clock-epoch-1";

#[derive(Default)]
struct MemoryFrontier {
    head: Mutex<u64>,
    commit_then_fail: AtomicBool,
}

impl AuthorityFrontierStore<u64> for MemoryFrontier {
    fn load(&self, owner_id: &str) -> Result<u64, AuthorityTrustError> {
        assert_eq!(owner_id, OWNER);
        Ok(*self.head.lock().unwrap())
    }

    fn compare_and_set(
        &self,
        owner_id: &str,
        expected: &u64,
        next: &u64,
    ) -> Result<(), AuthorityTrustError> {
        assert_eq!(owner_id, OWNER);
        let mut head = self.head.lock().unwrap();
        if *head != *expected {
            return Err(AuthorityTrustError::Conflict);
        }
        *head = *next;
        if self.commit_then_fail.load(Ordering::SeqCst) {
            return Err(AuthorityTrustError::Unavailable);
        }
        Ok(())
    }
}

fn policy() -> HostAuthorityClockPolicyV1 {
    HostAuthorityClockPolicyV1 {
        maximum_anchor_age: Duration::from_secs(600),
        maximum_wall_clock_skew: Duration::from_secs(2),
    }
}

fn projection() -> ClockProjection {
    ClockProjection {
        policy: policy(),
        anchor_unix_ms: 1_000_000,
        previous_elapsed: Duration::ZERO,
        acknowledged_unix_ms: 0,
        unavailable: false,
    }
}

fn sample(elapsed_ms: u64, wall_unix_ms: u64) -> ClockSample {
    ClockSample {
        elapsed: Some(Duration::from_millis(elapsed_ms)),
        wall_unix_ms: Ok(wall_unix_ms),
    }
}

#[test]
fn actual_host_clock_acknowledges_monotonic_time_and_retained_restart_floor() {
    let frontier = Arc::new(MemoryFrontier::default());
    let clock =
        HostAnchoredAuthorityClockV1::from_host(OWNER.to_owned(), policy(), frontier.clone())
            .unwrap();
    let first = clock.now_unix_ms().unwrap();
    let second = clock.now_unix_ms().unwrap();
    assert!(second >= first);
    assert_eq!(frontier.load(OWNER), Ok(second));
    drop(clock);
    let resumed =
        HostAnchoredAuthorityClockV1::from_host(OWNER.to_owned(), policy(), frontier.clone())
            .unwrap();
    assert!(resumed.now_unix_ms().unwrap() >= second);
    drop(resumed);
    *frontier.head.lock().unwrap() = u64::MAX;
    assert!(matches!(
        HostAnchoredAuthorityClockV1::from_host(OWNER.to_owned(), policy(), frontier),
        Err(AuthorityTrustError::Unavailable)
    ));
}

#[test]
fn expired_anchor_cannot_be_reanchored_by_later_valid_samples() {
    let frontier = MemoryFrontier::default();
    let mut projection = projection();
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 600_000, /*wall_unix_ms*/ 1_600_000)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(frontier.load(OWNER), Ok(0));
}

#[test]
fn wall_clock_jumps_in_both_directions_fence_the_original_clock() {
    for wall in [997_999, 1_002_001] {
        let frontier = MemoryFrontier::default();
        let mut projection = projection();
        assert_eq!(
            projection.observe(OWNER, &frontier, sample(/*elapsed_ms*/ 0, wall)),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(
            projection.observe(
                OWNER,
                &frontier,
                sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
            ),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(frontier.load(OWNER), Ok(0));
    }
}

#[test]
fn elapsed_regression_and_missing_clock_samples_do_not_return_time() {
    for bad in [
        sample(/*elapsed_ms*/ 9, /*wall_unix_ms*/ 1_000_009),
        ClockSample {
            elapsed: None,
            wall_unix_ms: Ok(1_000_010),
        },
        ClockSample {
            elapsed: Some(Duration::from_millis(11)),
            wall_unix_ms: Err(AuthorityTrustError::Unavailable),
        },
    ] {
        let frontier = MemoryFrontier::default();
        let mut projection = projection();
        assert_eq!(
            projection.observe(
                OWNER,
                &frontier,
                sample(/*elapsed_ms*/ 10, /*wall_unix_ms*/ 1_000_010)
            ),
            Ok(1_000_010)
        );
        assert_eq!(
            projection.observe(OWNER, &frontier, bad),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(frontier.load(OWNER), Ok(1_000_010));
    }
}

#[test]
fn unknown_durable_cas_is_never_retried_by_the_same_clock() {
    let frontier = MemoryFrontier::default();
    let mut projection = projection();
    frontier.commit_then_fail.store(true, Ordering::SeqCst);
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(frontier.load(OWNER), Ok(1_000_001));
    frontier.commit_then_fail.store(false, Ordering::SeqCst);
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 2, /*wall_unix_ms*/ 1_000_002)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(frontier.load(OWNER), Ok(1_000_001));
}

#[test]
fn delayed_durable_acknowledgment_is_not_returned_as_live_time() {
    for (elapsed, wall) in [(2_002, 1_002_002), (3_002, 1_000_001), (1_999, 999_000)] {
        let frontier = MemoryFrontier::default();
        let mut projection = projection();
        assert_eq!(
            projection.observe(
                OWNER,
                &frontier,
                sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
            ),
            Ok(1_000_001)
        );
        assert_eq!(
            projection.finish(sample(elapsed, wall)),
            Err(AuthorityTrustError::Unavailable)
        );
        assert_eq!(frontier.load(OWNER), Ok(1_000_001));
        assert_eq!(
            projection.observe(
                OWNER,
                &frontier,
                sample(/*elapsed_ms*/ 4_000, /*wall_unix_ms*/ 1_004_000)
            ),
            Err(AuthorityTrustError::Unavailable)
        );
    }
}

#[test]
fn same_millisecond_still_checks_original_frontier_ownership() {
    let frontier = MemoryFrontier::default();
    let mut projection = projection();
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
        ),
        Ok(1_000_001)
    );
    *frontier.head.lock().unwrap() = 1_000_002;
    assert_eq!(
        projection.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(frontier.load(OWNER), Ok(1_000_002));
}

#[test]
fn projection_overflow_and_persisted_future_floor_are_refused() {
    let frontier = MemoryFrontier::default();
    let mut overflow = projection();
    overflow.anchor_unix_ms = u64::MAX;
    assert_eq!(
        overflow.observe(OWNER, &frontier, sample(/*elapsed_ms*/ 1, u64::MAX)),
        Err(AuthorityTrustError::Unavailable)
    );
    let mut future = projection();
    future.acknowledged_unix_ms = 1_000_002;
    *frontier.head.lock().unwrap() = 1_000_002;
    assert_eq!(
        future.observe(
            OWNER,
            &frontier,
            sample(/*elapsed_ms*/ 1, /*wall_unix_ms*/ 1_000_001)
        ),
        Err(AuthorityTrustError::Unavailable)
    );
    assert_eq!(frontier.load(OWNER), Ok(1_000_002));
}

#[cfg(unix)]
#[test]
fn actual_host_clock_reopens_the_original_durable_file_floor() {
    use crate::FileAuthorityFrontierStoreV1;
    use std::fs::File;
    use std::fs::Permissions;
    use std::os::unix::fs::PermissionsExt;

    let directory = tempfile::tempdir().unwrap();
    std::fs::set_permissions(directory.path(), Permissions::from_mode(0o700)).unwrap();
    let frontier = Arc::new(
        FileAuthorityFrontierStoreV1::create(
            File::open(directory.path()).unwrap(),
            OWNER.to_owned(),
            /*initial*/ 0_u64,
        )
        .unwrap(),
    );
    let clock =
        HostAnchoredAuthorityClockV1::from_host(OWNER.to_owned(), policy(), frontier.clone())
            .unwrap();
    let previous = clock.now_unix_ms().unwrap();
    assert_eq!(frontier.load(OWNER), Ok(previous));
    drop(clock);
    drop(frontier);
    let reopened = Arc::new(
        FileAuthorityFrontierStoreV1::<u64>::open(
            File::open(directory.path()).unwrap(),
            OWNER.to_owned(),
        )
        .unwrap(),
    );
    assert_eq!(reopened.load(OWNER), Ok(previous));
    let resumed =
        HostAnchoredAuthorityClockV1::from_host(OWNER.to_owned(), policy(), reopened).unwrap();
    assert!(resumed.now_unix_ms().unwrap() >= previous);
}
