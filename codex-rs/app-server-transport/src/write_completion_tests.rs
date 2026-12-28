use super::OutgoingWriteTracker;
use pretty_assertions::assert_eq;
use std::task::Poll;
use tokio::sync::oneshot;

#[tokio::test(flavor = "current_thread")]
async fn physical_completion_notifies_original_caller_and_drain_without_a_relay_hop() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let completion = tracker.track(Some(requested_tx));
    let mut drain = Box::pin(tracker.wait_for_all_writes());
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Pending);
    assert_eq!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Empty)
    );

    completion.send(()).expect("original caller is retained");
    assert_eq!(requested_rx.try_recv(), Ok(()));
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Ready(true));
}

#[tokio::test(flavor = "current_thread")]
async fn last_success_cannot_hide_an_earlier_dropped_write() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let first = tracker.track(Some(requested_tx));
    let last = tracker.track(/*requested*/ None);
    drop(first);
    last.send(()).expect("complete actual later write");
    assert_eq!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Closed)
    );
    assert!(!tracker.wait_for_all_writes().await);
}

#[tokio::test(flavor = "current_thread")]
async fn removing_connection_tracking_does_not_cancel_original_write_acknowledgement() {
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let completion = {
        let tracker = OutgoingWriteTracker::default();
        tracker.track(Some(requested_tx))
    };
    completion
        .send(())
        .expect("writer still owns original completion");
    assert_eq!(requested_rx.try_recv(), Ok(()));
}

#[tokio::test(flavor = "current_thread")]
async fn caller_cancellation_does_not_misreport_physical_write_failure() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, requested_rx) = oneshot::channel();
    let completion = tracker.track(Some(requested_tx));
    drop(requested_rx);
    assert!(completion.send(()).is_err());
    assert!(tracker.wait_for_all_writes().await);
}

#[tokio::test(flavor = "current_thread")]
async fn dropping_the_actual_write_wakes_drain_and_never_acknowledges_the_caller() {
    let tracker = OutgoingWriteTracker::default();
    let (requested_tx, mut requested_rx) = oneshot::channel();
    let completion = tracker.track(Some(requested_tx));
    let mut drain = Box::pin(tracker.wait_for_all_writes());
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Pending);
    drop(completion);
    assert_eq!(
        requested_rx.try_recv(),
        Err(oneshot::error::TryRecvError::Closed)
    );
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Ready(false));
}

#[tokio::test(flavor = "current_thread")]
async fn every_inflight_write_must_settle_even_if_the_last_one_is_already_done() {
    let tracker = OutgoingWriteTracker::default();
    let first = tracker.track(/*requested*/ None);
    let last = tracker.track(/*requested*/ None);
    let mut drain = Box::pin(tracker.wait_for_all_writes());
    last.send(()).expect("later write completes first");
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Pending);
    first.send(()).expect("original earlier write completes");
    assert_eq!(futures::poll!(drain.as_mut()), Poll::Ready(true));
}
