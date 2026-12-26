use super::*;
use pretty_assertions::assert_eq;

fn intuition_input(fixture: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: fixture.request.run_id.clone(),
        snapshot_digest: fixture.request.snapshot.digest(),
        objective_digest: fixture.inputs.intuition_request.objective_digest,
        candidate_set_digest: digest("intuition.selection.candidates"),
        predecessor_digest: digest("intuition.selection.predecessor"),
        budget_micros: fixture.request.budget.intuition_micros,
        stage: CanonicalStageV1::IntuitionDecided,
    }
}

fn rebind_intuition(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("actual candidate set");
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates).expect("actual candidate order");
    request.completeness.candidate_count = request.candidates.len() as u32;
}

#[test]
fn intuition_port_preserves_outer_objective_guard_before_selection_admission() {
    let mut value = fixture();
    let input = intuition_input(&value);
    value.inputs.intuition_request.objective_digest = Digest32::ZERO;
    value
        .inputs
        .intuition_request
        .completeness
        .omitted_count_bound = 1;
    value.inputs.intuition_request.candidates.clear();
    let mut ports = AgentdOwnerPortsV1::new(value.inputs, None);
    assert_eq!(
        CanonicalOwnerPortsV1::decide_intuition(&mut ports, &input),
        Err(AgentdOwnerPortsV1::reject(
            input.stage,
            "intuition objective"
        ))
    );
    assert!(ports.intuition_request.is_none());
    assert!(ports.selected_candidate.is_none());
}

#[test]
fn intuition_port_retains_original_request_errors_and_never_returns_a_receipt() {
    for defect in 0..5 {
        let mut value = fixture();
        let request = &mut value.inputs.intuition_request;
        request.candidates[0].assignment_probability = ProbabilityQ32::ONE;
        request.assignment = AssignmentModeV1::CounterBased {
            random_stream_digest: digest("fixed stream"),
            draw: ProbabilityQ32::ZERO,
            abstain_probability: ProbabilityQ32::ZERO,
        };
        match defect {
            0 => request.completeness.omitted_count_bound = 1,
            1 => {
                request.assignment = AssignmentModeV1::CounterBased {
                    random_stream_digest: Digest32::ZERO,
                    draw: ProbabilityQ32::ONE,
                    abstain_probability: ProbabilityQ32::ONE,
                }
            }
            2 => {
                request.assignment = AssignmentModeV1::CounterBased {
                    random_stream_digest: digest("fixed stream"),
                    draw: ProbabilityQ32::ONE,
                    abstain_probability: ProbabilityQ32::ONE,
                }
            }
            3 => request.candidates[0].assignment_probability = ProbabilityQ32::ZERO,
            4 => request.candidates[0].legal = false,
            _ => unreachable!(),
        }
        rebind_intuition(request);
        let input = intuition_input(&value);
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, None);
        assert_eq!(
            CanonicalOwnerPortsV1::decide_intuition(&mut ports, &input),
            Err(AgentdOwnerPortsV1::reject(
                input.stage,
                "intuition decision"
            ))
        );
        assert!(ports.intuition_request.is_none());
        assert!(ports.selected_candidate.is_none());
    }
}

#[test]
fn intuition_port_binds_real_selection_abstention_and_exact_receipt_digest() {
    for mode in 0..3 {
        let mut value = fixture();
        let request = &mut value.inputs.intuition_request;
        let mut second = request.candidates[0].clone();
        request.candidates[0].candidate_id = id("candidate:a");
        request.candidates[0].utility = FixedQ32::from_raw(i64::MIN);
        second.candidate_id = id("candidate:b");
        second.utility = FixedQ32::from_raw(i64::MIN);
        request.candidates.push(second);
        if mode > 0 {
            request.candidates[1].assignment_probability = if mode == 1 {
                ProbabilityQ32::ONE
            } else {
                ProbabilityQ32::ZERO
            };
            request.assignment = AssignmentModeV1::CounterBased {
                random_stream_digest: digest("fixed stream"),
                draw: probability(ProbabilityQ32::ONE.raw() - 1),
                abstain_probability: if mode == 2 {
                    ProbabilityQ32::ONE
                } else {
                    ProbabilityQ32::ZERO
                },
            };
        }
        rebind_intuition(request);
        let actual = decide_calibrated_v2(request.clone()).expect("actual calibrated receipt");
        let input = intuition_input(&value);
        let selected = match mode {
            0 => Some(id("candidate:a")),
            1 => Some(id("candidate:b")),
            2 => None,
            _ => unreachable!(),
        };
        let decision = match &selected {
            Some(candidate_id) => CanonicalPortDecisionV1::Selected {
                candidate_id: candidate_id.clone(),
                propensity: ProbabilityQ32::ONE,
            },
            None => CanonicalPortDecisionV1::Abstained,
        };
        let expected = CanonicalPortReceiptV1 {
            stage: input.stage,
            producer: id("intuition.policy"),
            snapshot_digest: input.snapshot_digest,
            predecessor_digest: input.predecessor_digest,
            output_digest: actual.receipt_digest,
            decision,
            authority: AuthorityPosture::DENY_ALL,
        };
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, None);
        assert_eq!(
            CanonicalOwnerPortsV1::decide_intuition(&mut ports, &input),
            Ok(expected)
        );
        assert_eq!(ports.selected_candidate, selected);
        assert!(ports.intuition_request.is_none());
    }
}
