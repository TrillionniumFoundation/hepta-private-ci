// Exercise the same SelectedWork implementation and Tokio channel as the port.
fn work(v:&SelectedInput, bytes:Box<Bytes>) -> (SelectedWork, tokio::sync::oneshot::Receiver<SelectedText>) {
    let (sender,receiver)=tokio::sync::oneshot::channel();
    let mut worker=SelectedWork{registry:v.registry,owner:bytes,sender,prompts:None};
    worker.remember(v.prompts.clone(),v.portfolio);
    (worker,receiver)
}
#[test]
fn cancellation_closes_only_this_worker(){
    let (input,bytes)=example();
    let (worker,receiver)=work(&input,bytes);
    drop(receiver);
    assert_eq!(worker.compile(&id("b"),input.context,BUDGET),Err("selected run cancelled"));
}
#[test]
fn interleaved_work_preserves_snapshot_isolation(){
    let (one,bytes)=example();
    let (mut two,other)=example();
    two.context.run_snapshot_digest=hash("other");
    let (worker_a,mut rx_a)=work(&one,bytes);
    let (worker_b,mut rx_b)=work(&two,other);
    let digest_b=worker_b.compile(&id("b"),two.context,BUDGET).unwrap();
    assert!(matches!(rx_a.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Empty)));
    let digest_a=worker_a.compile(&id("b"),one.context,BUDGET).unwrap();
    assert_ne!(digest_a,digest_b);
    let b=rx_b.try_recv().unwrap();
    let a=rx_a.try_recv().unwrap();
    assert_eq!(a.context(),digest_a);
    assert_eq!(b.context(),digest_b);
    assert!(b.open(&id("b"),hash("objective"),hash("snapshot"),two.portfolio,digest_a).is_err());
    assert!(a.open(&id("b"),hash("objective"),hash("snapshot"),one.portfolio,digest_a).is_ok());
    assert!(rx_a.try_recv().is_err());
    assert!(rx_b.try_recv().is_err());
}
#[test]
fn rejection_sends_no_text(){
    let (input,bytes)=example();
    let (worker,mut receiver)=work(&input,bytes);
    assert!(worker.compile(&id("a"),input.context,BUDGET).is_err());
    assert!(matches!(receiver.try_recv(),Err(tokio::sync::oneshot::error::TryRecvError::Closed)));
}
