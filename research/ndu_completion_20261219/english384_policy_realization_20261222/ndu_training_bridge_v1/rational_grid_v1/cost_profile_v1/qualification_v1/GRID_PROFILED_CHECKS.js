"use strict";

/* Four fixed solves and one explicit algebraic F=0 value-kernel probe. */
function runGridProfiledChecks(solve, makeProblem, makeArithmetic, fixtureDocument) {
  const V = createJointCheckArithmetic();
  const {q, read, text, add, sub, mul, div, cmp, sum, dot} = V;
  const Z = q(0n), O = q(1n), T = q(2n);
  const checks = [], results = [];
  let solverAttempts = 0, solverReturns = 0, probe = null, probeR = null;
  const check = (name, yes, detail = null) => {
    if (checks.length >= 4000) throw new Error("verification_assertion_cap");
    checks.push({name, passed: Boolean(yes), detail});
    if (!yes) throw new Error("check_failed:" + name);
  };
  const eq = (name, a, b) => check(name, cmp(a, read(b)) === 0,
    {actual: text(a), expected: b});
  const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
  function vector(name, a, b) {
    check(name + ":length", a.length === b.length);
    for (let i = 0; i < a.length; i += 1) eq(name + ":" + i, a[i], b[i]);
  }
  function value(M, packed, label) {
    const a = M.profile(packed.t.map(read));
    vector(label + ":point", a.point, packed.point);
    vector(label + ":q", a.prob, packed.q);
    vector(label + ":gradient", a.gradient, packed.gradient);
    vector(label + ":profile_gradient", a.profileGradient, packed.profile_gradient);
    for (const key of ["z", "eta", "H", "C", "S", "F", "Psi", "Delta"]) {
      eq(label + ":" + key, a[key], packed[key]);
    }
    eq(label + ":sample_cost", a.sampleC, packed.sample_C);
    eq(label + ":full_cost", a.fullCost, packed.full_cost_upper);
    check(label + ":kind", packed.evaluation === "grid_profiled_active_full" &&
      packed.decision === "update_proposal" && packed.profile_branch === a.branch);
    eq(label + ":q_mass", sum(a.prob), "1");
    eq(label + ":t_mass", sum(a.t), "1");
    check(label + ":positive_cost", cmp(a.fullCost, Z) > 0);
    for (let i = 0; i < M.N; i += 1) check(label + ":floor:" + i, cmp(a.prob[i], M.l[i]) >= 0);
    check(label + ":eta_domain", cmp(a.eta, Z) >= 0 && cmp(a.eta, M.cap) <= 0);
    eq(label + ":N_2N_gap", a.gap, text(a.jointGap));
    if (cmp(M.r, Z) > 0) {
      check(label + ":cap_multiplier", cmp(a.gradient[M.N], Z) >= 0);
      eq(label + ":complementarity",
        mul(a.gradient[M.N], sub(mul(M.cap, a.H), a.z)), "0");
    } else {
      eq(label + ":lower_boundary", a.z, "0");
      check(label + ":lower_multiplier", cmp(a.gradient[M.N], Z) <= 0);
    }
    const smallerPositiveCost = div(a.fullCost, T);
    if (cmp(a.Delta, Z) >= 0) check(label + ":cost_upper_valid_direction",
      cmp(a.Psi, div(a.Delta, smallerPositiveCost)) <= 0);
    else check(label + ":negative_ratio_reverse_direction",
      cmp(a.Psi, div(a.Delta, smallerPositiveCost)) > 0);
    return a;
  }
  function linear(a, packed, label) {
    vector(label + ":scores", a.scores, packed.scores);
    check(label + ":vertex", packed.chosen_vertex === a.chosen);
    eq(label + ":gap", a.gap, packed.linear_gap);
    eq(label + ":raw_active_upper", a.activeUpper, packed.active_upper);
    eq(label + ":union_upper", a.upper, packed.point_upper);
  }
  function reference(f, M) {
    const e = f.expected, label = f.id + ":reference";
    vector(label + ":effective_costs", M.c, M.expectedPublicInput().effective_c);
    eq(label + ":r", M.r, e.r);
    eq(label + ":C0", M.C0, e.C0);
    if (e.effective_c) vector(label + ":manual_costs", M.c, e.effective_c);
    const probabilities = (e.q || e.active_q || M.initialQ.map(text)).map(read);
    const a = M.profile(M.tFromQ(probabilities));
    eq(label + ":active_optimum", a.Psi, e.Psi || e.active_maximum || e.global_guarantee);
    eq(label + ":global_gap_zero", a.gap, "0");
    eq(label + ":joint_gap_zero", a.jointGap, "0");
    const guarantee = cmp(a.Psi, Z) < 0 ? Z : a.Psi;
    eq(label + ":manual_union_optimum", guarantee, e.global_guarantee);
    if (e.eta || e.active_eta) eq(label + ":eta", a.eta, e.eta || e.active_eta);
    if (e.gradient) vector(label + ":joint_gradient", a.gradient, e.gradient);
    if (e.profile_gradient) vector(label + ":manual_profile_gradient", a.profileGradient, e.profile_gradient);
    if (e.active_z_zero_value) eq(label + ":active_zero_is_negative",
      M.assess([...a.t, Z]).Psi, e.active_z_zero_value);
    if (e.initial_value) {
      const initial = M.profile(M.tFromQ(M.initialQ));
      eq(label + ":initial_value", initial.Psi, e.initial_value);
      eq(label + ":initial_gap", initial.gap, e.initial_gap);
    }
  }
  function resultCheck(f, r) {
    const M = createGridCheckModel(V, f.input), e = f.expected, label = f.id, w = r.work;
    reference(f, M);
    check(label + ":schema", r.schema === "hepta.grid-profiled-training-fw.v1");
    check(label + ":complete", r.status === "optimal_within_tolerance" && r.solved);
    check(label + ":scope", r.actual_parameter_rounding_verified === false &&
      r.coefficient_bounds_verified === false && r.statistical_coverage_verified === false &&
      r.objective_scope === "grid_corrected_conservative_guarantee_with_separate_no_op" &&
      r.model_calls === 0 && r.RNG_calls === 0 && r.H_calls === 0);
    check(label + ":public_coefficients", same(r.input, M.expectedPublicInput()));
    check(label + ":objective_key", r.cache_objective_key === JSON.stringify(M.expectedPublicInput()));
    check(label + ":no_op_baseline", r.baseline.decision === "no_op" &&
      r.baseline.evaluation === "exact_no_op" && r.baseline.Psi === "0" &&
      r.baseline.eta === "0" && !Object.hasOwn(r.baseline, "point") &&
      r.baseline.parameter_update_performed === false && r.baseline.sampling_performed === false);
    vector(label + ":baseline_q", M.initialQ, r.baseline.q);
    eq(label + ":lower", read(r.lower_bound), e.global_guarantee);
    eq(label + ":upper", read(r.upper_bound), e.global_guarantee);
    check(label + ":decision", r.selected_decision === e.decision && r.candidate.decision === e.decision);
    check(label + ":no_pending", r.pending_profile === null &&
      r.pending_evaluation === null && r.pending_step === null);
    check(label + ":original_caps", r.limits.hard.iterations === 8 &&
      r.limits.hard.line_bisections === 12 && r.limits.arithmetic.rationalBits === 2048 &&
      r.limits.arithmetic.intermediateBits === 4097 &&
      r.limits.arithmetic.operations === 600000 && r.limits.arithmetic.gcdSteps === 4000000);
    check(label + ":counts", w.accepted_history_evaluations === r.history.length &&
      w.profile_attempts === w.profile_returns && w.profile_returns === w.joint_value_returns &&
      w.joint_value_attempts === w.joint_value_returns && w.coordinates_returns === w.profile_returns &&
      w.trial_attempts === w.trial_returns && w.trial_returns === r.trial_return_ledger.length);
    check(label + ":history_bytes", w.history_bytes === r.history.reduce(
      (s, row) => s + JSON.stringify(row).length + 1, 0));
    check(label + ":arithmetic", r.arithmetic_work.operations ===
      r.arithmetic_work.rational_constructions + r.arithmetic_work.comparisons &&
      r.arithmetic_work.isqrt_calls === 0 && r.arithmetic_work.isqrt_steps === 0);
    if (cmp(M.r, Z) <= 0) {
      check(label + ":analytic_no_op", r.reason === "no_positive_grid_bound" &&
        r.no_op_proof.reason === "nonpositive_effective_gradient" &&
        r.no_op_proof.effective_gradient === text(M.r) &&
        r.no_op_proof.rounding_penalty === text(M.C0) &&
        r.last_complete.kind === "analytic_no_op" && r.last_complete.iteration === null);
      check(label + ":zero_profile_work", w.profile_attempts === 0 &&
        w.initial_profile_attempts === 0 && w.initial_profile_returns === 0 &&
        w.t_updates === 0 && w.line_searches === 0 && r.history.length === 0 &&
        r.last_returned_profile === null);
    } else {
      let lower = Z, upper = null;
      r.history.forEach((row, i) => {
        const a = value(M, row.current, label + ":history:" + i);
        linear(a, row.linear, label + ":linear:" + i);
        check(label + ":iteration:" + i, row.iteration === i);
        if (cmp(a.Psi, lower) > 0) lower = a.Psi;
        if (upper === null || cmp(a.upper, upper) < 0) upper = a.upper;
        eq(label + ":running_lower:" + i, lower, row.lower_bound);
        eq(label + ":running_upper:" + i, upper, row.upper_bound);
        eq(label + ":running_gap:" + i, sub(upper, lower), row.gap);
        check(label + ":true_optimum_enclosed:" + i,
          cmp(lower, read(e.global_guarantee)) <= 0 && cmp(upper, read(e.global_guarantee)) >= 0);
        check(label + ":history_profile_id:" + i,
          row.current.profile_return_id === i + 1 +
            r.trial_return_ledger.filter(t => t.iteration < i).length);
      });
      check(label + ":initial_profile_counted", w.initial_profile_attempts === 1 && w.initial_profile_returns === 1);
      check(label + ":last_returned", r.last_returned_profile.value.profile_return_id === w.profile_returns);
      value(M, r.last_returned_profile.value, label + ":last_profile");
      check(label + ":last_complete", r.last_complete.iteration === r.history.length - 1 &&
        same(r.last_complete.current, r.history[r.history.length - 1].current));
      if (e.decision === "update_proposal") {
        const a = value(M, r.candidate, label + ":candidate");
        check(label + ":strict_positive_proposal", cmp(a.Delta, Z) > 0);
        vector(label + ":manual_selected_q", e.q.map(read), r.candidate.q);
        eq(label + ":manual_selected_eta", read(r.candidate.eta), e.eta);
      } else check(label + ":negative_active_does_not_replace_baseline",
        r.candidate.evaluation === "exact_no_op" && r.candidate.eta === "0" &&
        same(r.candidate, r.baseline) && cmp(read(r.history[0].linear.active_upper), Z) < 0);
    }
    if (f.id !== "zero_L_two_costs_nonoptimal_start") {
      check(label + ":no_lines", w.t_updates === 0 && w.line_searches === 0 &&
        w.trial_returns === 0 && w.cache_lookups === 0 && r.bracket_cache === null);
    } else {
      check(label + ":one_update", w.t_updates === 1 && w.profile_returns === 3 &&
        w.trial_returns === 1 && w.bisections === 0 && r.history.length === 2);
      const step = r.history[1].preceding_step, origin = r.history[0];
      check(label + ":linear_line", step.status === "complete" && step.kind === "right_endpoint" &&
        step.selected_gamma === "1" && step.standard_gamma === "1" && step.bisections === 0);
      const direction = M.vertices[origin.linear.chosen_vertex].map((x, i) =>
        sub(x, read(origin.current.t[i])));
      for (const [side, ep] of Object.entries(step.endpoint_records)) {
        const a = value(M, ep, label + ":endpoint:" + side);
        eq(label + ":endpoint_derivative:" + side, dot(a.profileGradient, direction), ep.directional_derivative);
      }
      check(label + ":cold_only_cache", w.cache_lookups === 1 && w.cache_misses === 1 &&
        w.cache_hits === 0 && w.cache_stores === 0 && w.cached_endpoint_reuses === 0 &&
        step.cache_lookup.reason === "empty" && step.cache_write === null && r.bracket_cache === null);
      check(label + ":single_return_origin", same(r.trial_return_ledger,
        [{trial_return_id: 1, profile_return_id: 2, iteration: 0, chosen_vertex: 0, gamma: "1"}]) &&
        step.last_returned_trial.profile_return_id === 2 &&
        step.last_returned_trial.origin.trial_return_id === 1);
      eq(label + ":positive_constant_direction", read(step.bracket.derivative_lower), "1/12");
      eq(label + ":same_right_direction", read(step.bracket.derivative_upper), "1/12");
    }
    check(label + ":ledger_bytes", w.trial_ledger_bytes === r.trial_return_ledger.reduce(
      (s, row) => s + JSON.stringify(row).length + 1, 0));
  }
  function zeroFProbe() {
    const input = {A: ["0"], c: ["1"], k0: "0", l: ["1/10"], n: 1,
      m_lower: "1", m_upper: "1", L: "1", B_bound: "1", rho: "1/4",
      R_g: "1", eta_max: "1", tolerance: "0"};
    probe = {input, interpretation: "algebraic_domain_only_not_realizable_gradient_moments",
      work: {factory_attempts: 0, factory_returns: 0, coordinate_attempts: 0, coordinate_returns: 0,
        joint_attempts: 0, joint_returns: 0, complete_attempts: 0, complete_returns: 0,
        oracle_attempts: 0, oracle_returns: 0},
      baseline: null, public_input: null, coordinates: null, joint: null, value: null, oracle: null};
    probeR = makeArithmetic();
    probe.work.factory_attempts += 1;
    const P = makeProblem(input, probeR, (baseline, publicInput) => {
      probe.baseline = baseline; probe.public_input = publicInput;
    });
    probe.work.factory_returns += 1;
    probe.work.coordinate_attempts += 1;
    const loc = P.coordinates(P.initial);
    probe.coordinates = P.packCoordinates(loc);
    probe.work.coordinate_returns += 1;
    probe.work.joint_attempts += 1;
    const joint = P.evaluateJoint(loc.point);
    probe.joint = P.packJoint(joint);
    probe.work.joint_returns += 1;
    probe.work.complete_attempts += 1;
    const profiled = P.completeProfile(loc, joint);
    probe.value = P.pack(profiled);
    probe.work.complete_returns += 1;
    probe.work.oracle_attempts += 1;
    const oracle = P.linearOracle(profiled);
    probe.oracle = {scores: oracle.scores.map(probeR.text), chosen_vertex: oracle.chosen,
      linear_gap: probeR.text(oracle.gap), active_upper: probeR.text(oracle.active_upper),
      point_upper: probeR.text(oracle.upper)};
    probe.work.oracle_returns += 1;
    const M = createGridCheckModel(V, input), a = value(M, probe.value, "zero_F_probe");
    linear(a, probe.oracle, "zero_F_probe:linear");
    eq("zero_F_probe:F", a.F, "0");
    eq("zero_F_probe:r", M.r, "3/4");
    eq("zero_F_probe:C0", M.C0, "9/32");
    eq("zero_F_probe:eta", a.eta, "1");
    eq("zero_F_probe:value", a.Psi, "15/32");
    vector("zero_F_probe:gradient", a.gradient, ["-9/32", "3/4"]);
    check("zero_F_probe:branch", probe.value.profile_branch === "zero_F_linear");
  }
  function finish(complete, reason = null) {
    return {schema: "hepta.grid-profiled-training-fixed-checks.v1",
      complete, verification_passed: complete, reason, checks, results,
      solver_attempts: solverAttempts, solver_returns: solverReturns,
      zero_F_value_probe: probe, probe_arithmetic_work: probeR === null ? null : probeR.snapshot(),
      probe_arithmetic_caps: probeR === null ? null : probeR.limits,
      checker_work: V.snapshot(), checker_caps: V.caps,
      old_fixture_calls: 0, actual_parameter_updates: 0, H_calls: 0, RNG_calls: 0,
      neural_model_calls: 0, statistical_coverage_verified: false};
  }
  try {
    check("entry:functions", typeof solve === "function" && typeof makeProblem === "function" &&
      typeof makeArithmetic === "function");
    const fixtures = fixtureDocument.cases;
    check("entry:four_fixed", Array.isArray(fixtures) && same(fixtures.map(f => f.id), [
      "nonzero_rho_active_cap_and_fixed_cost", "nonpositive_r_selects_no_op",
      "positive_r_but_rounding_penalty_dominates", "zero_L_two_costs_nonoptimal_start"]));
    for (const f of fixtures) {
      const before = JSON.stringify(f.input), record = {id: f.id, input: f.input, result: null};
      results.push(record);
      solverAttempts += 1;
      const result = solve(f.input);
      solverReturns += 1;
      record.result = result;
      check(f.id + ":input_unchanged", JSON.stringify(f.input) === before);
      resultCheck(f, result);
    }
    check("calls:four", solverAttempts === 4 && solverReturns === 4);
    zeroFProbe();
    check("probe:one_each_stage", Object.values(probe.work).every(x => x === 1));
    return finish(true);
  } catch (error) {
    return finish(false, String(error.message || error).slice(0, 512));
  }
}
