use super::*;
use crate::CountedPortfolioActionMapV1;
use pretty_assertions::assert_eq;

#[test]
fn terminal_fee_once() {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, Q / 4),
        decision("next", /*clock*/ 1, Q / 2),
        terminal("end", /*clock*/ 2, 3 * Q / 4, -Q / 4),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut g,
        &mut samples,
        /*from*/ 0,
        "step",
        /*duration*/ 1,
        Q / 4,
        &[(1, 0, 1)],
    );
    connect(
        &mut g,
        &mut samples,
        /*from*/ 1,
        "step",
        /*duration*/ 1,
        Q / 4,
        &[(2, 0, 1)],
    );
    let (model, g) = bind(g, samples);
    let (paid, p) = run(&model, &g);
    assert_eq!(
        p.nodes()[2].as_ref().unwrap().value,
        checked(RiccatiIntervalV1::point(FixedQ32::from_raw(-Q)))
    );
    let mut same_net = g;
    for node in &mut same_net.nodes {
        node.accumulated_cost_q32 = FixedQ32::ZERO;
        match &mut node.kind {
            RiccatiGraphNodeKindV1::Terminal {
                gross_assessment_q32,
                ..
            } => *gross_assessment_q32 = FixedQ32::from_raw(-Q),
            RiccatiGraphNodeKindV1::Decision { actions, .. } => actions
                .iter_mut()
                .for_each(|a| a.terminal_fee_q32 = FixedQ32::ZERO),
        }
    }
    let (already_net, _) = run(&model, &same_net);
    assert_eq!(paid.root.value, already_net.root.value);
    assert_ne!(paid.graph_digest, already_net.graph_digest);
}

#[test]
fn no_future_information_action() {
    let mut coarse = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        terminal("good", /*clock*/ 1, /*cost*/ 0, -Q),
        terminal("bad", /*clock*/ 1, /*cost*/ 0, -3 * Q),
    ]);
    let mut samples = Vec::new();
    for action in ["A", "B"] {
        connect(
            &mut coarse,
            &mut samples,
            /*from*/ 0,
            action,
            /*duration*/ 1,
            /*fee*/ 0,
            &[(1, 0, 1), (2, 0, 1)],
        );
    }
    let (model, coarse) = bind(coarse, samples);
    let (coarse_value, _) = run(&model, &coarse);
    let mut fine = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        decision("observation-0", /*clock*/ 1, /*cost*/ 0),
        decision("observation-1", /*clock*/ 1, /*cost*/ 0),
        terminal("good", /*clock*/ 1, /*cost*/ 0, -Q),
        terminal("bad", /*clock*/ 1, /*cost*/ 0, -3 * Q),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut fine,
        &mut samples,
        /*from*/ 0,
        "observe",
        /*duration*/ 1,
        /*fee*/ 0,
        &[(1, 0, 1), (2, 0, 1)],
    );
    for (node, good, bad) in [(1, 3, 4), (2, 4, 3)] {
        connect(
            &mut fine,
            &mut samples,
            node,
            "A",
            /*duration*/ 0,
            /*fee*/ 0,
            &[(good, 0, 1)],
        );
        connect(
            &mut fine,
            &mut samples,
            node,
            "B",
            /*duration*/ 0,
            /*fee*/ 0,
            &[(bad, 0, 1)],
        );
    }
    let (model, fine) = bind(fine, samples);
    let (fine_value, trace) = run(&model, &fine);
    assert!(fine_value.root.value.lower > coarse_value.root.value.upper);
    assert_eq!(
        (
            trace.nodes()[1].as_ref().unwrap().selected_catalog_index,
            trace.nodes()[2].as_ref().unwrap().selected_catalog_index
        ),
        (Some(0), Some(1))
    );
    let mut fake_split = fine;
    fake_split.nodes[2].public_information_digest = fake_split.nodes[1].public_information_digest;
    let mut failed = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &fake_split, &control(), &mut failed),
        Err(RiccatiGraphErrorV1::PublicPointAlias)
    );
    assert!(failed.rows().is_empty());
}

