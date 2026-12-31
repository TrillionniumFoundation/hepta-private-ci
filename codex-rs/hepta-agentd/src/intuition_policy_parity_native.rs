//! Typed Agentd projection into the private parity transport.
//!
//! These functions only borrow already-owned canonical/disposition/row fields.
//! The original authentication, commit, post-commit receipt retention, clock and
//! telemetry remain in intuition_policy_serving.rs. HIA decides every parity
//! result; ABI/transport failure never falls back to the original Rust closure.

use codex_hepta_intelligence::AdvisoryDecisionV1;
use codex_hepta_intuition::CalibratedCandidatePropensityV1;
use codex_hepta_intuition::ProductionDispositionV1;
use codex_utils_hia_native::ParityAuthenticatedInput;
use codex_utils_hia_native::ParityBoundaryError;
use codex_utils_hia_native::ParityCanonicalInput;
use codex_utils_hia_native::ParityOutcome;
use codex_utils_hia_native::ParityRowInput;

use crate::AgentdError;
use crate::intelligence_product::AgentdIntelligenceProductOutcomeV1;

pub(super) fn require_outcome_parity(
    canonical: &AgentdIntelligenceProductOutcomeV1,
    authenticated: &ProductionDispositionV1,
    propensities: &[CalibratedCandidatePropensityV1],
) -> Result<(), AgentdError> {
    require_wire_parity(canonical_view(canonical), authenticated, propensities)
}

fn canonical_view(canonical: &AgentdIntelligenceProductOutcomeV1) -> ParityCanonicalInput<'_> {
    match canonical {
        AgentdIntelligenceProductOutcomeV1::Ready(prepared) => {
            decision_view(&prepared.envelope.decision.decision)
        }
        AgentdIntelligenceProductOutcomeV1::Abstained => ParityCanonicalInput::OuterAbstained,
        AgentdIntelligenceProductOutcomeV1::SlowPath => ParityCanonicalInput::OuterSlowPath,
    }
}

fn decision_view(decision: &AdvisoryDecisionV1) -> ParityCanonicalInput<'_> {
    match decision {
        AdvisoryDecisionV1::Selected {
            candidate_id,
            propensity,
        } => ParityCanonicalInput::ReadySelected {
            candidate_id: candidate_id.as_str().as_bytes(),
            probability_raw: propensity.raw(),
        },
        AdvisoryDecisionV1::Abstained => ParityCanonicalInput::ReadyAbstained,
        AdvisoryDecisionV1::SlowPath => ParityCanonicalInput::ReadySlowPath,
    }
}

fn authenticated_view(authenticated: &ProductionDispositionV1) -> ParityAuthenticatedInput<'_> {
    match authenticated {
        ProductionDispositionV1::Selected(candidate_id) => ParityAuthenticatedInput::Selected {
            candidate_id: candidate_id.as_str().as_bytes(),
        },
        ProductionDispositionV1::Abstained(_) => ParityAuthenticatedInput::Abstained,
        ProductionDispositionV1::SlowPath(_) => ParityAuthenticatedInput::SlowPath,
    }
}

fn row_view(row: &CalibratedCandidatePropensityV1) -> ParityRowInput<'_> {
    ParityRowInput {
        candidate_id: row.candidate_id.as_str().as_bytes(),
        probability_raw: row.probability.raw(),
    }
}

fn require_wire_parity(
    canonical: ParityCanonicalInput<'_>,
    authenticated: &ProductionDispositionV1,
    propensities: &[CalibratedCandidatePropensityV1],
) -> Result<(), AgentdError> {
    let result = codex_utils_hia_native::agentd_intuition_parity(
        canonical,
        authenticated_view(authenticated),
        propensities,
        row_view,
    );
    // The test-only fault occurs after the real native call, before normal error mapping.
    #[cfg(test)]
    let result = super::parity_admission_tests::after_native(result);
    map_result(result)
}

fn map_result(result: Result<ParityOutcome, ParityBoundaryError>) -> Result<(), AgentdError> {
    match result {
        Ok(ParityOutcome::Match) => Ok(()),
        Ok(ParityOutcome::Mismatch) => Err(AgentdError::Protocol(
            "agentd.intuition.service.advisory_disposition_mismatch".to_string(),
        )),
        Err(error) => Err(AgentdError::Protocol(format!(
            "agentd.intuition.service.native_parity_boundary: {error}"
        ))),
    }
}

#[cfg(test)]
#[path = "intuition_policy_parity_native_tests.rs"]
mod tests;
