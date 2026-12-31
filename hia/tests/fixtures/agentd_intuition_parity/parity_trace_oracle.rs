// Test-only trace of the exact frozen original closure.
// Use the real crate types already imported by intuition_policy_serving.rs.
// No substitute enum, ID, probability, receipt or owner type is defined here.
// The original closure remains separately frozen and must also be compared.
// Only function names, a trace argument and an enumerate/filter observation differ.
// This file has not been compiled or executed.

fn require_outcome_parity_trace(
    canonical: &AgentdIntelligenceProductOutcomeV1,
    authenticated: &ProductionDispositionV1,
    propensities: &[codex_hepta_intuition::CalibratedCandidatePropensityV1],
    visited: &mut Vec<usize>,
) -> Result<(), AgentdError> {
    let matches = match canonical {
        AgentdIntelligenceProductOutcomeV1::Ready(prepared) => require_decision_parity_trace(
            &prepared.envelope.decision.decision,
            authenticated,
            propensities,
            visited,
        ),
        AgentdIntelligenceProductOutcomeV1::Abstained => {
            matches!(authenticated, ProductionDispositionV1::Abstained(_))
        }
        AgentdIntelligenceProductOutcomeV1::SlowPath => {
            matches!(authenticated, ProductionDispositionV1::SlowPath(_))
        }
    };
    if matches {
        Ok(())
    } else {
        Err(AgentdError::Protocol(
            "agentd.intuition.service.advisory_disposition_mismatch".to_string(),
        ))
    }
}

fn require_decision_parity_trace(
    canonical: &AdvisoryDecisionV1,
    authenticated: &ProductionDispositionV1,
    propensities: &[codex_hepta_intuition::CalibratedCandidatePropensityV1],
    visited: &mut Vec<usize>,
) -> bool {
    match (canonical, authenticated) {
        (
            AdvisoryDecisionV1::Selected {
                candidate_id,
                propensity,
            },
            ProductionDispositionV1::Selected(authenticated_id),
        ) if candidate_id == authenticated_id && propensity.raw() > 0 => {
            let mut matching = propensities
                .iter()
                .enumerate()
                .filter(|(index, row)| {
                    visited.push(*index);
                    &row.candidate_id == authenticated_id
                })
                .map(|(_, row)| row);
            matching
                .next()
                .is_some_and(|row| row.probability == *propensity)
                && matching.next().is_none()
        }
        (AdvisoryDecisionV1::Abstained, ProductionDispositionV1::Abstained(_)) => true,
        (AdvisoryDecisionV1::SlowPath, ProductionDispositionV1::SlowPath(_)) => true,
        _ => false,
    }
}
