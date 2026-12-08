use super::*;

fn triple_fixture() -> (AuthorityLeaseRegistry,tempfile::TempDir,Arc<Clock>,[AuthorityLease;3]) {
    let (registry,directory,clock,[first,second])=fixture();let mut third=second.clone();
    third.lease_id="distinct-short-retained-use".into();third.binding.operation_class="explicit-retained-use".into();
    third.binding.payload_sha256=[7;32];third.expires_at_unix_ms=4000;
    registry.put_lease(third.clone(),/*expected_revision*/0).unwrap();
    (registry,directory,clock,[first,second,third])
}
fn triple_tokens(verifier:&AuthorityLeaseVerifier,leases:&[AuthorityLease;3]) -> [LeaseVerifiedUseToken;3] {
    std::array::from_fn(|i|verifier.verify_use(&leases[i].lease_id,1,&leases[i].binding).unwrap())
}

#[test]
fn triple_keeps_all_original_witnesses_and_refuses_only_the_third_revocation() {
    let (registry,_directory,_clock,leases)=triple_fixture();let verifier=registry.verifier();
    let (returned,witnesses)=verifier.with_dispatch_triple_v1(triple_tokens(&verifier,&leases),leases.each_ref().map(|lease|&lease.binding),|_|Err::<(),_>("original-use-return")).unwrap();
    assert_eq!(returned,Err("original-use-return"));
    for (witness,lease) in witnesses.iter().zip(&leases) {
        witness.validate().unwrap();assert_eq!(witness.verified_at_unix_ms,1000);
        let crate::VerifiedUseAuthorityRefV1::AuthorityLease(actual)=&witness.authority_ref else {panic!("wrong witness")};
        assert_eq!(actual.lease_id,lease.lease_id);assert_eq!(actual.store_revision,3);
    }
    let pending=triple_tokens(&verifier,&leases);registry.revoke(&leases[2].lease_id,1,[9;32]).unwrap();
    let entered=AtomicBool::new(false);
    assert_eq!(verifier.with_dispatch_triple_v1(pending,leases.each_ref().map(|lease|&lease.binding),|_|entered.store(true,Ordering::SeqCst)).unwrap_err(),AuthorityLeaseError::Revoked);
    assert!(!entered.load(Ordering::SeqCst));
}

#[test]
fn triple_foreign_or_duplicate_third_token_cannot_complete_an_existing_pair() {
    let (registry,_directory,_clock,leases)=triple_fixture();let verifier=registry.verifier();
    let (other,_foreign,_other_clock,other_leases)=triple_fixture();let foreign=other.verifier();
    let [first,second,_]=triple_tokens(&verifier,&leases);
    let third=foreign.verify_use(&other_leases[2].lease_id,1,&other_leases[2].binding).unwrap();
    assert_eq!(verifier.with_dispatch_triple_v1([first,second,third],leases.each_ref().map(|lease|&lease.binding),|_|()).unwrap_err(),AuthorityLeaseError::BindingMismatch);
    let [first,second,_]=triple_tokens(&verifier,&leases);let duplicate=verifier.verify_use(&leases[0].lease_id,1,&leases[0].binding).unwrap();
    assert_eq!(verifier.with_dispatch_triple_v1([first,second,duplicate],[&leases[0].binding,&leases[1].binding,&leases[0].binding],|_|()).unwrap_err(),AuthorityLeaseError::BindingMismatch);
}

#[test]
fn triple_actual_lock_wait_consumes_the_short_third_window() {
    let (registry,_directory,clock,leases)=triple_fixture();let verifier=registry.verifier();let pending=triple_tokens(&verifier,&leases);
    let guard=verifier.lock_state().unwrap();let (started_tx,started_rx)=mpsc::channel();let (sampled_tx,sampled_rx)=mpsc::channel();
    clock.sampled.set(sampled_tx).unwrap();let target=verifier.clone();
    let worker=std::thread::spawn(move || {started_tx.send(()).unwrap();
        target.with_dispatch_triple_v1(pending,leases.each_ref().map(|lease|&lease.binding),|_|panic!("expired third lease entered"))});
    started_rx.recv_timeout(Duration::from_secs(2)).unwrap();let premature=sampled_rx.recv_timeout(Duration::from_millis(100));
    clock.now.store(4000,Ordering::SeqCst);drop(guard);
    assert!(premature.is_err());assert_eq!(worker.join().unwrap().unwrap_err(),AuthorityLeaseError::Expired);
}
