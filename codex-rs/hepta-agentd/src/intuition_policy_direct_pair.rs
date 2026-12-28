//! Native direct-pair trust borrowing through the selected product's sole writer.
//!
//! No caller-supplied trust snapshot, JSON capability, or copied activation is
//! admitted here. This owner does not execute providers or grant a source use.

use std::sync::Arc;
use std::sync::TryLockError;
use std::sync::Weak;

use codex_hepta_intelligence_eval::DirectPairErrorV1;
use codex_hepta_intelligence_eval::DirectPairMemoryHostV1;
use codex_hepta_intelligence_eval::DirectPairTrustOwnerV1;
use codex_hepta_intelligence_eval::DirectPairVerificationTimeV1;
use codex_hepta_learning_ledger::ActivatedLearningTrustV1;
use tokio_util::sync::CancellationToken;

use super::AgentdIntuitionPolicyError;
use super::AgentdIntuitionPolicyHostV1;
use super::IntuitionPolicyLearningSink;
use crate::AgentdState;
use crate::SharedTerminalRuntimeErrorV1;

/// Opaque local host returned only by the running terminal-runtime composition.
/// Its immutable source receipts remain subject to current source and host checks.
pub type AgentdDirectPairMemoryHostV1 = DirectPairMemoryHostV1<AgentdDirectPairTrustOwnerV1>;

/// Current trust authority is borrowed from the sole actual writer on each use.
/// Private fields and no public constructor prevent a wire request from minting
/// this host capability. Public trait calls are bounded synchronous verification;
/// they must not perform provider actions, persistence, or recursive locking.
pub struct AgentdDirectPairTrustOwnerV1 {
    state: Weak<AgentdState>,
    learning: Arc<IntuitionPolicyLearningSink>,
    policy: Arc<AgentdIntuitionPolicyHostV1>,
    runtime_alive: Weak<()>,
    cancellation: CancellationToken,
}

impl AgentdDirectPairTrustOwnerV1 {
    pub(crate) fn from_running_runtime(
        state: &Arc<AgentdState>,
        learning: &Arc<IntuitionPolicyLearningSink>,
        runtime_alive: Weak<()>,
        cancellation: &CancellationToken,
    ) -> Result<Self, SharedTerminalRuntimeErrorV1> {
        let selection =
            state
                .intuition_policy_owner
                .get()
                .ok_or(SharedTerminalRuntimeErrorV1::Binding(
                    "direct pair requires actual selected policy owner",
                ))?;
        selection.require_learning_sink(learning)?;
        let guard = learning.writer.try_lock().map_err(|error| match error {
            TryLockError::WouldBlock => DirectPairErrorV1::Binding("actual Agentd writer busy"),
            TryLockError::Poisoned(_) => {
                DirectPairErrorV1::Binding("actual Agentd writer poisoned")
            }
        })?;
        let policy = guard
            .selected_policy
            .as_ref()
            .and_then(Weak::upgrade)
            .ok_or(SharedTerminalRuntimeErrorV1::Binding(
                "actual selected policy is absent",
            ))?;
        guard.require_current_policy_host(&policy)?;
        drop(guard);
        policy.require_identity(
            &state.identity().agent_id,
            state.identity().spawn_generation,
        )?;
        policy.require_learning_sink(learning)?;
        let owner = Self {
            state: Arc::downgrade(state),
            learning: Arc::clone(learning),
            policy,
            runtime_alive,
            cancellation: cancellation.clone(),
        };
        owner.with_current_trust(|_, _| Ok(()))?;
        Ok(owner)
    }

    fn require_admission(&self, state: &AgentdState) -> Result<(), AgentdIntuitionPolicyError> {
        if self.runtime_alive.upgrade().is_none()
            || self.cancellation.is_cancelled()
            || !state.automation_admission_ready().map_err(|_| {
                AgentdIntuitionPolicyError::InvalidHost("direct pair admission owner refused")
            })?
        {
            return Err(AgentdIntuitionPolicyError::InvalidHost(
                "direct pair runtime is not current",
            ));
        }
        self.policy.require_identity(
            &state.identity().agent_id,
            state.identity().spawn_generation,
        )
    }
}

impl DirectPairTrustOwnerV1 for AgentdDirectPairTrustOwnerV1 {
    fn with_current_trust<T>(
        &self,
        operation: impl FnOnce(
            &ActivatedLearningTrustV1,
            DirectPairVerificationTimeV1,
        ) -> Result<T, DirectPairErrorV1>,
    ) -> Result<T, DirectPairErrorV1> {
        let state = self
            .state
            .upgrade()
            .ok_or(DirectPairErrorV1::Binding("actual Agentd owner ended"))?;
        // Read-only verification never waits indefinitely for another writer.
        // A busy or poisoned owner grants no input, comparison, or fresh claim.
        let guard = self
            .learning
            .writer
            .try_lock()
            .map_err(|error| match error {
                TryLockError::WouldBlock => DirectPairErrorV1::Binding("actual Agentd writer busy"),
                TryLockError::Poisoned(_) => {
                    DirectPairErrorV1::Binding("actual Agentd writer poisoned")
                }
            })?;
        guard
            .require_current_policy_host(&self.policy)
            .map_err(|_| DirectPairErrorV1::Binding("actual selected Agentd writer refused"))?;
        if guard.writer.verifier().trust_digest() != self.policy.verifier.trust_digest() {
            return Err(DirectPairErrorV1::Binding(
                "selected policy and current writer trust differ",
            ));
        }
        self.require_admission(&state)
            .map_err(|_| DirectPairErrorV1::Binding("actual Agentd admission refused"))?;
        let now_ms = crate::authbus_ingress::now_ms().map_err(|_| {
            DirectPairErrorV1::Binding("actual Agentd millisecond clock unavailable")
        })?;
        let checked = guard.writer.with_activated_trust(|trust| {
            operation(
                trust,
                DirectPairVerificationTimeV1::agentd_unix_milliseconds(now_ms),
            )
        });
        // The selected-policy CAS uses this same writer lock. Runtime admission
        // is a separate owner point read, explicitly not a global lease.
        self.require_admission(&state)
            .map_err(|_| DirectPairErrorV1::Binding("actual Agentd admission changed"))?;
        guard
            .require_current_policy_host(&self.policy)
            .map_err(|_| DirectPairErrorV1::Binding("actual selected Agentd writer changed"))?;
        checked
    }
}
