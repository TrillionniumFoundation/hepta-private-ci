"use strict";

/* Independent q/eta-value model, using only verification arithmetic. */
function createGridCheckModel(V, input) {
  const {q, read, add, sub, mul, div, cmp, sum, dot, text} = V;
  const Z = q(0n), O = q(1n), T = q(2n), N = input.A.length;
  const A = input.A.map(read), sample = input.c.map(read), l = input.l.map(read);
  const n = q(BigInt(input.n)), k0 = read(input.k0), mlo = read(input.m_lower);
  const mhi = read(input.m_upper), L = read(input.L), Bbound = read(input.B_bound);
  const rho = read(input.rho), Rg = read(input.R_g), cap = read(input.eta_max);
  const c = sample.map(x => add(x, div(k0, n))), d = c.map(x => div(O, x));
  const D = mul(sub(n, O), mhi), r = sub(mlo, mul(mul(L, Bbound), rho));
  const C0 = add(mul(Rg, rho), div(mul(L, mul(rho, rho)), T));
  const slack = sub(O, sum(l)), vertices = [], jointVertices = [];
  function tFromQ(prob) {
    const C = dot(c, prob);
    return prob.map((x, i) => div(mul(c[i], x), C));
  }
  const initialQ = input.initial_q === undefined ?
    l.map(x => add(x, div(slack, q(BigInt(N))))) : input.initial_q.map(read);
  for (let j = 0; j < N; j += 1) {
    const prob = l.map((x, i) => i === j ? add(x, slack) : x);
    const t = tFromQ(prob), H = dot(d, t);
    vertices.push(t);
    jointVertices.push([...t, Z], [...t, mul(cap, H)]);
  }
  function location(t) {
    const H = dot(d, t), prob = t.map((x, i) => div(x, mul(c[i], H)));
    const S = sum(A.map((x, i) => div(x, prob[i])));
    const curvature = mul(L, add(S, D));
    let eta, branch;
    if (cmp(r, Z) <= 0) { eta = Z; branch = "nonpositive_effective_gradient"; }
    else if (cmp(curvature, Z) === 0) {
      eta = cap; branch = cmp(L, Z) === 0 ? "zero_L_linear" : "zero_F_linear";
    } else {
      const free = div(mul(n, r), curvature);
      if (cmp(free, cap) >= 0) { eta = cap; branch = "active_cap"; }
      else { eta = free; branch = "interior_step"; }
    }
    return {point: [...t, mul(eta, H)], branch};
  }
  function assess(point) {
    const t = point.slice(0, N), z = point[N], H = dot(d, t);
    const prob = t.map((x, i) => div(x, mul(c[i], H))), eta = div(z, H);
    const C = dot(c, prob), sampleC = dot(sample, prob);
    const fullCost = add(k0, mul(n, sampleC)), S = sum(A.map((x, i) => div(x, prob[i])));
    const ideal = sub(mul(eta, mlo),
      div(mul(mul(L, mul(eta, eta)), add(S, D)), mul(T, n)));
    const gridError = add(mul(add(Rg, mul(mul(L, eta), Bbound)), rho),
      div(mul(L, mul(rho, rho)), T));
    const Delta = sub(ideal, gridError), Psi = div(Delta, fullCost);
    const F = mul(C, add(S, D)), b = div(L, mul(T, mul(n, n))), kappa = div(C0, n);
    const gt = t.map((x, i) => sub(mul(mul(b, mul(z, z)),
      add(div(mul(A[i], c[i]), mul(x, x)), div(mul(D, d[i]), mul(H, H)))),
      mul(kappa, d[i])));
    const gz = sub(div(r, n), mul(mul(mul(T, b), z), F));
    const gradient = [...gt, gz];
    const profileGradient = cmp(r, Z) <= 0 ? gt :
      gt.map((g, i) => add(g, mul(mul(cap, d[i]), gz)));
    const scores = vertices.map(v => dot(profileGradient, v));
    let chosen = 0;
    for (let i = 1; i < N; i += 1) if (cmp(scores[i], scores[chosen]) > 0) chosen = i;
    const gap = sub(scores[chosen], dot(profileGradient, t)), activeUpper = add(Psi, gap);
    const upper = cmp(activeUpper, Z) < 0 ? Z : activeUpper;
    const jointScores = jointVertices.map(v => dot(gradient, v));
    let jointChosen = 0;
    for (let i = 1; i < jointScores.length; i += 1) {
      if (cmp(jointScores[i], jointScores[jointChosen]) > 0) jointChosen = i;
    }
    const jointGap = sub(jointScores[jointChosen], dot(gradient, point));
    return {point, t, z, H, prob, eta, C, sampleC, fullCost, S, F, ideal, gridError,
      Delta, Psi, gradient, profileGradient, scores, chosen, gap, activeUpper, upper, jointGap};
  }
  function profile(t) {
    const loc = location(t);
    return {...assess(loc.point), branch: loc.branch};
  }
  function expectedPublicInput() {
    return {A: A.map(text), c: sample.map(text), k0: text(k0), l: l.map(text), n: input.n,
      m_lower: text(mlo), m_upper: text(mhi), L: text(L), B_bound: text(Bbound),
      rho: text(rho), R_g: text(Rg), eta_max: text(cap), tolerance: text(read(input.tolerance)),
      effective_c: c.map(text), effective_gradient: text(r), rounding_penalty: text(C0), D: text(D)};
  }
  return {N, n, c, sample, l, A, D, r, C0, cap, L, Rg, mhi, initialQ,
    vertices, jointVertices, tFromQ, location, assess, profile, expectedPublicInput};
}
