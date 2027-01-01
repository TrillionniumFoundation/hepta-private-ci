use std::future::Future;
use std::sync::Arc;
use std::task::Context;
use std::task::Waker;

use pretty_assertions::assert_eq;
use tokio::sync::oneshot;

use super::GuardianReviewSession;
use super::GuardianReviewSessionManager;
use super::GuardianReviewSessionReuseKey;

#[derive(Clone, Copy, PartialEq, Eq)]
pub(super) enum GatePoint {
    BeforeRegister,
    AfterRegister,
}

pub(super) struct Gate {
    point: GatePoint,
    reached: oneshot::Sender<Arc<GuardianReviewSession>>,
    resume: oneshot::Receiver<()>,
}

pub(super) async fn pause(
    manager: &GuardianReviewSessionManager,
    point: GatePoint,
    review_session: &Arc<GuardianReviewSession>,
) {
    let gate = {
        let mut gate = manager.spawn_owner_gate.lock().unwrap();
        if gate.as_ref().is_some_and(|gate| gate.point == point) {
            gate.take()
        } else {
            None
        }
    };
    if let Some(gate) = gate {
        let _ = gate.reached.send(Arc::clone(review_session));
        let _ = gate.resume.await;
    }
}

async fn cancel_ephemeral_at(point: GatePoint) {
    let manager = GuardianReviewSessionManager::default();
    let params = super::tests::test_review_params().await;
    let deadline = params.deadline;
    let reuse_key = GuardianReviewSessionReuseKey::from_spawn_config(
        &params.spawn_config,
        params.parent_session.user_instructions().await,
        params.parent_session.clone_history().await.history_version(),
    )
    .with_environments(params.parent_context.environments());
    let (reached_tx, reached_rx) = oneshot::channel();
    let (resume_tx, resume_rx) = oneshot::channel();
    *manager.spawn_owner_gate.lock().unwrap() = Some(Gate {
        point,
        reached: reached_tx,
        resume: resume_rx,
    });

    // This runs the real delegate spawn, then stops before a review turn is submitted.
    let mut review = Box::pin(manager.run_ephemeral_review(
        params,
        reuse_key,
        deadline,
        /*parent_compaction*/ None,
        /*fork_snapshot*/ None,
    ));
    let review_session = tokio::time::timeout_at(deadline, async {
        tokio::select! {
            reached = reached_rx => reached.expect("real reviewer reaches the ownership gate"),
            _ = &mut review => panic!("review returned before reaching the ownership gate"),
        }
    })
    .await
    .expect("reviewer spawn completes before the existing review deadline");
    let cancel_token = review_session.cancel_token.clone();
    assert!(!cancel_token.is_cancelled());

    {
        let state = manager.state.lock().await;
        match point {
            GatePoint::BeforeRegister => {
                resume_tx.send(()).expect("release the pre-registration gate");
                // No intervening await exists between the released gate and this real lock.
                // Poll directly: holding the manager lock must suspend registration.
                let mut context = Context::from_waker(Waker::noop());
                assert!(review.as_mut().poll(&mut context).is_pending());
                assert!(state.ephemeral_reviews.is_empty());
            }
            GatePoint::AfterRegister => {
                assert_eq!(state.ephemeral_reviews.len(), 1);
                assert!(Arc::ptr_eq(&state.ephemeral_reviews[0], &review_session));
            }
        }
        drop(review);
        assert_eq!(
            cancel_token.is_cancelled(),
            point == GatePoint::BeforeRegister,
        );
        assert!(!manager.cancellation_token.is_cancelled());
        // For an installed review, the existing cleanup owns shutdown and needs this lock.
        // No async wait occurs while this guard is held.
    }

    tokio::time::timeout_at(deadline, review_session.io.session_loop_termination.clone())
    .await
    .expect("the real child session terminates after its cancellation owner runs");
    assert!(cancel_token.is_cancelled());
    assert!(!manager.cancellation_token.is_cancelled());
    assert!(manager.state.lock().await.ephemeral_reviews.is_empty());
}

#[tokio::test(flavor = "current_thread")]
async fn dropping_ephemeral_registration_cancels_the_unregistered_reviewer() {
    cancel_ephemeral_at(GatePoint::BeforeRegister).await;
}

#[tokio::test(flavor = "current_thread")]
async fn registered_ephemeral_review_transfers_cancellation_to_cleanup() {
    cancel_ephemeral_at(GatePoint::AfterRegister).await;
}
