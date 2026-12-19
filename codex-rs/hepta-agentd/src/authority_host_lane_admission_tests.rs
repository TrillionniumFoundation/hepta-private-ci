use super::*;
use std::time::Duration;

#[test]
fn an_active_checkpoint_connection_rejects_a_second_worker_without_queuing() {
    let admission = LaneAdmission::new();
    let end = Instant::now() + Duration::from_secs(/*secs*/ 30);
    let first = admission.enter(HostAuthorityLane::Checkpoint, end).unwrap();
    std::thread::scope(|scope| {
        let second = scope.spawn(|| admission.enter(HostAuthorityLane::Checkpoint, end).is_err());
        assert!(second.join().unwrap());
    });
    // The five original lanes remain independently serviceable.
    for lane in [
        HostAuthorityLane::Observation,
        HostAuthorityLane::Issuer,
        HostAuthorityLane::DeviceConsumerFrontier,
        HostAuthorityLane::NotesConsumerFrontier,
    ] {
        drop(admission.enter(lane, end).unwrap());
    }
    drop(first);
    drop(admission.enter(HostAuthorityLane::Checkpoint, end).unwrap());
}

#[test]
fn elapsed_worker_end_does_not_acquire_or_renew_the_original_lane() {
    let admission = LaneAdmission::new();
    let elapsed = Instant::now();
    assert!(matches!(
        admission.enter(HostAuthorityLane::Checkpoint, elapsed),
        Err(HostIssuerTransportError::DeadlineElapsed)
    ));
    drop(
        admission
            .enter(
                HostAuthorityLane::Checkpoint,
                Instant::now() + Duration::from_secs(/*secs*/ 30),
            )
            .unwrap(),
    );
}

#[test]
fn a_panicked_lane_owner_is_not_silently_replaced() {
    let admission = LaneAdmission::new();
    let end = Instant::now() + Duration::from_secs(/*secs*/ 30);
    assert!(
        std::panic::catch_unwind(|| {
            let _owner = admission.enter(HostAuthorityLane::Checkpoint, end).unwrap();
            panic!("actual lane owner panic");
        })
        .is_err()
    );
    assert!(matches!(
        admission.enter(HostAuthorityLane::Checkpoint, end),
        Err(HostIssuerTransportError::Unavailable)
    ));
    drop(
        admission
            .enter(HostAuthorityLane::Observation, end)
            .unwrap(),
    );
}
