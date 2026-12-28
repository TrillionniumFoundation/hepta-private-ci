//! Complete structured policy input, without a selected action or later outcome.

use codex_hepta_intuition::*;
use codex_hepta_types::StableId;
use serde::Deserialize;
use serde::Serialize;

use super::MAX_CANDIDATES;
use super::PredecisionInputErrorV1 as E;

type Hash = [u8; 32];
type Candidate = (String, bool, bool, i64, u64, u64, u64, Hash);
type Request = (
    String,
    String,
    [Hash; 4],
    [u64; 5],
    u8,
    ([Hash; 7], [u32; 2]),
    ([Hash; 4], [u64; 3], u32),
    ([Hash; 4], [u64; 4], u32),
    Option<(Hash, u64, u64)>,
    Vec<Candidate>,
);
type Run = (
    String,
    String,
    Hash,
    (String, Hash, String, Hash, Vec<(String, Hash)>, u32),
    [u64; 8],
);

#[derive(Clone, Debug, Eq, PartialEq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Record {
    pub profile: String,
    pub owner: String,
    pub spawn_generation: u64,
    pub run_id: String,
    pub run_generation: u64,
    pub publication_sequence: u64,
    pub run_start_record: Hash,
    pub run_start_chain: Hash,
    pub objective_observation: Hash,
    pub objective_digest: Hash,
    pub canonical_snapshot: Hash,
    pub expected_decision_record_id: String,
    pub run_context: String,
    pub request: String,
}

pub(super) fn run_bytes(
    run: &codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1,
) -> Result<Vec<u8>, E> {
    use codex_hepta_intelligence::CanonicalBudgetV1;
    use codex_hepta_intelligence::CanonicalIntelligenceRunRequestV1;
    use codex_hepta_intelligence::LegalActionCandidateSetRequestV1;
    use codex_hepta_intelligence::LegalActionCandidateV1;
    let CanonicalIntelligenceRunRequestV1 {
        run_id,
        snapshot,
        legal_candidates,
        budget,
    } = run;
    let LegalActionCandidateSetRequestV1 {
        candidate_set_id,
        state_digest,
        generator_id,
        grammar_digest,
        candidates,
        support_floor_ppm,
    } = legal_candidates;
    if !(1..=MAX_CANDIDATES).contains(&candidates.len()) {
        return Err(E::Capacity);
    }
    let candidates = candidates
        .iter()
        .map(|c| {
            let LegalActionCandidateV1 {
                candidate_id,
                support_digest,
            } = c;
            (candidate_id.to_string(), support_digest.into_array())
        })
        .collect();
    let CanonicalBudgetV1 {
        total_micros,
        objective_micros,
        utility_micros,
        neural_micros,
        prompt_micros,
        intuition_micros,
        context_micros,
        evaluation_micros,
    } = budget;
    let value: Run = (
        "hepta.agentd.structured-invocation-context.v1".into(),
        run_id.to_string(),
        snapshot.digest().into_array(),
        (
            candidate_set_id.to_string(),
            state_digest.into_array(),
            generator_id.to_string(),
            grammar_digest.into_array(),
            candidates,
            *support_floor_ppm,
        ),
        [
            *total_micros,
            *objective_micros,
            *utility_micros,
            *neural_micros,
            *prompt_micros,
            *intuition_micros,
            *context_micros,
            *evaluation_micros,
        ],
    );
    serde_json::to_vec(&value).map_err(|_| E::InvalidInput)
}