#[test]
fn ambiguity_and_regret_do_not_commit_owner() {
    let (model, mut graph) = five_menu();
    for node in &mut graph.nodes[1..] {
        if let RiccatiGraphNodeKindV1::Terminal {
            gross_assessment_q32,
            ..
        } = &mut node.kind
        {
            *gross_assessment_q32 = FixedQ32::from_raw(-Q);
        }
    }
    let (solution, _) = run(&model, &graph);
    assert_eq!(
        (
            solution.root.selected_catalog_index,
            solution.root.strict_first_action
        ),
        (Some(0), false)
    );
    assert_eq!(
        solution.regret_upper_q32.raw(),
        solution.root.value.upper.raw() - solution.root.value.lower.raw()
    );
    let mut owner = owner();
    let before = owner.clone();
    let map = checked(CountedPortfolioActionMapV1::new(
        ["emit", "text", "audio", "image", "video"].map(id),
    ));
    let mut cumulative = solution.cumulative_work_units();
    let table = checked(riccati_graph_root_table_v1(
        &solution,
        owner.snapshot(),
        &map,
        &control(),
        &mut cumulative,
    ));
    let mut work = CountedPortfolioWorkV1 {
        cumulative_units: cumulative,
        ..Default::default()
    };
    assert!(matches!(
        choose_counted_portfolio_v1(
            &mut owner,
            table.snapshot,
            &model,
            &map,
            &table,
            &control(),
            &mut work,
        ),
        Err(crate::CountedPortfolioErrorV1::AmbiguousIntervals)
    ));
    assert_eq!(owner, before);
    assert_eq!(work.completed_mask, 31);
    assert!(work.cumulative_units > cumulative);
}

#[test]
fn different_cost_context_cannot_share() {
    let (model, graph) = five_menu();
    for change in 0..2 {
        let mut invalid = graph.clone();
        if change == 0 {
            row_actions(&mut invalid.nodes[0])[1].terminal_fee_q32 =
                FixedQ32::from_raw(/*raw*/ 1);
        } else {
            invalid.nodes[3].clock = 1;
        }
        let mut p = RiccatiGraphProgressV1::default();
        assert_eq!(
            solve_riccati_graph_v1(&model, &invalid, &control(), &mut p),
            Err(RiccatiGraphErrorV1::ChildBinding)
        );
        assert!(p.rows().is_empty());
        assert!(p.cumulative_work_units() > 0);
    }
}

#[test]
fn complete_catalog_required() {
    let (model, graph) = five_menu();
    for change in 0..5 {
        let mut invalid = graph.clone();
        let RiccatiGraphNodeKindV1::Decision {
            legal_catalog,
            actions,
        } = &mut invalid.nodes[0].kind
        else {
            panic!("fixture decision")
        };
        match change {
            0 => {
                actions.pop();
            }
            1 => {
                legal_catalog[4] = legal_catalog[0].clone();
            }
            2 => {
                legal_catalog.push(id("extra"));
                actions.push(actions[0].clone());
            }
            3 => {
                legal_catalog[4] = id("unsupported");
                actions[4].action_id = id("unsupported");
            }
            4 => {
                actions.swap(/*a*/ 0, /*b*/ 1);
            }
            _ => unreachable!(),
        }
        let mut p = RiccatiGraphProgressV1::default();
        let result = solve_riccati_graph_v1(&model, &invalid, &control(), &mut p);
        if change == 3 {
            assert!(matches!(
                result,
                Err(RiccatiGraphErrorV1::Joint(JointCountedErrorV1::Model(
                    codex_hepta_bellman_operator::WorldModelError::UnsupportedStateAction
                )))
            ));
            assert_eq!(p.rows().len(), 4);
        } else {
            assert_eq!(result, Err(RiccatiGraphErrorV1::Catalog));
            assert!(p.rows().is_empty());
        }
    }
}

