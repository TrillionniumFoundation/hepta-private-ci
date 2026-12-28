// These tests also compile standalone with rustc --test and no external crates.
use super::*;
use OutputActionV1::Emit;
use OutputActionV1::Refine;

fn offer(
    action: OutputActionV1,
    cost_macs: u64,
    utility: f64,
    law: &[(usize, u32)],
) -> OutputOfferV1 {
    OutputOfferV1 {
        action,
        cost_macs,
        utility,
        branches: law
            .iter()
            .map(|&(successor, weight)| OutputBranchV1 { successor, weight })
            .collect(),
    }
}

fn signal() -> OutputProblemV1 {
    OutputProblemV1 {
        initial: OutputStateV1 {
            node: 0,
            remaining_macs: 10,
            remaining_refinements: 2,
        },
        required_mask: 1,
        gamma: 0.0,
        discount: 1.0,
        nodes: vec![
            vec![
                offer(Emit(1), /*cost_macs*/ 1, /*utility*/ 0.6, &[]),
                offer(
                    Refine(3),
                    /*cost_macs*/ 2,
                    /*utility*/ -0.1,
                    &[(1, 1), (2, 1)],
                ),
            ],
            vec![
                offer(Emit(5), /*cost_macs*/ 8, /*utility*/ 1.0, &[]),
                offer(Emit(9), /*cost_macs*/ 6, /*utility*/ 0.0, &[]),
            ],
            vec![
                offer(Emit(5), /*cost_macs*/ 8, /*utility*/ 0.0, &[]),
                offer(Emit(9), /*cost_macs*/ 6, /*utility*/ 0.8, &[]),
            ],
        ],
    }
}

#[test]
fn feedback_beats_every_committed_bundle_and_stops_on_observation() -> Result<(), OutputPlanError> {
    let p = signal();
    let plan = solve_output_portfolio_v1(&p)?;
    let start = p.initial;
    let decision = plan.decision(start).ok_or(OutputPlanError::Infeasible)?;
    assert_eq!(
        decision,
        &OutputDecisionV1 {
            action: Refine(3),
            cost_macs: 2,
            value: 0.8,
            q_values: BTreeMap::from([(Emit(1), 0.6), (Refine(3), 0.8)]),
        }
    );
    // Fixed bundles after refinement give 0.4 or 0.3. Stopping now gives 0.6.
    for (node, action) in [(1, Emit(5)), (2, Emit(9))] {
        let after = plan.observe(start, node)?;
        assert_eq!(
            after,
            OutputStateV1 {
                node,
                remaining_macs: 8,
                remaining_refinements: 1
            }
        );
        assert_eq!(plan.decision(after).map(|d| d.action), Some(action));
        assert_eq!(
            plan.observe(after, node),
            Err(OutputPlanError::InvalidFeedback)
        );
    }
    assert_eq!(
        plan.observe(start, start.node),
        Err(OutputPlanError::InvalidFeedback)
    );
    Ok(())
}

#[test]
fn feedback_matches_enumeration_across_risk_and_discount() -> Result<(), OutputPlanError> {
    for gamma in [0.05_f64, 0.8, 5.0, 30.0] {
        for discount in [0.0, 0.5, 0.9, 1.0] {
            let mut p = signal();
            p.gamma = gamma;
            p.discount = discount;
            p.nodes[0][1].branches[1].weight = 3;
            let plan = solve_output_portfolio_v1(&p)?;
            let d = plan
                .decision(p.initial)
                .ok_or(OutputPlanError::Infeasible)?;
            let mut optimal: f64 = 0.6;
            for left in [1.0, 0.0] {
                for right in [0.0, 0.8] {
                    // Enumerate every contingent policy without the DP or its
                    // shifted exponential implementation. Fees and d are outside.
                    let moment = 0.25 * (-gamma * left).exp() + 0.75 * (-gamma * right).exp();
                    optimal = optimal.max(-0.1 - discount * moment.ln() / gamma);
                }
            }
            assert!((d.value - optimal).abs() < 1e-14);
        }
    }
    Ok(())
}

#[test]
fn rare_unaffordable_outcome_invalidates_whole_action_even_at_zero_discount()
-> Result<(), OutputPlanError> {
    let mut p = signal();
    p.discount = 0.0;
    p.nodes[0][1].utility = 100.0;
    p.nodes[0][1].branches[0].weight = u32::MAX;
    p.nodes[2][0].cost_macs = 9;
    p.nodes[2][1].action = Emit(8);
    let plan = solve_output_portfolio_v1(&p)?;
    assert_eq!(
        plan.decision(p.initial).map(|d| &d.q_values),
        Some(&BTreeMap::from([(Emit(1), 0.6)]))
    );
    p.nodes[0].remove(0);
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::Infeasible)
    );
    Ok(())
}

#[test]
fn shared_node_is_valued_separately_at_each_remaining_budget() -> Result<(), OutputPlanError> {
    let mut p = signal();
    p.nodes[0] = vec![
        offer(
            Refine(1),
            /*cost_macs*/ 2,
            /*utility*/ 0.0,
            &[(1, 1)],
        ),
        offer(
            Refine(2),
            /*cost_macs*/ 3,
            /*utility*/ 0.5,
            &[(1, 1)],
        ),
    ];
    for _ in 0..2 {
        let plan = solve_output_portfolio_v1(&p)?;
        let d = plan
            .decision(p.initial)
            .ok_or(OutputPlanError::Infeasible)?;
        assert_eq!(
            d.q_values,
            BTreeMap::from([(Refine(1), 1.0), (Refine(2), 0.5)])
        );
        p.nodes[0].reverse();
    }
    Ok(())
}

