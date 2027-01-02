use super::*;
use crate::*;
use pretty_assertions::assert_eq;
use std::collections::BTreeSet;

fn candidate(name: &str, gain: i64, cost: u64) -> PromptCandidate {
    PromptCandidate {
        candidate_id: StableId::new(name).expect("candidate identity"),
        factor_id: StableId::new(&format!("factor:{name}")).expect("factor identity"),
        realization_id: StableId::new(&format!("realization:{name}"))
            .expect("realization identity"),
        admitted: true,
        legal: true,
        expected_gain: FixedQ32::from_raw(gain),
        cost,
        registry_digest: Digest32::of_bytes(b"native-portfolio-registry"),
        support_digest: Digest32::of_bytes(name.as_bytes()),
    }
}

fn request(
    candidates: Vec<PromptCandidate>,
    budget: u64,
    maximum_selected: usize,
) -> OptimizationRequest {
    OptimizationRequest {
        decision_id: StableId::new("decision:native-portfolio").expect("decision identity"),
        objective_digest: Digest32::of_bytes(b"native-portfolio-objective"),
        registry_snapshot_digest: Digest32::of_bytes(b"native-portfolio-registry"),
        budget,
        maximum_selected,
        candidates,
    }
}

#[test]
fn native_graph_constraints_match_complete_reference_receipts() {
    for budget in [0, 1, 10, MAX_BUDGET] {
        for maximum_selected in [1, 2, MAX_SELECTED] {
            for gain in [-1, 0, 1, 10] {
                for flags in 0_u8..16 {
                    for cost in [1, budget + 1, u64::MAX] {
                        let anchor = candidate("anchor", /*gain*/ 100, /*cost*/ 1);
                        let mut probe = candidate("probe", gain, cost);
                        probe.admitted = flags & 1 != 0;
                        probe.legal = flags & 2 != 0;
                        let pair = canonical_factor_pair(&anchor.factor_id, &probe.factor_id);
                        let conflicts = if flags & 4 != 0 {
                            BTreeSet::from([pair.clone()])
                        } else {
                            BTreeSet::new()
                        };
                        let substitutes = if flags & 8 != 0 {
                            BTreeSet::from([pair])
                        } else {
                            BTreeSet::new()
                        };
                        let mut value = request(vec![probe, anchor], budget, maximum_selected);
                        let expected = reference_optimize(value.clone(), &conflicts, &substitutes);
                        assert_eq!(
                            optimize_with_factor_graph_constraints(
                                value.clone(),
                                &conflicts,
                                &substitutes
                            ),
                            expected,
                            "budget {budget}, limit {maximum_selected}, gain {gain}, cost {cost}, flags {flags}"
                        );
                        value.candidates.reverse();
                        assert_eq!(
                            optimize_with_factor_graph_constraints(value, &conflicts, &substitutes),
                            expected
                        );
                    }
                }
            }
        }
    }
}

#[test]
fn native_optimizer_matches_original_at_capacity_and_integer_bounds() {
    let mut cases = vec![
        request(Vec::new(), /*budget*/ 0, MAX_SELECTED),
        request(
            vec![
                candidate("z", /*gain*/ 7, /*cost*/ 1),
                candidate("a", /*gain*/ 7, /*cost*/ 1),
            ],
            /*budget*/ 1,
            /*maximum_selected*/ 1,
        ),
        request(
            vec![
                candidate("maximum", i64::MAX, /*cost*/ 1),
                candidate("one", /*gain*/ 1, /*cost*/ 1),
            ],
            /*budget*/ 2,
            /*maximum_selected*/ 2,
        ),
        request(
            vec![
                candidate("maximum-less-one", i64::MAX - 1, /*cost*/ 1),
                candidate("one", /*gain*/ 1, /*cost*/ 1),
            ],
            /*budget*/ 2,
            /*maximum_selected*/ 2,
        ),
        request(
            vec![
                candidate("minimum", i64::MIN, /*cost*/ 1),
                candidate("zero", /*gain*/ 0, /*cost*/ 1),
                candidate("maximum", i64::MAX, /*cost*/ 1),
            ],
            /*budget*/ 1,
            /*maximum_selected*/ 1,
        ),
        request(
            vec![
                candidate("expensive", /*gain*/ 20, u64::MAX),
                candidate("affordable", /*gain*/ 10, /*cost*/ 1),
            ],
            MAX_BUDGET,
            MAX_SELECTED,
        ),
    ];
    for count in [128, 129, MAX_CANDIDATES] {
        cases.push(request(
            (0..count)
                .map(|index| {
                    candidate(
                        &format!("candidate:{index:04}"),
                        /*gain*/ 1,
                        /*cost*/ 1,
                    )
                })
                .collect(),
            MAX_BUDGET,
            MAX_SELECTED,
        ));
    }
    for mut value in cases {
        let expected = reference_optimize(value.clone(), &BTreeSet::new(), &BTreeSet::new());
        assert_eq!(optimize(value.clone()), expected);
        value.candidates.reverse();
        assert_eq!(optimize(value), expected);
    }
}

