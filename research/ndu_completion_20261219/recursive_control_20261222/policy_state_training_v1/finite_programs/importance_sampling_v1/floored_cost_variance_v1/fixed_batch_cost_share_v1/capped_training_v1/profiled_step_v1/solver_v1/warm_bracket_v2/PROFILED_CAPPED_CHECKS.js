"use strict";

/* Nine fixed calls. No predecessor fixture or path enumeration is invoked. */
function runProfiledCappedTrainingChecks(solve) {
  const V = createJointCheckArithmetic();
  const {q, read, text, add, sub, mul, div, cmp, sum, dot} = V;
  const zero = q(0n), one = q(1n), two = q(2n);
  const checks = [], results = [];
  let solverAttempts = 0, solverReturns = 0;
  const check = (name, okay, detail = null) => {
    if (checks.length >= 4000) throw new Error("verification_assertion_cap");
    checks.push({name, passed: Boolean(okay), detail});
    if (!okay) throw new Error("check_failed:" + name);
  };
  const equal = (name, actual, expected) => check(name, cmp(actual, read(expected)) === 0,
    {actual: text(actual), expected});
  function vectorEqual(name, actual, expected) {
    check(name + ":length", actual.length === expected.length);
    for (let i = 0; i < actual.length; i += 1) equal(name + ":" + i, actual[i], expected[i]);
  }
  const cap = {A: ["1", "7"], c: ["1", "4"], l: ["1/10", "1/10"],
    n: 2, m_lower: "4", m_upper: "4", L: "1", eta_max: "108/659", tolerance: "0"};
  const fixtures = [
    {id: "capped_exact_KKT", input: {...cap, initial_q: ["3/4", "1/4"]},
      truth: "53568/434281", status: "optimal_within_tolerance", updates: 0},
    {id: "capped_nonoptimal", input: {...cap, tolerance: "1/1000000",
      initial_q: ["1/2", "1/2"], limits: {iterations: 8, line_bisections: 12}},
      truth: "53568/434281", status: "either_complete_or_budget"},
    {id: "one_branch_interior", input: {A: ["4"], c: ["2"], l: ["1/10"],
      n: 1, m_lower: "1", m_upper: "1", L: "1", eta_max: "1", tolerance: "0"},
      truth: "1/16", status: "optimal_within_tolerance", updates: 0},
    {id: "zero_A_positive_D", input: {A: ["0", "1"], c: ["2", "2"],
      l: ["1/10", "1/10"], n: 2, m_lower: "1", m_upper: "1", L: "1",
      eta_max: "1", tolerance: "0", initial_q: ["1/10", "9/10"]},
      truth: "9/76", status: "optimal_within_tolerance", updates: 0},
    {id: "zero_step_cap", input: {...cap, eta_max: "0"},
      truth: "0", status: "optimal_within_tolerance", updates: 0},
    {id: "iteration_zero", input: {...cap, limits: {iterations: 0}},
      truth: "53568/434281", status: "budget_exhausted", updates: 0},
    {id: "invalid_mean_bounds", input: {...cap, m_lower: "5"}, status: "invalid_input"},
    {id: "zero_F_linear", input: {A: ["0", "0"], c: ["1", "3"],
      l: ["1/10", "1/10"], n: 1, m_lower: "1", m_upper: "1", L: "1",
      eta_max: "1", tolerance: "0"}, truth: "5/6", status: "optimal_within_tolerance",
      updates: 1, interpretation: "algebraic_domain_only_not_realizable_gradient_moments"},
    {id: "zero_F_zero", input: {A: ["0", "0"], c: ["1", "3"],
      l: ["1/10", "1/10"], n: 1, m_lower: "0", m_upper: "0", L: "1",
      eta_max: "1", tolerance: "0"}, truth: "0", status: "optimal_within_tolerance", updates: 0}
  ];
  const model = input => createProfiledCheckModel(V, input);
  function verifyValue(M, packed, label, profiled = true) {
    check(label + ":dimension", Array.isArray(packed.point) && packed.point.length === M.N + 1);
    const point = packed.point.map(read), a = M.assess(point), location = M.locate(a.t);
    vectorEqual(label + ":analytic_profile_point", location.point, packed.point);
    equal(label + ":t_mass", sum(a.t), "1");
    equal(label + ":q_mass", sum(a.probabilities), "1");
    check(label + ":positive_H", cmp(a.H, zero) > 0);
    check(label + ":step_domain", cmp(a.eta, zero) >= 0 && cmp(a.eta, M.etaMax) <= 0);
    for (let i = 0; i < M.N; i += 1) {
      check(label + ":floor:" + i, cmp(a.probabilities[i], M.l[i]) >= 0);
    }
    vectorEqual(label + ":t", a.t, packed.t);
    vectorEqual(label + ":q", a.probabilities, packed.q);
    vectorEqual(label + ":gradient", a.gradient, packed.gradient);
    for (const key of ["z", "eta", "H", "C", "S", "F", "Delta", "Psi"]) {
      equal(label + ":" + key, a[key], packed[key]);
    }
    check(label + ":cap_multiplier", cmp(a.gradient[M.N], zero) >= 0);
    equal(label + ":complementarity",
      mul(a.gradient[M.N], sub(mul(M.etaMax, a.H), a.z)), "0");
    equal(label + ":N_equals_2N_gap", a.gap, text(a.jointGap));
    if (profiled) {
      vectorEqual(label + ":profile_gradient", a.profileGradient, packed.profile_gradient);
      check(label + ":profile_branch", packed.profile_branch === location.branch);
    }
    check(label + ":evaluation_kind", packed.evaluation === (profiled ? "profiled_full" : "full"));
    return a;
  }
  function verifyLinear(a, linear, label) {
    vectorEqual(label + ":scores", a.scores, linear.scores);
    check(label + ":choice", a.chosen === linear.chosen_vertex);
    equal(label + ":gap", a.gap, linear.linear_gap);
    equal(label + ":upper", a.upper, linear.point_upper);
  }
  function verifyStep(M, step, from, label) {
    check(label + ":parent", step.from_iteration === from.iteration);
    check(label + ":curve", step.curve === "t_affine_z_reprofiled");
    const a = M.profile(from.current.t.map(read));
    check(label + ":vertex", step.chosen_vertex === a.chosen);
    const direction = M.vertices[a.chosen].map((x, i) => sub(x, a.t[i]));
    const tAt = gamma => a.t.map((x, i) => add(x, mul(gamma, direction[i])));
    const at = gamma => M.profile(tAt(gamma));
    function checkTrial(trial, name, complete) {
      const gamma = read(trial.gamma);
      check(name + ":gamma", cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
      const packed = complete ? trial : trial.value;
      vectorEqual(name + ":t_line", tAt(gamma), packed.t);
      const b = verifyValue(M, packed, name + ":value");
      if (complete) equal(name + ":profile_derivative",
        dot(b.profileGradient, direction), trial.directional_derivative);
    }
    if (step.last_returned_trial !== null) checkTrial(step.last_returned_trial, label + ":last_trial", true);
    if (step.current_trial !== null) {
      const trial = step.current_trial, gamma = read(trial.gamma);
      check(label + ":pending_gamma", cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
      if (trial.stage === "profile_returned") checkTrial(trial, label + ":pending_value", false);
      else if (trial.stage === "t_returned") vectorEqual(label + ":pending_t", tAt(gamma), trial.t);
      else check(label + ":constructing", trial.stage === "constructing");
    }
    const bracket = step.bracket, lo = read(bracket.lower), hi = read(bracket.upper);
    check(label + ":bracket", cmp(lo, zero) >= 0 && cmp(lo, hi) <= 0 && cmp(hi, one) <= 0);
    const al = at(lo), dl = dot(al.profileGradient, direction);
    equal(label + ":lower_derivative", dl, bracket.derivative_lower);
    if (bracket.derivative_upper !== null) {
      const ah = at(hi), dh = dot(ah.profileGradient, direction);
      equal(label + ":upper_derivative", dh, bracket.derivative_upper);
      equal(label + ":lower_value", al.Psi, bracket.lower_value);
      equal(label + ":upper_value", ah.Psi, bracket.upper_value);
      if (bracket.root_bracketed) check(label + ":root_signs", cmp(dl, zero) >= 0 && cmp(dh, zero) <= 0);
    } else check(label + ":sign_not_accepted", bracket.root_bracketed === false);
    if (step.status !== "complete") return null;
    const gamma = read(step.selected_gamma), selected = at(gamma);
    const standardGamma = div(two, q(BigInt(from.iteration + 2))), standard = at(standardGamma);
    equal(label + ":initial", a.Psi, step.initial_value);
    equal(label + ":selected", selected.Psi, step.selected_value);
    equal(label + ":standard_gamma", standardGamma, step.standard_gamma);
    equal(label + ":standard", standard.Psi, step.standard_value);
    let winner = {tag: "current", gamma: zero, value: a.Psi};
    for (const item of [
      {tag: "lower", gamma: lo, value: al.Psi},
      {tag: "upper", gamma: hi, value: at(hi).Psi},
      {tag: "standard", gamma: standardGamma, value: standard.Psi}
    ]) if (cmp(item.value, winner.value) > 0) winner = item;
    check(label + ":selection_source", step.selected_from === winner.tag);
    equal(label + ":selection_gamma", gamma, text(winner.gamma));
    check(label + ":safeguard", cmp(selected.Psi, a.Psi) >= 0 && cmp(selected.Psi, standard.Psi) >= 0);
    return selected.point;
  }

  function verifyResult(fixture, result) {
    const label = fixture.id, w = result.work, aw = result.arithmetic_work;
    check(label + ":schema", result.schema === "hepta.profiled-capped-training-fw.v2");
    check(label + ":scope", result.initial_eta_is_free_input === false &&
      result.statistical_coverage_verified === false &&
      result.model_calls === 0 && result.RNG_calls === 0 && result.H_calls === 0);
    const statuses = fixture.status === "either_complete_or_budget" ?
      ["optimal_within_tolerance", "budget_exhausted"] : [fixture.status];
    check(label + ":status", statuses.includes(result.status));
    check(label + ":solved", result.solved === (result.status === "optimal_within_tolerance"));
    check(label + ":coordinate_counts", w.profile_attempts >= w.coordinates_returns &&
      w.profile_attempts - w.coordinates_returns <= 1 &&
      w.coordinates_returns === w.joint_value_attempts);
    check(label + ":joint_counts", w.joint_value_attempts >= w.joint_value_returns &&
      w.joint_value_attempts - w.joint_value_returns <= 1);
    const unfinishedProfile = result.pending_profile &&
      result.pending_profile.stage === "joint_value_returned" ? 1 : 0;
    check(label + ":profile_counts", w.joint_value_returns === w.profile_returns + unfinishedProfile);
    check(label + ":trial_counts", w.trial_attempts >= w.trial_returns &&
      w.trial_attempts - w.trial_returns <= 1);
    check(label + ":accepted_count", w.accepted_history_evaluations === result.history.length);
    check(label + ":history_bytes", w.history_bytes === result.history.reduce(
      (total, entry) => total + JSON.stringify(entry).length + 1, 0));
    check(label + ":arithmetic_count", aw.operations === aw.rational_constructions + aw.comparisons);
    check(label + ":arithmetic_caps", result.limits.arithmetic.rationalBits === 2048 &&
      result.limits.arithmetic.intermediateBits === 4097 &&
      result.limits.arithmetic.operations === 600000 && result.limits.arithmetic.gcdSteps === 4000000);
    check(label + ":algorithm_caps", result.limits.hard.iterations === 8 &&
      result.limits.hard.line_bisections === 12 && result.limits.hard.history_bytes === 1048576);
    check(label + ":bounded_counts", w.t_updates <= result.limits.algorithm.iterations &&
      w.bisections <= 12 * w.line_searches && w.trial_attempts <= 14 * w.line_searches &&
      w.profile_attempts <= 121);
    check(label + ":no_sqrt", aw.isqrt_calls === 0 && aw.isqrt_steps === 0);
    const returnedPending = result.pending_step && result.pending_step.current_trial &&
      result.pending_step.current_trial.stage === "profile_returned" ? 1 : 0;
    check(label + ":return_partition", w.profile_returns === result.history.length +
      (result.pending_evaluation === null ? 0 : 1) + w.trial_returns + returnedPending);
    if (fixture.updates !== undefined) check(label + ":updates", w.t_updates === fixture.updates);
    if (result.status === "invalid_input") {
      check(label + ":invalid_prefix", result.domain_validated === false &&
        result.baseline === null && result.candidate === null && result.last_complete === null &&
        result.lower_bound === null && result.upper_bound === null && result.history.length === 0);
      check(label + ":invalid_no_profile", w.profile_attempts === 0 &&
        w.initial_profile_attempts === 0 && w.initial_profile_returns === 0);
      check(label + ":invalid_no_cache", result.trial_return_ledger.length === 0 &&
        result.bracket_cache === null && result.cache_objective_key === null &&
        w.cache_lookups === 0 && w.cache_hits === 0 && w.cache_misses === 0 &&
        w.cache_stores === 0 && w.cached_endpoint_reuses === 0 && w.trial_ledger_bytes === 0);
      return;
    }
    const M = model(fixture.input), truth = read(fixture.truth);
    check(label + ":domain", result.domain_validated === true);
    check(label + ":initial_profile_was_counted", w.initial_profile_attempts === 1 &&
      w.initial_profile_returns === 1);
    const baselineQ = result.baseline.q.map(read);
    equal(label + ":baseline_mass", sum(baselineQ), "1");
    equal(label + ":baseline_eta", read(result.baseline.eta), "0");
    equal(label + ":baseline_Psi", read(result.baseline.Psi), "0");
    for (let i = 0; i < M.N; i += 1) {
      check(label + ":baseline_floor:" + i, cmp(baselineQ[i], M.l[i]) >= 0);
    }
    if (result.baseline.point !== undefined) {
      vectorEqual(label + ":baseline_inverse", [...M.tFromQ(baselineQ), zero], result.baseline.point);
    }
    check(label + ":vertices_count", result.vertices.length === M.N &&
      result.joint_vertices.length === 2 * M.N);
    result.vertices.forEach((v, i) => {
      vectorEqual(label + ":vertex:" + i, M.vertices[i], v.t);
      check(label + ":vertex_description:" + i, v.branch === i);
    });
    result.joint_vertices.forEach((v, i) => vectorEqual(label + ":joint_vertex:" + i, M.jointVertices[i], v));
    let lower = zero, upper = null, previous = null;
    for (let i = 0; i < result.history.length; i += 1) {
      const row = result.history[i], prefix = label + ":history:" + i;
      check(prefix + ":iteration", row.iteration === i);
      const a = verifyValue(M, row.current, prefix + ":value");
      verifyLinear(a, row.linear, prefix + ":linear");
      if (previous === null) {
        check(prefix + ":no_previous_step", row.preceding_step === null);
        vectorEqual(prefix + ":initial_t", M.tFromQ(baselineQ), row.current.t);
      } else {
        const expected = verifyStep(M, row.preceding_step, previous, prefix + ":step");
        vectorEqual(prefix + ":continuation", expected, row.current.point);
      }
      if (cmp(a.Psi, lower) > 0) lower = a.Psi;
      if (upper === null || cmp(a.upper, upper) < 0) upper = a.upper;
      equal(prefix + ":lower", lower, row.lower_bound);
      equal(prefix + ":upper", upper, row.upper_bound);
      equal(prefix + ":gap", sub(upper, lower), row.gap);
      check(prefix + ":truth_enclosed", cmp(lower, truth) <= 0 && cmp(truth, upper) <= 0);
      previous = row;
    }
    check(label + ":nonempty_completed_prefix", previous !== null);
    equal(label + ":reported_lower", lower, result.lower_bound);
    equal(label + ":reported_upper", upper, result.upper_bound);
    check(label + ":last_iteration", result.last_complete.iteration === previous.iteration);
    check(label + ":last_current", JSON.stringify(result.last_complete.current) === JSON.stringify(previous.current));
    equal(label + ":last_lower", lower, result.last_complete.lower_bound);
    equal(label + ":last_upper", upper, result.last_complete.upper_bound);
    equal(label + ":last_gap", sub(upper, lower), result.last_complete.gap);
    check(label + ":same_candidate", JSON.stringify(result.candidate) === JSON.stringify(result.last_complete.candidate));
    const attained = verifyValue(M, result.candidate, label + ":candidate");
    equal(label + ":attained_lower", attained.Psi, result.lower_bound);
    if (result.pending_step !== null) verifyStep(M, result.pending_step, previous, label + ":pending_step");
    if (result.pending_evaluation !== null) {
      const pending = result.pending_evaluation;
      check(label + ":pending_iteration", pending.iteration === previous.iteration + 1);
      const a = verifyValue(M, pending.value, label + ":pending_value");
      if (pending.linear !== undefined) verifyLinear(a, pending.linear, label + ":pending_linear");
      if (pending.preceding_step !== null) {
        const expected = verifyStep(M, pending.preceding_step, previous, label + ":pending_preceding");
        vectorEqual(label + ":pending_point", expected, pending.value.point);
      }
    }
    if (result.pending_profile !== null) {
      const pending = result.pending_profile, context = pending.context;
      check(label + ":pending_profile_context", context.kind === "iteration" || context.kind === "trial");
      check(label + ":pending_profile_iteration", context.iteration === previous.iteration +
        (context.kind === "iteration" ? 1 : 0));
      const step = result.pending_step;
      check(label + ":pending_profile_step", step !== null && step.from_iteration === previous.iteration);
      const gamma = read(context.kind === "trial" ? context.gamma : step.selected_gamma);
      const direction = M.vertices[previous.linear.chosen_vertex].map((x, i) =>
        sub(x, read(previous.current.t[i])));
      const t = previous.current.t.map((x, i) => add(read(x), mul(gamma, direction[i])));
      if (pending.stage === "coordinates_started") vectorEqual(label + ":pending_start_t", t, pending.t);
      else {
        check(label + ":pending_profile_stage",
          ["coordinates_returned", "joint_value_returned"].includes(pending.stage));
        const coords = pending.coordinates, expected = M.profile(t);
        vectorEqual(label + ":pending_coords_t", t, coords.t);
        vectorEqual(label + ":pending_coords_point", expected.point, coords.point);
        equal(label + ":pending_coords_H", expected.H, coords.H);
        equal(label + ":pending_coords_F", expected.F, coords.F);
        equal(label + ":pending_coords_ceiling", mul(M.etaMax, expected.H), coords.ceiling);
        check(label + ":pending_coords_branch", coords.branch === expected.branch);
        if (pending.stage === "joint_value_returned") verifyValue(M, pending.value, label + ":pending_joint", false);
      }
    }
    check(label + ":last_returned_exists", result.last_returned_profile !== null);
    verifyValue(M, result.last_returned_profile.value, label + ":last_returned_profile");
    check(label + ":update_prefix", w.t_updates >= result.history.length - 1 && w.t_updates <= result.history.length);
    check(label + ":line_prefix", w.line_searches >= w.t_updates && w.line_searches <= w.t_updates + 1);
    if (result.solved) {
      check(label + ":certified_gap", cmp(sub(upper, lower), read(fixture.input.tolerance)) <= 0);
      check(label + ":no_pending_on_success", result.pending_step === null &&
        result.pending_evaluation === null && result.pending_profile === null);
    }
    verifyProfiledCacheTrace(V, check, M, fixture, result);
    if (fixture.id === "iteration_zero") {
      equal(label + ":exact_lower", lower, "226368/2171405");
      equal(label + ":exact_upper", upper, "991872/5645653");
      check(label + ":limit_reason", result.reason === "iterations" && w.trial_attempts === 0);
    }
    if (fixture.id === "capped_nonoptimal") {
      check(label + ":initial_not_optimal", cmp(read(result.history[0].upper_bound), truth) > 0 &&
        cmp(read(result.history[0].lower_bound), truth) < 0);
      check(label + ":profile_initial_gain", cmp(read(result.history[0].lower_bound), zero) > 0);
    }
  }

  function independentReferenceChecks() {
    const M = model(cap), t = M.tFromQ([read("3/4"), read("1/4")]), a = M.profile(t);
    vectorEqual("KKT:profiled_point", a.point, ["3/7", "4/7", "432/4613"]);
    equal("KKT:global_value", a.Psi, "53568/434281");
    vectorEqual("KKT:joint_gradient", a.gradient,
      ["8424/434281", "42282/434281", "418/659"]);
    vectorEqual("KKT:profile_gradient", a.profileGradient,
      ["53568/434281", "53568/434281"]);
    equal("KKT:N_gap", a.gap, "0");
    equal("KKT:2N_gap", a.jointGap, "0");
    for (let i = 0; i < a.jointScores.length; i += 1) {
      check("KKT:vertex_support:" + i, cmp(a.jointScores[i], a.Psi) <= 0);
      if (i % 2 === 1) equal("KKT:upper_face:" + i, a.jointScores[i], "53568/434281");
    }
    const start = M.profile(M.tFromQ([read("1/2"), read("1/2")]));
    equal("profile:initial_value", start.Psi, "226368/2171405");
    equal("profile:initial_upper", start.upper, "991872/5645653");
    equal("profile:initial_eta", start.eta, "108/659");
    vectorEqual("profile:initial_gradient", start.profileGradient,
      ["95688/434281", "32670/434281"]);
    equal("profile:improvement_available", sub(a.Psi, start.Psi), "41472/2171405");
    check("curve:start_cap", start.branch === "active_cap" && start.chosen === 0);
    const endpoint = M.profile(M.vertices[start.chosen]);
    equal("curve:endpoint_eta", endpoint.eta, "18/169");
    equal("curve:endpoint_z", endpoint.z, "180/2197");
    equal("curve:endpoint_value", endpoint.Psi, "180/2197");
    check("curve:endpoint_interior", endpoint.branch === "interior_step");
    const tMiddle = start.t.map((x, i) => div(add(x, endpoint.t[i]), two));
    const middle = M.profile(tMiddle);
    vectorEqual("curve:mid_t", middle.t, ["29/65", "36/65"]);
    vectorEqual("curve:mid_q", middle.probabilities, ["29/38", "9/38"]);
    equal("curve:mid_z", middle.z, "4104/42835");
    check("curve:mid_cap", middle.branch === "active_cap");
    check("curve:z_not_linear", cmp(middle.z, div(add(start.z, endpoint.z), two)) !== 0);
    const direction = endpoint.t.map((x, i) => sub(x, start.t[i]));
    const wrongDirection = endpoint.point.map((x, i) => sub(x, start.point[i]));
    check("curve:joint_line_derivative_is_wrong",
      cmp(dot(middle.profileGradient, direction), dot(middle.gradient, wrongDirection)) !== 0);
    equal("curve:N_equals_2N_gap", middle.gap, text(middle.jointGap));
    const single = model(fixtures[2].input), s = single.profile([one]);
    equal("KKT:single_eta", s.eta, "1/4");
    equal("KKT:single_value", s.Psi, "1/16");
    equal("KKT:single_gap", s.gap, "0");
    const zeroA = model(fixtures[3].input);
    const b = zeroA.profile(zeroA.tFromQ([read("1/10"), read("9/10")]));
    equal("KKT:zero_A_eta", b.eta, "18/19");
    equal("KKT:zero_A_value", b.Psi, "9/76");
    equal("KKT:zero_A_gap", b.gap, "0");
    vectorEqual("KKT:zero_A_gradient", b.gradient, ["81/1444", "181/1444", "0"]);
    const linear = model(fixtures[7].input);
    const f = linear.profile(linear.tFromQ([read("9/10"), read("1/10")]));
    equal("F0:linear_value", f.Psi, "5/6");
    equal("F0:linear_eta", f.eta, "1");
    equal("F0:linear_gap", f.gap, "0");
    vectorEqual("F0:linear_gradient", f.profileGradient, ["1", "1/3"]);
    const flat = model(fixtures[8].input).profile([read("1/4"), read("3/4")]);
    equal("F0:zero_value", flat.Psi, "0");
    equal("F0:zero_eta", flat.eta, "0");
    equal("F0:zero_gap", flat.gap, "0");
  }

  try {
    check("entry:function", typeof solve === "function");
    independentReferenceChecks();
    for (const fixture of fixtures) {
      const before = JSON.stringify(fixture.input);
      const record = {id: fixture.id, input: fixture.input,
        interpretation: fixture.interpretation || "algebraic_optimizer_check", result: null};
      results.push(record);
      solverAttempts += 1;
      const result = solve(fixture.input);
      solverReturns += 1;
      record.result = result;
      check(fixture.id + ":input_unchanged", JSON.stringify(fixture.input) === before);
      verifyResult(fixture, result);
    }
    check("calls:nine", results.length === 9 && solverAttempts === 9 && solverReturns === 9);
    const nonoptimal = results.find(row => row.id === "capped_nonoptimal").result;
    return {
      schema: "hepta.profiled-capped-training-checks.v2", complete: true,
      verification_passed: true, checks, solver_calls: solverAttempts,
      solver_returns: solverReturns, results,
      nonoptimal_start_status: nonoptimal.status,
      all_valid_cases_converged: results.filter(row => row.result.status !== "invalid_input")
        .every(row => row.result.solved),
      checker_work: V.snapshot(), checker_caps: V.caps,
      old_fixture_calls: 0, path_enumerations: 0, RNG_calls: 0, model_calls: 0, H_calls: 0
    };
  } catch (error) {
    return {
      schema: "hepta.profiled-capped-training-checks.v2", complete: false,
      verification_passed: false, reason: String(error.message || error).slice(0, 512),
      checks, solver_calls: solverAttempts, solver_returns: solverReturns, results,
      checker_work: V.snapshot(), checker_caps: V.caps,
      old_fixture_calls: 0, path_enumerations: 0, RNG_calls: 0, model_calls: 0, H_calls: 0
    };
  }
}
