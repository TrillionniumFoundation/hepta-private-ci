"use strict";

/** Verify the stable-basis risk-envelope example against the exact LP solver. */
function runPortfolioRiskGradientChecks(createSolver) {
  if (typeof createSolver !== "function") throw Error("solver_factory_required");
  const solver = createSolver(), checks = [], cases = [];
  let arithmetic = 0, maximumBits = 0;
  function q(n, d = 1n) {
    if (++arithmetic > 20000) throw Error("envelope_arithmetic_budget");
    if (d === 0n) throw Error("zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) { const c = a % b; a = b; b = c; }
    n /= a; d /= a;
    maximumBits = Math.max(maximumBits, (n < 0n ? -n : n).toString(2).length, d.toString(2).length);
    if (maximumBits > 128) throw Error("envelope_size_budget");
    return { n, d };
  }
  function read(s) { const [n, d = "1"] = String(s).split("/"); return q(BigInt(n), BigInt(d)); }
  function add(a, b) { return q(a.n * b.d + b.n * a.d, a.d * b.d); }
  function neg(a) { return q(-a.n, a.d); }
  function sub(a, b) { return add(a, neg(b)); }
  function mul(a, b) { return q(a.n * b.n, a.d * b.d); }
  function div(a, b) { return q(a.n * b.d, a.d * b.n); }
  function fmt(a) { return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d); }
  function positive(a) { return a.n > 0n; }
  function eq(name, actual, expected) {
    const pass = JSON.stringify(actual) === JSON.stringify(expected);
    checks.push({ name, pass, actual, expected });
    if (!pass) throw Error("check_failed:" + name);
  }
  const one = read(1), four = read(4), seven = read(7), ten = read(10);
  const expected = [
    ["-1/10", "179/60", "1/3", "17/3", "14/9"],
    ["-1/20", "61/20", "2/7", "5", "8/7"],
    ["0", "31/10", "1/4", "9/2", "7/8"],
    ["1/20", "113/36", "2/9", "37/9", "56/81"],
    ["1/10", "317/100", "1/5", "19/5", "14/25"]
  ];
  for (const [thetaText, momentExpected, weightExpected, priceExpected, derivativeExpected] of expected) {
    const theta = read(thetaText), ca = sub(read("11/5"), theta), ra = add(read("2/5"), theta);
    const solved = solver.solve({ programs: [
      { id: "a", moment: fmt(ca), risks: [fmt(ra), 0] },
      { id: "b", moment: "11/5", risks: [0, "2/5"] },
      { id: "safe", moment: 4, risks: [0, 0] }
    ], budgets: ["1/10", "1/10"] });
    eq(thetaText + ":optimal_status", solved.status, "optimal");
    eq(thetaText + ":exact_moment", solved.moment, momentExpected);
    eq(thetaText + ":a_weight", solved.support.find(x => x.id === "a").weight, weightExpected);
    eq(thetaText + ":risk_price", solved.dual.lambda, [priceExpected, "9/2"]);
    eq(thetaText + ":physical_risk_budgets", solved.risks, ["1/10", "1/10"]);
    eq(thetaText + ":primal_dual_gap", solved.dual.gap, "0");
    const wa = read(weightExpected), lambda = read(priceExpected);
    const direct = neg(wa), riskTerm = mul(wa, lambda), envelope = add(direct, riskTerm);
    const denominator = add(four, mul(ten, theta));
    const analytic = div(read(14), mul(denominator, denominator));
    const closedMoment = add(read("31/10"), div(mul(seven, theta), add(read(8), mul(read(20), theta))));
    eq(thetaText + ":closed_form_moment", fmt(closedMoment), solved.moment);
    eq(thetaText + ":envelope_equals_analytic_derivative", fmt(envelope), fmt(analytic));
    eq(thetaText + ":independent_derivative_target", fmt(envelope), derivativeExpected);
    eq(thetaText + ":direct_gradient_negative", positive(neg(direct)), true);
    eq(thetaText + ":full_gradient_positive", positive(envelope), true);
    cases.push({ theta: thetaText, solved, directMomentGradient: fmt(direct),
      riskGradientTerm: fmt(riskTerm), fullMomentGradient: fmt(envelope),
      nduGradientEtaOne: fmt(neg(div(envelope, read(solved.moment)))) });
  }
  const atZero = cases.find(x => x.theta === "0");
  eq("zero_full_ndu_gradient", atZero.nduGradientEtaOne, "-35/124");
  eq("zero_wrong_ndu_direction_if_risk_omitted",
    fmt(neg(div(read(atZero.directMomentGradient), read(atZero.solved.moment)))), "5/62");
  eq("zero_risk_gradient_term", atZero.riskGradientTerm, "9/8");
  const oldAWeight = read("1/4"), newARisk = read("1/2");
  eq("old_portfolio_risk_after_model_update", fmt(mul(oldAWeight, newARisk)), "1/8");
  eq("old_portfolio_risk_exceeds_budget", positive(sub(mul(oldAWeight, newARisk), read("1/10"))), true);
  const final = cases.find(x => x.theta === "1/10");
  eq("reoptimized_portfolio_restores_budget", final.solved.risks, ["1/10", "1/10"]);
  eq("reoptimized_moment_is_worse", positive(sub(read(final.solved.moment), read(atZero.solved.moment))), true);
  const probability = read("2/5"), otherProbability = sub(one, probability);
  const moment = read("11/5"), lambda = read("9/2"), wa = read("1/4");
  const badScore = div(one, probability), goodScore = neg(div(one, otherProbability));
  eq("full_law_score_has_zero_mean", fmt(add(mul(probability, badScore), mul(otherProbability, goodScore))), "0");
  const badMomentGradient = sub(mul(moment, badScore), one);
  const goodMomentGradient = sub(mul(moment, goodScore), one);
  const conditionalMomentGradient = add(mul(probability, badMomentGradient), mul(otherProbability, goodMomentGradient));
  const conditionalRiskGradient = mul(probability, badScore);
  eq("full_law_moment_gradient", fmt(conditionalMomentGradient), "-1");
  eq("physical_law_risk_gradient", fmt(conditionalRiskGradient), "1");
  const badLagrangianGradient = add(badMomentGradient, mul(lambda, badScore));
  const goodLagrangianGradient = goodMomentGradient;
  const fullExpectedGradient = mul(wa, add(mul(probability, badLagrangianGradient), mul(otherProbability, goodLagrangianGradient)));
  eq("bad_path_lagrangian_gradient", fmt(badLagrangianGradient), "63/4");
  eq("good_path_lagrangian_gradient", fmt(goodLagrangianGradient), "-14/3");
  eq("unbiased_full_law_envelope_gradient", fmt(fullExpectedGradient), "7/8");
  return {
    schema: "hepta.ndu.optimal-portfolio-model-risk-gradient-checks.v1",
    scope: "Five finite stable-basis LPs and exact analytic gradients; no finite differences, RNG, model execution or training.",
    checksPassed: checks.filter(x => x.pass).length, checksTotal: checks.length,
    independentArithmetic: { countedRationalConstructions: arithmetic, maximumBits },
    solverWork: solver.work, cases, checks
  };
}
