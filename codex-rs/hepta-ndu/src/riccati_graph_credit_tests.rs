use super::Q;
use super::bind;
use super::checked;
use super::connect;
use super::control;
use super::decision;
use super::five_menu;
use super::graph;
use super::terminal;
use crate::EpisodeRiccatiGraphV1;
use crate::EpisodeWorkAccountV1;
use crate::EpisodeWorkFailureV1;
use crate::RiccatiCotangentQ32V1;
use crate::RiccatiGraphCreditErrorV1;
use crate::RiccatiGraphCreditProgressV1;
use codex_hepta_bellman_operator::WorkControlError;
use codex_hepta_bellman_operator::WorkControlV1;
use pretty_assertions::assert_eq;

fn exact(raw: i64) -> RiccatiCotangentQ32V1 {
    RiccatiCotangentQ32V1 {
        lower_raw: raw,
        upper_raw: raw,
    }
}

#[test]
fn complete_five_menu_uses_joint_counts_and_terminal_net_coordinates() {
    let (model, graph) = five_menu();
    let account = EpisodeWorkAccountV1::new(control());
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(handle.solve(&model, &graph));
    let primal = handle.solution().cloned();
    let mut detached = checked(primal.clone().ok_or("missing solution"));
    detached.root.strict_first_action = false;
    detached.charged_work_units = 0;
    assert!(!detached.root.strict_first_action);
    let before = account.snapshot().spent_units;
    let mut credit = RiccatiGraphCreditProgressV1::default();
    checked(handle.continuous_value_pullback(&mut credit));
    assert!(credit.completed());
    assert_eq!(credit.first_error(), None);
    assert_eq!(credit.graph_digest(), handle.progress().graph_digest());
    assert_eq!(
        credit
            .nodes()
            .iter()
            .map(|n| (n.node_index, n.terminal, n.cotangent))
            .collect::<Vec<_>>(),
        vec![
            (0, false, exact(Q)),
            (1, true, exact(3 * Q / 4)),
            (2, true, exact(Q / 4))
        ],
    );
    let row = &credit.rows()[0];
    assert_eq!(row.strict_gap_q32.map(|gap| gap.raw()), Some(Q));
    assert_eq!(
        (row.action_index, row.mean, row.log_exponent),
        (0, exact(Q), exact(-3 * Q / 4))
    );
    assert_eq!(
        row.probabilities
            .iter()
            .map(|p| (p.child_node_index, p.count, p.sample_count, p.cotangent))
            .collect::<Vec<_>>(),
        vec![(2, 1, 4, exact(-4 * Q)), (1, 3, 4, exact(/*raw*/ 0))],
    );
    // Holding complete terminal fees fixed is essential; cost has the negative
    // net-value cotangent. This receipt supplies no Encoder weight derivative.
    assert_eq!(handle.solution().cloned(), primal);
    assert_eq!(
        account.snapshot().spent_units - before,
        credit.charged_work_units()
    );
    assert!(credit.charged_work_units() > 0);
    let spent = account.snapshot().spent_units;
    assert_eq!(
        handle.continuous_value_pullback(&mut credit),
        Err(RiccatiGraphCreditErrorV1::ReusedAttempt)
    );
    assert_eq!(account.snapshot().spent_units, spent);
}

#[test]
fn shared_child_receives_all_incoming_probability_weighted_credit() {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        decision("left", /*clock*/ 0, /*cost*/ 0),
        decision("right", /*clock*/ 0, /*cost*/ 0),
        decision("shared", /*clock*/ 0, /*cost*/ 0),
        terminal("last", /*clock*/ 0, /*cost*/ 0, -2 * Q),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut g,
        &mut samples,
        /*from*/ 0,
        "branch",
        /*duration*/ 0,
        /*fee*/ 0,
        &[(1, 0, 1), (2, 0, 3)],
    );
    connect(
        &mut g,
        &mut samples,
        /*from*/ 1,
        "wait",
        /*duration*/ 0,
        /*fee*/ 0,
        &[(3, 0, 1), (3, Q, 1)],
    );
    connect(
        &mut g,
        &mut samples,
        /*from*/ 2,
        "wait",
        /*duration*/ 0,
        /*fee*/ 0,
        &[(3, 0, 1)],
    );
    connect(
        &mut g,
        &mut samples,
        /*from*/ 3,
        "finish",
        /*duration*/ 0,
        /*fee*/ 0,
        &[(4, 0, 1)],
    );
    let (model, g) = bind(g, samples);
    let account = EpisodeWorkAccountV1::new(control());
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(handle.solve(&model, &g));
    let mut credit = RiccatiGraphCreditProgressV1::default();
    checked(handle.continuous_value_pullback(&mut credit));
    assert_eq!(
        credit
            .nodes()
            .iter()
            .map(|n| (n.node_index, n.cotangent))
            .collect::<Vec<_>>(),
        vec![
            (0, exact(Q)),
            (1, exact(Q / 4)),
            (2, exact(3 * Q / 4)),
            (3, exact(Q)),
            (4, exact(Q))
        ],
    );
    let atoms = &credit.rows()[1].probabilities;
    assert_eq!(
        (
            atoms.len(),
            atoms[0].child_node_index,
            atoms[1].child_node_index
        ),
        (2, 3, 3)
    );
    assert_eq!((atoms[0].atom_index, atoms[1].atom_index), (0, 1));
    assert_ne!(atoms[0].atom_digest, atoms[1].atom_digest);
    assert!(credit.rows().iter().all(|row| row.strict_gap_q32.is_none()));
    assert_eq!(
        credit
            .rows()
            .iter()
            .map(|r| (r.node_index, r.log_exponent))
            .collect::<Vec<_>>(),
        vec![
            (0, exact(-Q)),
            (1, exact(-Q / 4)),
            (2, exact(-3 * Q / 4)),
            (3, exact(-Q))
        ],
    );
}

