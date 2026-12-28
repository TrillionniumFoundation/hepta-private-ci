use pretty_assertions::assert_eq;

use super::*;

#[test]
fn saturation_rejects_before_delivery_and_recovers_capacity() {
    let (sender, mut receiver) = channel(2).unwrap();
    sender.send(1).unwrap();
    sender.send(2).unwrap();
    assert_eq!(sender.send(3), Err(SendError::Full));
    let metrics = sender.metrics().unwrap();
    assert_eq!(metrics.depth, 2);
    assert_eq!(metrics.high_water, 2);
    assert_eq!(metrics.rejected_full, 1);
    assert!(metrics.last_enqueue_unix_ms.is_some());
    assert_eq!(receiver.blocking_recv(), Some(1));
    sender.send(4).unwrap();
    assert_eq!(receiver.blocking_recv(), Some(2));
    assert_eq!(receiver.blocking_recv(), Some(4));
    assert_eq!(sender.metrics().unwrap().depth, 0);
}

#[test]
fn shutdown_is_admitted_when_full_and_fences_every_clone() {
    let (sender, mut receiver) = channel(1).unwrap();
    let clone = sender.clone();
    sender.send(1).unwrap();
    sender.seal_and_send(9).unwrap();
    assert_eq!(clone.send(2), Err(SendError::Closed));
    assert_eq!(clone.seal_and_send(10), Err(SendError::Closed));
    assert_eq!(receiver.blocking_recv(), Some(1));
    assert_eq!(receiver.blocking_recv(), Some(9));
    assert!(!sender.metrics().unwrap().accepting);
    assert_eq!(sender.metrics().unwrap().depth, 0);
}

#[test]
fn disconnected_receiver_never_looks_like_overload() {
    let (sender, receiver) = channel(1).unwrap();
    drop(receiver);
    assert_eq!(sender.send(1), Err(SendError::Closed));
    assert!(!sender.metrics().unwrap().accepting);
    assert_eq!(sender.metrics().unwrap().rejected_full, 0);
    assert!(channel::<u8>(0).is_none());
    assert!(channel::<u8>(MAX_QUEUE_CAPACITY + 1).is_none());
}

#[test]
fn more_than_one_hundred_thousand_mailbox_lifecycles_remain_bounded() {
    let (sender, mut receiver) = channel(4).unwrap();
    for sequence in 0..100_001 {
        sender.send(sequence).unwrap();
        assert_eq!(receiver.blocking_recv(), Some(sequence));
    }
    let metrics = sender.metrics().unwrap();
    assert_eq!(metrics.depth, 0);
    assert_eq!(metrics.high_water, 1);
    assert_eq!(metrics.rejected_full, 0);
}
