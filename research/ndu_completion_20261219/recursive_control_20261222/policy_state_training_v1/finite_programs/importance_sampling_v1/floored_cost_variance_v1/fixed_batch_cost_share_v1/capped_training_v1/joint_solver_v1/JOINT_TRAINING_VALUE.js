"use strict";

class JointTrainingInvalid extends Error {}

/* Uses the caller's one bounded arithmetic meter. No solve is run here. */
function createJointTrainingProblem(input, R, onBaseline = () => {}) {
  const {ZERO: Z, ONE: O, TWO: T, make, parseInput, cmp, add, sub,
    mul, div, square, sum, text} = R;
  const requireInput = (yes, why) => { if (!yes) throw new JointTrainingInvalid(why); };
  const invariant = (yes, why) => { if (!yes) throw new Error(why); };
  function parse(value) {
    try { return parseInput(value); }
    catch (error) {
      if (error instanceof R.BudgetStop) throw error;
      throw new JointTrainingInvalid(error.message);
    }
  }
  requireInput(input !== null && typeof input === "object" && !Array.isArray(input),
    "input_object");
  const allowed = ["A", "c", "l", "n", "m_lower", "m_upper", "L", "eta_max",
    "tolerance", "initial_q", "initial_eta", "limits"];
  requireInput(Object.keys(input).every(k => allowed.includes(k)), "unknown_input_field");
  requireInput(Array.isArray(input.A) && input.A.length >= 1 && input.A.length <= 4,
    "branch_count");
  const N = input.A.length;
  requireInput(Array.isArray(input.c) && Array.isArray(input.l) &&
    input.c.length === N && input.l.length === N, "parallel_arrays");
  requireInput(Number.isInteger(input.n) && input.n >= 1 && input.n <= 64, "batch_count");
  const A = input.A.map(parse), c = input.c.map(parse), l = input.l.map(parse);
  const mlo = parse(input.m_lower), mhi = parse(input.m_upper);
  const L = parse(input.L), etaMax = parse(input.eta_max), tolerance = parse(input.tolerance);
  requireInput(A.every(x => cmp(x, Z) >= 0) && c.every(x => cmp(x, Z) > 0) &&
    l.every(x => cmp(x, Z) > 0), "coefficient_domain");
  requireInput(cmp(mlo, Z) >= 0 && cmp(mhi, mlo) >= 0 && cmp(L, Z) > 0 &&
    cmp(etaMax, Z) >= 0 && cmp(tolerance, Z) >= 0, "training_bound_domain");
  const floorMass = sum(l);
  requireInput(cmp(floorMass, O) < 0, "floor_mass");
  const slack = sub(O, floorMass), n = make(BigInt(input.n), 1n);
  const D = mul(sub(n, O), mhi), B = A.map((x, i) => mul(x, c[i]));
  const d = c.map(x => div(O, x));
  const linear = div(mlo, n), quadratic = div(L, mul(T, square(n)));
  const dot = (a, b) => sum(a.map((x, i) => mul(x, b[i])));
  let q0;
  if (input.initial_q === undefined) {
    const share = div(slack, make(BigInt(N), 1n));
    q0 = l.map(x => add(x, share));
  } else {
    requireInput(Array.isArray(input.initial_q) && input.initial_q.length === N,
      "initial_probability_shape");
    q0 = input.initial_q.map(parse);
  }
  requireInput(cmp(sum(q0), O) === 0 && q0.every((x, i) => cmp(x, l[i]) >= 0),
    "initial_probability_feasibility");
  const eta0 = input.initial_eta === undefined ? Z : parse(input.initial_eta);
  requireInput(cmp(eta0, Z) >= 0 && cmp(eta0, etaMax) <= 0, "initial_step_feasibility");
  const publicInput = {A: A.map(text), c: c.map(text), l: l.map(text), n: input.n,
    m_lower: text(mlo), m_upper: text(mhi), L: text(L), eta_max: text(etaMax),
    tolerance: text(tolerance), D: text(D)};
  onBaseline({q: q0.map(text), eta: "0", Psi: "0",
    evaluation: "feasible_probability_zero_step"}, publicInput);
  const C0 = dot(c, q0), H0 = div(O, C0);
  const t0 = q0.map((x, i) => div(mul(c[i], x), C0));
  const initial = [...t0, mul(eta0, H0)];
  const baseline = {
    point: [...t0, Z].map(text), t: t0.map(text), z: "0",
    q: q0.map(text), eta: "0", H: text(H0), C: text(C0), Psi: "0",
    evaluation: "zero_step_identity"
  };
  onBaseline(baseline, publicInput);
  const vertices = [];
  const vertexDescriptions = [];
  for (let j = 0; j < N; j += 1) {
    const qj = l.map((x, i) => i === j ? add(x, slack) : x);
    const Cj = dot(c, qj), Hj = div(O, Cj);
    const tj = qj.map((x, i) => div(mul(c[i], x), Cj));
    vertices.push([...tj, Z], [...tj, mul(etaMax, Hj)]);
    vertexDescriptions.push({branch: j, level: "lower"}, {branch: j, level: "upper"});
  }

  function evaluate(point) {
    invariant(Array.isArray(point) && point.length === N + 1, "point_dimension");
    const t = point.slice(0, N), z = point[N];
    invariant(cmp(sum(t), O) === 0 && t.every(x => cmp(x, Z) > 0),
      "positive_cost_share_simplex");
    const H = dot(d, t);
    invariant(cmp(H, Z) > 0 && cmp(z, Z) >= 0 && cmp(z, mul(etaMax, H)) <= 0,
      "joint_step_constraint");
    const q = t.map((x, i) => div(mul(d[i], x), H));
    const eta = div(z, H);
    invariant(cmp(sum(q), O) === 0 && q.every((x, i) => cmp(x, l[i]) >= 0) &&
      cmp(eta, Z) >= 0 && cmp(eta, etaMax) <= 0, "inverse_probability_and_step");
    const C = dot(c, q), S = sum(A.map((x, i) => div(x, q[i])));
    const F = add(sum(B.map((x, i) => div(x, t[i]))), div(D, H));
    invariant(cmp(F, mul(C, add(S, D))) === 0, "cost_share_objective_identity");
    const z2 = square(z);
    const Psi = sub(mul(linear, z), mul(mul(quadratic, z2), F));
    const Delta = sub(mul(eta, mlo),
      mul(div(mul(L, square(eta)), mul(T, n)), add(S, D)));
    invariant(cmp(Psi, div(Delta, mul(n, C))) === 0, "training_ratio_identity");
    const gt = B.map((x, i) => mul(mul(quadratic, z2),
      add(div(x, square(t[i])), div(mul(D, d[i]), square(H)))));
    const gz = sub(linear, mul(mul(mul(T, quadratic), z), F));
    return {point, t, z, q, eta, H, C, S, F, Psi, Delta, gradient: [...gt, gz]};
  }

  function pack(value) {
    return {
      point: value.point.map(text), t: value.t.map(text), z: text(value.z),
      q: value.q.map(text), eta: text(value.eta), H: text(value.H),
      C: text(value.C), S: text(value.S), F: text(value.F), Psi: text(value.Psi),
      Delta: text(value.Delta), gradient: value.gradient.map(text), evaluation: "full"
    };
  }
  function linearOracle(value) {
    const scores = vertices.map(x => dot(value.gradient, x));
    let chosen = 0;
    for (let i = 1; i < scores.length; i += 1) {
      if (cmp(scores[i], scores[chosen]) > 0) chosen = i;
    }
    const gap = sub(scores[chosen], dot(value.gradient, value.point));
    invariant(cmp(gap, Z) >= 0, "concave_linear_gap");
    const upper = add(value.Psi, gap);
    invariant(cmp(upper, Z) >= 0, "zero_step_implies_nonnegative_upper");
    return {scores, chosen, gap, upper};
  }
  return {
    N, n, tolerance, etaMax, initial, baseline, publicInput,
    vertices, vertexDescriptions, evaluate, pack, linearOracle, dot
  };
}
