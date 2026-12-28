//! Keep the exact acknowledged policy input for the existing capture owner.

use codex_hepta_intuition::ProductionDispositionV1;

use crate::AgentdIntuitionDecisionReceiptV2;
use crate::NativeTerminalDecisionV1;
use crate::SharedTerminalRuntimeErrorV1;

impl AgentdIntuitionDecisionReceiptV2 {
    /// Original predecessor, Decision and generator signature accepted by the
    /// product writer. This retained material is not source or dispatch authority.
    /// The capture owner still verifies exact witnessed history and current use.
    pub fn original_decision(&self) -> Option<&NativeTerminalDecisionV1> {
        self.original_decision.as_deref()
    }
}

impl TryFrom<&AgentdIntuitionDecisionReceiptV2> for NativeTerminalDecisionV1 {
    type Error = SharedTerminalRuntimeErrorV1;

    /// Transfer the original signed bytes, without reconstructing a Decision
    /// from digests, replacing its evidence, or extending any validity window.
    fn try_from(receipt: &AgentdIntuitionDecisionReceiptV2) -> Result<Self, Self::Error> {
        let original = receipt.original_decision().ok_or(Self::Error::Binding(
            "policy receipt has no acknowledged original Decision",
        ))?;
        let ProductionDispositionV1::Selected(selected) = &receipt.decision.decision.disposition
        else {
            return Err(Self::Error::Binding("policy receipt is not selected"));
        };
        if receipt.learning.is_none()
            || receipt.production_record_id.as_ref() != Some(&original.decision.record_id)
            || selected != &original.decision.selected_candidate_id
        {
            return Err(Self::Error::Binding(
                "policy receipt does not match its retained original Decision",
            ));
        }
        Ok(original.clone())
    }
}

/// Non-authoritative, process-local originals, bounded independently of the ledger.
/// Exact retries do not extend residency; eviction and restart are unavailable,
/// never permission to reconstruct, re-sign or append historical material.
#[derive(Default)]
pub(super) struct RetainedPolicyDecisions {
    originals: std::collections::VecDeque<NativeTerminalDecisionV1>,
}

impl RetainedPolicyDecisions {
    pub(super) fn retain(&mut self, original: NativeTerminalDecisionV1) {
        if original.decision.candidate_ids.len() > 128 || self.originals.contains(&original) {
            return;
        }
        if self.originals.len() == 64 {
            self.originals.pop_front();
        }
        self.originals.push_back(original);
    }

    fn for_episode(
        &self,
        episode_id: &codex_hepta_types::StableId,
    ) -> Result<Option<&NativeTerminalDecisionV1>, SharedTerminalRuntimeErrorV1> {
        let mut matching = self
            .originals
            .iter()
            .filter(|original| &original.decision.episode_id == episode_id);
        let original = matching.next();
        if matching.next().is_some() {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "multiple retained policy Decisions for episode",
            ));
        }
        Ok(original)
    }
}

impl super::IntuitionPolicyLearningSink {
    pub(crate) fn retained_decision(
        &self,
        episode_id: &codex_hepta_types::StableId,
        admission: impl FnOnce() -> Result<(), SharedTerminalRuntimeErrorV1>,
    ) -> Result<Option<NativeTerminalDecisionV1>, SharedTerminalRuntimeErrorV1> {
        let owner = self
            .writer
            .lock()
            .map_err(|_| super::AgentdIntuitionPolicyError::LearningLockPoisoned)?;
        admission()?;
        let Some(original) = owner.originals.for_episode(episode_id)?.cloned() else {
            return Ok(None);
        };
        // Historical verification uses the original witness and authority time.
        // This read never refreshes evidence, repairs a witness or appends.
        let historical = owner.writer.historical_decision_receipt(
            original.predecessor,
            &original.decision,
            &original.evidence,
        )?;
        if !historical.is_some_and(|receipt| {
            receipt.state
                == codex_hepta_learning_ledger::HistoricalAppendStateV1::WitnessAcknowledged
        }) {
            return Err(SharedTerminalRuntimeErrorV1::Binding(
                "retained policy Decision is not witness acknowledged",
            ));
        }
        Ok(Some(original))
    }
}
