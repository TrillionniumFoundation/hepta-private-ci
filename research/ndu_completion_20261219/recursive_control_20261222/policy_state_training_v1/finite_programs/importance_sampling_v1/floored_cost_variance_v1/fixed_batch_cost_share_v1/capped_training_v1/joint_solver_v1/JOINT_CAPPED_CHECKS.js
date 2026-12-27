"use strict";

/* Seven new optimizer calls and one nine-row exact path enumeration. */
function runJointCappedTrainingChecks(solve) {
  const V = createJointCheckArithmetic();
  const {q, read, text, add, sub, mul, div, cmp, sum, dot} = V;
  const zero = q(0n), one = q(1n), two = q(2n);
  const checks = [], results = [], pathRows = [];
  let solverAttempts = 0, solverReturns = 0;
  const check = (name, okay, detail = null) => {
    if (checks.length >= 4000) throw new Error("verification_assertion_cap");
    checks.push({name, passed: Boolean(okay), detail});
    if (!okay) throw new Error("check_failed:" + name);
  };
  const equal = (name, a, b) => check(name, cmp(a, read(b)) === 0,
    {actual: text(a), expected: b});
  function vectorEqual(name, a, b) {
    check(name + ":length", a.length === b.length);
    for (let i = 0; i < a.length; i += 1) equal(name + ":" + i, a[i], b[i]);
  }
  const cap = {A: ["1", "7"], c: ["1", "4"], l: ["1/10", "1/10"],
    n: 2, m_lower: "4", m_upper: "4", L: "1", eta_max: "108/659", tolerance: "0"};
  const fixtures = [
    {id: "capped_exact_KKT", input: {...cap, initial_q: ["3/4", "1/4"],
      initial_eta: "108/659"}, truth: "53568/434281", status: "optimal_within_tolerance", updates: 0},
    {id: "capped_nonoptimal", input: {...cap, tolerance: "1/1000000",
      initial_q: ["1/2", "1/2"], initial_eta: "0",
      limits: {iterations: 8, line_bisections: 12}},
      truth: "53568/434281", status: "either_complete_or_budget"},
    {id: "one_branch_interior", input: {A: ["4"], c: ["2"], l: ["1/10"],
      n: 1, m_lower: "1", m_upper: "1", L: "1", eta_max: "1",
      tolerance: "0", initial_eta: "0"}, truth: "1/16", status: "optimal_within_tolerance", updates: 1},
    {id: "zero_A_positive_D", input: {A: ["0", "1"], c: ["2", "2"],
      l: ["1/10", "1/10"], n: 2, m_lower: "1", m_upper: "1", L: "1",
      eta_max: "1", tolerance: "0", initial_q: ["1/10", "9/10"], initial_eta: "18/19"},
      truth: "9/76", status: "optimal_within_tolerance", updates: 0},
    {id: "zero_step_cap", input: {...cap, eta_max: "0"},
      truth: "0", status: "optimal_within_tolerance", updates: 0},
    {id: "iteration_zero", input: {...cap, limits: {iterations: 0}},
      truth: "53568/434281", status: "budget_exhausted", updates: 0},
    {id: "invalid_mean_bounds", input: {...cap, m_lower: "5"},
      status: "invalid_input"}
  ];
  function problem(input) {
    const A = input.A.map(read), c = input.c.map(read), l = input.l.map(read), N = A.length;
    const n = q(BigInt(input.n)), mlo = read(input.m_lower), mhi = read(input.m_upper);
    const L = read(input.L), etaMax = read(input.eta_max);
    const D = mul(sub(n, one), mhi), d = c.map(x => div(one, x));
    const B = A.map((x, i) => mul(x, c[i])), slack = sub(one, sum(l));
    const vertices = [];
    for (let j = 0; j < N; j += 1) {
      const probabilities = l.map((x, i) => i === j ? add(x, slack) : x);
      const C = dot(c, probabilities), H = div(one, C);
      const t = probabilities.map((x, i) => div(mul(c[i], x), C));
      vertices.push([...t, zero], [...t, mul(etaMax, H)]);
    }
    function fromProbability(probabilities, eta) {
      const C = dot(c, probabilities), H = div(one, C);
      return [...probabilities.map((x, i) => div(mul(c[i], x), C)), mul(eta, H)];
    }
    function assess(point) {
      const t = point.slice(0, N), z = point[N], H = dot(d, t);
      const probabilities = t.map((x, i) => div(x, mul(c[i], H)));
      const eta = div(z, H), C = dot(c, probabilities);
      const S = sum(A.map((x, i) => div(x, probabilities[i])));
      const Delta = sub(mul(eta, mlo), div(mul(mul(L, mul(eta, eta)), add(S, D)), mul(two, n)));
      const Psi = div(Delta, mul(n, C)), F = mul(C, add(S, D));
      const factor = div(mul(L, mul(z, z)), mul(two, mul(n, n)));
      const gt = t.map((x, i) => mul(factor,
        add(div(B[i], mul(x, x)), div(mul(D, d[i]), mul(H, H)))));
      const gz = sub(div(mlo, n), div(mul(mul(L, z), F), mul(n, n)));
      const gradient = [...gt, gz], scores = vertices.map(v => dot(gradient, v));
      let chosen = 0;
      for (let i = 1; i < scores.length; i += 1) if (cmp(scores[i], scores[chosen]) > 0) chosen = i;
      const gap = sub(scores[chosen], dot(gradient, point));
      return {point, t, z, probabilities, eta, H, C, S, F, Delta, Psi,
        gradient, scores, chosen, gap, upper: add(Psi, gap)};
    }
    return {A, c, l, N, n, D, mlo, mhi, L, etaMax, vertices, fromProbability, assess};
  }

  function verifyValue(M, packed, label) {
    check(label + ":dimension", Array.isArray(packed.point) && packed.point.length === M.N + 1);
    const point = packed.point.map(read), a = M.assess(point);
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
    check(label + ":full", packed.evaluation === "full");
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
    const a = M.assess(from.current.point.map(read));
    check(label + ":vertex", step.chosen_vertex === a.chosen);
    const vertex = M.vertices[a.chosen];
    const direction = vertex.map((x, i) => sub(x, a.point[i]));
    const at = gamma => a.point.map((x, i) => add(x, mul(gamma, direction[i])));
    function checkTrial(trial, name, complete) {
      const gamma = read(trial.gamma);
      check(name + ":gamma", cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
      const packed = complete ? trial : trial.value;
      vectorEqual(name + ":line", at(gamma), packed.point);
      const b = verifyValue(M, packed, name + ":value");
      if (complete) equal(name + ":derivative", dot(b.gradient, direction), trial.directional_derivative);
    }
    if (step.last_returned_trial !== null) checkTrial(step.last_returned_trial, label + ":last_trial", true);
    if (step.current_trial !== null && step.current_trial.stage === "value_returned") {
      checkTrial(step.current_trial, label + ":pending_value", false);
    }
    const bracket = step.bracket;
    const lo = read(bracket.lower), hi = read(bracket.upper);
    check(label + ":bracket", cmp(lo, zero) >= 0 && cmp(lo, hi) <= 0 && cmp(hi, one) <= 0);
    const al = M.assess(at(lo)), dl = dot(al.gradient, direction);
    equal(label + ":lower_derivative", dl, bracket.derivative_lower);
    if (bracket.derivative_upper !== null) {
      const ah = M.assess(at(hi)), dh = dot(ah.gradient, direction);
      equal(label + ":upper_derivative", dh, bracket.derivative_upper);
      equal(label + ":lower_value", al.Psi, bracket.lower_value);
      equal(label + ":upper_value", ah.Psi, bracket.upper_value);
      if (bracket.root_bracketed) {
        check(label + ":root_signs", cmp(dl, zero) >= 0 && cmp(dh, zero) <= 0);
      }
    } else {
      check(label + ":unaccepted_upper_sign", bracket.root_bracketed === false);
    }
    if (step.status !== "complete") return null;
    const gamma = read(step.selected_gamma), selected = M.assess(at(gamma));
    const standardGamma = div(two, q(BigInt(from.iteration + 2)));
    const standard = M.assess(at(standardGamma));
    equal(label + ":initial", a.Psi, step.initial_value);
    equal(label + ":selected", selected.Psi, step.selected_value);
    equal(label + ":standard_gamma", standardGamma, step.standard_gamma);
    equal(label + ":standard", standard.Psi, step.standard_value);
    check(label + ":safeguard", cmp(selected.Psi, a.Psi) >= 0 && cmp(selected.Psi, standard.Psi) >= 0);
    check(label + ":selection_source", ["current", "lower", "upper", "standard"].includes(step.selected_from));
    const choices = {current: zero, lower: lo, upper: hi, standard: standardGamma};
    equal(label + ":selection_gamma", gamma, text(choices[step.selected_from]));
    return selected.point;
  }

  function verifyResult(fixture, result) {
    const label = fixture.id, w = result.work, aw = result.arithmetic_work;
    check(label + ":schema", result.schema === "hepta.joint-capped-training-fw.v1");
    check(label + ":scope", result.statistical_coverage_verified === false &&
      result.model_calls === 0 && result.RNG_calls === 0 && result.H_calls === 0);
    const statuses = fixture.status === "either_complete_or_budget" ?
      ["optimal_within_tolerance", "budget_exhausted"] : [fixture.status];
    check(label + ":status", statuses.includes(result.status));
    check(label + ":solved", result.solved === (result.status === "optimal_within_tolerance"));
    check(label + ":value_counts", w.value_attempts >= w.value_returns &&
      w.value_attempts - w.value_returns <= 1);
    check(label + ":trial_counts", w.trial_attempts >= w.trial_returns &&
      w.trial_attempts - w.trial_returns <= 1);
    check(label + ":accepted_count", w.accepted_history_evaluations === result.history.length);
    check(label + ":history_bytes", w.history_bytes === result.history.reduce(
      (total, entry) => total + JSON.stringify(entry).length + 1, 0));
    check(label + ":arithmetic_count", aw.operations === aw.rational_constructions + aw.comparisons);
    check(label + ":arithmetic_caps", result.limits.arithmetic.rationalBits === 2048 &&
      result.limits.arithmetic.intermediateBits === 4097 &&
      result.limits.arithmetic.operations === 600000 && result.limits.arithmetic.gcdSteps === 4000000);
    check(label + ":no_sqrt", aw.isqrt_calls === 0 && aw.isqrt_steps === 0);
    const returnedPending = result.pending_step && result.pending_step.current_trial &&
      result.pending_step.current_trial.stage === "value_returned" ? 1 : 0;
    check(label + ":return_partition", w.value_returns === result.history.length +
      (result.pending_evaluation === null ? 0 : 1) + w.trial_returns + returnedPending);
    if (fixture.updates !== undefined) check(label + ":updates", w.updates === fixture.updates);
    if (result.status === "invalid_input") {
      check(label + ":invalid_prefix", result.domain_validated === false &&
        result.baseline === null && result.candidate === null && result.last_complete === null &&
        result.lower_bound === null && result.upper_bound === null && result.history.length === 0);
      return;
    }
    const M = problem(fixture.input), truth = read(fixture.truth);
    check(label + ":domain", result.domain_validated === true);
    const baselineQ = result.baseline.q.map(read);
    equal(label + ":baseline_mass", sum(baselineQ), "1");
    equal(label + ":baseline_eta", read(result.baseline.eta), "0");
    equal(label + ":baseline_Psi", read(result.baseline.Psi), "0");
    for (let i = 0; i < M.N; i += 1) {
      check(label + ":baseline_floor:" + i, cmp(baselineQ[i], M.l[i]) >= 0);
    }
    if (result.baseline.point !== undefined) {
      vectorEqual(label + ":baseline_inverse", M.fromProbability(baselineQ, zero), result.baseline.point);
    }
    check(label + ":vertices_count", result.vertices.length === 2 * M.N);
    result.vertices.forEach((v, i) => {
      vectorEqual(label + ":vertex:" + i, M.vertices[i], v.point);
      check(label + ":vertex_description:" + i, v.branch === Math.floor(i / 2) &&
        v.level === (i % 2 === 0 ? "lower" : "upper"));
    });
    let lower = zero, upper = null, previous = null;
    for (let i = 0; i < result.history.length; i += 1) {
      const row = result.history[i], prefix = label + ":history:" + i;
      check(prefix + ":iteration", row.iteration === i);
      const a = verifyValue(M, row.current, prefix + ":value");
      verifyLinear(a, row.linear, prefix + ":linear");
      if (previous === null) {
        check(prefix + ":no_previous_step", row.preceding_step === null);
        const q0 = fixture.input.initial_q ? fixture.input.initial_q.map(read) :
          M.l.map(x => add(x, div(sub(one, sum(M.l)), q(BigInt(M.N)))));
        vectorEqual(prefix + ":initial_point", M.fromProbability(q0,
          read(fixture.input.initial_eta || "0")), row.current.point);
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
    if (result.candidate.evaluation === "full") {
      const a = verifyValue(M, result.candidate, label + ":candidate");
      equal(label + ":attained_lower", a.Psi, result.lower_bound);
    } else {
      equal(label + ":zero_lower_only", lower, "0");
      check(label + ":baseline_candidate", JSON.stringify(result.candidate) === JSON.stringify(result.baseline));
    }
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
    check(label + ":update_prefix", w.updates >= result.history.length - 1 && w.updates <= result.history.length);
    check(label + ":line_prefix", w.line_searches >= w.updates && w.line_searches <= w.updates + 1);
    if (result.solved) {
      check(label + ":certified_gap", cmp(sub(upper, lower), read(fixture.input.tolerance)) <= 0);
      check(label + ":no_pending_on_success", result.pending_step === null && result.pending_evaluation === null);
    }
    if (fixture.id === "iteration_zero") {
      equal(label + ":exact_lower", lower, "0");
      equal(label + ":exact_upper", upper, "2160/8567");
      check(label + ":limit_reason", result.reason === "iterations" && w.trial_attempts === 0);
    }
    if (fixture.id === "capped_nonoptimal") {
      check(label + ":initial_not_optimal", cmp(read(result.history[0].upper_bound), truth) > 0 &&
        cmp(read(result.history[0].lower_bound), truth) < 0);
      if (result.history.length >= 2) check(label + ":first_standard_improvement",
        cmp(lower, read("328320/5645653")) >= 0);
    }
  }

  function independentReferenceChecks() {
    const M = problem(cap), point = M.fromProbability([read("3/4"), read("1/4")], read("108/659"));
    const a = M.assess(point);
    vectorEqual("KKT:capped_point", point, ["3/7", "4/7", "432/4613"]);
    equal("KKT:capped_value", a.Psi, "53568/434281");
    vectorEqual("KKT:capped_gradient", a.gradient,
      ["8424/434281", "42282/434281", "2926/4613"]);
    equal("KKT:capped_global_gap", a.gap, "0");
    for (let i = 0; i < a.scores.length; i += 1) {
      check("KKT:vertex_support:" + i, cmp(a.scores[i], a.Psi) <= 0);
      if (i % 2 === 1) equal("KKT:upper_face:" + i, a.scores[i], "53568/434281");
    }
    const old = M.assess(M.fromProbability([read("1/2"), read("1/2")], read("108/659")));
    equal("KKT:old_clipped_value", old.Psi, "226368/2171405");
    equal("KKT:strict_improvement", sub(a.Psi, old.Psi), "41472/2171405");
    const single = problem(fixtures[2].input);
    const s = single.assess(single.fromProbability([one], read("1/4")));
    equal("KKT:single_value", s.Psi, "1/16");
    equal("KKT:single_gap", s.gap, "0");
    const zeroA = problem(fixtures[3].input);
    const b = zeroA.assess(zeroA.fromProbability([read("1/10"), read("9/10")], read("18/19")));
    equal("KKT:zero_A_value", b.Psi, "9/76");
    equal("KKT:zero_A_gap", b.gap, "0");
    vectorEqual("KKT:zero_A_gradient", b.gradient, ["81/1444", "181/1444", "0"]);
  }
  function ninePathChecks() {
    const atoms = [
      {p: read("1/2"), Y: read("2"), cost: read("1")},
      {p: read("1/5"), Y: read("-4"), cost: read("4")},
      {p: read("3/10"), Y: read("6"), cost: read("4")}
    ];
    const etaWrong = one, etaTrue = read("2/5");
    let probability = zero, mean = zero, squareMean = zero, expectedCost = zero;
    let wrong = zero, correct = zero;
    for (let i = 0; i < atoms.length; i += 1) for (let j = 0; j < atoms.length; j += 1) {
      const mass = mul(atoms[i].p, atoms[j].p);
      const average = div(add(atoms[i].Y, atoms[j].Y), two);
      const cost = add(atoms[i].cost, atoms[j].cost), square = mul(average, average);
      const objective = eta => sub(div(mul(mul(eta, eta), square), two), mul(mul(two, eta), average));
      const wrongValue = objective(etaWrong), trueValue = objective(etaTrue);
      pathRows.push({i, j, probability: text(mass), average_gradient: text(average),
        batch_cost: text(cost), objective_wrong_eta: text(wrongValue),
        objective_true_eta: text(trueValue)});
      probability = add(probability, mass);
      mean = add(mean, mul(mass, average));
      squareMean = add(squareMean, mul(mass, square));
      expectedCost = add(expectedCost, mul(mass, cost));
      wrong = add(wrong, mul(mass, wrongValue));
      correct = add(correct, mul(mass, trueValue));
    }
    check("paths:exact_nine", pathRows.length === 9);
    equal("paths:probability", probability, "1");
    equal("paths:mean", mean, "2");
    equal("paths:second_moment", squareMean, "10");
    equal("paths:expected_cost", expectedCost, "5");
    equal("paths:wrong_step_objective_increase", wrong, "1");
    equal("paths:true_step_objective", correct, "-4/5");
    equal("paths:descent_per_expected_batch_cost", div(sub(zero, correct), expectedCost), "4/25");
    const trueS = add(div(read("1"), read("1/2")), div(read("7"), read("1/2")));
    const wrongS = add(div(read("1"), read("1/2")), div(read("1"), read("1/2")));
    equal("paths:true_single_second_moment", trueS, "16");
    equal("paths:wrong_squared_mean_moment", wrongS, "4");
    equal("paths:true_optimal_eta", div(read("4"), div(add(trueS, read("4")), two)), "2/5");
    equal("paths:wrong_optimal_eta", div(read("4"), div(add(wrongS, read("4")), two)), "1");
  }
  try {
    check("entry:function", typeof solve === "function");
    independentReferenceChecks();
    ninePathChecks();
    for (const fixture of fixtures) {
      const before = JSON.stringify(fixture.input);
      const record = {id: fixture.id, input: fixture.input, result: null};
      results.push(record);
      solverAttempts += 1;
      const result = solve(fixture.input);
      solverReturns += 1;
      record.result = result;
      check(fixture.id + ":input_unchanged", JSON.stringify(fixture.input) === before);
      verifyResult(fixture, result);
    }
    check("calls:seven", results.length === 7);
    const nonoptimal = results.find(row => row.id === "capped_nonoptimal").result;
    return {
      schema: "hepta.joint-capped-training-checks.v1", complete: true,
      verification_passed: true, checks, solver_calls: solverAttempts, solver_returns: solverReturns, results, pathRows,
      nonoptimal_start_status: nonoptimal.status,
      all_valid_cases_converged: results.filter(row => row.result.status !== "invalid_input")
        .every(row => row.result.solved),
      checker_work: V.snapshot(), checker_caps: V.caps,
      old_fixture_calls: 0, RNG_calls: 0, model_calls: 0, H_calls: 0
    };
  } catch (error) {
    return {
      schema: "hepta.joint-capped-training-checks.v1", complete: false,
      verification_passed: false, reason: String(error.message || error).slice(0, 512),
      checks, solver_calls: solverAttempts, solver_returns: solverReturns, results, pathRows,
      checker_work: V.snapshot(), checker_caps: V.caps,
      old_fixture_calls: 0, RNG_calls: 0, model_calls: 0, H_calls: 0
    };
  }
}
