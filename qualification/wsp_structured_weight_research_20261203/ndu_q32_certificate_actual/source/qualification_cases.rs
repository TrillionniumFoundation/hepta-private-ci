//! Eight fixed synthetic methods. No checkpoint, world file or external law is
//! loaded. Expected fractions are handwritten binary-exact constants, not
//! computed by a second call to the implementation under test.

use crate::certificate::*;

pub const METHODS: [&str; 8] = [
    "q32_nearest_even_and_signed_limits",
    "dag_subsolution_and_actual_strict_root",
    "dag_clip_plateau_and_wrong_value",
    "ratio_reversal_and_positive_denominator",
    "transient_reset_and_divergence",
    "rate_resources_connectivity_and_positive_time",
    "reference_binding_and_unbound_checkpoint",
    "checked_arithmetic_and_invalid_graph",
];

pub struct Qualification {
    pub completed_methods: usize,
    pub verifier_calls: usize,
    pub accepted_calls: usize,
    pub rejected_calls: usize,
    pub trace: Vec<String>,
}

fn need(condition: bool, message: &str) -> Result<(), String> {
    if condition { Ok(()) } else { Err(message.to_owned()) }
}

fn digest(x: u8) -> Digest { [x; 32] }

fn context(profile: Profile, states: usize) -> Binding {
    Binding { profile, objective: digest(1), reference_law: digest(2), units: digest(3),
        source_profile: digest(4), external_outcome: digest(5),
        states: (0..states).map(|i| digest(16 + u8::try_from(i).expect("fixed tiny fixture"))).collect(),
        parent_checkpoint: None }
}

fn request(reference: &Binding) -> ProposalBinding {
    ProposalBinding { reference: reference.clone(), candidate_checkpoint: None }
}

fn accept<T: std::fmt::Debug>(q: &mut Qualification, label: &str, result: Verification<T>) -> Result<Verified<T>, String> {
    q.verifier_calls += 1;
    match result {
        Ok(value) => {
            q.accepted_calls += 1;
            q.trace.push(format!("ACCEPT {label}\n{value:#?}"));
            Ok(value)
        }
        Err(error) => {
            q.trace.push(format!("UNEXPECTED_REJECT {label}\n{error:#?}"));
            Err(format!("{label}: {error:?}"))
        }
    }
}

fn reject<T: std::fmt::Debug>(q: &mut Qualification, label: &str, result: Verification<T>, expected: Error) -> Result<(), String> {
    q.verifier_calls += 1;
    match result {
        Err(value) => {
            q.rejected_calls += 1;
            q.trace.push(format!("REJECT {label}\n{value:#?}"));
            need(value.error == expected, &format!("{label}: exact rejection kind"))
        }
        Ok(value) => {
            q.trace.push(format!("UNEXPECTED_ACCEPT {label}\n{value:#?}"));
            Err(format!("{label}: accepted invalid fixture"))
        }
    }
}

fn dag_fixture(plateau: bool) -> (DagReference, ProposalBinding, DagPolicyValues) {
    let (r0, r1, discount, baseline, candidate, floor) = if plateau {
        (ONE / 2, 3 * ONE / 4, ONE, ONE, ONE, ONE)
    } else {
        (0, ONE / 4, ONE / 2, ONE / 2, 3 * ONE / 4, 3 * ONE / 4)
    };
    let binding = context(Profile::ClippedSingleSuccessorDagV1, 2);
    let proposal = request(&binding);
    let action = |id, instant| DagAction { id, instant,
        next: Some(DiscountedNext { state: 1, discount }), hard_values: vec![] };
    let reference = DagReference { binding, lower: 0, upper: ONE,
        states: vec![DagState { terminal: None, actions: vec![action(0, r0), action(1, r1)] },
            DagState { terminal: Some(ONE), actions: vec![] }],
        baseline: DagPolicyValues { actions: vec![Some(0), None], values: vec![baseline, ONE] },
        required_floor: vec![floor, ONE], roots: vec![0], root_gate: RootGate::StrictEveryRoot,
        hard_guards: vec![] };
    let candidate = DagPolicyValues { actions: vec![Some(1), None], values: vec![candidate, ONE] };
    (reference, proposal, candidate)
}