#[test]
fn cycle_or_reversed_order_rejected() {
    let (model, graph) = five_menu();
    for target in [0, graph.nodes.len(), usize::MAX] {
        let mut invalid = graph.clone();
        row_actions(&mut invalid.nodes[0])[0].children[0].child = target;
        let mut p = RiccatiGraphProgressV1::default();
        assert_eq!(
            solve_riccati_graph_v1(&model, &invalid, &control(), &mut p),
            Err(RiccatiGraphErrorV1::EdgeOrder)
        );
        assert!(p.rows().is_empty());
    }
    let mut reversed = graph.clone();
    row_actions(&mut reversed.nodes[0])[0]
        .children
        .swap(/*a*/ 0, /*b*/ 1);
    let mut p = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &reversed, &control(), &mut p),
        Err(RiccatiGraphErrorV1::EdgeOrder)
    );
    let mut disconnected = graph;
    disconnected.nodes.push(terminal(
        "unreachable",
        /*clock*/ 0,
        /*cost*/ 0,
        -Q,
    ));
    let mut p = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &disconnected, &control(), &mut p),
        Err(RiccatiGraphErrorV1::Unreachable)
    );
}

#[test]
fn work_control_failure_retained() {
    let (model, graph) = five_menu();
    let (cancelled, flag) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ));
    flag.cancel();
    let mut p = RiccatiGraphProgressV1::with_spent_work(/*cumulative_work_units*/ 7);
    assert_eq!(
        solve_riccati_graph_v1(&model, &graph, &cancelled, &mut p),
        Err(RiccatiGraphErrorV1::Work(
            codex_hepta_bellman_operator::WorkControlError::Cancelled
        ))
    );
    assert_eq!(p.cumulative_work_units(), 7);
    let first = p.first_error().cloned();
    assert_eq!(
        solve_riccati_graph_v1(&model, &graph, &control(), &mut p),
        Err(RiccatiGraphErrorV1::ReusedAttempt)
    );
    assert_eq!(p.first_error(), first.as_ref());
    let (small, _) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ 1,
    ));
    let mut p = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &graph, &small, &mut p),
        Err(RiccatiGraphErrorV1::Work(
            codex_hepta_bellman_operator::WorkControlError::OperationBudgetExceeded
        ))
    );
    assert_eq!(p.cumulative_work_units(), 1);
    let mut bad = graph.clone();
    row_actions(&mut bad.nodes[0])[4].conditional_law_digest = hash("wrong-estimate");
    let mut p = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &bad, &control(), &mut p),
        Err(RiccatiGraphErrorV1::Joint(
            JointCountedErrorV1::ModelBinding
        ))
    );
    assert_eq!((p.rows().len(), p.active_row()), (4, Some((0, 4))));
    assert!(p.nodes()[0].is_none() && p.nodes()[1..].iter().all(Option::is_some));
    assert!(p.cumulative_work_units() > p.rows()[3].receipt.cumulative_work_units);
    let first = p.first_error().cloned();
    assert_eq!(
        solve_riccati_graph_v1(&model, &graph, &control(), &mut p),
        Err(RiccatiGraphErrorV1::ReusedAttempt)
    );
    assert_eq!(p.first_error(), first.as_ref());
}

#[test]
fn domain_and_identity() {
    let (model, graph) = five_menu();
    for change in 0..7 {
        let mut invalid = graph.clone();
        match change {
            0 => invalid.objective_digest = Digest32::ZERO,
            1 => invalid.nodes[0].preference_axes_q32[0] = FixedQ32::from_raw(Q + 1),
            2 => invalid.nodes[0].accumulated_cost_q32 = FixedQ32::from_raw(/*raw*/ -1),
            3 => invalid.deadline = 12,
            4 => invalid.dataset_digest = hash("wrong-dataset"),
            5 => row_actions(&mut invalid.nodes[0])[0].sample_count += 1,
            6 => {
                if let RiccatiGraphNodeKindV1::Terminal {
                    gross_assessment_q32,
                    ..
                } = &mut invalid.nodes[1].kind
                {
                    *gross_assessment_q32 = FixedQ32::ONE;
                }
            }
            _ => unreachable!(),
        }
        let mut p = RiccatiGraphProgressV1::default();
        let result = solve_riccati_graph_v1(&model, &invalid, &control(), &mut p);
        match change {
            0..=3 => assert_eq!(result, Err(RiccatiGraphErrorV1::Identity)),
            4 => assert_eq!(
                result,
                Err(RiccatiGraphErrorV1::Joint(
                    JointCountedErrorV1::ModelBinding
                ))
            ),
            5 => {
                assert_eq!(result, Err(RiccatiGraphErrorV1::SampleCount));
                assert_eq!(p.rows()[0].receipt.prediction.sample_count, 4);
            }
            6 => assert!(matches!(result, Err(RiccatiGraphErrorV1::Numeric(_)))),
            _ => unreachable!(),
        }
    }
    let mut oversized = graph;
    oversized
        .nodes
        .resize(RICCATI_GRAPH_MAX_NODES_V1 + 1, oversized.nodes[1].clone());
    let mut p = RiccatiGraphProgressV1::default();
    assert_eq!(
        solve_riccati_graph_v1(&model, &oversized, &control(), &mut p),
        Err(RiccatiGraphErrorV1::Shape)
    );
    assert!(p.rows().is_empty() && p.nodes().is_empty());
}