/// Exhaustive destructuring makes each new policy field an encoding obligation.
pub(super) fn request_bytes(r: &CalibratedDecisionRequestV1) -> Result<Vec<u8>, E> {
    if !(1..=MAX_CANDIDATES).contains(&r.candidates.len()) {
        return Err(E::Capacity);
    }
    let CalibratedDecisionRequestV1 {
        decision_id,
        objective_digest,
        objective_class_digest,
        state_digest,
        policy_digest,
        policy_generation,
        sequence,
        minimum_confidence,
        maximum_ece_ppm,
        maximum_ood_false_acceptance_ppm,
        risk_class,
        completeness,
        calibration,
        ood,
        assignment,
        candidates,
    } = r;
    let CandidateSetCompletenessBindingV1 {
        receipt_digest,
        generator_digest,
        grammar_digest,
        hard_filter_digest,
        truncation_digest,
        candidate_set_digest,
        canonical_order_digest,
        candidate_count,
        omitted_count_bound,
    } = completeness;
    let completeness = (
        [
            *receipt_digest,
            *generator_digest,
            *grammar_digest,
            *hard_filter_digest,
            *truncation_digest,
            *candidate_set_digest,
            *canonical_order_digest,
        ]
        .map(codex_hepta_types::Digest32::into_array),
        [*candidate_count, *omitted_count_bound],
    );
    let CalibrationArtifactV1 {
        artifact_digest,
        policy_digest: calibration_policy,
        objective_class_digest: calibration_class,
        generation,
        valid_from_sequence,
        expires_after_sequence,
        measured_ece_ppm,
        subgroup_audit_digest,
    } = calibration;
    let calibration = (
        [
            *artifact_digest,
            *calibration_policy,
            *calibration_class,
            *subgroup_audit_digest,
        ]
        .map(codex_hepta_types::Digest32::into_array),
        [*generation, *valid_from_sequence, *expires_after_sequence],
        *measured_ece_ppm,
    );
    let OodArtifactV1 {
        artifact_digest,
        policy_digest: ood_policy,
        detector_digest,
        support_digest,
        generation,
        valid_from_sequence,
        expires_after_sequence,
        maximum_in_domain_score,
        measured_false_acceptance_ppm,
    } = ood;
    let ood = (
        [
            *artifact_digest,
            *ood_policy,
            *detector_digest,
            *support_digest,
        ]
        .map(codex_hepta_types::Digest32::into_array),
        [
            *generation,
            *valid_from_sequence,
            *expires_after_sequence,
            maximum_in_domain_score.raw(),
        ],
        *measured_false_acceptance_ppm,
    );
    let assignment = match assignment {
        AssignmentModeV1::Deterministic => None,
        AssignmentModeV1::CounterBased {
            random_stream_digest,
            draw,
            abstain_probability,
        } => Some((
            random_stream_digest.into_array(),
            draw.raw(),
            abstain_probability.raw(),
        )),
    };
    let candidates = candidates
        .iter()
        .map(|c| {
            let CalibratedActionCandidateV1 {
                candidate_id,
                legal,
                hard_veto,
                utility,
                calibrated_confidence,
                ood_score,
                assignment_probability,
                support_digest,
            } = c;
            (
                candidate_id.to_string(),
                *legal,
                *hard_veto,
                utility.raw(),
                calibrated_confidence.raw(),
                ood_score.raw(),
                assignment_probability.raw(),
                support_digest.into_array(),
            )
        })
        .collect();
    let value: Request = (
        "hepta.agentd.structured-predecision-request.v1".into(),
        decision_id.to_string(),
        [
            *objective_digest,
            *objective_class_digest,
            *state_digest,
            *policy_digest,
        ]
        .map(codex_hepta_types::Digest32::into_array),
        [
            *policy_generation,
            *sequence,
            minimum_confidence.raw(),
            u64::from(*maximum_ece_ppm),
            u64::from(*maximum_ood_false_acceptance_ppm),
        ],
        match risk_class {
            RiskClass::Low => 0,
            RiskClass::Elevated => 1,
            RiskClass::High => 2,
        },
        completeness,
        calibration,
        ood,
        assignment,
        candidates,
    );
    let bytes = serde_json::to_vec(&value).map_err(|_| E::InvalidInput)?;
    validate_request(&bytes)?;
    Ok(bytes)
}

fn validate_request(bytes: &[u8]) -> Result<Request, E> {
    if bytes.len() > 64 * 1024 {
        return Err(E::Capacity);
    }
    let value: Request = serde_json::from_slice(bytes).map_err(|_| E::Corrupt)?;
    if value.0 != "hepta.agentd.structured-predecision-request.v1"
        || StableId::new(&value.1).is_err()
        || value.4 > 2
        || !(1..=MAX_CANDIDATES).contains(&value.9.len())
        || value.9.iter().any(|c| StableId::new(&c.0).is_err())
        || serde_json::to_vec(&value).map_err(|_| E::Corrupt)? != bytes
    {
        return Err(E::Corrupt);
    }
    Ok(value)
}

