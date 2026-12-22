use super::*;
use pretty_assertions::assert_eq;

fn prompt_input(fixture: &Fixture) -> CanonicalPortInputV1 {
    CanonicalPortInputV1 {
        run_id: fixture.request.run_id.clone(),
        snapshot_digest: fixture.request.snapshot.digest(),
        objective_digest: fixture.inputs.prompt_request.objective_digest,
        candidate_set_digest: digest("prompt.request.candidates"),
        predecessor_digest: digest("prompt.request.predecessor"),
        budget_micros: fixture.request.budget.prompt_micros,
        stage: CanonicalStageV1::PromptPortfolioBuilt,
    }
}

#[test]
fn prompt_port_keeps_original_objective_guard_before_request_admission() {
    let mut fixture = fixture();
    let input = prompt_input(&fixture);
    fixture.inputs.prompt_request.objective_digest = Digest32::ZERO;
    fixture.inputs.prompt_request.maximum_selected = 0;
    let mut ports = AgentdOwnerPortsV1::new(fixture.inputs, /* evaluation_session */ None);
    assert_eq!(
        CanonicalOwnerPortsV1::build_prompt_portfolio(&mut ports, &input),
        Err(AgentdOwnerPortsV1::reject(input.stage, "prompt objective"))
    );
}

#[test]
fn prompt_port_maps_original_header_rejections_without_a_receipt() {
    for defect in 0..5 {
        let mut fixture = fixture();
        let request = &mut fixture.inputs.prompt_request;
        match defect {
            0 => {
                request.candidates = vec![request.candidates[0].clone(); 4_097];
                request.maximum_selected = 0;
                request.budget = u64::MAX;
            }
            1 => {
                request.maximum_selected = 0;
                request.budget = u64::MAX;
            }
            2 => request.budget = u64::MAX,
            3 => request.objective_digest = Digest32::ZERO,
            4 => request.registry_snapshot_digest = Digest32::ZERO,
            _ => unreachable!(),
        }
        // Bind the port objective so this reaches its existing optimizer call.
        let input = prompt_input(&fixture);
        let mut ports = AgentdOwnerPortsV1::new(fixture.inputs, /* evaluation_session */ None);
        assert_eq!(
            CanonicalOwnerPortsV1::build_prompt_portfolio(&mut ports, &input),
            Err(AgentdOwnerPortsV1::reject(
                input.stage,
                "prompt optimization"
            ))
        );
        assert!(ports.prompt_request.is_none());
    }
}

#[test]
fn prompt_port_success_binds_actual_optimizer_receipt() {
    let fixture = fixture();
    let input = prompt_input(&fixture);
    let receipt = optimize(fixture.inputs.prompt_request.clone()).expect("actual optimizer");
    let expected = CanonicalPortReceiptV1 {
        stage: input.stage,
        producer: id("prompt.optimizer"),
        snapshot_digest: input.snapshot_digest,
        predecessor_digest: input.predecessor_digest,
        output_digest: receipt.receipt_digest,
        decision: CanonicalPortDecisionV1::Continue,
        authority: AuthorityPosture::DENY_ALL,
    };
    let mut ports = AgentdOwnerPortsV1::new(fixture.inputs, /* evaluation_session */ None);
    assert_eq!(
        CanonicalOwnerPortsV1::build_prompt_portfolio(&mut ports, &input),
        Ok(expected)
    );
    assert!(ports.prompt_request.is_none());
}