fn q32_method(q: &mut Qualification) -> Result<(), String> {
    let cases = [
        (1, ONE / 2, 0), (3, ONE / 2, 2), (-1, ONE / 2, 0), (-3, ONE / 2, -2),
        (3 * ONE / 2, ONE / 2, 3 * ONE / 4), (i64::MIN, ONE, i64::MIN),
    ];
    let mut work = Work::default();
    for (left, right, expected) in cases {
        let got = mul_q32_nearest_even(left, right, &mut work).map_err(|e| format!("RNE: {e:?}"))?;
        q.trace.push(format!("RNE left={left} right={right} expected={expected} actual={got}"));
        need(got == expected, "handwritten nearest-even result")?;
    }
    let overflow = mul_q32_nearest_even(i64::MAX, 2 * ONE, &mut work);
    need(overflow == Err(Error::Arithmetic("Q32 result extent")), "Q32 narrowing overflow refuses")?;
    need(work.q32_rne_products == 7 && work.checked_i128_products == 7, "seven direct RNE helper calls")?;
    q.trace.push(format!("RNE_OVERFLOW {overflow:?}\n{work:#?}"));
    Ok(())
}

fn strict_dag_method(q: &mut Qualification) -> Result<(), String> {
    let (reference, proposal, candidate) = dag_fixture(false);
    q.trace.push(format!("INPUT strict_dag\n{reference:#?}\n{proposal:#?}\n{candidate:#?}"));
    let v = accept(q, "strict_dag", verify_and_compile_dag(&reference, &proposal, Some(&candidate)))?;
    need(v.report.model_scope == ModelScope::Unbound, "synthetic checkpoint unbound")?;
    need(v.report.topological_order == vec![0, 1] && v.report.allowed_actions == vec![vec![1], vec![]], "complete DAG allowed set")?;
    need(v.report.action_residuals[0].floor_slack_raw == -i128::from(ONE / 4)
        && v.report.action_residuals[1].floor_slack_raw == 0, "hand exact action slacks")?;
    let actual = v.report.actual.as_ref().ok_or("missing actual")?;
    need(actual.floor_actions_realized && actual.actual_retention_and_root_gate_pass
        && actual.roots[0].gain_raw == i128::from(ONE / 4), "strict root uses final value")?;
    need(v.work.baseline_value_equations == 2 && v.work.candidate_value_equations == 2,
        "all four local value equations")?;
    // Same real operator, but the sufficient local floor condition is not
    // necessary. An improved child compensates a negative root floor residual.
    let b = context(Profile::ClippedSingleSuccessorDagV1, 3);
    let p = request(&b);
    let action = |id, instant, state, discount| DagAction { id, instant,
        next: Some(DiscountedNext { state, discount }), hard_values: vec![] };
    let compensation = DagReference { binding: b, lower: -ONE, upper: ONE,
        states: vec![
            DagState { terminal: None, actions: vec![action(0, 0, 1, ONE), action(1, -ONE / 4, 1, ONE)] },
            DagState { terminal: None, actions: vec![action(0, 0, 2, 0), action(1, 0, 2, ONE / 2)] },
            DagState { terminal: Some(ONE), actions: vec![] }],
        baseline: DagPolicyValues { actions: vec![Some(0), Some(0), None], values: vec![0, 0, ONE] },
        required_floor: vec![0, 0, ONE], roots: vec![0], root_gate: RootGate::StrictEveryRoot,
        hard_guards: vec![] };
    let c = DagPolicyValues { actions: vec![Some(1), Some(1), None], values: vec![ONE / 4, ONE / 2, ONE] };
    q.trace.push(format!("INPUT descendant_compensation\n{compensation:#?}\n{c:#?}"));
    let v = accept(q, "descendant_compensation_outside_local_floor",
        verify_and_compile_dag(&compensation, &p, Some(&c)))?;
    let actual = v.report.actual.as_ref().ok_or("missing compensation actual")?;
    need(v.report.action_residuals[1].floor_slack_raw == -i128::from(ONE / 4)
        && !actual.floor_actions_realized && actual.actual_all_states_at_least_floor
        && actual.actual_all_states_retained && actual.actual_retention_and_root_gate_pass
        && actual.roots[0].gain_raw == i128::from(ONE / 4)
        && v.work.baseline_value_equations == 3 && v.work.candidate_value_equations == 3,
        "negative local residual does not veto complete actual value certificate")?;
    Ok(())
}

