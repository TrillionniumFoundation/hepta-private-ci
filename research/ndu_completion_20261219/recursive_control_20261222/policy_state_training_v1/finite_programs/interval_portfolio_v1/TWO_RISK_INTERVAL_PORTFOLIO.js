"use strict";

/**
 * Two-risk finite complete-program interval portfolio.
 * Conclusions require simultaneous interval coverage for the same frozen
 * complete programs and normalized moment. No estimation or dispatch occurs.
 */
function createTwoRiskIntervalPortfolioSolver(createSolver) {
  if (typeof createSolver !== "function") throw Error("solver_factory_required");
  const engine = createSolver();
  const limits = Object.freeze({ programs: 16, rationalConstructions: 40000, reducedBits: 128 });
  let arithmetic = 0, maximumBits = 0, lowerSolves = 0, upperSolves = 0;
  function q(n, d = 1n) {
    if (++arithmetic > limits.rationalConstructions) throw Error("interval_arithmetic_budget");
    if (d === 0n) throw Error("zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) { const r = a % b; a = b; b = r; }
    n /= a; d /= a;
    maximumBits = Math.max(maximumBits, (n < 0n ? -n : n).toString(2).length, d.toString(2).length);
    if (maximumBits > limits.reducedBits) throw Error("interval_rational_size_budget");
    return { n, d };
  }
  function parse(value) {
    if (typeof value !== "string" && typeof value !== "number") throw Error("rational_input_type");
    if (typeof value === "number" && !Number.isSafeInteger(value)) throw Error("integer_or_fraction_required");
    const s = String(value);
    if (s.length > 96 || !/^-?\d+(\/[1-9]\d*)?$/.test(s)) throw Error("rational_input_syntax");
    const [n, d = "1"] = s.split("/");
    return q(BigInt(n), BigInt(d));
  }
  function cmp(a, b) { const d = a.n * b.d - b.n * a.d; return d < 0n ? -1 : d > 0n ? 1 : 0; }
  function fmt(a) { return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d); }
  function div(a, b) { return q(a.n * b.d, a.d * b.n); }
  const zero = parse(0), one = parse(1);
  function interval(raw, floor, label) {
    if (!raw || typeof raw !== "object" || Array.isArray(raw)) throw Error(label + "_interval_shape");
    const lower = parse(raw.lower), upper = parse(raw.upper);
    if (cmp(lower, zero) < 0 || cmp(upper, one) > 0 || cmp(lower, upper) > 0) throw Error(label + "_interval_range");
    const clipped = cmp(lower, floor) < 0 ? floor : lower;
    if (cmp(clipped, upper) > 0) throw Error(label + "_interval_empty");
    return { lower: fmt(clipped), upper: fmt(upper) };
  }
  function solve(input) {
    if (!input || !Array.isArray(input.programs) || input.programs.length < 1 ||
        input.programs.length > limits.programs || !Array.isArray(input.budgets) ||
        input.budgets.length !== 2) throw Error("interval_input_shape");
    const ell = parse(input.normalizedMomentFloor);
    if (cmp(ell, zero) <= 0 || cmp(ell, one) > 0) throw Error("normalized_moment_floor_range");
    const budgets = input.budgets.map(parse);
    if (budgets.some(b => cmp(b, zero) < 0 || cmp(b, one) > 0)) throw Error("risk_budget_range");
    const ids = new Set();
    const programs = input.programs.map(p => {
      if (!p || typeof p.id !== "string" || !/^[a-zA-Z0-9_.-]{1,80}$/.test(p.id)) throw Error("program_id");
      if (ids.has(p.id)) throw Error("duplicate_program_id");
      ids.add(p.id);
      if (!Array.isArray(p.risks) || p.risks.length !== 2) throw Error("two_risks_required");
      return { id: p.id, moment: interval(p.moment, ell, "moment"),
        risks: p.risks.map(r => interval(r, zero, "risk")) };
    }).sort((a, b) => a.id < b.id ? -1 : a.id > b.id ? 1 : 0);
    function matrix(endpoint) {
      return { programs: programs.map(p => ({ id: p.id, moment: p.moment[endpoint],
        risks: p.risks.map(r => r[endpoint]) })), budgets: budgets.map(fmt) };
    }
    let optimistic = null, conservative = null, lower = ell, stage = "optimistic";
    try {
      lowerSolves++;
      optimistic = engine.solve(matrix("lower"));
      if (optimistic.status === "infeasible") {
        return { status: "infeasible_under_interval_coverage", conditionalOnSimultaneousCoverage: true,
          candidate: null, optimistic, conservative: null };
      }
      if (optimistic.status !== "optimal" || optimistic.dual.gap !== "0") throw Error("lower_solver_not_qualified");
      lower = parse(optimistic.dual.bound);
      if (cmp(lower, ell) < 0) throw Error("lower_moment_floor_inconsistent");
      stage = "conservative";
      upperSolves++;
      conservative = engine.solve(matrix("upper"));
      if (conservative.status === "infeasible") {
        return { status: "no_robust_candidate", conditionalOnSimultaneousCoverage: true,
          candidate: null, lowerMoment: fmt(lower), optimistic, conservative };
      }
      if (conservative.status !== "optimal" || conservative.dual.gap !== "0") throw Error("upper_solver_not_qualified");
      stage = "bounds";
      const upper = parse(conservative.moment);
      if (cmp(lower, upper) > 0 || cmp(upper, one) > 0) throw Error("moment_sandwich_inconsistent");
      return { status: "robust_feasible", conditionalOnSimultaneousCoverage: true,
        candidate: conservative.support, riskUpperBounds: conservative.risks,
        lowerMoment: fmt(lower), upperMoment: fmt(upper),
        ceRegret: { exactLogRatio: fmt(div(upper, lower)), formula: "log(exactLogRatio)/eta",
          etaRequirement: "the same externally fixed positive eta and reward units" },
        optimistic, conservative };
    } catch (error) {
      // Keep completed bounds and stages, never qualify a new candidate after
      // an interrupted or internally inconsistent solve.
      return { status: "incomplete", stage, reason: String(error?.message ?? error),
        conditionalOnSimultaneousCoverage: true, candidate: null,
        lowerMoment: fmt(lower), optimistic, conservative };
    }
  }
  return { solve, limits, get work() {
    return Object.freeze({ rationalConstructions: arithmetic, maximumBits, lowerSolves, upperSolves,
      exactSolver: engine.work });
  } };
}
