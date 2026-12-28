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