fn plateau_method(q: &mut Qualification) -> Result<(), String> {
    let (reference, proposal, candidate) = dag_fixture(true);
    q.trace.push(format!("INPUT clip_plateau\n{reference:#?}\n{candidate:#?}"));
    let v = accept(q, "clip_plateau", verify_and_compile_dag(&reference, &proposal, Some(&candidate)))?;
    let a = v.report.actual.as_ref().ok_or("missing plateau actual")?;
    need(v.report.allowed_actions == vec![vec![0, 1], vec![]] && a.floor_actions_realized
        && a.actual_all_states_retained && !a.actual_root_gate_pass
        && !a.actual_retention_and_root_gate_pass && a.roots[0].gain_raw == 0,
        "larger reward clipped to identical root is not strict improvement")?;
    let mut forged = candidate;
    forged.values[0] = 3 * ONE / 4;
    reject(q, "wrong_complete_value_vector", verify_and_compile_dag(&reference, &proposal, Some(&forged)),
        Error::ValueEquation { state: 0, baseline: false })?;
    // Every exact sum is strictly inside the clip bounds. This plateau is due
    // solely to nearest-even rounding of the child's one-raw-unit improvement.
    let b = context(Profile::ClippedSingleSuccessorDagV1, 2);
    let p = request(&b);
    let rounded = DagReference { binding: b, lower: -ONE, upper: ONE,
        states: vec![
            DagState { terminal: None, actions: vec![DagAction { id: 0, instant: 0,
                next: Some(DiscountedNext { state: 1, discount: ONE / 2 }), hard_values: vec![] }] },
            DagState { terminal: None, actions: vec![
                DagAction { id: 0, instant: 0, next: None, hard_values: vec![] },
                DagAction { id: 1, instant: 1, next: None, hard_values: vec![] }] }],
        baseline: DagPolicyValues { actions: vec![Some(0), Some(0)], values: vec![0, 0] },
        required_floor: vec![0, 1], roots: vec![0], root_gate: RootGate::StrictEveryRoot,
        hard_guards: vec![] };
    let c = DagPolicyValues { actions: vec![Some(0), Some(1)], values: vec![0, 1] };
    q.trace.push(format!("INPUT pure_RNE_plateau\n{rounded:#?}\n{c:#?}"));
    let v = accept(q, "one_raw_unit_descendant_RNE_plateau", verify_and_compile_dag(&rounded, &p, Some(&c)))?;
    let actual = v.report.actual.as_ref().ok_or("missing RNE plateau actual")?;
    need(v.report.allowed_actions == vec![vec![0], vec![1]] && actual.floor_actions_realized
        && actual.actual_all_states_retained && actual.values == vec![0, 1]
        && actual.roots[0].gain_raw == 0 && !actual.actual_root_gate_pass
        && !actual.actual_retention_and_root_gate_pass,
        "positive descendant change can be erased by RNE without clipping")
}

