//! Observers for the real run mutex; no admission result is manufactured here.

use std::sync::MutexGuard;
use std::sync::TryLockError;

use crate::AgentRunCoordinator;
use crate::AgentdError;
use crate::AgentdIntuitionDecisionReceiptV2;
use crate::AgentdIntuitionProductInvocationV1;
use crate::AgentdState;
use crate::PreparedAgentdIntelligenceRunV1;
use crate::intelligence_product::PreparedPublishedFixture;
use codex_hepta_learning_ledger::RunStartRecordV1;
use tokio::sync::oneshot;

pub(crate) struct WaitObservation {
    pub(crate) blocked: bool,
    pub(crate) deadline: tokio::time::Instant,
    pub(crate) receipt: Option<AgentdIntuitionDecisionReceiptV2>,
}

pub(crate) type WaitObserver = oneshot::Sender<WaitObservation>;

pub(crate) fn install_observer(state: &AgentdState) -> oneshot::Receiver<WaitObservation> {
    let (sender, receiver) = oneshot::channel();
    let previous = state
        .canonical_admission_wait
        .lock()
        .unwrap()
        .replace(sender);
    assert!(previous.is_none(), "one observer for this owned state");
    receiver
}

pub(crate) fn lock_runs(state: &AgentdState) -> MutexGuard<'_, AgentRunCoordinator> {
    state.runs.lock().expect("the actual state run coordinator")
}

pub(super) fn observe_wait(
    state: &AgentdState,
    prepared: &PreparedAgentdIntelligenceRunV1,
    policy: Option<&AgentdIntuitionDecisionReceiptV2>,
) {
    if let Some(observer) = state.canonical_admission_wait.lock().unwrap().take() {
        let blocked = matches!(state.runs.try_lock(), Err(TryLockError::WouldBlock));
        let _ = observer.send(WaitObservation {
            blocked,
            deadline: prepared.preparation_deadline_for_test(),
            receipt: policy.cloned(),
        });
    }
}

pub(crate) fn admit(
    state: &AgentdState,
    record: &RunStartRecordV1,
    prepared: PreparedPublishedFixture,
    product: AgentdIntuitionProductInvocationV1,
) -> Result<Option<crate::intuition_policy_service::CanonicalIntuitionAdmissionV2>, AgentdError> {
    state.admit_prepared_canonical_intelligence(
        record,
        Some(product),
        prepared.intuition_request,
        record.snapshot.run_id.clone(),
        prepared.run_snapshot_digest,
        prepared.outcome,
    )
}

#[path = "state_canonical_after_start_test_support.rs"]
mod after_start;
pub(crate) use after_start::AfterStartObserver;
pub(crate) use after_start::install_after_start_observer;
pub(super) use after_start::observe_after_start;
