"use strict";

/**
 * Exact finite complete-program portfolio solver with two physical-law risks.
 * Inputs describe whole registered programs under one fixed original law.
 * This solves a finite mixture LP; it does not estimate a model or execute it.
 */
function createTwoRiskPortfolioSolver() {
  const limits = Object.freeze({ programs: 16, arithmetic: 1000000, bits: 256 });
  const work = { arithmetic: 0, maximumBits: 0, linearSystems: 0 };
  function tick() {
    if (++work.arithmetic > limits.arithmetic) throw Error("arithmetic_budget");
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a;
    b = b < 0n ? -b : b;
    while (b !== 0n) { const r = a % b; a = b; b = r; }
    return a;
  }
  function rational(n, d = 1n) {
    tick();
    if (d === 0n) throw Error("zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    const g = gcd(n, d);
    n /= g; d /= g;
    const bits = Math.max((n < 0n ? -n : n).toString(2).length, d.toString(2).length);
    work.maximumBits = Math.max(work.maximumBits, bits);
    if (bits > limits.bits) throw Error("rational_size_budget");
    return { n, d };
  }
  const zero = rational(0n), one = rational(1n);
  function parse(value) {
    if (typeof value === "number" && !Number.isSafeInteger(value)) throw Error("integer_or_fraction_required");
    if (typeof value !== "number" && typeof value !== "string") throw Error("rational_input_type");
    const text = String(value);
    if (text.length > 160 || !/^-?\d+(\/[1-9]\d*)?$/.test(text)) throw Error("rational_input_syntax");
    const pieces = text.split("/");
    return rational(BigInt(pieces[0]), pieces.length === 1 ? 1n : BigInt(pieces[1]));
  }
  function add(a, b) { return rational(a.n * b.d + b.n * a.d, a.d * b.d); }
  function neg(a) { return rational(-a.n, a.d); }
  function sub(a, b) { return add(a, neg(b)); }
  function mul(a, b) { return rational(a.n * b.n, a.d * b.d); }
  function div(a, b) { return rational(a.n * b.d, a.d * b.n); }
  function cmp(a, b) { tick(); const d = a.n * b.d - b.n * a.d; return d < 0n ? -1 : d > 0n ? 1 : 0; }
  function fmt(a) { return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d); }
  function dot(a, b) { return a.reduce((s, x, i) => add(s, mul(x, b[i])), zero); }
  function linear3(rows, rhs) {
    work.linearSystems++;
    const matrix = rows.map((row, i) => [...row, rhs[i]]);
    for (let col = 0; col < 3; col++) {
      let pivot = col;
      while (pivot < 3 && matrix[pivot][col].n === 0n) pivot++;
      if (pivot === 3) return null;
      [matrix[col], matrix[pivot]] = [matrix[pivot], matrix[col]];
      const scale = matrix[col][col];
      matrix[col] = matrix[col].map(x => div(x, scale));
      for (let i = 0; i < 3; i++) {
        if (i === col) continue;
        const factor = matrix[i][col];
        matrix[i] = matrix[i].map((x, j) => sub(x, mul(factor, matrix[col][j])));
      }
    }
    return matrix.map(row => row[3]);
  }
  function solve(input) {
    if (!input || !Array.isArray(input.programs) || !Array.isArray(input.budgets)) throw Error("input_shape");
    if (input.programs.length < 1 || input.programs.length > limits.programs || input.budgets.length !== 2) throw Error("input_cardinality");
    const budget = input.budgets.map(parse);
    if (budget.some(x => cmp(x, zero) < 0 || cmp(x, one) > 0)) throw Error("risk_budget_range");
    const programs = input.programs.map(p => {
      if (!p || typeof p.id !== "string" || !/^[a-zA-Z0-9_.-]{1,80}$/.test(p.id)) throw Error("program_id");
      if (!Array.isArray(p.risks) || p.risks.length !== 2) throw Error("two_risks_required");
      const moment = parse(p.moment), risks = p.risks.map(parse);
      if (cmp(moment, zero) <= 0 || risks.some(x => cmp(x, zero) < 0 || cmp(x, one) > 0)) throw Error("program_range");
      return { id: p.id, moment, risks };
    }).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    if (new Set(programs.map(p => p.id)).size !== programs.length) throw Error("duplicate_program_id");
    const count = programs.length;
    let primal = null, dual = null, primalCandidates = 0, dualCandidates = 0;
    function primalCandidate(indices, weights) {
      primalCandidates++;
      if (!weights || weights.some(x => cmp(x, zero) < 0) || cmp(weights.reduce(add, zero), one) !== 0) return;
      const risk = [0, 1].map(j => dot(weights, indices.map(i => programs[i].risks[j])));
      if (risk.some((x, j) => cmp(x, budget[j]) > 0)) return;
      const moment = dot(weights, indices.map(i => programs[i].moment));
      if (primal === null || cmp(moment, primal.moment) < 0) primal = { indices, weights, risk, moment };
    }
    for (let i = 0; i < count; i++) primalCandidate([i], [one]);
    for (let i = 0; i < count; i++) {
      for (let j = i + 1; j < count; j++) {
        for (let risk = 0; risk < 2; risk++) {
          const difference = sub(programs[i].risks[risk], programs[j].risks[risk]);
          if (difference.n === 0n) continue;
          const w = div(sub(budget[risk], programs[j].risks[risk]), difference);
          primalCandidate([i, j], [w, sub(one, w)]);
        }
        for (let k = j + 1; k < count; k++) {
          const indices = [i, j, k];
          const rows = [[one, one, one], ...[0, 1].map(risk => indices.map(n => programs[n].risks[risk]))];
          primalCandidate(indices, linear3(rows, [one, ...budget]));
        }
      }
    }
    if (primal === null) return { status: "infeasible", programCount: count, primalCandidates };
    const faces = [
      { row: [one, zero, zero], rhs: zero },
      { row: [zero, one, zero], rhs: zero },
      ...programs.map(p => ({ row: [neg(p.risks[0]), neg(p.risks[1]), one], rhs: p.moment }))
    ];
    for (let i = 0; i < faces.length; i++) {
      for (let j = i + 1; j < faces.length; j++) {
        for (let k = j + 1; k < faces.length; k++) {
          dualCandidates++;
          const fs = [faces[i], faces[j], faces[k]];
          const x = linear3(fs.map(f => f.row), fs.map(f => f.rhs));
          if (!x || cmp(x[0], zero) < 0 || cmp(x[1], zero) < 0) continue;
          const lambda = x.slice(0, 2), level = x[2];
          if (programs.some(p => cmp(level, add(p.moment, dot(lambda, p.risks))) > 0)) continue;
          const bound = sub(level, dot(lambda, budget));
          if (dual === null || cmp(bound, dual.bound) > 0) dual = { lambda, level, bound };
        }
      }
    }
    if (dual === null || cmp(primal.moment, dual.bound) !== 0) throw Error("primal_dual_gap");
    const support = primal.indices.map((i, j) => ({ id: programs[i].id, weight: fmt(primal.weights[j]) }))
      .filter((_, j) => primal.weights[j].n !== 0n);
    return {
      status: "optimal", programCount: count, moment: fmt(primal.moment), risks: primal.risk.map(fmt),
      support, dual: { lambda: dual.lambda.map(fmt), level: fmt(dual.level), bound: fmt(dual.bound), gap: "0" },
      primalCandidates, dualCandidates
    };
  }
  return { solve, limits, get work() { return Object.freeze({ ...work }); } };
}