fn ratio_method(q: &mut Qualification) -> Result<(), String> {
    let binding = context(Profile::ExactDyadicRatioV1, 1);
    let proposal = request(&binding);
    let reference = RatioReference { binding, threshold_numerator: ONE, threshold_denominator: ONE,
        rows: vec![RatioRow { candidate_id: 0, numerator: ONE, denominator: ONE },
            RatioRow { candidate_id: 1, numerator: 11 * ONE / 8, denominator: 2 * ONE },
            RatioRow { candidate_id: 2, numerator: 3 * ONE / 2, denominator: ONE }] };
    q.trace.push(format!("INPUT ratio\n{reference:#?}"));
    let v = accept(q, "ratio_reversal", verify_ratios(&reference, &proposal))?;
    const Q_SQUARED: i128 = 18_446_744_073_709_551_616;
    need(v.report.allowed_candidates == vec![0, 2]
        && v.report.residuals[0].cross_product_slack == 0
        && v.report.residuals[1].cross_product_slack == -(Q_SQUARED / 8 * 5)
        && v.report.residuals[2].cross_product_slack == Q_SQUARED / 2,
        "ratio ordering and exact cross products")?;
    let mut bad = reference.clone(); bad.rows[0].denominator = 0;
    reject(q, "zero_candidate_denominator", verify_ratios(&bad, &proposal), Error::Invalid("candidate denominator"))?;
    bad.rows[0].denominator = -ONE;
    reject(q, "negative_candidate_denominator", verify_ratios(&bad, &proposal), Error::Invalid("candidate denominator"))?;
    bad = reference; bad.threshold_denominator = 0;
    reject(q, "zero_threshold_denominator", verify_ratios(&bad, &proposal), Error::Invalid("threshold denominator"))
}

fn transient_method(q: &mut Qualification) -> Result<(), String> {
    let binding = context(Profile::ExactDyadicTransientV1, 2);
    let proposal = TransientProposal { binding: request(&binding), positive_w: vec![2 * ONE, 3 * ONE / 2],
        kappa: 3 * ONE / 4, selected_actions: Some(vec![0, 0]) };
    let reference = TransientReference { binding, rows: vec![
        vec![LinearAction { id: 0, reward: ONE / 2, edges: vec![Edge { state: 1, weight: ONE }], hard_values: vec![] }],
        vec![LinearAction { id: 0, reward: ONE / 4, edges: vec![Edge { state: 0, weight: ONE / 2 }], hard_values: vec![] }]],
        required_floor: vec![ONE, ONE / 2], hard_guards: vec![] };
    q.trace.push(format!("INPUT transient_reset\n{reference:#?}\n{proposal:#?}"));
    let v = accept(q, "transient_reset", verify_and_compile_transient(&reference, &proposal))?;
    const Q_SQUARED: i128 = 18_446_744_073_709_551_616;
    need(v.report.selected_policy_certified == Some(true) && v.report.allowed_actions == vec![vec![0], vec![0]]
        && v.report.residuals[0].contraction_slack == 0
        && v.report.residuals[1].contraction_slack == Q_SQUARED / 8
        && v.report.residuals[0].reward_floor_slack == 0
        && v.report.residuals[1].reward_floor_slack == Q_SQUARED / 4,
        "reset cycle exact contraction and reward inequalities")?;
    let b = context(Profile::ExactDyadicTransientV1, 1);
    let divergent = TransientReference { binding: b.clone(), rows: vec![vec![LinearAction { id: 0,
        reward: ONE, edges: vec![Edge { state: 0, weight: ONE }], hard_values: vec![] }]],
        required_floor: vec![0], hard_guards: vec![] };
    let p = TransientProposal { binding: request(&b), positive_w: vec![ONE], kappa: 3 * ONE / 4,
        selected_actions: Some(vec![0]) };
    let d = accept(q, "divergent_reset_not_certified", verify_and_compile_transient(&divergent, &p))?;
    need(d.report.residuals[0].reward_floor_slack == Q_SQUARED
        && d.report.residuals[0].contraction_slack == -(Q_SQUARED / 4)
        && d.report.selected_policy_certified == Some(false), "positive reward residual alone cannot certify reset loop")?;
    let mut bad = p.clone(); bad.kappa = ONE;
    reject(q, "kappa_one", verify_and_compile_transient(&divergent, &bad), Error::Invalid("strict positive w or kappa<1"))?;
    bad = p; bad.positive_w[0] = 0;
    reject(q, "zero_w", verify_and_compile_transient(&divergent, &bad), Error::Invalid("strict positive w or kappa<1"))
}

