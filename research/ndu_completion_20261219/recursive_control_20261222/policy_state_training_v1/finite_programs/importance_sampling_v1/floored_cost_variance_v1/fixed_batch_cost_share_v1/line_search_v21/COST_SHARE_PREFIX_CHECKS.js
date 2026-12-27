"use strict";

/* Five fixed new calls; this definition does not invoke the solver. */
function runCostShareV21PrefixChecks(solve) {
  const results = [];
  const checks = [];
  const counts = {rational: 0, comparisons: 0, gcd_steps: 0, max_bits: 0};
  const caps = {rational: 30000, comparisons: 30000, gcd_steps: 1000000,
    reduced_bits: 4096, intermediate_bits: 8193, solve_calls: 5, assertions: 1000};
  function bitLength(n) { return (n < 0n ? -n : n).toString(2).length; }
  function bounded(n) {
    if (bitLength(n) > caps.intermediate_bits) throw new Error("checker_intermediate_bits");
    return n;
  }
  function q(n, d = 1n) {
    if (counts.rational >= caps.rational) throw new Error("checker_rational_cap");
    counts.rational += 1;
    bounded(n); bounded(d);
    if (d === 0n) throw new Error("checker_zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      if (counts.gcd_steps >= caps.gcd_steps) throw new Error("checker_gcd_cap");
      counts.gcd_steps += 1;
      const r = a % b; a = b; b = r;
    }
    n /= a; d /= a;
    const bits = Math.max(bitLength(n), bitLength(d));
    counts.max_bits = Math.max(counts.max_bits, bits);
    if (bits > caps.reduced_bits) throw new Error("checker_reduced_bits");
    return {n, d};
  }
  function read(s) {
    if (typeof s !== "string" || s.length > 2600 ||
        !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s)) throw new Error("checker_fraction");
    const a = s.split("/");
    const r = q(BigInt(a[0]), a.length === 2 ? BigInt(a[1]) : 1n);
    if (text(r) !== s) throw new Error("checker_noncanonical_fraction");
    return r;
  }
  function text(r) { return r.d === 1n ? String(r.n) : String(r.n) + "/" + String(r.d); }
  function add(a, b) { return q(bounded(a.n * b.d + b.n * a.d), bounded(a.d * b.d)); }
  function sub(a, b) { return q(bounded(a.n * b.d - b.n * a.d), bounded(a.d * b.d)); }
  function mul(a, b) { return q(bounded(a.n * b.n), bounded(a.d * b.d)); }
  function div(a, b) { return q(bounded(a.n * b.d), bounded(a.d * b.n)); }
  function cmp(a, b) {
    if (counts.comparisons >= caps.comparisons) throw new Error("checker_comparison_cap");
    counts.comparisons += 1;
    const x = bounded(a.n * b.d), y = bounded(b.n * a.d);
    return x < y ? -1 : x > y ? 1 : 0;
  }
  function sum(xs) { return xs.reduce(add, q(0n)); }
  function dot(a, b) { return sum(a.map((x, i) => mul(x, b[i]))); }
  function check(name, okay, detail = null) {
    if (checks.length >= caps.assertions) throw new Error("checker_assertion_cap");
    checks.push({name, passed: Boolean(okay), detail});
    if (!okay) throw new Error("check_failed:" + name);
  }
  function equal(name, actual, expected) {
    check(name, cmp(actual, read(expected)) === 0,
      {actual: text(actual), expected});
  }
  function sameVector(name, actual, expected) {
    check(name + ":length", actual.length === expected.length);
    for (let i = 0; i < expected.length; i += 1) equal(name + ":" + i, actual[i], expected[i]);
  }
  function compareOptimum(value) {
    const t = div(sub(value, read("7")), read("2"));
    if (t.n < 0n) return -1;
    return cmp(mul(t, t), read("6"));
  }
  const base = {
    A: ["1", "2"], c: ["1", "3"], l: ["1/10", "1/10"],
    D: "0", tolerance: "1/10000", limits: {iterations: 128}
  };
  const expected = [
    {id: "operations_179", operations: 179, evaluations: 1, updates: 0,
      line_searches: 1, trial_attempts: 1, trial_returns: 1, bisections: 0,
      history_length: 1, pending_iteration: 0, status: "budget_exhausted", reason: "rational_operations"},
    {id: "operations_180", operations: 180, evaluations: 1, updates: 0,
      line_searches: 1, trial_attempts: 1, trial_returns: 1, bisections: 0,
      history_length: 1, pending_iteration: 0, status: "budget_exhausted", reason: "rational_operations"},
    {id: "operations_2000", operations: 2000, evaluations: 2, updates: 1,
      line_searches: 2, trial_attempts: 52, trial_returns: 51, bisections: 48,
      history_length: 2, pending_iteration: 1, status: "budget_exhausted", reason: "rational_operations"},
    {id: "normal", operations: 1120, evaluations: 2, updates: 1,
      line_searches: 1, trial_attempts: 26, trial_returns: 26, bisections: 24,
      history_length: 2, pending_iteration: null, status: "optimal_within_tolerance", reason: null},
    {id: "history_bytes_1", operations: 140, evaluations: 0, updates: 0,
      line_searches: 0, trial_attempts: 0, trial_returns: 0, bisections: 0,
      history_length: 0, pending_iteration: null, status: "budget_exhausted", reason: "history_bytes"}
  ];
  const A = base.A.map(read), c = base.c.map(read), floors = base.l.map(read);
  const zero = q(0n), one = q(1n), D = read(base.D);
  const reciprocal = c.map(x => div(one, x));
  const slack = sub(one, sum(floors));
  const vertices = floors.map((_, j) => {
    const probabilities = floors.map((x, i) => i === j ? add(x, slack) : x);
    const C = dot(c, probabilities);
    return probabilities.map((x, i) => div(mul(c[i], x), C));
  });

  function derive(point) {
    const H = dot(reciprocal, point);
    const probabilities = point.map((x, i) => div(mul(reciprocal[i], x), H));
    const C = dot(c, probabilities);
    const S = sum(A.map((x, i) => div(x, probabilities[i])));
    const value = mul(C, add(S, D));
    const gradient = A.map((x, i) => sub(zero, add(
      div(mul(x, c[i]), mul(point[i], point[i])),
      div(mul(D, reciprocal[i]), mul(H, H)))));
    const scores = vertices.map(v => dot(gradient, v));
    let chosen = 0;
    for (let i = 1; i < scores.length; i += 1) {
      if (cmp(scores[i], scores[chosen]) < 0) chosen = i;
    }
    const gap = sub(dot(gradient, point), scores[chosen]);
    const lower = sub(value, gap);
    return {point, probabilities, H, C, S, value, gradient, scores, chosen, gap,
      lower: cmp(lower, zero) > 0 ? lower : zero};
  }
  function atGamma(from, gamma) {
    const direction = vertices[from.chosen].map((x, i) => sub(x, from.point[i]));
    const point = from.point.map((x, i) => add(x, mul(gamma, direction[i])));
    const value = derive(point);
    return {...value, derivative: dot(value.gradient, direction)};
  }
  function floorCheck(name, value) {
    equal(name + ":mass", sum(value.probabilities), "1");
    for (let i = 0; i < 2; i += 1) {
      check(name + ":floor:" + i, cmp(value.probabilities[i], floors[i]) >= 0);
    }
  }
  function verifyStep(step, from, name) {
    check(name + ":parent_iteration", step.from_iteration === from.iteration);
    check(name + ":chosen_vertex", step.chosen_vertex === from.chosen);
    check(name + ":returned_trial_present", step.last_returned_trial !== null &&
      typeof step.last_returned_trial === "object");
    const saved = step.last_returned_trial;
    const gamma = read(saved.gamma);
    check(name + ":returned_gamma_domain", cmp(gamma, zero) >= 0 && cmp(gamma, one) <= 0);
    const actual = atGamma(from, gamma);
    sameVector(name + ":returned_point", actual.point, saved.point);
    equal(name + ":returned_H", actual.H, saved.H);
    equal(name + ":returned_original_objective", actual.value, saved.value);
    equal(name + ":returned_directional_derivative", actual.derivative, saved.derivative);
    floorCheck(name + ":returned", actual);

    const bracket = step.bracket;
    const lo = read(bracket.lower), hi = read(bracket.upper);
    check(name + ":bracket_domain", cmp(lo, zero) >= 0 && cmp(lo, hi) <= 0 && cmp(hi, one) <= 0);
    const left = atGamma(from, lo);
    equal(name + ":left_derivative", left.derivative, bracket.derivative_lower);
    if (bracket.derivative_upper === null) {
      check(name + ":null_is_unaccepted_sign", bracket.root_bracketed === false);
    } else {
      const right = atGamma(from, hi);
      equal(name + ":right_derivative", right.derivative, bracket.derivative_upper);
      equal(name + ":left_value", left.value, bracket.lower_value);
      equal(name + ":right_value", right.value, bracket.upper_value);
      if (bracket.root_bracketed) {
        check(name + ":stationary_bracket_signs",
          cmp(left.derivative, zero) <= 0 && cmp(right.derivative, zero) >= 0);
      } else {
        check(name + ":right_endpoint_sign", cmp(right.derivative, zero) <= 0);
      }
    }
    if (step.status === "complete") {
      const selectedGamma = read(step.selected_gamma);
      check(name + ":selected_gamma_domain",
        cmp(selectedGamma, zero) >= 0 && cmp(selectedGamma, one) <= 0);
      const selected = atGamma(from, selectedGamma);
      equal(name + ":selected_value", selected.value, step.selected_value);
      equal(name + ":initial_value", from.value, step.initial_value);
      equal(name + ":standard_gamma", q(2n, BigInt(from.iteration + 2)), step.standard_gamma);
      const standard = atGamma(from, read(step.standard_gamma));
      equal(name + ":standard_value", standard.value, step.standard_value);
      check(name + ":selected_monotone", cmp(selected.value, from.value) <= 0);
      check(name + ":selected_standard_bound", cmp(selected.value, standard.value) <= 0);
      return selected.point;
    }
    check(name + ":pending_status", step.status === "in_progress");
    return null;
  }
  function verifyHistory(result, name) {
    let lower = zero, best = null;
    const points = [];
    for (let i = 0; i < result.history.length; i += 1) {
      const entry = result.history[i];
      check(name + ":iteration:" + i, entry.iteration === i);
      check(name + ":point_dimension:" + i, entry.t.length === 2);
      const point = entry.t.map(read);
      equal(name + ":share_mass:" + i, sum(point), "1");
      check(name + ":share_positive:" + i, point.every(x => cmp(x, zero) > 0));
      const value = {...derive(point), iteration: i};
      floorCheck(name + ":history:" + i, value);
      sameVector(name + ":inverse_probability:" + i, value.probabilities, entry.q);
      equal(name + ":objective:" + i, value.value, entry.objective);
      equal(name + ":linear_gap:" + i, value.gap, entry.linear_gap);
      check(name + ":chosen:" + i, entry.chosen_vertex === value.chosen);
      if (i === 0) {
        check(name + ":initial_no_step", entry.preceding_step === null);
        sameVector(name + ":initial_q", value.probabilities, ["1/2", "1/2"]);
      } else {
        const selected = verifyStep(entry.preceding_step, points[i - 1], name + ":step:" + i);
        sameVector(name + ":selected_point:" + i, selected, entry.t);
      }
      if (cmp(value.lower, lower) > 0) lower = value.lower;
      if (best === null || cmp(value.value, best.value) < 0) best = value;
      equal(name + ":global_lower:" + i, lower, entry.global_lower);
      equal(name + ":best_upper:" + i, best.value, entry.best_upper);
      equal(name + ":global_gap:" + i, sub(best.value, lower), entry.global_gap);
      check(name + ":analytic_lower:" + i, compareOptimum(lower) <= 0);
      check(name + ":analytic_upper:" + i, compareOptimum(best.value) >= 0);
      points.push(value);
    }
    if (best === null) {
      check(name + ":no_checkpoint", result.last_complete === null);
    } else {
      const last = result.last_complete;
      check(name + ":checkpoint_iteration", last.iterations === points.length - 1);
      equal(name + ":checkpoint_lower", lower, last.lower_bound);
      equal(name + ":checkpoint_upper", best.value, last.upper_bound);
      equal(name + ":checkpoint_gap", sub(best.value, lower), last.absolute_gap);
      check(name + ":best_iteration", last.candidate.iteration === best.iteration);
      sameVector(name + ":best_q", best.probabilities, last.candidate.q);
      sameVector(name + ":best_t", best.point, last.candidate.t);
      sameVector(name + ":best_gradient", best.gradient, last.candidate.gradient);
      sameVector(name + ":best_vertex_scores", best.scores, last.candidate.vertex_scores);
      equal(name + ":best_H", best.H, last.candidate.H);
      equal(name + ":best_C", best.C, last.candidate.C);
      equal(name + ":best_S", best.S, last.candidate.S);
      equal(name + ":best_objective", best.value, last.candidate.objective);
      equal(name + ":best_gap", best.gap, last.candidate.linear_gap);
      check(name + ":best_vertex", best.chosen === last.candidate.linear_min_vertex);
      check(name + ":checkpoint_flags", last.exact_rational_bounds === true &&
        last.all_original_floors_preserved === true);
    }
    if (result.pending_step !== null) {
      check(name + ":pending_has_parent", points.length > 0);
      verifyStep(result.pending_step, points[points.length - 1], name + ":pending");
    }
    return points;
  }

  try {
    check("solver_function", typeof solve === "function");
    for (const fixture of expected) {
      const input = JSON.parse(JSON.stringify(base));
      if (fixture.id.startsWith("operations_")) {
        input.tolerance = "0";
        input.limits.operations = fixture.operations;
      } else if (fixture.id === "history_bytes_1") {
        input.limits.history_bytes = 1;
      }
      if (results.length >= caps.solve_calls) throw new Error("checker_solve_cap");
      const record = {id: fixture.id, input, invoked: true, returned: false, result: null};
      results.push(record);
      const result = solve(input);
      record.result = result;
      record.returned = true;
      check(fixture.id + ":schema", result.schema === "hepta.fixed-batch-cost-share-line-search.v2.1");
      check(fixture.id + ":status", result.status === fixture.status);
      check(fixture.id + ":reason", result.reason === fixture.reason);
      check(fixture.id + ":solved", result.solved === (fixture.status === "optimal_within_tolerance"));
      check(fixture.id + ":domain", result.domain_validated === true);
      for (const key of ["operations", "evaluations", "updates", "line_searches",
                         "trial_attempts", "trial_returns", "bisections"]) {
        check(fixture.id + ":count:" + key, result.work[key] === fixture[key],
          {actual: result.work[key], expected: fixture[key]});
      }
      check(fixture.id + ":history_length", result.history.length === fixture.history_length);
      const expectedLimits = {
        iterations: 128, operations: input.limits.operations ?? 1000000,
        gcd_steps: 5000000, reduced_bits: 512,
        history_bytes: input.limits.history_bytes ?? 262144, line_bisections: 24
      };
      for (const [key, value] of Object.entries(expectedLimits)) {
        check(fixture.id + ":unchanged_limit:" + key, result.limits[key] === value);
      }
      check(fixture.id + ":work_bounds", result.work.operations <= result.limits.operations &&
        result.work.gcd_steps <= result.limits.gcd_steps &&
        result.work.max_reduced_bits <= result.limits.reduced_bits &&
        result.work.max_intermediate_bits <= 2 * result.limits.reduced_bits + 1);
      const historyBytes = result.history.reduce((bytes, entry) =>
        bytes + JSON.stringify(entry).length + 1, 0);
      check(fixture.id + ":history_byte_count", result.work.history_bytes === historyBytes &&
        historyBytes <= result.limits.history_bytes);
      check(fixture.id + ":accepted_history_evaluations",
        result.work.evaluations === result.history.length);
      check(fixture.id + ":no_external_calls", result.model_calls === 0 &&
        result.random_draws === 0 && result.external_solver_calls === 0);
      verifyHistory(result, fixture.id);

      if (fixture.pending_iteration === null) {
        check(fixture.id + ":no_pending", result.pending_step === null);
      } else {
        check(fixture.id + ":pending_iteration",
          result.pending_step.from_iteration === fixture.pending_iteration);
      }
      if (fixture.id === "operations_179" || fixture.id === "operations_180") {
        const p = result.pending_step;
        check(fixture.id + ":upper_sign_unaccepted", p.bracket.derivative_upper === null &&
          p.bracket.root_bracketed === false && p.bisections === 0);
        equal(fixture.id + ":returned_gamma_one", read(p.last_returned_trial.gamma), "1");
        sameVector(fixture.id + ":literal_returned_point",
          p.last_returned_trial.point.map(read), ["3/4", "1/4"]);
        equal(fixture.id + ":literal_H", read(p.last_returned_trial.H), "5/6");
        equal(fixture.id + ":literal_F", read(p.last_returned_trial.value), "76/3");
        equal(fixture.id + ":literal_derivative", read(p.last_returned_trial.derivative), "424/9");
        equal(fixture.id + ":initial_lower", read(result.last_complete.lower_bound), "28/3");
        equal(fixture.id + ":initial_upper", read(result.last_complete.upper_bound), "12");
        equal(fixture.id + ":initial_gap", read(result.last_complete.absolute_gap), "8/3");
      }
      if (fixture.id === "operations_2000") {
        const p = result.pending_step;
        check("late_budget_incomplete_trial", result.work.trial_attempts === result.work.trial_returns + 1);
        check("late_budget_complete_bracket", p.bisections === 24 && p.bracket.root_bracketed === true);
        const g = read(p.last_returned_trial.gamma);
        check("late_budget_last_return_is_bracket_endpoint",
          cmp(g, read(p.bracket.lower)) === 0 || cmp(g, read(p.bracket.upper)) === 0);
      }
      if (fixture.id === "operations_2000" || fixture.id === "normal") {
        equal(fixture.id + ":original_first_update_gap",
          read(result.last_complete.absolute_gap),
          "50614009465174753280/17906476224227569806487305387");
      }
      if (fixture.id === "normal") {
        check("normal_tolerance", cmp(read(result.last_complete.absolute_gap), read("1/10000")) <= 0);
      }
      if (fixture.id === "history_bytes_1") {
        check("history_failure_no_promoted_certificate", result.last_complete === null &&
          result.pending_step === null && result.history.length === 0);
        check("history_failure_no_trial_return", result.work.trial_returns === 0);
      }
    }
    check("exactly_five_new_calls", results.length === 5 && results.every(x => x.returned));
    return {
      schema: "hepta.cost-share-v2.1-prefix-checks.v1", status: "passed",
      checks, results, verification_work: {...counts}, verification_caps: caps,
      solver_calls: results.length, old_21_case_calls: 0,
      model_calls: 0, RNG_calls: 0, H_calls: 0
    };
  } catch (error) {
    return {
      schema: "hepta.cost-share-v2.1-prefix-checks.v1", status: "failed",
      error: String(error.message || error).slice(0, 512),
      checks, results, verification_work: {...counts}, verification_caps: caps,
      solver_calls: results.length, old_21_case_calls: 0,
      model_calls: 0, RNG_calls: 0, H_calls: 0
    };
  }
}
