use super::*;
use pretty_assertions::assert_eq;
use std::sync::OnceLock;
use std::sync::atomic::{AtomicBool, AtomicU64, Ordering};
use std::sync::mpsc;
use std::time::Duration;
#[path="authority_lease_triple_tests.rs"]
mod triple;

struct Clock { now:AtomicU64, sampled:OnceLock<mpsc::Sender<u64>> }
impl AuthorityClock for Clock {
    fn now_unix_ms(&self) -> Result<u64,AuthorityTrustError> {
        let now=self.now.load(Ordering::SeqCst);
        if let Some(sender)=self.sampled.get() {let _=sender.send(now);}
        Ok(now)
    }
}
fn fixture() -> (AuthorityLeaseRegistry,tempfile::TempDir,Arc<Clock>,[AuthorityLease;2]) {
    let directory=tempfile::tempdir().unwrap();
    let clock=Arc::new(Clock {now:AtomicU64::new(1000),sampled:OnceLock::new()});
    let registry=AuthorityLeaseRegistry::open_state_dir_with_clock(&directory.path().join("actual-pair-owner"),
        "pair-owner".into(),AuthorityLeaseFrontier::for_empty_epoch(1).unwrap(),clock.clone()).unwrap();
    let leases=std::array::from_fn(|index|AuthorityLease {schema_version:1,lease_id:format!("pair-lease-{index}"),
        authority_epoch:1,revision:1,issued_at_unix_ms:1000,expires_at_unix_ms:5000+index as u64*1000,
        binding:AuthorityLeaseBinding {principal_id:"actual-memory-owner".into(),operation_class:format!("explicit-operation-{index}"),
            destination_id:"same-private-owner".into(),scope_sha256:[1;32],payload_sha256:[index as u8+1;32]}});
    for lease in &leases {registry.put_lease(lease.clone(),/*expected_revision*/0).unwrap();}
    (registry,directory,clock,leases)
}
fn tokens(verifier:&AuthorityLeaseVerifier,leases:&[AuthorityLease;2]) -> [LeaseVerifiedUseToken;2] {
    std::array::from_fn(|index|verifier.verify_use(&leases[index].lease_id,1,&leases[index].binding).unwrap())
}

#[test]
fn pair_uses_one_actual_fence_and_retains_original_return_with_both_witnesses() {
    let (registry,_directory,_clock,leases)=fixture();let verifier=registry.verifier();
    let pair=tokens(&verifier,&leases);let (entered_tx,entered_rx)=mpsc::channel();let (revoked_tx,revoked_rx)=mpsc::channel();
    let second=leases[1].lease_id.clone();
    let revoker=std::thread::spawn(move || {entered_rx.recv().unwrap();revoked_tx.send(registry.revoke(&second,1,[9;32])).unwrap();});
    let (original,witnesses)=verifier.with_dispatch_pair_v1(pair,[&leases[0].binding,&leases[1].binding],|witnesses| {
        assert_eq!(witnesses[0].verified_at_unix_ms,witnesses[1].verified_at_unix_ms);
        match (&witnesses[0].authority_ref,&witnesses[1].authority_ref) {
            (crate::VerifiedUseAuthorityRefV1::AuthorityLease(first),crate::VerifiedUseAuthorityRefV1::AuthorityLease(second))=> {
                assert_eq!((&first.owner_id,first.store_revision),(&second.owner_id,second.store_revision));
                assert_eq!((&first.lease_id,&second.lease_id),(&leases[0].lease_id,&leases[1].lease_id));
            }
            other=>panic!("wrong actual pair witness: {other:?}"),
        }
        entered_tx.send(()).unwrap();
        assert!(revoked_rx.recv_timeout(Duration::from_millis(100)).is_err());
        Err::<(),_>("original bounded dispatch returned an error")
    }).unwrap();
    assert_eq!(original,Err("original bounded dispatch returned an error"));
    for witness in &witnesses {witness.validate().unwrap();assert_eq!(witness.boundary,VerifiedUseBoundaryV1::DispatchEntry);}
    assert!(revoked_rx.recv_timeout(Duration::from_secs(2)).unwrap().is_ok());revoker.join().unwrap();
    assert_eq!(verifier.verify_use(&leases[1].lease_id,1,&leases[1].binding).unwrap_err(),AuthorityLeaseError::Revoked);
}

#[test]
fn pair_rechecks_each_original_lease_and_refuses_foreign_or_duplicate_tokens() {
    let (registry,_directory,_clock,leases)=fixture();let verifier=registry.verifier();
    let pair=tokens(&verifier,&leases);registry.revoke(&leases[1].lease_id,1,[4;32]).unwrap();
    let entered=AtomicBool::new(false);
    assert_eq!(verifier.with_dispatch_pair_v1(pair,[&leases[0].binding,&leases[1].binding],|_|entered.store(true,Ordering::SeqCst)).unwrap_err(),AuthorityLeaseError::Revoked);
    assert!(!entered.load(Ordering::SeqCst));
    let (other,_foreign,_other_clock,other_leases)=fixture();let foreign=other.verifier();
    let pair=[verifier.verify_use(&leases[0].lease_id,1,&leases[0].binding).unwrap(),foreign.verify_use(&other_leases[1].lease_id,1,&other_leases[1].binding).unwrap()];
    assert_eq!(verifier.with_dispatch_pair_v1(pair,[&leases[0].binding,&other_leases[1].binding],|_|()).unwrap_err(),AuthorityLeaseError::BindingMismatch);
    let duplicate=std::array::from_fn(|_|verifier.verify_use(&leases[0].lease_id,1,&leases[0].binding).unwrap());
    assert_eq!(verifier.with_dispatch_pair_v1(duplicate,[&leases[0].binding,&leases[0].binding],|_|()).unwrap_err(),AuthorityLeaseError::BindingMismatch);
}

#[test]
fn pair_samples_time_after_the_actual_owner_lock_wait() {
    let (registry,_directory,clock,leases)=fixture();let verifier=registry.verifier();let pair=tokens(&verifier,&leases);
    let guard=verifier.lock_state().unwrap();let (sampled_tx,sampled_rx)=mpsc::channel();clock.sampled.set(sampled_tx).unwrap();
    let (started_tx,started_rx)=mpsc::channel();let entered=Arc::new(AtomicBool::new(false));let attempted=entered.clone();
    let worker_verifier=verifier.clone();let worker=std::thread::spawn(move || {
        started_tx.send(()).unwrap();worker_verifier.with_dispatch_pair_v1(pair,[&leases[0].binding,&leases[1].binding],|_|attempted.store(true,Ordering::SeqCst))
    });
    started_rx.recv_timeout(Duration::from_secs(2)).unwrap();
    let premature=sampled_rx.recv_timeout(Duration::from_millis(100));
    clock.now.store(5000,Ordering::SeqCst);drop(guard);
    assert_eq!(worker.join().unwrap().unwrap_err(),AuthorityLeaseError::Expired);
    assert!(premature.is_err());assert!(!entered.load(Ordering::SeqCst));
}