fn two_stage_menu() -> (JointWorldModelV1, RiccatiGraphV1) {
    let mut g = graph(vec![
        decision("start", /*clock*/ 0, Q / 16),
        decision("descendant", /*clock*/ 1, 3 * Q / 16),
        terminal("poor", /*clock*/ 1, 3 * Q / 16, -3 * Q),
        terminal("finish", /*clock*/ 2, 5 * Q / 16, -Q),
    ]);
    g.nodes[1].preference_digest = hash("declared-successor-P");
    g.nodes[1].preference_axes_q32 = [FixedQ32::from_raw(Q / 4), FixedQ32::from_raw(-Q / 4)];
    let mut samples = Vec::new();
    for action in ["emit", "text", "audio", "image", "video"] {
        let next = if action == "image" { 1 } else { 2 };
        connect(
            &mut g,
            &mut samples,
            /*from*/ 0,
            action,
            /*duration*/ 1,
            Q / 8,
            &[(next, 0, 1)],
        );
        connect(
            &mut g,
            &mut samples,
            /*from*/ 1,
            action,
            /*duration*/ 1,
            Q / 8,
            &[(3, 0, 1)],
        );
    }
    bind(g, samples)
}

#[test]
fn descendant_table_keeps_graph_identity_and_checks_its_own_ambiguity() {
    let (model, graph) = two_stage_menu();
    let (solution, progress) = run(&model, &graph);
    assert!(progress.completed());
    assert_eq!(
        (
            solution.root.selected_catalog_index,
            solution.root.strict_first_action
        ),
        (Some(3), true),
    );
    let child = progress.nodes()[1].as_ref().unwrap();
    assert_eq!(
        (child.selected_catalog_index, child.strict_first_action),
        (Some(0), false)
    );
    let map = checked(CountedPortfolioActionMapV1::new(
        ["emit", "text", "audio", "image", "video"].map(id),
    ));
    let mut owner = owner();
    let before = owner.clone();
    let mut cumulative = solution.cumulative_work_units();
    let table = checked(riccati_graph_node_table_v1(
        &solution,
        &progress,
        /*node_index*/ 1,
        owner.snapshot(),
        &map,
        &control(),
        &mut cumulative,
    ));
    assert_eq!(table.context.state_id, graph.nodes[1].state_id);
    assert_eq!(table.context.clock, 1);
    assert_eq!(
        table.context.accumulated_cost_q32,
        FixedQ32::from_raw(3 * Q / 16)
    );
    assert_eq!(
        table.context.preference_digest,
        graph.nodes[1].preference_digest
    );
    assert_eq!(
        table.context.preference_axes_q32,
        graph.nodes[1].preference_axes_q32
    );
    assert_eq!(table.context.continuation_digest, solution.graph_digest);
    assert_eq!(table.query_digest, graph.query_digest);
    for row in progress.rows().iter().filter(|row| row.node_index == 1) {
        assert_eq!(
            table.rows[usize::from(row.action_index)].as_ref(),
            Some(&row.request),
        );
    }
    // The actual P/ledger lifecycle is exercised by the separate combined test.
    // Here the original owner must reject this descendant's complete tied menu.
    let mut work = CountedPortfolioWorkV1 {
        cumulative_units: cumulative,
        ..Default::default()
    };
    assert!(matches!(
        choose_counted_portfolio_v1(
            &mut owner,
            table.snapshot,
            &model,
            &map,
            &table,
            &control(),
            &mut work,
        ),
        Err(crate::CountedPortfolioErrorV1::AmbiguousIntervals)
    ));
    assert_eq!(owner, before);
    assert_eq!(work.completed_mask, 31);
    assert!(work.cumulative_units > cumulative);

    // Editable report summaries cannot replace the private execution bindings.
    let mut report = solution.clone();
    report.graph_digest = Digest32::ZERO;
    report.computed_nodes = 0;
    report.computed_rows = 0;
    report.charged_work_units = 0;
    let same = checked(riccati_graph_node_table_v1(
        &report,
        &progress,
        /*node_index*/ 1,
        owner.snapshot(),
        &map,
        &control(),
        &mut cumulative,
    ));
    assert_eq!(same, table);
}

