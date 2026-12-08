//! Storage-layer mechanics only; explicit native A/U is tested at the Host.
use super::*;
use std::sync::{Arc,mpsc};
use std::time::Duration;

#[tokio::test(flavor="multi_thread",worker_threads=2)]
async fn retained_actual_sql_writer_is_excluded_until_original_callback_returns() {
    let fixture=Fixture::new(30).await;let record=fixture.retain().await;let pin=record.pin().unwrap();
    let store=Arc::new(fixture.store);let other=store.clone();let owner=fixture.owner.clone();let usage=fixture.usage.clone();
    let runtime=tokio::runtime::Handle::current();let (entry_tx,entry_rx)=mpsc::channel();let (attempt_tx,attempt_rx)=mpsc::channel();
    let (done_tx,done_rx)=mpsc::channel();
    let writer=std::thread::spawn(move || {
        entry_rx.recv().unwrap();attempt_tx.send(()).unwrap();
        done_tx.send(runtime.block_on(other.revoke_shared_experience(&owner,&usage))).unwrap();
    });
    let actual=store.with_retained_replay_history_v1(&fixture.owner,&pin,SharedReplayConsumerBudgetV1 {
        maximum_content_bytes:1024*1024,maximum_elapsed_micros:5_000_000},|entry| {
        entry.check_current().unwrap();entry_tx.send(()).unwrap();attempt_rx.recv_timeout(Duration::from_secs(2)).unwrap();
        assert!(done_rx.recv_timeout(Duration::from_millis(100)).is_err());
        assert_eq!(entry.record().history(),record.history());
        71_u64
    }).await.unwrap();
    assert_eq!(actual.outcome,71);actual.source_postcheck.unwrap();actual.transaction_release.unwrap();
    done_rx.recv_timeout(Duration::from_secs(2)).unwrap().unwrap();writer.join().unwrap();
    assert!(store.inspect_retained_replay_history_v1(&fixture.owner,&pin).await.is_err());
    assert_eq!(store.read_citation(&fixture.owner,&record.history().id).await.unwrap(),*record.history());
}

#[tokio::test]
async fn retained_content_budget_and_wrong_pin_never_enter_callback() {
    let fixture=Fixture::new(30).await;let record=fixture.retain().await;let pin=record.pin().unwrap();
    let entered=std::cell::Cell::new(0usize);
    for (candidate,bytes) in [(pin.clone(),1),(RetainedReplayPinV1 {history_sha256:workspace("wrong.retained.H"),..pin},1024*1024)] {
        assert!(fixture.store.with_retained_replay_history_v1(&fixture.owner,&candidate,SharedReplayConsumerBudgetV1 {
            maximum_content_bytes:bytes,maximum_elapsed_micros:5_000_000},|_|entered.set(entered.get()+1)).await.is_err());
    }
    assert_eq!(entered.get(),0);
}