#[test]
fn cycles_stop_at_horizon_and_never_wrap_mac_arithmetic() -> Result<(), OutputPlanError> {
    let mut p = signal();
    p.initial.remaining_macs = u64::MAX;
    p.initial.remaining_refinements = 64;
    p.nodes[0] = vec![
        offer(Emit(1), /*cost_macs*/ 2, /*utility*/ -100.0, &[]),
        offer(
            Refine(1),
            /*cost_macs*/ 1,
            /*utility*/ 1.0,
            &[(0, 1)],
        ),
        offer(Refine(2), u64::MAX, /*utility*/ 1e20, &[(0, 1)]),
    ];
    let plan = solve_output_portfolio_v1(&p)?;
    let mut state = p.initial;
    for i in 0..64 {
        let d = plan.decision(state).ok_or(OutputPlanError::Infeasible)?;
        assert_eq!((d.action, d.value), (Refine(1), -36.0 - f64::from(i)));
        state = plan.observe(state, state.node)?;
    }
    assert_eq!(plan.decision(state).map(|d| d.action), Some(Emit(1)));
    Ok(())
}

#[test]
fn exact_ties_and_tiny_real_improvements_are_distinct() -> Result<(), OutputPlanError> {
    let mut p = signal();
    p.nodes[0][0].utility = 0.8;
    p.nodes[0].reverse();
    let plan = solve_output_portfolio_v1(&p)?;
    assert_eq!(plan.decision(p.initial).map(|d| d.action), Some(Emit(1)));
    p.nodes[0][1].utility = 0.8_f64.next_down();
    let plan = solve_output_portfolio_v1(&p)?;
    assert_eq!(plan.decision(p.initial).map(|d| d.action), Some(Refine(3)));
    Ok(())
}

#[test]
fn stable_conditional_equivalent_handles_extreme_scale_and_rare_losses() {
    let samples = [(-2.0, 1.0), (2.0, 3.0)];
    for gamma in [0.0, 1e-300, 1e-14, 1e-9] {
        let actual = certainty_equivalent(&samples, gamma);
        assert!((actual - (1.0 - 1.5 * gamma)).abs() < 1e-14);
    }
    let extreme = [(-1e90, 1.0), (1e90, f64::from(u32::MAX))];
    assert_eq!(certainty_equivalent(&extreme, MAX_MAGNITUDE), -1e90);
    let rare = [(-1000.0, 1.0), (3000.0, f64::from(u32::MAX))];
    let expected = -1000.0 + 32.0 * std::f64::consts::LN_2;
    assert!((certainty_equivalent(&rare, /*gamma*/ 1.0) - expected).abs() < 1e-12);
}

#[test]
fn preflight_rejects_invalid_data_even_outside_the_selected_path() {
    let mut p = signal();
    p.nodes.push(vec![offer(
        Refine(2),
        /*cost_macs*/ 2,
        /*utility*/ 1.0,
        &[(0, 0)],
    )]);
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::InvalidBranch)
    );
    p.nodes[3][0].branches[0].weight = 1;
    p.nodes[3][0].branches[0].successor = usize::MAX;
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::InvalidBranch)
    );
    p.nodes[3][0].branches[0].successor = 0;
    p.nodes[3][0].utility = f64::NAN;
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::InvalidOffer)
    );
    p.nodes[3][0].utility = 0.0;
    p.nodes[3].push(offer(
        Refine(2),
        /*cost_macs*/ 1,
        /*utility*/ 5.0,
        &[(0, 1)],
    ));
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::DuplicateAction)
    );
    p.gamma = -0.01;
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::InvalidProfile)
    );
}

#[test]
fn limits_fail_explicitly_instead_of_truncating_policy_search() {
    let mut p = signal();
    p.initial.remaining_refinements = 16;
    p.initial.remaining_macs = u64::MAX;
    p.nodes = (0..16)
        .map(|i| {
            vec![
                offer(
                    Refine(1),
                    /*cost_macs*/ 1,
                    /*utility*/ -1.0,
                    &[(i + 1, 1)],
                ),
                offer(
                    Refine(2),
                    1 + (1 << i),
                    /*utility*/ -1.0,
                    &[(i + 1, 1)],
                ),
            ]
        })
        .collect();
    p.nodes.push(vec![offer(
        Emit(1),
        /*cost_macs*/ 1,
        /*utility*/ 0.0,
        &[],
    )]);
    assert_eq!(
        solve_output_portfolio_v1(&p).err(),
        Some(OutputPlanError::WorkLimit)
    );
}

#[test]
fn tiny_risk_premium_breaks_near_zero_action_ties() -> Result<(), OutputPlanError> {
    let mut p = signal();
    p.nodes[0][0].utility = -1e-21;
    p.nodes[0][1].utility = 0.0;
    p.nodes[1] = vec![offer(
        Emit(1),
        /*cost_macs*/ 1,
        /*utility*/ -1.0,
        &[],
    )];
    p.nodes[2] = vec![offer(
        Emit(1),
        /*cost_macs*/ 1,
        /*utility*/ 1.0,
        &[],
    )];
    let plan = solve_output_portfolio_v1(&p)?;
    assert_eq!(plan.decision(p.initial).map(|d| d.action), Some(Refine(3)));
    p.gamma = 1e-20;
    let plan = solve_output_portfolio_v1(&p)?;
    let d = plan
        .decision(p.initial)
        .ok_or(OutputPlanError::Infeasible)?;
    assert_eq!(d.action, Emit(1));
    assert!((d.q_values[&Refine(3)] + 5e-21).abs() < 1e-35);
    // The equivalent is -log(cosh(gamma))/gamma = -gamma/2 + O(gamma^3).
    let balanced = [(-1.0, 1.0), (1.0, 1.0)];
    assert_eq!(certainty_equivalent(&balanced, /*gamma*/ 1e-300), -5e-301);
    Ok(())
}
