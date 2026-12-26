//! Original rejected-admission clock regression assertions.
use pretty_assertions::assert_eq;

use super::*;

#[test]
fn rejected_future_admission_never_poisoned_monotonic_clock() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 10,
        intent(
            "original", "scope-a", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();

    let mut invalid_digest = intent(
        "invalid", "scope-b", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 2_000,
    );
    invalid_digest.feature_digest = Digest32::ZERO;
    assert_eq!(
        q.enqueue(/*now_ms*/ 1_000, invalid_digest),
        Err(SchedulerErrorV1::EmptyDigest)
    );

    // The rejected request is not a clock observation: time 11 remains valid.
    q.enqueue(
        /*now_ms*/ 11,
        intent(
            "accepted", "scope-b", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();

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

    // Neither the invalid feature nor the duplicate may advance the clock.
    assert_eq!(q.pending(), 2);
    assert!(q.poll(/*now_ms*/ 20).unwrap().batch.is_some());
}

#[test]
fn rejected_expired_request_does_not_fence_later_valid_admission() {
    let mut q = BoundedMicrobatchSchedulerV1::new(limits()).unwrap();
    q.enqueue(
        /*now_ms*/ 4,
        intent(
            "first", "one", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(
        q.enqueue(
            /*now_ms*/ 200,
            intent(
                "expired", "two", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100
            )
        ),
        Err(SchedulerErrorV1::Expired)
    );
    q.enqueue(
        /*now_ms*/ 5,
        intent(
            "second", "two", /*generation*/ 1, /*fence*/ 1, /*deadline*/ 100,
        ),
    )
    .unwrap();
    assert_eq!(q.pending(), 2);
    assert_eq!(q.poll(/*now_ms*/ 15).unwrap().pending, 1);
}