#[test]
fn ambiguous_policy_keeps_prefix_and_fences_account_without_changing_primal() {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        terminal("last", /*clock*/ 0, /*cost*/ 0, -Q),
    ]);
    let mut samples = Vec::new();
    for name in ["left", "right"] {
        connect(
            &mut g,
            &mut samples,
            /*from*/ 0,
            name,
            /*duration*/ 0,
            /*fee*/ 0,
            &[(1, 0, 1)],
        );
    }
    let (model, g) = bind(g, samples);
    let account = EpisodeWorkAccountV1::new(control());
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(handle.solve(&model, &g));
    let primal = handle.solution().cloned();
    let mut credit = RiccatiGraphCreditProgressV1::default();
    let error = RiccatiGraphCreditErrorV1::AmbiguousPolicy { node_index: 0 };
    assert_eq!(
        handle.continuous_value_pullback(&mut credit),
        Err(error.clone())
    );
    assert!(!credit.completed());
    assert_eq!(credit.first_error(), Some(&error));
    assert_eq!((credit.nodes().len(), credit.rows().len()), (1, 0));
    assert!(credit.charged_work_units() > 0);
    assert_eq!(handle.solution().cloned(), primal);
    assert_eq!(
        account.snapshot().first_failure,
        Some(EpisodeWorkFailureV1::Consumer("graph credit"))
    );
}

#[test]
fn incomplete_graph_and_cancelled_account_reject_before_credit_allocation() {
    let account = EpisodeWorkAccountV1::new(control());
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    let mut credit = RiccatiGraphCreditProgressV1::default();
    assert_eq!(
        handle.continuous_value_pullback(&mut credit),
        Err(RiccatiGraphCreditErrorV1::IncompleteGraph)
    );
    assert_eq!(credit.charged_work_units(), 1);
    assert!(credit.nodes().is_empty() && credit.rows().is_empty());

    let (model, graph) = five_menu();
    let (control, cancel) = checked(WorkControlV1::new(
        /*max_duration_millis*/ 10_000,
        /*max_operations*/ 200_000_000,
    ));
    let account = EpisodeWorkAccountV1::new(control);
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(handle.solve(&model, &graph));
    cancel.cancel();
    let before = account.snapshot().spent_units;
    let mut credit = RiccatiGraphCreditProgressV1::default();
    assert_eq!(
        handle.continuous_value_pullback(&mut credit),
        Err(RiccatiGraphCreditErrorV1::Work(
            EpisodeWorkFailureV1::Control(WorkControlError::Cancelled)
        )),
    );
    assert_eq!(account.snapshot().spent_units, before);
    assert_eq!(credit.charged_work_units(), 0);
    assert!(credit.nodes().is_empty() && credit.rows().is_empty());
}

#[test]
fn positive_canonical_duration_uses_retained_exp_and_mean_bounds() {
    let mut g = graph(vec![
        decision("root", /*clock*/ 0, /*cost*/ 0),
        terminal("last", /*clock*/ 1, /*cost*/ 0, -2 * Q),
    ]);
    let mut samples = Vec::new();
    connect(
        &mut g,
        &mut samples,
        /*from*/ 0,
        "wait",
        /*duration*/ 1,
        /*fee*/ 0,
        &[(1, 0, 1)],
    );
    let (model, g) = bind(g, samples);
    let account = EpisodeWorkAccountV1::new(control());
    let mut handle = checked(EpisodeRiccatiGraphV1::new(&account));
    checked(handle.solve(&model, &g));
    let mut credit = RiccatiGraphCreditProgressV1::default();
    checked(handle.continuous_value_pullback(&mut credit));
    let a = credit.rows()[0].mean;
    // P=0,d=1: 1<E=exp(1/16)<16/15, hence 960/961 < F_m < 1 at m=-2.
    assert!(i128::from(a.lower_raw) * 961 > 960 * i128::from(Q));
    assert!(a.upper_raw < Q);
    assert_eq!(credit.nodes()[1].cotangent, a);
    assert_eq!(
        credit.rows()[0].log_exponent,
        RiccatiCotangentQ32V1 {
            lower_raw: -a.upper_raw,
            upper_raw: -a.lower_raw
        },
    );
}
