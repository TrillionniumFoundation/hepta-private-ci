//! Real NDU lock contention between dequeue admission and proposal mutation.

use super::*;
use crate::PlasticityOwnerEvidenceQueryV1;
use crate::PlasticityOwnerEvidenceResolverV1;
use crate::VerifiedPlasticityOwnerEvidenceV1;
use std::sync::atomic::AtomicU64;
use std::sync::mpsc::Receiver;
use std::sync::mpsc::SyncSender;
use std::sync::mpsc::{self};

struct NotifyNduResolution {
    inner: Box<dyn PlasticityOwnerEvidenceResolverV1 + Send>,
    entered: SyncSender<()>,
}

impl PlasticityOwnerEvidenceResolverV1 for NotifyNduResolution {
    fn resolve(
        &self,
        query: &PlasticityOwnerEvidenceQueryV1,
    ) -> Result<VerifiedPlasticityOwnerEvidenceV1, PlasticityOwnerEvidenceErrorV1> {
        if query.kind == PlasticityOwnerEvidenceKindV1::Modulator {
            self.entered
                .try_send(())
                .expect("one modulator owner resolution");
        }
        self.inner.resolve(query)
    }
}

fn notify_ndu_resolution(fixture: &mut ClockFixture) -> Receiver<()> {
    let (entered, receive) = mpsc::sync_channel(/*bound*/ 1);
    let mut owner = fixture.owner.take().expect("unstarted original owner");
    owner.owner_evidence_resolver = Box::new(NotifyNduResolution {
        inner: owner.owner_evidence_resolver,
        entered,
    });
    fixture.owner = Some(owner);
    receive
}

enum AfterNduLock {
    Current,
    Expired,
    Draining,
    ClockFailure,
    ClockMovedBackward,
}

async fn parameter_waits_for_real_ndu_lock(change: AfterNduLock) {
    let mut fixture = ClockFixture::new().await;
    let entered = notify_ndu_resolution(&mut fixture);
    let state = Arc::clone(&fixture.state);
    let mut request =
        std::pin::pin!(state.submit_parameter_plasticity_v1(fixture.parameter.clone(), /*now*/ 50));
    enqueue_before_owner_runs(request.as_mut()).await;
    let before = fixture.bytes();
    let ndu = Arc::clone(&fixture.ndu);
    let time = Arc::new(AtomicU64::new(/*v*/ 50));
    let samples = Arc::new(AtomicUsize::new(/*v*/ 0));
    let clock_time = Arc::clone(&time);
    let clock_samples = Arc::clone(&samples);
    let owner;
    {
        // The configured concrete resolver must acquire this exact journal's
        // read lock. The notification only observes its call; it supplies no
        // receipts, signatures, source state or admission decisions.
        let _original_ndu_guard = ndu.write().expect("original NDU owner lock");
        owner = fixture.start_with_clock(move || {
            clock_samples.fetch_add(/*val*/ 1, Ordering::SeqCst);
            match clock_time.load(Ordering::SeqCst) {
                u64::MAX => Err(AgentdError::Invalid("post-lock clock unavailable".into())),
                now => Ok(now),
            }
        });
        entered
            .recv_timeout(RESPONSE_TIMEOUT)
            .expect("actual owner reached its contended NDU read lock");
        assert_eq!(samples.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.bytes(), before);
        match change {
            AfterNduLock::Current => time.store(/*val*/ 55, Ordering::SeqCst),
            AfterNduLock::Expired => time.store(/*val*/ 61, Ordering::SeqCst),
            AfterNduLock::ClockFailure => time.store(u64::MAX, Ordering::SeqCst),
            AfterNduLock::ClockMovedBackward => time.store(/*val*/ 49, Ordering::SeqCst),
            AfterNduLock::Draining => {
                fixture
                    .daemon
                    .registry
                    .compare_and_transition(
                        &fixture.daemon.identity.agent_id,
                        state.current_generation().expect("original generation"),
                        AgentLifecycle::Draining,
                    )
                    .expect("real generation drains during owner wait");
            }
        }
    }
    let result = tokio::time::timeout(RESPONSE_TIMEOUT, request)
        .await
        .expect("post-lock proposal response");
    match change {
        AfterNduLock::Current => {
            let receipt = result.expect("current original proposal admitted");
            assert_eq!(receipt.proposal.window, fixture.parameter.admission.window);
            assert_eq!(
                receipt.generator_authentication_digest,
                original_attestation_digest(&fixture.parameter.generator_attestation)
            );
            let after = fixture.bytes();
            assert_eq!(
                [&after[0], &after[3], &after[4]],
                [&before[0], &before[3], &before[4]]
            );
            assert_ne!(after[1], before[1]);
            assert_ne!(after[2], before[2]);
        }
        AfterNduLock::Expired | AfterNduLock::ClockMovedBackward => {
            assert!(
                matches!(
                    &result,
                    Err(CallError::Parameter(
                        AgentdPlasticityHostErrorV1::OwnerEvidence(
                            PlasticityOwnerEvidenceErrorV1::Stale
                        )
                    ))
                ),
                "unexpected post-lock result: {result:?}"
            );
            assert_eq!(fixture.bytes(), before);
        }
        AfterNduLock::Draining | AfterNduLock::ClockFailure => {
            assert!(
                matches!(&result, Err(CallError::Unavailable)),
                "unexpected result: {result:?}"
            );
            assert_eq!(fixture.bytes(), before);
        }
    }
    let expected_samples = match change {
        AfterNduLock::Draining => 1,
        _ => 2,
    };
    assert_eq!(samples.load(Ordering::SeqCst), expected_samples);
    owner.stop().await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plasticity_expiry_after_real_ndu_lock_wait_preserves_all_owner_files() {
    parameter_waits_for_real_ndu_lock(AfterNduLock::Expired).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plasticity_drain_during_real_ndu_lock_wait_preserves_all_owner_files() {
    parameter_waits_for_real_ndu_lock(AfterNduLock::Draining).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plasticity_clock_failure_after_real_ndu_lock_wait_preserves_all_owner_files() {
    parameter_waits_for_real_ndu_lock(AfterNduLock::ClockFailure).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plasticity_backward_clock_after_real_ndu_lock_wait_preserves_all_owner_files() {
    parameter_waits_for_real_ndu_lock(AfterNduLock::ClockMovedBackward).await;
}

#[tokio::test(flavor = "multi_thread", worker_threads = 2)]
async fn plasticity_current_after_real_ndu_lock_wait_keeps_original_signed_identity() {
    parameter_waits_for_real_ndu_lock(AfterNduLock::Current).await;
}