#[test]
fn native_keeps_complete_validation_before_numeric_decisions() {
    let overflowing = vec![
        candidate("maximum", i64::MAX, /*cost*/ 1),
        candidate("one", /*gain*/ 1, /*cost*/ 1),
    ];
    let mut cases = Vec::new();
    for kind in 0..4 {
        let mut value = request(
            overflowing.clone(),
            /*budget*/ 2,
            /*maximum_selected*/ 2,
        );
        let mut invalid = candidate("late", /*gain*/ -1, /*cost*/ 1);
        match kind {
            0 => invalid.registry_digest = Digest32::of_bytes(b"other-registry"),
            1 => invalid.support_digest = Digest32::ZERO,
            2 => invalid.cost = 0,
            3 => invalid.candidate_id = value.candidates[0].candidate_id.clone(),
            _ => unreachable!("bounded fixture"),
        }
        value.candidates.push(invalid);
        cases.push(value);
    }
    for maximum_selected in [0, MAX_SELECTED + 1] {
        cases.push(request(
            overflowing.clone(),
            MAX_BUDGET + 1,
            maximum_selected,
        ));
    }
    cases.push(request(overflowing.clone(), MAX_BUDGET + 1, MAX_SELECTED));
    let mut zero_digest = request(overflowing, /*budget*/ 2, /*maximum_selected*/ 2);
    zero_digest.objective_digest = Digest32::ZERO;
    zero_digest.registry_snapshot_digest = Digest32::ZERO;
    cases.push(zero_digest);
    cases.push(request(
        (0..=MAX_CANDIDATES)
            .map(|index| {
                candidate(
                    &format!("candidate:{index:04}"),
                    /*gain*/ 1,
                    /*cost*/ 1,
                )
            })
            .collect(),
        MAX_BUDGET + 1,
        /*maximum_selected*/ 0,
    ));
    for value in cases {
        let expected = reference_optimize(value.clone(), &BTreeSet::new(), &BTreeSet::new());
        assert!(expected.is_err());
        assert!(!matches!(expected, Err(Error::Arithmetic)));
        assert_eq!(optimize(value), expected);
    }
}

fn forged_reply<const CASE: u8>(
    source: &[u8],
    output: &mut [u8],
    workspace: &mut [u8],
) -> Result<u32, NativeAbiError> {
    assert!(workspace.is_empty());
    let words = source
        .chunks_exact(/*chunk_size*/ 8)
        .map(|bytes| u64::from_le_bytes(bytes.try_into().expect("word")))
        .collect::<Vec<_>>();
    let mut reply = [
        0,
        0,
        words[1] - 1,
        words[2] + 1,
        words[4] + words[6],
        words[5],
    ];
    match CASE {
        0 | 1 => {}
        2 => reply[3] = words[2],
        3 => reply[4] = 1_u64 << 63,
        4 => reply[0] = 9,
        5 => reply = [1, 8, words[1] - 1, words[2], words[4], words[5]],
        6 => reply = [0, 6, words[1] - 1, words[2], words[4], words[5]],
        7 => return Err(NativeAbiError::InvalidRequest),
        8 => return Err(NativeAbiError::InsufficientBuffer),
        _ => unreachable!("bounded fixture"),
    }
    for (slot, word) in output[..48].chunks_exact_mut(/*chunk_size*/ 8).zip(reply) {
        slot.copy_from_slice(&word.to_le_bytes());
    }
    output[48..].copy_from_slice(source);
    if CASE == 0 {
        output[48] ^= 1;
    }
    Ok(if CASE == 1 { 151 } else { 152 })
}

#[test]
fn native_boundary_rejects_transport_and_reply_corruption() {
    let value = candidate("probe", /*gain*/ 5, /*cost*/ 1);
    let original_candidate = value.clone();
    let state = State {
        remaining: 5,
        count: 1,
        total_gain: FixedQ32::from_raw(/*raw*/ 7),
        marginal_excluded_gain: FixedQ32::from_raw(/*raw*/ 3),
    };
    let invokers: [NativeInvoker; 9] = [
        forged_reply::<0>,
        forged_reply::<1>,
        forged_reply::<2>,
        forged_reply::<3>,
        forged_reply::<4>,
        forged_reply::<5>,
        forged_reply::<6>,
        forged_reply::<7>,
        forged_reply::<8>,
    ];
    for invoke in invokers {
        assert_eq!(
            decide_with(
                Request {
                    state,
                    candidate: &value,
                    maximum_selected: 3,
                    budget: 10,
                    conflict: false,
                    substitute: false
                },
                invoke
            ),
            Err(Error::NativeBoundary)
        );
        assert_eq!(value, original_candidate);
    }
}