/** Finite deterministic verification cases, independent closed-form targets. */
function runTwoRiskPortfolioChecks() {
  const engine = createTwoRiskPortfolioSolver();
  const checks = [], cases = {};
  function eq(name, actual, expected) {
    const pass = JSON.stringify(actual) === JSON.stringify(expected);
    checks.push({ name, pass, actual, expected });
    if (!pass) throw Error("check_failed:" + name);
  }
  function rejects(name, thunk, message) {
    let observed = null;
    try { thunk(); } catch (error) { observed = String(error.message); }
    eq(name, observed, message);
  }
  const canonical = [
    { id: "a", moment: "11/5", risks: ["2/5", 0] },
    { id: "b", moment: "11/5", risks: [0, "2/5"] },
    { id: "safe", moment: 4, risks: [0, 0] }
  ];
  cases.threeSupport = engine.solve({ programs: canonical, budgets: ["1/10", "1/10"] });
  eq("three_support_moment", cases.threeSupport.moment, "31/10");
  eq("three_support_weights", cases.threeSupport.support, [{ id: "a", weight: "1/4" }, { id: "b", weight: "1/4" }, { id: "safe", weight: "1/2" }]);
  eq("both_original_law_risks", cases.threeSupport.risks, ["1/10", "1/10"]);
  eq("dual_risk_prices", cases.threeSupport.dual.lambda, ["9/2", "9/2"]);
  eq("dual_level", cases.threeSupport.dual.level, "4");
  eq("exact_duality_gap", cases.threeSupport.dual.gap, "0");
  cases.reordered = engine.solve({ programs: [...canonical].reverse(), budgets: ["1/10", "1/10"] });
  eq("input_order_invariance", cases.reordered, cases.threeSupport);
  cases.dominated = engine.solve({ programs: [...canonical, { id: "dominated", moment: 5, risks: ["2/5", "2/5"] }], budgets: ["1/10", "1/10"] });
  eq("dominated_program_preserves_value", cases.dominated.moment, "31/10");
  eq("dominated_program_unused", cases.dominated.support, cases.threeSupport.support);
  cases.zeroBudgets = engine.solve({ programs: canonical, budgets: [0, 0] });
  eq("zero_budgets_safe", cases.zeroBudgets.support, [{ id: "safe", weight: "1" }]);
  eq("zero_budgets_value", cases.zeroBudgets.moment, "4");
  cases.looseBudgets = engine.solve({ programs: canonical, budgets: [1, 1] });
  eq("loose_budgets_value", cases.looseBudgets.moment, "11/5");
  eq("loose_budgets_prices", cases.looseBudgets.dual.lambda, ["0", "0"]);
  const adaptive = [
    { id: "a_only", moment: "38/5", risks: ["1/10", 0] },
    { id: "b_only", moment: "71/10", risks: ["9/10", 0] },
    { id: "both", moment: "67/10", risks: [1, 0] },
    { id: "safe", moment: 8, risks: [0, 0] }
  ];
  cases.adaptive = engine.solve({ programs: adaptive, budgets: ["1/10", 0] });
  eq("history_contingent_complete_program", cases.adaptive.support, [{ id: "a_only", weight: "1" }]);
  eq("global_budget_adaptive_moment", cases.adaptive.moment, "38/5");
  cases.noObservation = engine.solve({ programs: [adaptive[2], adaptive[3]], budgets: ["1/10", 0] });
  eq("nonadaptive_mix_moment", cases.noObservation.moment, "787/100");
  eq("nonadaptive_mix_weights", cases.noObservation.support, [{ id: "both", weight: "1/10" }, { id: "safe", weight: "9/10" }]);
  cases.duplicateRisk = engine.solve({ programs: [
    { id: "a", moment: 1, risks: ["1/2", "1/2"] },
    { id: "safe", moment: 3, risks: [0, 0] }
  ], budgets: ["1/4", "1/4"] });
  eq("dependent_risk_rows", cases.duplicateRisk.moment, "2");
  eq("dependent_rows_pair_support", cases.duplicateRisk.support, [{ id: "a", weight: "1/2" }, { id: "safe", weight: "1/2" }]);
  const opposed = [
    { id: "a", moment: 1, risks: [1, 0] },
    { id: "b", moment: 3, risks: [0, 1] }
  ];
  cases.mixtureOnly = engine.solve({ programs: opposed, budgets: ["1/2", "1/2"] });
  eq("feasible_mixture_without_feasible_singleton", cases.mixtureOnly.moment, "2");
  eq("mixture_only_support", cases.mixtureOnly.support, [{ id: "a", weight: "1/2" }, { id: "b", weight: "1/2" }]);
  cases.infeasibleOpposed = engine.solve({ programs: opposed, budgets: ["2/5", "2/5"] });
  eq("infeasible_even_after_mixing", cases.infeasibleOpposed.status, "infeasible");
  cases.singularTriple = engine.solve({ programs: [
    { id: "a", moment: 1, risks: ["1/2", "1/2"] },
    { id: "mid", moment: 2, risks: ["1/4", "1/4"] },
    { id: "safe", moment: 3, risks: [0, 0] }
  ], budgets: ["1/8", "1/8"] });
  eq("singular_three_column_candidate_falls_back_to_pair", cases.singularTriple.moment, "5/2");
  cases.infeasible = engine.solve({ programs: [{ id: "only", moment: 1, risks: [1, 1] }], budgets: [0, 0] });
  eq("infeasible_is_explicit", cases.infeasible.status, "infeasible");
  cases.singleSafe = engine.solve({ programs: [canonical[2]], budgets: [0, 0] });
  eq("single_safe_dual", cases.singleSafe.dual, { lambda: ["0", "0"], level: "4", bound: "4", gap: "0" });
  rejects("decimal_float_rejected", () => engine.solve({ programs: canonical, budgets: [0.1, 0] }), "integer_or_fraction_required");
  rejects("negative_risk_budget_rejected", () => engine.solve({ programs: canonical, budgets: ["-1/10", 0] }), "risk_budget_range");
  rejects("duplicate_identity_rejected", () => engine.solve({ programs: [canonical[0], canonical[0]], budgets: [1, 1] }), "duplicate_program_id");
  const workSnapshot = engine.work, countedBefore = workSnapshot.arithmetic;
  let snapshotWriteRejected = false;
  try { workSnapshot.arithmetic = -Infinity; } catch (error) { snapshotWriteRejected = error instanceof TypeError; }
  eq("work_snapshot_frozen", Object.isFrozen(workSnapshot), true);
  eq("work_snapshot_write_rejected", snapshotWriteRejected, true);
  eq("private_counter_unchanged_by_snapshot_write", engine.work.arithmetic, countedBefore);
  rejects("zero_moment_rejected", () => engine.solve({ programs: [{ id: "bad", moment: 0, risks: [0, 0] }], budgets: [1, 1] }), "program_range");
  eq("work_getter_returns_current_snapshot", engine.work.arithmetic > countedBefore, true);
  eq("previous_work_snapshot_stays_fixed", workSnapshot.arithmetic, countedBefore);
  rejects("too_many_programs_rejected", () => engine.solve({ programs: Array.from({ length: 17 }, (_, i) => ({ id: "p" + i, moment: 1, risks: [0, 0] })), budgets: [1, 1] }), "input_cardinality");
  return {
    schema: "hepta.ndu.two-risk-complete-program-exact-checks.v1",
    scope: "Exact finite mixture LP and fixed closed-form examples; no model, sampling, training, H or natural generation.",
    checksPassed: checks.filter(x => x.pass).length, checksTotal: checks.length,
    limits: engine.limits, work: engine.work, cases, checks
  };
}
