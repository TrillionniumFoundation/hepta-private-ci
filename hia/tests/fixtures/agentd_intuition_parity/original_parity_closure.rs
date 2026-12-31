fn require_outcome_parity(
    canonical: &AgentdIntelligenceProductOutcomeV1,
    authenticated: &ProductionDispositionV1,
    propensities: &[codex_hepta_intuition::CalibratedCandidatePropensityV1],
) -> Result<(), AgentdError> {
    let matches = match canonical {
        AgentdIntelligenceProductOutcomeV1::Ready(prepared) => require_decision_parity(
            &prepared.envelope.decision.decision,
            authenticated,
            propensities,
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

fn require_decision_parity(
    canonical: &AdvisoryDecisionV1,
    authenticated: &ProductionDispositionV1,
    propensities: &[codex_hepta_intuition::CalibratedCandidatePropensityV1],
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
                .filter(|row| &row.candidate_id == authenticated_id);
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
