use super::*;
use pretty_assertions::assert_eq;

fn intuition_input(fixture: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: fixture.request.run_id.clone(),
        snapshot_digest: fixture.request.snapshot.digest(),
        objective_digest: fixture.inputs.intuition_request.objective_digest,
        candidate_set_digest: digest("intuition.assignment.candidates"),
        predecessor_digest: digest("intuition.assignment.predecessor"),
        budget_micros: fixture.request.budget.intuition_micros,
        stage: CanonicalStageV1::IntuitionDecided,
    }
}

fn rebind(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("actual candidate set");
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates).expect("actual candidate order");
    request.completeness.candidate_count = request.candidates.len() as u32;
}

#[test]
fn assignment_port_keeps_the_outer_objective_guard_ahead_of_all_inner_errors() {
    let mut value = fixture();
    let input = intuition_input(&value);
    let request = &mut value.inputs.intuition_request;
    request.objective_digest = Digest32::ZERO;
    request.candidates.clear();
    request.assignment = AssignmentModeV1::CounterBased {
        random_stream_digest: Digest32::ZERO,
        draw: ProbabilityQ32::ONE,
        abstain_probability: ProbabilityQ32::ONE,
    };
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
fn assignment_errors_reach_the_real_port_without_a_receipt_or_selected_candidate() {
    for defect in 0..5 {
        let mut value = fixture();
        let request = &mut value.inputs.intuition_request;
        request.candidates[0].assignment_probability = ProbabilityQ32::ONE;
        request.risk_class = codex_hepta_intuition::RiskClass::High;
        request.assignment = AssignmentModeV1::CounterBased {
            random_stream_digest: digest("assignment stream"),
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
                    random_stream_digest: digest("assignment stream"),
                    draw: ProbabilityQ32::ONE,
                    abstain_probability: ProbabilityQ32::ONE,
                }
            }
            3 => request.candidates[0].legal = false,
            4 => request.candidates[0].assignment_probability = ProbabilityQ32::ZERO,
            _ => unreachable!(),
        }
        rebind(request);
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
fn admitted_assignment_preserves_actual_selected_abstained_slow_path_receipts() {
    for mode in 0..5 {
        let mut value = fixture();
        let request = &mut value.inputs.intuition_request;
        request.candidates[0].candidate_id = id("candidate:assignment._:-");
        if mode > 0 {
            let mut stream = [0; 32];
            stream[31] = 0x80;
            request.candidates[0].assignment_probability = if mode == 1 || mode == 4 {
                ProbabilityQ32::ONE
            } else {
                ProbabilityQ32::ZERO
            };
            request.assignment = AssignmentModeV1::CounterBased {
                random_stream_digest: Digest32::from_array(stream),
                draw: probability(ProbabilityQ32::ONE.raw() - 1),
                abstain_probability: if mode == 2 || mode == 3 {
                    ProbabilityQ32::ONE
                } else {
                    ProbabilityQ32::ZERO
                },
            };
        }
        if mode == 3 {
            request.candidates[0].legal = false;
        }
        if mode == 4 {
            request.risk_class = codex_hepta_intuition::RiskClass::High;
        }
        rebind(request);
        let receipt = decide_calibrated_v2(request.clone()).expect("actual admitted assignment");
        let input = intuition_input(&value);
        let selected = if mode == 0 || mode == 1 {
            Some(id("candidate:assignment._:-"))
        } else {
            None
        };
        let decision = match mode {
            0 | 1 => CanonicalPortDecisionV1::Selected {
                candidate_id: selected.clone().expect("selected"),
                propensity: ProbabilityQ32::ONE,
            },
            2 | 3 => CanonicalPortDecisionV1::Abstained,
            4 => CanonicalPortDecisionV1::SlowPath,
            _ => unreachable!(),
        };
        let expected = CanonicalPortReceiptV1 {
            stage: input.stage,
            producer: id("intuition.policy"),
            snapshot_digest: input.snapshot_digest,
            predecessor_digest: input.predecessor_digest,
            output_digest: receipt.receipt_digest,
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
