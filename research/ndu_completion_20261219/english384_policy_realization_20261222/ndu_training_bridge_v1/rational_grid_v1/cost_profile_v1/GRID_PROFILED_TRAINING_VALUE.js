"use strict";

class GridTrainingInvalid extends Error {}

/* Algebraic grid-corrected guarantee. It does not update model parameters. */
function createGridProfiledTrainingProblem(input, R, onBaseline = () => {}) {
  const {ZERO: Z, ONE: O, TWO: T, make, parseInput, cmp, add, sub,
    mul, div, square, sum, max, text} = R;
  const need = (yes, why) => { if (!yes) throw new GridTrainingInvalid(why); };
  const invariant = (yes, why) => { if (!yes) throw new Error(why); };
  function parse(value) {
    try { return parseInput(value); }
    catch (error) {
      if (error instanceof R.BudgetStop) throw error;
      throw new GridTrainingInvalid(error.message);
    }
  }
  need(input !== null && typeof input === "object" && !Array.isArray(input), "input_object");
  const allowed = ["A", "c", "k0", "l", "n", "m_lower", "m_upper", "L",
    "B_bound", "rho", "R_g", "eta_max", "tolerance", "initial_q", "limits"];
  need(Object.keys(input).every(k => allowed.includes(k)), "unknown_input_field");
  need(Array.isArray(input.A) && input.A.length >= 1 && input.A.length <= 4, "branch_count");
  const N = input.A.length;
  need(Array.isArray(input.c) && Array.isArray(input.l) &&
    input.c.length === N && input.l.length === N, "parallel_arrays");
  need(Number.isInteger(input.n) && input.n >= 1 && input.n <= 64, "batch_count");
  const A = input.A.map(parse), sampleCost = input.c.map(parse), l = input.l.map(parse);
  const k0 = parse(input.k0), mlo = parse(input.m_lower), mhi = parse(input.m_upper);
  const L = parse(input.L), normBound = parse(input.B_bound), rho = parse(input.rho);
  const Rg = parse(input.R_g), etaMax = parse(input.eta_max), tolerance = parse(input.tolerance);
  need(A.every(x => cmp(x, Z) >= 0) && sampleCost.every(x => cmp(x, Z) >= 0) &&
    l.every(x => cmp(x, Z) > 0), "coefficient_domain");
  need([k0, mlo, L, normBound, rho, Rg, etaMax, tolerance].every(x => cmp(x, Z) >= 0) &&
    cmp(mhi, mlo) >= 0, "grid_bound_domain");
  need(cmp(square(Rg), mhi) >= 0, "gradient_norm_upper_domain");
  const floorMass = sum(l);
  need(cmp(floorMass, O) < 0, "floor_mass");
  const n = make(BigInt(input.n), 1n), slack = sub(O, floorMass);
  const overheadPerSample = div(k0, n), c = sampleCost.map(x => add(x, overheadPerSample));
  need(c.every(x => cmp(x, Z) > 0), "positive_full_cost");
  const d = c.map(x => div(O, x)), B = A.map((x, i) => mul(x, c[i]));
  const D = mul(sub(n, O), mhi);
  const effective = sub(mlo, mul(mul(L, normBound), rho));
  const roundPenalty = add(mul(Rg, rho), div(mul(L, square(rho)), T));
  const linear = div(effective, n), quadratic = div(L, mul(T, square(n)));
  const kappa = div(roundPenalty, n);
  const dot = (a, b) => sum(a.map((x, i) => mul(x, b[i])));
  let q0;
  if (input.initial_q === undefined) {
    const share = div(slack, make(BigInt(N), 1n));
    q0 = l.map(x => add(x, share));
  } else {
    need(Array.isArray(input.initial_q) && input.initial_q.length === N,
      "initial_probability_shape");
    q0 = input.initial_q.map(parse);
  }
  need(cmp(sum(q0), O) === 0 && q0.every((x, i) => cmp(x, l[i]) >= 0),
    "initial_probability_feasibility");
  const publicInput = {
    A: A.map(text), c: sampleCost.map(text), k0: text(k0), l: l.map(text), n: input.n,
    m_lower: text(mlo), m_upper: text(mhi), L: text(L), B_bound: text(normBound),
    rho: text(rho), R_g: text(Rg), eta_max: text(etaMax), tolerance: text(tolerance),
    effective_c: c.map(text), effective_gradient: text(effective),
    rounding_penalty: text(roundPenalty), D: text(D)
  };
  const earlyBaseline = {q: q0.map(text), eta: "0", Psi: "0",
    decision: "no_op", evaluation: "exact_no_op",
    parameter_update_performed: false, sampling_performed: false};
  onBaseline(earlyBaseline, publicInput);
  const initialCost = dot(c, q0), initialH = div(O, initialCost);
  const initial = q0.map((x, i) => div(mul(c[i], x), initialCost));
  const baseline = {...earlyBaseline, t: initial.map(text), H: text(initialH),
    effective_C: text(initialCost),
    note: "No active-objective value is assigned to the no-op t representation."};
  onBaseline(baseline, publicInput);
  const nonpositiveEffectiveGradient = cmp(effective, Z) <= 0;
  const vertices = [], jointVertices = [];
  for (let j = 0; j < N; j += 1) {
    const probabilities = l.map((x, i) => i === j ? add(x, slack) : x);
    const cost = dot(c, probabilities), H = div(O, cost);
    const t = probabilities.map((x, i) => div(mul(c[i], x), cost));
    vertices.push(t);
    jointVertices.push([...t, Z], [...t, mul(etaMax, H)]);
  }
  function coordinates(t) {
    invariant(Array.isArray(t) && t.length === N, "profile_dimension");
    invariant(cmp(sum(t), O) === 0 && t.every(x => cmp(x, Z) > 0), "profile_positive_simplex");
    const H = dot(d, t);
    invariant(cmp(H, Z) > 0, "profile_positive_H");
    const F = add(sum(B.map((x, i) => div(x, t[i]))), div(D, H));
    const ceiling = mul(etaMax, H), curvature = mul(L, F);
    let z, branch;
    if (nonpositiveEffectiveGradient) { z = Z; branch = "nonpositive_effective_gradient"; }
    else if (cmp(curvature, Z) === 0) {
      z = ceiling; branch = cmp(L, Z) === 0 ? "zero_L_linear" : "zero_F_linear";
    } else {
      invariant(cmp(curvature, Z) > 0, "profile_nonnegative_curvature");
      const free = div(mul(effective, n), curvature);
      if (cmp(free, ceiling) >= 0) { z = ceiling; branch = "active_cap"; }
      else { z = free; branch = "interior_step"; }
    }
    return {t, H, F, z, ceiling, branch, point: [...t, z]};
  }
  function packCoordinates(v) {
    return {t: v.t.map(text), H: text(v.H), F: text(v.F), z: text(v.z),
      ceiling: text(v.ceiling), branch: v.branch, point: v.point.map(text)};
  }
  function evaluateJoint(point) {
    invariant(Array.isArray(point) && point.length === N + 1, "point_dimension");
    const t = point.slice(0, N), z = point[N], H = dot(d, t);
    invariant(cmp(sum(t), O) === 0 && t.every(x => cmp(x, Z) > 0) && cmp(H, Z) > 0,
      "positive_cost_share_simplex");
    invariant(cmp(z, Z) >= 0 && cmp(z, mul(etaMax, H)) <= 0, "joint_step_constraint");
    const q = t.map((x, i) => div(mul(d[i], x), H)), eta = div(z, H);
    invariant(cmp(sum(q), O) === 0 && q.every((x, i) => cmp(x, l[i]) >= 0),
      "inverse_probability_feasibility");
    const C = dot(c, q), S = sum(A.map((x, i) => div(x, q[i])));
    const sampleC = dot(sampleCost, q), fullCost = add(k0, mul(n, sampleC));
    invariant(cmp(fullCost, mul(n, C)) === 0, "fixed_cost_once");
    const F = add(sum(B.map((x, i) => div(x, t[i]))), div(D, H));
    invariant(cmp(F, mul(C, add(S, D))) === 0, "cost_share_objective_identity");
    const z2 = square(z);
    const Psi = sub(sub(mul(linear, z), mul(mul(quadratic, z2), F)), mul(kappa, H));
    const Delta = sub(sub(mul(eta, effective),
      mul(div(mul(L, square(eta)), mul(T, n)), add(S, D))), roundPenalty);
    invariant(cmp(Psi, div(Delta, fullCost)) === 0, "grid_training_ratio_identity");
    const gt = B.map((x, i) => sub(mul(mul(quadratic, z2),
      add(div(x, square(t[i])), div(mul(D, d[i]), square(H)))), mul(kappa, d[i])));
    const gz = sub(linear, mul(mul(mul(T, quadratic), z), F));
    return {point, t, z, q, eta, H, C, sampleC, fullCost, S, F, Psi, Delta,
      gradient: [...gt, gz]};
  }
  function packJoint(v) {
    return {point: v.point.map(text), t: v.t.map(text), z: text(v.z), q: v.q.map(text),
      eta: text(v.eta), H: text(v.H), C: text(v.C), sample_C: text(v.sampleC),
      full_cost_upper: text(v.fullCost), S: text(v.S), F: text(v.F), Psi: text(v.Psi),
      Delta: text(v.Delta), gradient: v.gradient.map(text), evaluation: "grid_active_full",
      decision: "update_proposal"};
  }
  function completeProfile(location, value) {
    invariant(cmp(value.H, location.H) === 0 && cmp(value.F, location.F) === 0 &&
      cmp(value.z, location.z) === 0, "profile_joint_value_identity");
    const gz = value.gradient[N];
    let gradient;
    if (nonpositiveEffectiveGradient) {
      invariant(cmp(value.z, Z) === 0 && cmp(gz, Z) <= 0, "lower_boundary_multiplier");
      gradient = value.gradient.slice(0, N);
    } else {
      invariant(cmp(gz, Z) >= 0 &&
        cmp(mul(gz, sub(location.ceiling, value.z)), Z) === 0, "profile_complementarity");
      gradient = value.gradient.slice(0, N).map((g, i) => add(g, mul(mul(etaMax, d[i]), gz)));
    }
    return {...value, profile_gradient: gradient, profile_branch: location.branch};
  }
  function pack(v) {
    return {...packJoint(v), evaluation: "grid_profiled_active_full",
      profile_gradient: v.profile_gradient.map(text), profile_branch: v.profile_branch};
  }
  function linearOracle(v) {
    const scores = vertices.map(x => dot(v.profile_gradient, x));
    let chosen = 0;
    for (let i = 1; i < scores.length; i += 1) if (cmp(scores[i], scores[chosen]) > 0) chosen = i;
    const gap = sub(scores[chosen], dot(v.profile_gradient, v.t));
    invariant(cmp(gap, Z) >= 0, "profile_concave_linear_gap");
    const activeUpper = add(v.Psi, gap), upper = max(Z, activeUpper);
    return {scores, chosen, gap, active_upper: activeUpper, upper};
  }
  return {N, tolerance, etaMax, initial, baseline, publicInput, vertices, jointVertices,
    coordinates, packCoordinates, evaluateJoint, packJoint, completeProfile, pack,
    linearOracle, dot, nonpositiveEffectiveGradient,
    algebraic_coefficients: {effective, roundPenalty, c, D, kappa},
    actual_parameter_rounding_verified: false, coefficient_bounds_verified: false};
}
