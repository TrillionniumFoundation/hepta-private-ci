"use strict";

/* Independent fixed acceptance suite. No call occurs on source loading. */
function runFlooredCvRootChecks(solve) {
  const calls = [];
  const checks = [];
  const verifyWork = {rational_constructions: 0, comparisons: 0, gcd_steps: 0,
    max_bits: 0, max_intermediate_bits: 0};
  const verifyCaps = Object.freeze({
    rationalConstructions: 50000, comparisons: 50000, gcdSteps: 2000000,
    rationalBits: 8192, intermediateBits: 16385, solverCalls: 8
  });
  function bitLength(x) {
    return (x < 0n ? -x : x).toString(2).length;
  }
  function bound(x) {
    const bits = bitLength(x);
    verifyWork.max_intermediate_bits = Math.max(verifyWork.max_intermediate_bits, bits);
    if (bits > verifyCaps.intermediateBits) throw new Error("verification_intermediate_cap");
    return x;
  }
  function rat(n, d = 1n) {
    if (verifyWork.rational_constructions >= verifyCaps.rationalConstructions) {
      throw new Error("verification_rational_cap");
    }
    verifyWork.rational_constructions += 1;
    if (d === 0n) throw new Error("verification_zero_denominator");
    bound(n);
    bound(d);
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      if (verifyWork.gcd_steps >= verifyCaps.gcdSteps) throw new Error("verification_gcd_cap");
      verifyWork.gcd_steps += 1;
      const t = a % b;
      a = b;
      b = t;
    }
    n /= a;
    d /= a;
    const bits = Math.max(bitLength(n), bitLength(d));
    verifyWork.max_bits = Math.max(verifyWork.max_bits, bits);
    if (bits > verifyCaps.rationalBits) throw new Error("verification_rational_bits");
    return {n, d};
  }
  function read(s) {
    if (typeof s !== "string" || s.length > 5000 ||
        !/^-?[0-9]+(\/[1-9][0-9]*)?$/.test(s)) throw new Error("verification_rational_text");
    const p = s.split("/");
    return rat(BigInt(p[0]), p.length === 2 ? BigInt(p[1]) : 1n);
  }
  function plus(a, b) { return rat(bound(a.n * b.d + b.n * a.d), bound(a.d * b.d)); }
  function minus(a, b) { return plus(a, rat(-b.n, b.d)); }
  function times(a, b) { return rat(bound(a.n * b.n), bound(a.d * b.d)); }
  function quotient(a, b) { return rat(bound(a.n * b.d), bound(a.d * b.n)); }
  function compare(a, b) {
    if (verifyWork.comparisons >= verifyCaps.comparisons) throw new Error("verification_comparison_cap");
    verifyWork.comparisons += 1;
    const l = bound(a.n * b.d), r = bound(b.n * a.d);
    return l < r ? -1 : l > r ? 1 : 0;
  }
  function total(values) {
    let x = rat(0n);
    for (const y of values) x = plus(x, y);
    return x;
  }
  function exactText(x) { return x.d === 1n ? String(x.n) : String(x.n) + "/" + String(x.d); }
  function check(name, passed, details = null) {
    checks.push({name, passed: Boolean(passed), details});
    if (!passed) throw new Error("acceptance_failed:" + name);
  }
  function same(name, actual, expected) {
    check(name, compare(actual, read(expected)) === 0,
      {actual: exactText(actual), expected});
  }
  function compareSqrt6(x) {
    if (x.n < 0n) return -1;
    return compare(times(x, x), read("6"));
  }
  function compareSurd(x, pair) {
    const a = read(pair[0]), b = read(pair[1]);
    if (b.n === 0n) return compare(x, a);
    const t = quotient(minus(x, a), b);
    return (b.n > 0n ? 1 : -1) * compareSqrt6(t);
  }
  function compareExpected(x, expected) {
    return Array.isArray(expected) ? compareSurd(x, expected) : compare(x, read(expected));
  }
  function invoke(id, input, configuration = {}) {
    if (calls.length >= verifyCaps.solverCalls) throw new Error("solver_call_cap");
    const record = {id, input, configuration, invoked: true, returned: false, result: null};
    calls.push(record);
    const result = solve(input, configuration);
    record.result = result;
    record.returned = true;
    return result;
  }
  function independentValue(input, qText, prefix) {
    const q = qText.map(read), A = input.A.map(read);
    const c = input.c.map(read), l = input.l.map(read), M = read(input.M);
    same(prefix + ":mass", total(q), "1");
    for (let i = 0; i < q.length; i += 1) {
      check(prefix + ":floor:" + i, compare(q[i], l[i]) >= 0);
    }
    const C = total(q.map((x, i) => times(c[i], x)));
    const S = total(q.map((x, i) => quotient(A[i], x)));
    const V = minus(S, M);
    const Gamma = times(C, V);
    return {C, S, V, Gamma};
  }

  const fixtures = [
    {
      id: "active_positive",
      input: {A: ["1/4", "1/4", "9/16"], c: ["1", "2", "7"],
        l: ["1/2", "1/10", "1/10"], M: "1"},
      optimum: "121/16", alpha: "2", beta: "1",
      r: ["1/2", "1/4", "1/4"]
    },
    {
      id: "active_zero_A",
      input: {A: ["1/4", "1/4", "9/16", "0"],
        c: ["1", "17/4", "193/16", "1"],
        l: ["1/2", "1/10", "1/10", "1/10"], M: "7/10"},
      optimum: "95481/6400", alpha: "2", beta: "1",
      r: ["1/2", "1/5", "1/5", "1/10"]
    },
    {
      id: "equal_cost",
      input: {A: ["1", "4"], c: ["3", "3"], l: ["2/5", "1/10"], M: "1"},
      optimum: "49/2", alpha: "53/18", beta: "49/18",
      r: ["2/5", "3/5"]
    },
    {
      id: "zero_variance",
      input: {A: ["1", "4"], c: ["1", "7"], l: ["1/3", "1/10"], M: "9"},
      optimum: "0", alpha: "9", beta: "0", r: ["1/3", "2/3"]
    },
    {
      id: "irrational_CS",
      input: {A: ["1", "2"], c: ["1", "3"], l: ["1/10", "1/10"], M: "0"},
      optimum: ["7", "2"], alpha: "0", beta: ["5/3", "2/3"],
      r: [["3", "-1"], ["-2", "1"]]
    }
  ];
  function workBounds(result, prefix) {
    const w = result.work;
    const caps = {
      operations: 600000, gcd_steps: 4000000, isqrt_calls: 60000,
      isqrt_steps: 4000000, max_reduced_bits: 2048,
      max_intermediate_bits: 4097, max_shifted_bits: 4097
    };
    for (const [name, cap] of Object.entries(caps)) {
      check(prefix + ":cap:" + name,
        Number.isInteger(w[name]) && w[name] >= 0 && w[name] <= cap);
    }
    check(prefix + ":operation_identity",
      w.operations === w.rational_constructions + w.comparisons);
    check(prefix + ":trace_bytes", result.trace_bytes <= 2097152);
    check(prefix + ":trace_events", result.completed_trace.length <= 4096);
    check(prefix + ":frozen_work", Object.isFrozen(w));
    const previous = w.operations;
    let refused = false;
    try { w.operations = 0; } catch (_) { refused = true; }
    check(prefix + ":work_mutation_refused", refused && w.operations === previous);
  }
  function rootBox(result, fixture) {
    for (const coordinate of ["alpha", "beta"]) {
      const interval = result.root_box[coordinate];
      check(fixture.id + ":root_lower:" + coordinate,
        compareExpected(read(interval[0]), fixture[coordinate]) <= 0);
      check(fixture.id + ":root_upper:" + coordinate,
        compareExpected(read(interval[1]), fixture[coordinate]) >= 0);
    }
    check(fixture.id + ":component_count", result.component_box.length === fixture.r.length);
    for (let i = 0; i < fixture.r.length; i += 1) {
      const interval = result.component_box[i];
      check(fixture.id + ":component_lower:" + i,
        compareExpected(read(interval[0]), fixture.r[i]) <= 0);
      check(fixture.id + ":component_upper:" + i,
        compareExpected(read(interval[1]), fixture.r[i]) >= 0);
    }
  }
  try {
    check("solve_function", typeof solve === "function");
    for (const fixture of fixtures) {
      const r = invoke(fixture.id, fixture.input);
      check(fixture.id + ":status", r.status === "value_enclosed", r.status);
      check(fixture.id + ":domain", r.domain_qualified === true);
      check(fixture.id + ":no_pending", r.pending === null);
      const value = independentValue(fixture.input, r.candidate.q, fixture.id);
      for (const field of ["C", "S", "V", "Gamma"]) {
        same(fixture.id + ":actual_" + field, value[field], r.candidate[field]);
      }
      const lo = read(r.certificate.lowerGamma);
      const hi = read(r.certificate.upperGamma);
      check(fixture.id + ":lower_vs_analytic", compareExpected(lo, fixture.optimum) <= 0);
      check(fixture.id + ":upper_vs_analytic", compareExpected(hi, fixture.optimum) >= 0);
      check(fixture.id + ":actual_upper", compare(hi, value.Gamma) === 0);
      const gap = minus(hi, lo);
      same(fixture.id + ":reported_gap", gap, r.certificate.gap);
      check(fixture.id + ":target_gap", compare(gap, read("1/1048576")) <= 0);
      rootBox(r, fixture);
      workBounds(r, fixture.id);
      if (fixture.id === "active_zero_A") same("zero_A_stays_at_floor", read(r.candidate.q[3]), "1/10");
      if (fixture.id === "zero_variance") check("zero_variance_exact_value", r.certificate.exact_optimal_value === true);
    }

    const invalid = invoke("invalid_floor_sum",
      {A: ["1", "1"], c: ["1", "1"], l: ["1/2", "1/2"], M: "0"});
    check("invalid_status", invalid.status === "invalid" && invalid.reason === "floor_sum");
    check("invalid_no_candidate", invalid.candidate === null && invalid.baseline === null);
    workBounds(invalid, "invalid");

    const uncertainInput = {A: ["1", "2"], c: ["1", "3"],
      l: ["1/10", "1/10"], M: "5"};
    const unresolved = invoke("input_domain_unresolved", uncertainInput,
      {inputPrecisionLevels: 1});
    check("domain_unresolved_status", unresolved.status === "domain_unresolved");
    check("domain_unresolved_not_qualified", unresolved.domain_qualified === false);
    check("domain_unresolved_no_value_claim",
      unresolved.candidate === null && unresolved.certificate === null);
    independentValue(uncertainInput, unresolved.baseline.q, "unresolved_baseline");
    check("domain_unresolved_prefix", unresolved.domain_evidence.length === 1 &&
      unresolved.completed_trace.length >= 2);
    workBounds(unresolved, "unresolved");

    const limited = invoke("outer_budget_zero", fixtures[0].input, {outerSteps: 0});
    check("budget_status", limited.status === "budget_exhausted" && limited.reason === "outer_steps");
    check("budget_domain_valid", limited.domain_qualified === true);
    check("budget_baseline_retained",
      JSON.stringify(limited.baseline.q) === JSON.stringify(["3/5", "1/5", "1/5"]));
    const base = independentValue(fixtures[0].input, limited.baseline.q, "budget_baseline");
    same("budget_baseline_value", base.Gamma, "167/20");
    const retained = independentValue(fixtures[0].input, limited.candidate.q, "budget_incumbent");
    check("budget_incumbent_not_worse", compare(retained.Gamma, base.Gamma) <= 0);
    check("budget_retained_upper", compare(retained.Gamma, read(limited.certificate.upperGamma)) === 0);
    check("budget_retained_lower", compare(read(limited.certificate.lowerGamma), read("121/16")) <= 0);
    check("budget_completed_prefix", limited.completed_trace.length > 0 &&
      limited.iterations.outer === 0 && limited.work.operations > 0);
    workBounds(limited, "budget");
    check("exactly_eight_new_calls", calls.length === 8 && calls.every(x => x.returned));
    return {
      schema: "hepta.floored-cv-root-acceptance.v1", status: "passed",
      checks, calls, verification_work: Object.freeze({...verifyWork}),
      verification_caps: verifyCaps,
      old_fixture_calls: 0, model_calls: 0, rng_calls: 0,
      solver_calls: calls.length, planned_solver_calls: 8,
      planned_assertions_on_success: 254
    };
  } catch (error) {
    return {
      schema: "hepta.floored-cv-root-acceptance.v1", status: "failed",
      error: error.message, checks, calls,
      verification_work: Object.freeze({...verifyWork}),
      verification_caps: verifyCaps,
      old_fixture_calls: 0, model_calls: 0, rng_calls: 0,
      solver_calls: calls.length, planned_solver_calls: 8,
      planned_assertions_on_success: 254
    };
  }
}