fn rate_fixture() -> (RateReference, RateProposal) {
    let b = context(Profile::ExactDyadicIrreducibleRateV1, 2);
    let action = |state, id, cost| RateAction { linear: LinearAction { id, reward: ONE,
        edges: vec![Edge { state, weight: ONE }], hard_values: vec![ONE / 16] },
        holding_time: ONE, additive_costs: vec![cost] };
    let reference = RateReference { binding: b.clone(), rows: vec![
        vec![action(1, 0, ONE / 4), action(1, 1, 3 * ONE / 4), action(0, 2, ONE / 4)],
        vec![action(0, 0, ONE / 4), action(0, 1, 3 * ONE / 4), action(1, 2, ONE / 4)]],
        reward_rate_floor: 3 * ONE / 4,
        axes: vec![RateAxis { axis: digest(40), kind: AxisKind::Resource, rate_ceiling: ONE / 2 }],
        hard_guards: vec![HardGuard { axis: digest(41), kind: AxisKind::Risk, maximum: ONE / 8 }] };
    let proposal = RateProposal { binding: request(&b), reward_potential: vec![0, 0],
        cost_potentials: vec![vec![0, 0]], selected_actions: Some(vec![0, 0]) };
    (reference, proposal)
}

fn rate_method(q: &mut Qualification) -> Result<(), String> {
    let (reference, proposal) = rate_fixture();
    q.trace.push(format!("INPUT rate\n{reference:#?}\n{proposal:#?}"));
    let v = accept(q, "irreducible_rate_and_resources", verify_and_compile_rate(&reference, &proposal))?;
    const Q_SQUARED: i128 = 18_446_744_073_709_551_616;
    need(v.report.selected_policy_certified == Some(true)
        && v.report.allowed_actions == vec![vec![0, 2], vec![0, 2]]
        && v.report.residuals[0].reward_slack == Q_SQUARED / 4
        && v.report.residuals[0].cost_slacks == vec![Q_SQUARED / 4]
        && v.report.residuals[1].cost_slacks == vec![-(Q_SQUARED / 4)]
        && v.report.residuals[0].guard_slacks_raw == vec![i128::from(ONE / 16)],
        "all reward/resource and risk gates")?;
    let c = v.report.connectivity.as_ref().ok_or("missing connectivity")?;
    need(c.strongly_connected && c.forward_reached == vec![true, true]
        && c.reverse_reached == vec![true, true]
        && c.forward_parent[1].as_ref().map(|e| (e.from, e.to)) == Some((0, 1))
        && c.reverse_parent[1].as_ref().map(|e| (e.from, e.to)) == Some((1, 0)), "explicit positive-edge connectivity witnesses")?;
    let mut p = proposal.clone(); p.selected_actions = Some(vec![2, 2]);
    let disconnected = accept(q, "local_allowed_but_disconnected", verify_and_compile_rate(&reference, &p))?;
    need(disconnected.report.all_states_nonempty && disconnected.report.selected_policy_certified == Some(false)
        && !disconnected.report.connectivity.as_ref().ok_or("missing graph")?.strongly_connected,
        "nonempty local action sets do not certify arbitrary rate policy")?;
    p.selected_actions = Some(vec![1, 1]);
    let costly = accept(q, "resource_ceiling_failure", verify_and_compile_rate(&reference, &p))?;
    need(costly.report.connectivity.as_ref().ok_or("missing graph")?.strongly_connected
        && costly.report.selected_policy_certified == Some(false), "reward improvement cannot bypass resource ceiling")?;
    let mut bad = reference.clone(); bad.rows[0][0].holding_time = 0;
    reject(q, "zero_holding_time", verify_and_compile_rate(&bad, &proposal), Error::Invalid("strict positive holding time"))?;
    bad = reference; bad.rows[0][0].linear.edges[0].weight = ONE / 2;
    reject(q, "nonstochastic_rate_row", verify_and_compile_rate(&bad, &proposal), Error::Invalid("exact row-stochastic Q32 mass"))
}

