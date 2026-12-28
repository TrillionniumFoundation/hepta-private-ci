//! Scheduling observer for the actual post-start admission boundary.

use super::*;
use std::sync::mpsc;
use std::time::Duration;

pub(crate) struct AfterStartObservation {
    pub(crate) admitted: crate::RunReceipt,
    pub(crate) deadline: tokio::time::Instant,
    pub(crate) receipt: Option<AgentdIntuitionDecisionReceiptV2>,
}

pub(crate) struct AfterStartObserver {
    observed: oneshot::Sender<AfterStartObservation>,
    release: mpsc::Receiver<()>,
}

pub(crate) struct ReleaseAfterStart(Option<mpsc::SyncSender<()>>);

impl Drop for ReleaseAfterStart {
    fn drop(&mut self) {
        if let Some(sender) = self.0.take() {
            let _ = sender.send(());
        }
    }
}

pub(crate) fn install_after_start_observer(
    state: &AgentdState,
) -> (oneshot::Receiver<AfterStartObservation>, ReleaseAfterStart) {
    let (observed, receiver) = oneshot::channel();
    let (release, wait) = mpsc::sync_channel(1);
    let previous = state
        .canonical_admission_after_start
        .lock()
        .unwrap()
        .replace(AfterStartObserver {
            observed,
            release: wait,
        });
    assert!(
        previous.is_none(),
        "one post-start observer per original state"
    );
    (receiver, ReleaseAfterStart(Some(release)))
}

pub(crate) fn observe_after_start(
    state: &AgentdState,
    admitted: &crate::RunReceipt,
    prepared: &PreparedAgentdIntelligenceRunV1,
    policy: Option<&AgentdIntuitionDecisionReceiptV2>,
) {
    let observer = state.canonical_admission_after_start.lock().unwrap().take();
    if let Some(observer) = observer
        && observer
            .observed
            .send(AfterStartObservation {
                admitted: admitted.clone(),
                deadline: prepared.preparation_deadline_for_test(),
                receipt: policy.cloned(),
            })
            .is_ok()
    {
        observer
            .release
            .recv_timeout(Duration::from_secs(15))
            .expect("bounded release of the actual admission worker");
    }
}
