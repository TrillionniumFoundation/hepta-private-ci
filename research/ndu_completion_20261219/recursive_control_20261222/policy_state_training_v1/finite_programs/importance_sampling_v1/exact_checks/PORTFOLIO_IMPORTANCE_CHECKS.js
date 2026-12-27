"use strict";

/**
 * Exact finite checks for full-Lagrangian portfolio importance sampling.
 * One normalized two-risk LP, five full-law atoms, no RNG/model/remote work.
 */
function runPortfolioImportanceChecks(createSolver) {
  if (typeof createSolver !== "function") throw Error("solver_factory_required");
  const solver = createSolver(), checks = [];
  const limits = Object.freeze({ rationalConstructions: 30000, reducedBits: 128, atoms: 8 });
  let arithmetic = 0, maximumBits = 0;
  function q(n, d = 1n) {
    if (++arithmetic > limits.rationalConstructions) throw Error("importance_arithmetic_budget");
    if (d === 0n) throw Error("zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) { const r = a % b; a = b; b = r; }
    n /= a; d /= a;
    maximumBits = Math.max(maximumBits, (n < 0n ? -n : n).toString(2).length, d.toString(2).length);
    if (maximumBits > limits.reducedBits) throw Error("importance_rational_size_budget");
    return { n, d };
  }
  function read(s) {
    const v = String(s);
    if (v.length > 96 || !/^-?\d+(\/[1-9]\d*)?$/.test(v)) throw Error("fixture_rational_syntax");
    const [n, d = "1"] = v.split("/");
    return q(BigInt(n), BigInt(d));
  }
  function add(a, b) { return q(a.n * b.d + b.n * a.d, a.d * b.d); }
  function neg(a) { return q(-a.n, a.d); }
  function sub(a, b) { return add(a, neg(b)); }
  function mul(a, b) { return q(a.n * b.n, a.d * b.d); }
  function div(a, b) { return q(a.n * b.d, a.d * b.n); }
  function square(a) { return mul(a, a); }
  function abs(a) { return a.n < 0n ? neg(a) : a; }
  function cmp(a, b) { const v = a.n * b.d - b.n * a.d; return v < 0n ? -1 : v > 0n ? 1 : 0; }
  function fmt(a) { return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d); }
  function eq(name, actual, expected) {
    const pass = JSON.stringify(actual) === JSON.stringify(expected);
    checks.push({ name, pass, actual, expected });
    if (!pass) throw Error("check_failed:" + name);
  }
  const zero = read(0), one = read(1);
  function sum(xs) { return xs.reduce(add, zero); }
  function dot(xs, ys) {
    if (xs.length !== ys.length) throw Error("shape");
    return sum(xs.map((x, i) => mul(x, ys[i])));
  }
  const solved = solver.solve({ programs: [
    { id: "a", moment: "11/20", risks: ["2/5", 0] },
    { id: "b", moment: "11/20", risks: [0, "2/5"] },
    { id: "safe", moment: 1, risks: [0, 0] }
  ], budgets: ["1/10", "1/10"] });
  eq("normalized_lp_status", solved.status, "optimal");
  eq("normalized_lp_moment", solved.moment, "31/40");
  eq("normalized_lp_weights", solved.support.map(x => [x.id, x.weight]), [["a","1/4"],["b","1/4"],["safe","1/2"]]);
  eq("normalized_lp_prices", solved.dual.lambda, ["9/8","9/8"]);
  eq("normalized_lp_risks", solved.risks, ["1/10","1/10"]);
  eq("normalized_lp_gap", solved.dual.gap, "0");

  const names = ["a_bad", "a_good", "b_bad", "b_good", "safe"];
  const p = ["1/10","3/20","1/10","3/20","1/2"].map(read);
  const x = ["11/20","11/20","11/20","11/20","1"].map(read);
  const risk1 = [1,0,0,0,0].map(read), risk2 = [0,0,1,0,0].map(read);
  const hC = ["9/8","-7/6",0,0,0].map(read);
  const hr = ["5/2",0,0,0,0].map(read);
  const price = read(solved.dual.lambda[0]);
  const H = hC.map((v, i) => add(v, mul(price, hr[i])));
  eq("full_lagrangian_atoms", H.map(fmt), ["63/16","-7/6","0","0","0"]);
  eq("reward_only_mean", fmt(dot(p, hC)), "-1/16");
  eq("full_lagrangian_mean", fmt(dot(p, H)), "7/32");
  eq("risk_gradient_term", fmt(sub(dot(p, H), dot(p, hC))), "9/32");
  eq("full_ndu_gradient_eta_one", fmt(neg(div(dot(p, H), read(solved.moment)))), "-35/124");
  const wrongH = hC.map((v, i) => add(v, mul(read("9/2"), hr[i])));
  eq("unscaled_dual_is_wrong_target", fmt(dot(p, wrongH)), "17/16");

  function stats(proposal, integrand, shift = zero) {
    if (proposal.length !== p.length || integrand.length !== p.length || p.length > limits.atoms) throw Error("atom_shape");
    if (cmp(sum(proposal), one) !== 0 || proposal.some(v => cmp(v, zero) <= 0)) throw Error("proposal_support");
    const weights = p.map((v, i) => div(v, proposal[i]));
    const ys = integrand.map((v, i) => sub(mul(weights[i], v), shift));
    const mean = dot(proposal, ys), second = dot(proposal, ys.map(square));
    return { weights, ys, mean, second, variance: sub(second, square(mean)),
      moment: dot(proposal, weights.map((w, i) => mul(w, x[i]))),
      risks: [risk1, risk2].map(r => dot(proposal, weights.map((w, i) => mul(w, r[i])))) };
  }
  function serial(s) {
    return { weights: s.weights.map(fmt), values: s.ys.map(fmt), mean: fmt(s.mean),
      secondMoment: fmt(s.second), variance: fmt(s.variance), moment: fmt(s.moment), risks: s.risks.map(fmt) };
  }
  const base = stats(p, H);
  eq("physical_mean", fmt(base.mean), "7/32");
  eq("physical_second_moment", fmt(base.second), "2695/1536");
  eq("physical_variance", fmt(base.variance), "5243/3072");
  eq("physical_moment", fmt(base.moment), "31/40");
  eq("physical_risks", base.risks.map(fmt), ["1/10","1/10"]);

  const epsilon = read("1/4");
  const proposal = ["9/16","1/4","1/40","3/80","1/8"].map(read);
  const improved = stats(proposal, H);
  eq("floor_weights", improved.weights.map(fmt), ["8/45","3/5","4","4","4"]);
  eq("floor_gradient_values", improved.ys.map(fmt), ["7/10","-7/10","0","0","0"]);
  eq("floor_mean_unchanged", fmt(improved.mean), "7/32");
  eq("floor_second_moment", fmt(improved.second), "637/1600");
  eq("floor_variance", fmt(improved.variance), "8967/25600");
  eq("floor_moment_unchanged", fmt(improved.moment), "31/40");
  eq("floor_risks_unchanged", improved.risks.map(fmt), ["1/10","1/10"]);
  eq("all_atoms_have_trajectory_floor", proposal.every((v, i) => cmp(v, mul(epsilon, p[i])) >= 0), true);
  eq("all_weights_bounded_by_four", improved.weights.every(v => cmp(v, read(4)) <= 0), true);
  eq("variance_strictly_reduced", cmp(improved.variance, base.variance) < 0, true);
  const b = p.map((v, i) => mul(v, abs(H[i])));
  eq("active_norm_mass", fmt(sum(b)), "91/160");
  eq("active_kkt_ratio_is_equal", fmt(div(b[0], proposal[0])), fmt(div(b[1], proposal[1])));
  eq("active_kkt_ratio", fmt(div(b[0], proposal[0])), "7/10");
  eq("inactive_zero_gradient_atoms_at_floor", proposal.slice(2).map(fmt), p.slice(2).map(v => fmt(mul(epsilon, v))));
  const proxy = proposal.map((v, i) => div(sub(v, mul(epsilon, p[i])), sub(one, epsilon)));
  eq("actual_defensive_mixture_proxy", proxy.map(fmt), ["43/60","17/60","0","0","0"]);
  eq("mixture_reconstruction", proxy.map((v, i) => fmt(add(mul(epsilon, p[i]), mul(sub(one, epsilon), v)))), proposal.map(fmt));

  const rewardProposal = ["117/368","91/184","1/40","3/80","1/8"].map(read);
  const rewardChosen = stats(rewardProposal, H);
  eq("reward_norm_proposal_remains_unbiased", fmt(rewardChosen.mean), "7/32");
  eq("reward_norm_proposal_second_moment", fmt(rewardChosen.second), "11431/20800");
  eq("reward_norm_proposal_variance", fmt(rewardChosen.variance), "166971/332800");
  eq("full_norm_proposal_variance_gain", fmt(sub(rewardChosen.variance, improved.variance)), "63/416");
  eq("reward_proposal_also_preserves_risks", rewardChosen.risks.map(fmt), ["1/10","1/10"]);
  const unscaledH = H.map(v => mul(read(4), v));
  const unscaledNorm = p.map((v, i) => mul(v, abs(unscaledH[i])));
  eq("normalization_leaves_active_proposal_ratio", unscaledNorm.slice(0,2).map(v => fmt(div(v, sum(unscaledNorm)))), b.slice(0,2).map(v => fmt(div(v, sum(b)))));

  const budgetDerivative = read("1/10"), kb = mul(price, budgetDerivative);
  const shifted = stats(proposal, H, kb);
  eq("deterministic_budget_term", fmt(kb), "9/80");
  eq("moving_budget_gradient", fmt(shifted.mean), "17/160");
  eq("moving_budget_second_moment", fmt(shifted.second), "1157/3200");
  eq("budget_shift_keeps_variance", fmt(shifted.variance), fmt(improved.variance));
  eq("wrong_centering_would_change_variance", fmt(sub(improved.second, square(shifted.mean))), "9903/25600");

  function costCase(probabilities) {
    const pp = ["1/2","1/2"].map(read), hh = [2,"-1/2"].map(read), costs = [4,1].map(read);
    const qq = probabilities.map(read), mu = dot(pp, hh);
    const second = sum(pp.map((v, i) => div(square(mul(v, hh[i])), qq[i])));
    const variance = sub(second, square(mu)), cost = dot(qq, costs);
    return { cost: fmt(cost), secondMoment: fmt(second), variance: fmt(variance),
      costSecondMoment: fmt(mul(cost, second)), costVariance: fmt(mul(cost, variance)) };
  }
  const costSqrt = costCase(["2/3","1/3"]), lowerCV = costCase(["3/4","1/4"]);
  eq("cost_sqrt_exact_metrics", costSqrt, {cost:"3",secondMoment:"27/16",variance:"9/8",costSecondMoment:"81/16",costVariance:"27/8"});
  eq("lower_cost_variance_exact_metrics", lowerCV, {cost:"13/4",secondMoment:"19/12",variance:"49/48",costSecondMoment:"247/48",costVariance:"637/192"});
  eq("cost_variance_counterexample_gap", fmt(sub(read(costSqrt.costVariance), read(lowerCV.costVariance))), "11/192");
  return { schema: "hepta.ndu.portfolio-importance-exact-checks.v1",
    scope: "One finite normalized LP and five original-law atoms; fixed candidate/proposals, exact rational sums. No RNG, model, training or wall-time speed claim.",
    checksPassed: checks.filter(v => v.pass).length, checksTotal: checks.length,
    limits, arithmetic: { countedRationalConstructions: arithmetic, maximumBits }, solverWork: solver.work,
    lp: solved, atoms: names, originalLaw: p.map(fmt), normalizedLagrangian: H.map(fmt),
    baseline: serial(base), fullGradientFloor: serial(improved), rewardOnlyProposal: serial(rewardChosen),
    movingBudget: serial(shifted), costSqrt, lowerCostVariance: lowerCV, checks };
}
