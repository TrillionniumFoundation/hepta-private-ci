    use std::sync::Arc;

    use super::*;

    #[test]
    fn repository_supplies_separated_authoritative_provider_composition() {
        let provider = AgentdIntelligenceInvocationV1::authoritative_provider(
            |_, _| {
                Err(AgentdError::Invalid(
                    "request owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "objective owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "utility owner unavailable".to_string(),
                ))
            },
            |_, _| Err(AgentdError::Invalid("neuron owner unavailable".to_string())),
            |_, _| Err(AgentdError::Invalid("prompt owner unavailable".to_string())),
            |_, _| {
                Err(AgentdError::Invalid(
                    "intuition owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "context owner unavailable".to_string(),
                ))
            },
            |_, _| {
                Err(AgentdError::Invalid(
                    "evaluation owner unavailable".to_string(),
                ))
            },
        );
        let _: Arc<dyn AgentdIntelligenceInvocationProviderV1> = provider;
    }
}

/// Commit to the exact owner request without granting admission or effect authority.
/// Candidate order is canonicalized by the existing bounded legal-set validator.
pub(crate) fn canonical_intelligence_request_digest_v1(
    request: &CanonicalIntelligenceRunRequestV1,
) -> Result<Digest32, CanonicalIntelligenceError> {
    let legal = build_legal_candidates(request.legal_candidates.clone())?;
    let run_id = request.run_id.as_str().as_bytes();
    let run_id_len =
        u32::try_from(run_id.len()).map_err(|_| CanonicalIntelligenceError::Arithmetic)?;
    let mut bytes = b"hepta.agentd.canonical-intelligence-request.v1\0".to_vec();
    bytes.extend_from_slice(&run_id_len.to_be_bytes());
    bytes.extend_from_slice(run_id);
    bytes.extend_from_slice(request.snapshot.digest().as_array());
    bytes.extend_from_slice(legal.candidate_set_digest.as_array());
    for value in [
        request.budget.total_micros,
        request.budget.objective_micros,
        request.budget.utility_micros,
        request.budget.neural_micros,
        request.budget.prompt_micros,
        request.budget.intuition_micros,
        request.budget.context_micros,
        request.budget.evaluation_micros,
    ] {
        bytes.extend_from_slice(&value.to_be_bytes());
    }
    Ok(Digest32::of_bytes(&bytes))
