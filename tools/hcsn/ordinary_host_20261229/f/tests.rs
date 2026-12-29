use super::*;
use tokio::sync::mpsc;
struct Item {
    _slot:tokio::sync::OwnedSemaphorePermit,
    id:u32,
}
fn make(id:u32)->impl FnOnce(tokio::sync::OwnedSemaphorePermit)->Item {
    move |_slot|Item{_slot,id}
}

#[test]
fn original_permit_send_does_not_report_missing_receiver(){
    let (tx,rx)=mpsc::channel(1);
    let reserved=tx.clone().try_reserve_owned().unwrap();
    assert!(!tx.is_closed());
    let (notify,mut observe)=tokio::sync::oneshot::channel::<()>();
    // Deterministic cut between the original is_closed check and send.
    drop(rx);
    let back=reserved.send(notify);
    assert!(back.is_closed());
    drop(tx);
    drop(back);
    assert!(matches!(observe.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Closed)));
}

#[test]
fn no_turn_enters_a_closed_mailbox_after_precommit_reservation(){
    for capacity in [1,2,128] {
        let (tx,rx)=TurnQueue::bounded(capacity);
        let reserved=tx.reserve().unwrap();
        assert!(!tx.is_closed());
        drop(rx);
        assert_eq!(tx.enqueue(reserved,make(1)),Err("native consumer closed before enqueue"));
        assert_eq!(tx.slots.available_permits(),capacity);
        assert!(tx.reserve().is_err());
    }
}

#[test]
fn reserved_or_queued_turn_owns_capacity_until_open_or_drop(){
    for capacity in [1,2,128] {
        let (tx,mut rx)=TurnQueue::bounded(capacity);
        let slots=(0..capacity).map(|_|tx.reserve().unwrap()).collect::<Vec<_>>();
        assert!(tx.reserve().is_err());
        for (n,slot) in slots.into_iter().enumerate() {
            tx.enqueue(slot,make(n as u32)).unwrap();
            assert!(tx.reserve().is_err());
        }
        for n in 0..capacity {
            let value=rx.try_recv().unwrap();
            assert_eq!(value.id,n as u32);
            assert_eq!(tx.slots.available_permits(),n);
            drop(value);
            assert_eq!(tx.slots.available_permits(),n+1);
        }
        assert!(rx.try_recv().is_err());
        let cancelled=tx.reserve().unwrap();
        drop(cancelled);
        assert_eq!(tx.slots.available_permits(),capacity);
    }
}

#[test]
fn accepted_is_not_durable_or_an_observation(){
    let (tx,rx)=TurnQueue::bounded(1);
    let slot=tx.reserve().unwrap();
    tx.enqueue(slot,make(1)).unwrap();
    assert!(tx.reserve().is_err());
    drop(rx);
    assert_eq!(tx.slots.available_permits(),1);
    assert!(tx.is_closed());
}
