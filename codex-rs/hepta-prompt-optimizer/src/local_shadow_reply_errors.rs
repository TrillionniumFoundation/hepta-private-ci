//! Original domain-error mapping after the supplied first-error location has
//! satisfied every preceding constraint. No alternative error is produced.

use codex_hepta_types::StableId;

use super::super::ArithmeticInvariant;
use super::super::InsufficientEvidence;
use super::super::IntegrityMismatch;
use super::super::InvalidInput;
use super::super::LOCAL_NO_INTERVENTION_ID;
use super::super::LocalHardConstraint;
use super::super::LocalShadowError;
use super::super::LocalShadowInput;
use super::reply::constraint_key;
use super::reply::require;

fn index(value: u64) -> usize {
    usize::try_from(value)
        .unwrap_or_else(|error| panic!("local shadow error witness index: {error}"))
}

fn known(input: &LocalShadowInput, id: &StableId) -> bool {
    input
        .factor_candidates
        .iter()
        .any(|candidate| &candidate.candidate_id == id)
}

pub(super) fn decode(
    input: &LocalShadowInput,
    status: u64,
    first: u64,
    second: u64,
) -> LocalShadowError {
    let prefix = if input.factor_candidates.len() == usize::MAX {
        1
    } else if input.factor_candidates.len() > 127 {
        2
    } else if input.maximum_selected_factors > 16 {
        3
    } else if input.interaction_edges.len() > 512 {
        4
    } else if input.hard_constraints.len() > 512 {
        5
    } else if input.token_budget > 1_000_000 {
        6
    } else {
        0
    };
    if prefix != 0 {
        require(status == prefix && first == 0 && second == 0);
    } else {
        super::error_precedence::admit(input, status, first, second);
    }
    let invalid = LocalShadowError::InvalidInput;
    let insufficient = LocalShadowError::InsufficientEvidence;
    let arithmetic = LocalShadowError::ArithmeticInvariant;
    match status {
        1 => arithmetic(ArithmeticInvariant::CandidateCount),
        2 => invalid(InvalidInput::TotalCandidateLimitExceeded),
        3 => invalid(InvalidInput::SelectedFactorLimitExceeded),
        4 => invalid(InvalidInput::InteractionEdgeLimitExceeded),
        5 => invalid(InvalidInput::HardConstraintLimitExceeded),
        6 => invalid(InvalidInput::TokenBudgetLimitExceeded),
        7 => {
            require(first == 0 && second == 0 && input.decision_id.as_str().is_empty());
            invalid(InvalidInput::EmptyIdentifier("decision"))
        }
        8..=11 => {
            require(first == 0 && second == 0);
            let (digest, label) = match status {
                8 => (input.objective_digest, "objective"),
                9 => (input.state_digest, "state"),
                10 => (input.registry_snapshot_digest, "registry snapshot"),
                11 => (
                    input.no_intervention.registry_digest,
                    "no-intervention registry",
                ),
                _ => unreachable!(),
            };
            require(digest.is_zero());
            invalid(InvalidInput::EmptyDigest(label))
        }
        12 => {
            require(
                first == 0
                    && second == 0
                    && input.no_intervention.arm_id.as_str() != LOCAL_NO_INTERVENTION_ID,
            );
            invalid(InvalidInput::InvalidNoInterventionIdentity(
                input.no_intervention.arm_id.to_string(),
            ))
        }
        13 => {
            require(
                first == 0
                    && second == 0
                    && input.no_intervention.support_reference_digest.is_zero(),
            );
            insufficient(InsufficientEvidence::EmptySupportReference(
                "no-intervention baseline",
            ))
        }
        14 => {
            require(
                first == 0
                    && second == 0
                    && input.no_intervention.registry_digest != input.registry_snapshot_digest,
            );
            LocalShadowError::IntegrityMismatch(IntegrityMismatch::RegistrySnapshot(
                input.no_intervention.arm_id.to_string(),
            ))
        }
        15..=25 => {
            let at = index(first);
            let Some(candidate) = input.factor_candidates.get(at) else {
                panic!("HIA local shadow candidate error witness is outside original input");
            };
            if !matches!(status, 18..=20) {
                require(second == 0);
            }
            match status {
                15..=17 => {
                    let (id, label) = match status {
                        15 => (&candidate.candidate_id, "factor candidate"),
                        16 => (&candidate.factor_id, "factor"),
                        17 => (&candidate.realization_id, "realization"),
                        _ => unreachable!(),
                    };
                    require(id.as_str().is_empty());
                    invalid(InvalidInput::EmptyIdentifier(label))
                }
                18 => {
                    if second == u64::MAX {
                        require(candidate.candidate_id == input.no_intervention.arm_id);
                    } else {
                        let prior = index(second);
                        require(prior < at);
                        require(
                            candidate.candidate_id == input.factor_candidates[prior].candidate_id,
                        );
                    }
                    invalid(InvalidInput::DuplicateCandidate(
                        candidate.candidate_id.to_string(),
                    ))
                }
                19 | 20 => {
                    let prior = index(second);
                    require(prior < at);
                    let original = &input.factor_candidates[prior];
                    if status == 19 {
                        require(candidate.factor_id == original.factor_id);
                        invalid(InvalidInput::DuplicateFactor(
                            candidate.factor_id.to_string(),
                        ))
                    } else {
                        require(candidate.realization_id == original.realization_id);
                        invalid(InvalidInput::DuplicateRealization(
                            candidate.realization_id.to_string(),
                        ))
                    }
                }
                21 => {
                    require(candidate.registry_digest != input.registry_snapshot_digest);
                    LocalShadowError::IntegrityMismatch(IntegrityMismatch::RegistrySnapshot(
                        candidate.candidate_id.to_string(),
                    ))
                }
                22 => {
                    require(candidate.support_digest.is_zero());
                    insufficient(InsufficientEvidence::EmptySupportReference(
                        "factor candidate",
                    ))
                }
                23 => {
                    require(!candidate.admitted);
                    invalid(InvalidInput::UnadmittedFactor(
                        candidate.candidate_id.to_string(),
                    ))
                }
                24 => {
                    require(!candidate.legal);
                    invalid(InvalidInput::IllegalFactor(
                        candidate.candidate_id.to_string(),
                    ))
                }
                25 => {
                    require(candidate.cost == 0);
                    invalid(InvalidInput::InvalidFactorCost(
                        candidate.candidate_id.to_string(),
                    ))
                }
                _ => unreachable!(),
            }
        }
        26 => {
            let at = index(first);
            require(second == 0 && at > 0 && at < input.factor_candidates.len());
            require(
                input.factor_candidates[at - 1].candidate_id
                    >= input.factor_candidates[at].candidate_id,
            );
            invalid(InvalidInput::NonCanonicalCandidateOrder)
        }
        27..=31 => {
            let at = index(first);
            let Some(edge) = input.interaction_edges.get(at) else {
                panic!("HIA local shadow interaction error witness is outside original input");
            };
            match status {
                27 => {
                    require(second == 0 && edge.left_candidate_id >= edge.right_candidate_id);
                    invalid(InvalidInput::InvalidInteractionEndpoints)
                }
                28 => {
                    require(second <= 1);
                    let endpoint = if second == 0 {
                        &edge.left_candidate_id
                    } else {
                        &edge.right_candidate_id
                    };
                    require(endpoint == &input.no_intervention.arm_id || !known(input, endpoint));
                    invalid(InvalidInput::UnknownInteractionEndpoint(
                        endpoint.to_string(),
                    ))
                }
                29 => {
                    require(second == 0 && edge.support_reference_digest.is_zero());
                    insufficient(InsufficientEvidence::EmptySupportReference(
                        "pair interaction",
                    ))
                }
                30 => {
                    let prior = index(second);
                    require(prior < at);
                    let original = &input.interaction_edges[prior];
                    require(
                        edge.left_candidate_id == original.left_candidate_id
                            && edge.right_candidate_id == original.right_candidate_id,
                    );
                    invalid(InvalidInput::DuplicateInteractionEdge(
                        edge.left_candidate_id.to_string(),
                        edge.right_candidate_id.to_string(),
                    ))
                }
                31 => {
                    require(second == 0 && at > 0);
                    let prior = &input.interaction_edges[at - 1];
                    require(
                        (&prior.left_candidate_id, &prior.right_candidate_id)
                            >= (&edge.left_candidate_id, &edge.right_candidate_id),
                    );
                    invalid(InvalidInput::NonCanonicalInteractionOrder)
                }
                _ => unreachable!(),
            }
        }
        32..=36 => {
            let at = index(first);
            let Some(constraint) = input.hard_constraints.get(at) else {
                panic!("HIA local shadow constraint error witness is outside original input");
            };
            let (kind, left, right) = constraint_key(constraint);
            match status {
                32 => {
                    require(second == 0 && (left == right || (kind == 0 && left > right)));
                    invalid(InvalidInput::InvalidHardConstraintEndpoints)
                }
                33 => {
                    require(second <= 1);
                    let endpoint = if second == 0 { left } else { right };
                    require(endpoint == &input.no_intervention.arm_id || !known(input, endpoint));
                    invalid(InvalidInput::UnknownHardConstraintEndpoint(
                        endpoint.to_string(),
                    ))
                }
                34 => {
                    let support = match constraint {
                        LocalHardConstraint::Conflict {
                            support_reference_digest,
                            ..
                        }
                        | LocalHardConstraint::Requires {
                            support_reference_digest,
                            ..
                        } => support_reference_digest,
                    };
                    require(second == 0 && support.is_zero());
                    insufficient(InsufficientEvidence::EmptySupportReference(
                        "hard constraint",
                    ))
                }
                35 => {
                    let prior = index(second);
                    require(
                        prior < at
                            && constraint_key(&input.hard_constraints[prior])
                                == (kind, left, right),
                    );
                    invalid(InvalidInput::DuplicateHardConstraint(
                        if kind == 0 { "conflict" } else { "requires" },
                        left.to_string(),
                        right.to_string(),
                    ))
                }
                36 => {
                    require(
                        second == 0
                            && at > 0
                            && constraint_key(&input.hard_constraints[at - 1])
                                >= (kind, left, right),
                    );
                    invalid(InvalidInput::NonCanonicalHardConstraintOrder)
                }
                _ => unreachable!(),
            }
        }
        37 => {
            let left = index(first);
            let right = index(second);
            require(
                input.maximum_selected_factors > 1
                    && left < right
                    && right < input.factor_candidates.len(),
            );
            let left = &input.factor_candidates[left].candidate_id;
            let right = &input.factor_candidates[right].candidate_id;
            require(
                !input.interaction_edges.iter().any(|edge| {
                    &edge.left_candidate_id == left && &edge.right_candidate_id == right
                }),
            );
            insufficient(InsufficientEvidence::MissingPairInteraction(
                left.to_string(),
                right.to_string(),
            ))
        }
        _ => panic!("HIA local shadow returned unknown domain status {status}"),
    }
}