/// Decode only public descriptive values using this exact existing wire.
/// This does not construct an observed invocation, source, or grant.
pub(super) fn descriptive_request_from_bytes(
    bytes: &[u8],
) -> Result<CalibratedDecisionRequestV1, E> {
    use codex_hepta_types::Digest32;
    use codex_hepta_types::FixedQ32;
    use codex_hepta_types::ProbabilityQ32;
    let (
        _,
        decision_id,
        hashes,
        numbers,
        risk,
        completeness,
        calibration,
        ood,
        assignment,
        candidates,
    ) = validate_request(bytes)?;
    let hash = Digest32::from_array;
    let probability = |raw| ProbabilityQ32::from_raw(raw).map_err(|_| E::InvalidInput);
    let [objective, class, state, policy] = hashes;
    let [generation, sequence, confidence, ece, false_acceptance] = numbers;
    let ([receipt, generator, grammar, filter, truncation, set, order], [count, omitted]) =
        completeness;
    let (
        [artifact, calibration_policy, calibration_class, subgroups],
        [cal_generation, cal_from, cal_until],
        measured_ece,
    ) = calibration;
    let (
        [ood_artifact, ood_policy, detector, support],
        [ood_generation, ood_from, ood_until, maximum_score],
        measured_false_acceptance,
    ) = ood;
    let request = CalibratedDecisionRequestV1 {
        decision_id: StableId::new(decision_id).map_err(|_| E::InvalidInput)?,
        objective_digest: hash(objective),
        objective_class_digest: hash(class),
        state_digest: hash(state),
        policy_digest: hash(policy),
        policy_generation: generation,
        sequence,
        minimum_confidence: probability(confidence)?,
        maximum_ece_ppm: u32::try_from(ece).map_err(|_| E::InvalidInput)?,
        maximum_ood_false_acceptance_ppm: u32::try_from(false_acceptance)
            .map_err(|_| E::InvalidInput)?,
        risk_class: match risk {
            0 => RiskClass::Low,
            1 => RiskClass::Elevated,
            2 => RiskClass::High,
            _ => return Err(E::InvalidInput),
        },
        completeness: CandidateSetCompletenessBindingV1 {
            receipt_digest: hash(receipt),
            generator_digest: hash(generator),
            grammar_digest: hash(grammar),
            hard_filter_digest: hash(filter),
            truncation_digest: hash(truncation),
            candidate_set_digest: hash(set),
            canonical_order_digest: hash(order),
            candidate_count: count,
            omitted_count_bound: omitted,
        },
        calibration: CalibrationArtifactV1 {
            artifact_digest: hash(artifact),
            policy_digest: hash(calibration_policy),
            objective_class_digest: hash(calibration_class),
            generation: cal_generation,
            valid_from_sequence: cal_from,
            expires_after_sequence: cal_until,
            measured_ece_ppm: measured_ece,
            subgroup_audit_digest: hash(subgroups),
        },
        ood: OodArtifactV1 {
            artifact_digest: hash(ood_artifact),
            policy_digest: hash(ood_policy),
            detector_digest: hash(detector),
            support_digest: hash(support),
            generation: ood_generation,
            valid_from_sequence: ood_from,
            expires_after_sequence: ood_until,
            maximum_in_domain_score: probability(maximum_score)?,
            measured_false_acceptance_ppm: measured_false_acceptance,
        },
        assignment: match assignment {
            None => AssignmentModeV1::Deterministic,
            Some((stream, draw, abstain)) => AssignmentModeV1::CounterBased {
                random_stream_digest: hash(stream),
                draw: probability(draw)?,
                abstain_probability: probability(abstain)?,
            },
        },
        candidates: candidates
            .into_iter()
            .map(
                |(id, legal, veto, utility, confidence, score, assignment, support)| {
                    Ok(CalibratedActionCandidateV1 {
                        candidate_id: StableId::new(id).map_err(|_| E::InvalidInput)?,
                        legal,
                        hard_veto: veto,
                        utility: FixedQ32::from_raw(utility),
                        calibrated_confidence: probability(confidence)?,
                        ood_score: probability(score)?,
                        assignment_probability: probability(assignment)?,
                        support_digest: hash(support),
                    })
                },
            )
            .collect::<Result<_, E>>()?,
    };
    if request_bytes(&request)? != bytes {
        return Err(E::Corrupt);
    }
    Ok(request)
}

pub(super) fn decode(bytes: &[u8]) -> Result<Record, E> {
    if bytes.len() > 128 * 1024 {
        return Err(E::Capacity);
    }
    let r: Record = serde_json::from_slice(bytes).map_err(|_| E::Corrupt)?;
    if r.profile != "hepta.agentd.durable-invocation-input.v1"
        || r.spawn_generation == 0
        || r.run_generation == 0
        || r.publication_sequence == 0
        || codex_hepta_contracts::AgentId::parse(&r.owner).is_err()
        || StableId::new(&r.run_id).is_err()
        || StableId::new(&r.expected_decision_record_id).is_err()
        || [
            r.run_start_record,
            r.run_start_chain,
            r.objective_observation,
            r.objective_digest,
            r.canonical_snapshot,
        ]
        .contains(&[0; 32])
        || serde_json::to_vec(&r).map_err(|_| E::Corrupt)? != bytes
    {
        return Err(E::Corrupt);
    }
    let request = validate_request(r.request.as_bytes())?;
    let run: Run = serde_json::from_str(&r.run_context).map_err(|_| E::Corrupt)?;
    if run.0 != "hepta.agentd.structured-invocation-context.v1"
        || run.1 != r.run_id
        || run.2 != r.canonical_snapshot
        || !(1..=MAX_CANDIDATES).contains(&run.3.4.len())
        || run.3.1 != r.objective_digest
        || StableId::new(&run.3.0).is_err()
        || StableId::new(&run.3.2).is_err()
        || run
            .3
            .4
            .iter()
            .map(|c| &c.0)
            .ne(request.9.iter().map(|c| &c.0))
        || serde_json::to_vec(&run).map_err(|_| E::Corrupt)? != r.run_context.as_bytes()
    {
        return Err(E::ContextMismatch);
    }
    let owner = codex_hepta_contracts::AgentId::parse(&r.owner).map_err(|_| E::Corrupt)?;
    let decision_id = StableId::new(&request.1).map_err(|_| E::Corrupt)?;
    let expected = crate::intuition_policy::intuition_policy_record_id_v1(
        &owner,
        r.spawn_generation,
        &decision_id,
        codex_hepta_types::Digest32::from_array(request.2[3]),
        request.3[1],
    )
    .map_err(|_| E::Corrupt)?;
    if request.2[0] != r.objective_digest || expected.as_str() != r.expected_decision_record_id {
        return Err(E::ContextMismatch);
    }
    Ok(r)
}
