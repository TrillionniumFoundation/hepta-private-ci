//! Sealed original producer variants for one factual Outcome owner. An
//! explicit independent verification never fabricates a canonical policy.

use crate::AgentdState;
use crate::IntuitionPolicyLearningSink;
use crate::NativeTerminalDecisionV1;
use crate::PreparedRegisteredSoftwareActionV1;
use crate::RegisteredSoftwareActionRequestV1;
use crate::SemanticPredictionResultV1;
use crate::registered_verification_controller::PreparedRegisteredVerificationV1;
use codex_hepta_contracts::AgentId;
use codex_hepta_learning_ledger::LedgerWriter;
use codex_hepta_learning_ledger::RunStartRecordV1;
use codex_hepta_types::Digest32;
use std::sync::Arc;

pub(crate) enum RegisteredOutcomeOriginV1<'a> {
    Canonical {
        action: &'a PreparedRegisteredSoftwareActionV1,
        state: &'a AgentdState,
        record: &'a RunStartRecordV1,
    },
    Independent(&'a PreparedRegisteredVerificationV1),
    Prospective(&'a crate::PreparedProspectiveProgramV1),
    #[cfg(target_os="linux")]
    LearnedResearch(&'a crate::research_learning_namespace::PreparedResearchReadoutActionV1),
}

impl RegisteredOutcomeOriginV1<'_> {
    pub(crate) fn require_run(&self) -> SemanticPredictionResultV1<()> {
        match self {
            Self::Canonical { state, record, .. } => {
                state.require_current_run_start(record)?;
                Ok(())
            }
            Self::Independent(action) => action.require_live_clock(),
            Self::Prospective(action) => action.require_live_clock(),
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.require_original_files(),
        }
    }
    pub(crate) fn require_current_decision(
        &self,
        writer: &LedgerWriter,
    ) -> SemanticPredictionResultV1<()> {
        self.require_run()?;
        match self {
            Self::Canonical { action, .. } => action.require_current_decision(writer),
            Self::Independent(action) => action.require_current_decision(writer),
            Self::Prospective(action) => action.require_current_decision(writer),
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.require_current_decision(writer),
        }
    }
    pub(crate) fn learning(&self) -> &Arc<IntuitionPolicyLearningSink> {
        match self {
            Self::Canonical { action, .. } => &action.learning,
            Self::Independent(action) => &action.learning,
            Self::Prospective(action) => &action.learning,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.learning(),
        }
    }
    pub(crate) fn owner(&self) -> &AgentId {
        match self {
            Self::Canonical { action, .. } => action.original_observation().owner(),
            Self::Independent(action) => &action.plan.intent.subject,
            Self::Prospective(action) => &action.policies.identity.agent_id,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.subject(),
        }
    }
    pub(crate) fn request(&self) -> &RegisteredSoftwareActionRequestV1 {
        match self {
            Self::Canonical { action, .. } => action.request(),
            Self::Independent(action) => &action.request,
            Self::Prospective(action) => &action.request,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.request(),
        }
    }
    pub(crate) fn semantic(&self) -> SemanticPredictionResultV1<(Digest32, &[u8])> {
        match self {
            Self::Canonical { action, .. } => action
                .original_observation()
                .semantic_source()
                .ok_or_else(|| "actual full predecision semantic source missing".into()),
            Self::Independent(action) => Ok((
                action.prediction.source_digest(),
                action.prediction.source_bytes(),
            )),
            Self::Prospective(action) => Ok((
                action.policies.prediction.source_digest(),
                action.policies.prediction.source_bytes(),
            )),
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => Ok((Digest32::of_bytes(action.semantic()),action.semantic())),
        }
    }
    pub(crate) fn original(&self) -> &NativeTerminalDecisionV1 {
        match self {
            Self::Canonical { action, .. } => &action.original,
            Self::Independent(action) => &action.original,
            Self::Prospective(action) => &action.original,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.original(),
        }
    }
    pub(crate) fn decision_event(&self) -> Digest32 {
        match self {
            Self::Canonical { action, .. } => action.decision_event,
            Self::Independent(action) => action.decision_event,
            Self::Prospective(action) => action.decision_event,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.decision_event(),
        }
    }
    pub(crate) fn ledger_binding(&self) -> Digest32 {
        match self {
            Self::Canonical { action, .. } => action.ledger_binding,
            Self::Independent(action) => action.ledger_binding,
            Self::Prospective(action) => action.ledger_binding,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(action) => action.ledger_binding(),
        }
    }
    pub(crate) fn canonical_observation(&self) -> Option<Digest32> {
        match self {
            Self::Canonical { action, .. } => Some(action.original_observation().digest()),
            Self::Independent(_) => None,
            Self::Prospective(_) => None,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(_) => None,
        }
    }
    pub(crate) fn name(&self) -> &'static str {
        match self {
            Self::Canonical { .. } => "qualified-canonical-selected-policy",
            Self::Independent(_) => "explicit-independent-registered-verification",
            Self::Prospective(_) => "explicit-prospective-randomized-registered-behavior",
            #[cfg(target_os="linux")]
            Self::LearnedResearch(_) => "explicit-uncalibrated-learned-research-program",
        }
    }
    pub(crate) fn target_route(&self) -> &'static str {
        match self {
            Self::Canonical { .. } => "unchanged-policy-imitation-v1",
            Self::Independent(_) => {
                "separate-explicit-observed-program-goal-error-research; no fitting authority"
            }
            Self::Prospective(_) => "prospective record-only collection; no fitting authority",
            #[cfg(target_os="linux")]
            Self::LearnedResearch(_) => "learned research selected-only actual software outcome; no fitting or qualification authority",
        }
    }
    pub(crate) fn additional_source(&self) -> Option<&[u8]> {
        match self {
            Self::Prospective(action) => action.capture_source(),
            Self::Canonical { .. } | Self::Independent(_) => None,
            #[cfg(target_os="linux")]
            Self::LearnedResearch(_) => None,
        }
    }
}