fn binding_method(q: &mut Qualification) -> Result<(), String> {
    let (reference, proposal, candidate) = dag_fixture(false);
    let mut p = proposal.clone(); p.reference.reference_law = digest(100);
    reject(q, "model_cannot_replace_reference_law", verify_and_compile_dag(&reference, &p, Some(&candidate)), Error::BindingMismatch)?;
    p = proposal.clone(); p.reference.objective = digest(101);
    reject(q, "model_cannot_replace_objective", verify_and_compile_dag(&reference, &p, Some(&candidate)), Error::BindingMismatch)?;
    p = proposal.clone(); p.reference.states.swap(0, 1);
    reject(q, "complete_ordered_state_identity", verify_and_compile_dag(&reference, &p, Some(&candidate)), Error::BindingMismatch)?;
    let mut duplicate = reference.clone(); duplicate.binding.states[1] = duplicate.binding.states[0];
    let bad_p = request(&duplicate.binding);
    reject(q, "duplicate_state_ID", verify_and_compile_dag(&duplicate, &bad_p, Some(&candidate)), Error::Duplicate("state identity"))?;
    let mut declared = reference; declared.binding.parent_checkpoint = Some(digest(102));
    let mut declared_p = request(&declared.binding); declared_p.candidate_checkpoint = Some(digest(103));
    let v = accept(q, "checkpoint_ID_is_not_model_verification", verify_and_compile_dag(&declared, &declared_p, Some(&candidate)))?;
    need(v.report.model_scope == ModelScope::OwnerSuppliedIdentitiesOnly, "digest-only model boundary")
}

fn arithmetic_and_graph_method(q: &mut Qualification) -> Result<(), String> {
    let mut work = Work::default();
    let a = crate::certificate::add128(i128::MAX, 1, &mut work);
    let b = crate::certificate::sub128(i128::MIN, 1, &mut work);
    let c = crate::certificate::mul128(i128::MAX, 2, &mut work);
    need(a == Err(Error::Arithmetic("i128 addition"))
        && b == Err(Error::Arithmetic("i128 subtraction"))
        && c == Err(Error::Arithmetic("i128 multiplication")), "checked i128 overflow refuses")?;
    q.trace.push(format!("CHECKED_OVERFLOW {a:?} {b:?} {c:?}\n{work:#?}"));
    let (mut cyclic, proposal, _) = dag_fixture(false);
    cyclic.states[1] = DagState { terminal: None, actions: vec![DagAction { id: 0, instant: 0,
        next: Some(DiscountedNext { state: 0, discount: ONE }), hard_values: vec![] }] };
    reject(q, "cycle_refuses_DAG_profile", verify_and_compile_dag(&cyclic, &proposal, None), Error::CyclicDag)?;
    let (mut duplicate, proposal, _) = dag_fixture(false);
    duplicate.states[0].actions[1].id = 0;
    reject(q, "duplicate_action_id", verify_and_compile_dag(&duplicate, &proposal, None), Error::Duplicate("action ID"))
}

pub fn run_fixed(q: &mut Qualification) -> Result<(), String> {
    let methods: [fn(&mut Qualification) -> Result<(), String>; 8] = [q32_method, strict_dag_method,
        plateau_method, ratio_method, transient_method, rate_method, binding_method, arithmetic_and_graph_method];
    for (i, method) in methods.iter().enumerate() {
        q.trace.push(format!("BEGIN_METHOD {} {}", i + 1, METHODS[i]));
        method(q)?;
        q.completed_methods += 1;
        q.trace.push(format!("PASS_METHOD {} {}", i + 1, METHODS[i]));
    }
    need(q.completed_methods == 8 && q.verifier_calls == 25
        && q.accepted_calls == 11 && q.rejected_calls == 14, "fixed 8-method / 25-verifier-call extent")
}