#[test]
fn node_handoff_rejects_unfinished_foreign_and_underfunded_progress() {
    let (model, graph) = two_stage_menu();
    let (solution, progress) = run(&model, &graph);
    let snapshot = owner().snapshot();
    let map = checked(CountedPortfolioActionMapV1::new(
        ["emit", "text", "audio", "image", "video"].map(id),
    ));
    let start = solution.cumulative_work_units();
    let mut work = start;
    assert_eq!(
        riccati_graph_node_table_v1(
            &solution,
            &RiccatiGraphProgressV1::default(),
            /*node_index*/ 1,
            snapshot,
            &map,
            &control(),
            &mut work,
        ),
        Err(RiccatiGraphErrorV1::ProgressBinding)
    );
    assert_eq!(work, start);

    let mut failed_graph = graph.clone();
    row_actions(&mut failed_graph.nodes[0])[4].conditional_law_digest = hash("false-law");
    let mut failed = RiccatiGraphProgressV1::default();
    assert!(solve_riccati_graph_v1(&model, &failed_graph, &control(), &mut failed,).is_err());
    assert!(!failed.completed());
    assert!(failed.first_error().is_some() && failed.nodes()[1].is_some());
    assert!(!failed.rows().is_empty());
    assert_eq!(
        riccati_graph_node_table_v1(
            &solution,
            &failed,
            /*node_index*/ 1,
            snapshot,
            &map,
            &control(),
            &mut work,
        ),
        Err(RiccatiGraphErrorV1::ProgressBinding)
    );
    assert_eq!(work, start);

    let mut foreign = graph.clone();
    foreign.information_contract_digest = hash("another-public-information-contract");
    let (_, foreign_progress) = run(&model, &foreign);
    assert!(foreign_progress.completed());
    assert_eq!(
        riccati_graph_node_table_v1(
            &solution,
            &foreign_progress,
            /*node_index*/ 1,
            snapshot,
            &map,
            &control(),
            &mut work,
        ),
        Err(RiccatiGraphErrorV1::ProgressBinding)
    );
    assert_eq!(work, start);

    let mut below = start - 1;
    assert_eq!(
        riccati_graph_node_table_v1(
            &solution,
            &progress,
            /*node_index*/ 1,
            snapshot,
            &map,
            &control(),
            &mut below,
        ),
        Err(RiccatiGraphErrorV1::ProgressBinding)
    );
    assert_eq!(below, start - 1);
    for node_index in [2, graph.nodes.len(), usize::MAX] {
        assert_eq!(
            riccati_graph_node_table_v1(
                &solution,
                &progress,
                node_index,
                snapshot,
                &map,
                &control(),
                &mut work,
            ),
            Err(RiccatiGraphErrorV1::NodeMenu)
        );
        assert_eq!(work, start);
    }

    // A later copy-budget failure must retain the already charged scan.
    let after_scan = start + 512 + progress.rows().len() as u64;
    let (limited, _) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000, /*max_operations*/ after_scan,
    ));
    assert_eq!(
        riccati_graph_node_table_v1(
            &solution, &progress, /*node_index*/ 1, snapshot, &map, &limited, &mut work,
        ),
        Err(RiccatiGraphErrorV1::Work(
            codex_hepta_bellman_operator::WorkControlError::OperationBudgetExceeded,
        ))
    );
    assert_eq!(work, after_scan);
    assert_eq!(progress.cumulative_work_units(), start);
    assert!(progress.completed() && progress.first_error().is_none());
}