#[test]
fn native_domain_overflow_preserves_input_and_original_error() {
    let value = candidate("overflow", i64::MAX, /*cost*/ 1);
    let original_candidate = value.clone();
    let state = State {
        remaining: 1,
        count: 1,
        total_gain: FixedQ32::from_raw(/*raw*/ 1),
        marginal_excluded_gain: FixedQ32::ZERO,
    };
    assert_eq!(
        decide(Request {
            state,
            candidate: &value,
            maximum_selected: 2,
            budget: 2,
            conflict: false,
            substitute: false
        }),
        Err(Error::Arithmetic)
    );
    assert_eq!(value, original_candidate);
}

// The complete original Rust function follows unchanged except for its test name.

fn reference_optimize(
    mut request: OptimizationRequest,
    conflicts: &BTreeSet<(StableId, StableId)>,
    substitutes: &BTreeSet<(StableId, StableId)>,
) -> Result<PromptPortfolioReceipt, Error> {
    validate_request(&request)?;
    request.candidates.sort_by(|left, right| {
        right
            .expected_gain
            .cmp(&left.expected_gain)
            .then_with(|| left.cost.cmp(&right.cost))
            .then_with(|| left.candidate_id.cmp(&right.candidate_id))
    });

    let mut seen = BTreeSet::new();
    for candidate in &request.candidates {
        if !seen.insert(candidate.candidate_id.clone()) {
            return Err(Error::DuplicateCandidate(
                candidate.candidate_id.to_string(),
            ));
        }
        if candidate.registry_digest != request.registry_snapshot_digest {
            return Err(Error::RegistrySnapshotMismatch(
                candidate.candidate_id.to_string(),
            ));
        }
        if candidate.support_digest.is_zero() {
            return Err(Error::EmptyDigest("candidate support"));
        }
        if candidate.cost == 0 {
            return Err(Error::ZeroCost(candidate.candidate_id.to_string()));
        }
    }

    let mut selected = Vec::new();
    let mut selected_factor_ids = BTreeSet::new();
    let mut decisions = Vec::with_capacity(request.candidates.len());
    let mut remaining = request.budget;
    let mut total_gain = FixedQ32::ZERO;
    let mut marginal_excluded_gain = FixedQ32::ZERO;

    for candidate in &request.candidates {
        let disposition = if !candidate.admitted {
            CandidateDisposition::NotAdmitted
        } else if !candidate.legal {
            CandidateDisposition::Illegal
        } else if candidate.expected_gain <= FixedQ32::ZERO {
            CandidateDisposition::NonPositiveGain
        } else if selected_factor_ids.iter().any(|selected_factor| {
            let pair = canonical_factor_pair(&candidate.factor_id, selected_factor);
            conflicts.contains(&pair)
        }) {
            CandidateDisposition::GraphConflict
        } else if selected_factor_ids.iter().any(|selected_factor| {
            let pair = canonical_factor_pair(&candidate.factor_id, selected_factor);
            substitutes.contains(&pair)
        }) {
            CandidateDisposition::GraphSubstitute
        } else if selected.len() >= request.maximum_selected {
            marginal_excluded_gain = marginal_excluded_gain.max(candidate.expected_gain);
            CandidateDisposition::SelectionLimit
        } else if candidate.cost > remaining {
            marginal_excluded_gain = marginal_excluded_gain.max(candidate.expected_gain);
            CandidateDisposition::OverBudget
        } else {
            remaining = remaining
                .checked_sub(candidate.cost)
                .ok_or(Error::Arithmetic)?;
            total_gain = total_gain
                .checked_add(candidate.expected_gain)
                .map_err(|_| Error::Arithmetic)?;
            selected.push(candidate.candidate_id.clone());
            selected_factor_ids.insert(candidate.factor_id.clone());
            CandidateDisposition::Selected
        };
        decisions.push(CandidateDecision {
            candidate_id: candidate.candidate_id.clone(),
            disposition,
        });
    }

    let total_cost = request
        .budget
        .checked_sub(remaining)
        .ok_or(Error::Arithmetic)?;
    let receipt_digest = digest_receipt(
        DEFAULT_PORTFOLIO_RECEIPT_DOMAIN,
        &request,
        &selected,
        &decisions,
        total_cost,
        total_gain,
        marginal_excluded_gain,
    );

    Ok(PromptPortfolioReceipt {
        decision_id: request.decision_id,
        selected,
        decisions,
        total_cost,
        total_expected_gain: total_gain,
        unspent_budget: remaining,
        marginal_excluded_gain,
        receipt_digest,
        authority: AuthorityPosture::DENY_ALL,
    })
}
