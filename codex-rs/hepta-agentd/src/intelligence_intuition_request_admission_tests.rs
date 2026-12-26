use super::*;
use pretty_assertions::assert_eq;

fn request_input(fixture: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: fixture.request.run_id.clone(),
        snapshot_digest: fixture.request.snapshot.digest(),
        objective_digest: fixture.inputs.intuition_request.objective_digest,
        candidate_set_digest: digest("intuition.request.candidates"),
        predecessor_digest: digest("intuition.request.predecessor"),
        budget_micros: fixture.request.budget.intuition_micros,
        stage: CanonicalStageV1::IntuitionDecided,
    }
}

fn bind_request(request: &mut CalibratedDecisionRequestV1) {
    request.completeness.candidate_set_digest =
        canonical_candidate_set_digest_v1(&request.candidates).expect("actual candidate set");
    request.completeness.canonical_order_digest =
        canonical_candidate_order_digest_v1(&request.candidates).expect("actual candidate order");
    request.completeness.candidate_count = request.candidates.len() as u32;
}

#[test]
fn request_admission_rejections_reach_the_owner_without_a_receipt_or_selected_candidate() {
    for defect in 0..8 {
        let mut value = fixture();
        let request = &mut value.inputs.intuition_request;
        match defect {
            0 => request.candidates.clear(),
            1 => request.candidates = vec![request.candidates[0].clone(); 129],
            2 => request.state_digest = Digest32::ZERO,
            3 => request.calibration.policy_digest = Digest32::ZERO,
            4 => request.calibration.generation = request.policy_generation.wrapping_add(1),
            5 => {
                request.calibration.valid_from_sequence = u64::MAX;
                request.calibration.expires_after_sequence = 0;
            }
            6 => {
                request.maximum_ece_ppm = 0;
                request.calibration.measured_ece_ppm = 1;
            }
            7 => {
                request.candidates[0].support_digest = Digest32::ZERO;
                bind_request(request);
            }
            _ => unreachable!(),
        }
        let input = request_input(&value);
        let mut ports = AgentdOwnerPortsV1::new(value.inputs, None);
        assert_eq!(
            CanonicalOwnerPortsV1::decide_intuition(&mut ports, &input),
            Err(AgentdOwnerPortsV1::reject(
                input.stage,
                "intuition decision"
            ))
        );
        assert_eq!(
            (ports.intuition_request, ports.selected_candidate),
            (None, None)
        );
    }
}

#[test]
fn request_admission_maximum_vector_and_inclusive_windows_preserve_the_complete_owner_receipt() {
    let mut value = fixture();
    let request = &mut value.inputs.intuition_request;
    let template = request.candidates[0].clone();
    request.candidates = (0..128)
        .map(|index| {
            let mut candidate = template.clone();
            candidate.candidate_id = id(&format!("{}:{index:03}", "x".repeat(124)));
            candidate
        })
        .collect();
    request.policy_generation = u64::MAX;
    request.calibration.generation = u64::MAX;
    request.ood.generation = u64::MAX;
    request.sequence = u64::MAX;
    request.calibration.valid_from_sequence = 0;
    request.calibration.expires_after_sequence = u64::MAX;
    request.ood.valid_from_sequence = 0;
    request.ood.expires_after_sequence = u64::MAX;
    bind_request(request);
    let selected = request.candidates[0].candidate_id.clone();
    let receipt = decide_calibrated_v2(request.clone()).expect("actual admitted request");
    assert_eq!(receipt.authority, AuthorityPosture::DENY_ALL);
    let input = request_input(&value);
    let expected = CanonicalPortReceiptV1 {
        stage: input.stage,
        producer: id("intuition.policy"),
        snapshot_digest: input.snapshot_digest,
        predecessor_digest: input.predecessor_digest,
        output_digest: receipt.receipt_digest,
        decision: CanonicalPortDecisionV1::Selected {
            candidate_id: selected.clone(),
            propensity: ProbabilityQ32::ONE,
        },
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut ports = AgentdOwnerPortsV1::new(value.inputs, None);
    assert_eq!(
        CanonicalOwnerPortsV1::decide_intuition(&mut ports, &input),
        Ok(expected)
    );
    assert_eq!(
        (ports.intuition_request, ports.selected_candidate),
        (None, Some(selected))
    );
}
