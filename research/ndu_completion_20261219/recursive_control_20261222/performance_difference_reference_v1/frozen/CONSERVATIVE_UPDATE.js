"use strict";
return function makeConservative(A, V) {
  const { q, add, sub, mul, div, cmp, abs, zero, one } = A;
  const max = (a, b) => cmp(a, b) >= 0 ? a : b;
  function logDifferenceUpper(a, b) {
    A.work();
    if (cmp(a, b) === 0) return { upper: zero, exact: true, reason: "equal positive E" };
    const ratio = cmp(a, b) > 0 ? div(a, b) : div(b, a);
    if (cmp(ratio, q(2)) !== 0) A.fail("UnresolvedClockLogBound", {});
    return { upper: one, exact: false,
      reason: "E ratio 2; abs(delta log E)=integral_1^2 dt/t <= 1" };
  }
  function stageProducts(model) {
    const bounds = [one]; A.work(model.N+1);
    for (let k = 0; k < model.N; k++) bounds.push(mul(bounds[k], model.stage_Ebar[k]));
    return bounds;
  }
  function signedLower(model, ell, nu) {
    const bounds = stageProducts(model); let lower = zero, running = zero, terminal = zero;
    const contributions = []; A.work(model.nodes.length);
    for (let i = 0; i < model.nodes.length; i++) {
      const e = ell[i], b = bounds[model.nodes[i].stage];
      const contribution = mul(nu[i], cmp(e, zero) >= 0 ? div(e, b) : mul(e, b));
      contributions.push(contribution); lower = add(lower, contribution);
      if (model.nodes[i].stage === model.N) terminal = add(terminal, contribution);
      else running = add(running, contribution);
    }
    return { lower, running, terminal, contributions, bounds };
  }
  function assess(old, next, C, xi, approximateNew = null) {
    const binding = V.pair(old, next);
    if (!binding.valid) return binding;
    if (C.length !== old.nodes.length || xi.length !== C.length) A.fail("CriticShape", {});
    let xiMax = zero; A.work(C.length);
    for (let i = 0; i < C.length; i++) {
      if (!V.within(C[i], A.minusFour, zero) || cmp(xi[i], zero) < 0)
        A.fail("CriticBoundDomain", { i });
      xiMax = max(xiMax, xi[i]);
    }
    const probe = approximateNew || next;
    if (approximateNew) {
      const p = V.pair(next, approximateNew); if (!p.valid) return p;
    }
    const before = V.backup(old, C), after = V.backup(probe, C);
    const estimates = [], errors = [], modelErrors = [], ell = [], detail = [];
    A.work(5*C.length);
    for (let i = 0; i < C.length; i++) {
      const o = old.nodes[i], n = next.nodes[i], p = probe.nodes[i];
      if (n.stage === next.N) {
        const estimate = sub(p.g, o.g), modelError = abs(sub(p.g, n.g));
        estimates.push(estimate); errors.push(zero); modelErrors.push(modelError);
        ell.push(sub(estimate, modelError)); detail.push([]);
        continue;
      }
      const estimate = sub(after.totals[i], before.totals[i]);
      let error = zero, modelError = zero; const parts = [];
      for (let j = 0; j < n.actions.length; j++) {
        const a = o.actions[j], b = n.actions[j], ap = p.actions[j]; A.work(1+a.branches.length);
        if (a.kind === "stop") {
          modelError = add(modelError, mul(b.prob, abs(sub(p.g, n.g))));
          parts.push({ action: a.id, critic_error: zero }); continue;
        }
        if (cmp(ap.prob, b.prob) !== 0) A.fail("ApproximateActorMismatch", { i, j });
        let expectedXi = zero;
        for (const edge of a.branches) expectedXi = add(expectedXi, mul(edge.p, xi[edge.to]));
        const actorError = mul(abs(sub(b.prob, a.prob)), mul(a.E, expectedXi));
        const Ebar = max(a.E, b.E), distance = V.tv(a, b);
        const clock = logDifferenceUpper(a.E, b.E);
        const mixedCoefficient = mul(Ebar, add(mul(mul(q(2), Ebar), distance), clock.upper));
        const mixedError = old.mode === "joint" ? mul(mul(b.prob, xiMax), mixedCoefficient) : zero;
        error = add(error, add(actorError, mixedError));
        const modelTV = V.tv(b, ap), modelClock = logDifferenceUpper(b.E, ap.E);
        const modelEbar = max(b.E, ap.E);
        const actionModelError = add(mul(mul(q(4), modelEbar), modelTV), modelClock.upper);
        modelError = add(modelError, mul(b.prob, actionModelError));
        parts.push({ action: a.id, actor_error: actorError, mixed_error: mixedError,
          mixed_coefficient: mixedCoefficient, true_law_TV: distance, clock_log_bound: clock,
          approximate_law_TV: modelTV, model_error: actionModelError });
      }
      estimates.push(estimate); errors.push(error); modelErrors.push(modelError);
      ell.push(sub(sub(estimate, error), modelError)); detail.push(parts);
    }
    const nu = V.physical(next), bound = signedLower(next, ell, nu);
    let pointwise = true, somePositive = false; A.work(ell.length);
    for (let i = 0; i < ell.length; i++) if (cmp(nu[i], zero) > 0) {
      if (cmp(ell[i], zero) < 0) pointwise = false;
      if (cmp(ell[i], zero) > 0) somePositive = true;
    }
    const sign = cmp(bound.lower, zero);
    return { status: sign > 0 ? "GuaranteedImprovement" :
        sign === 0 ? "CertifiedNondecrease" : "NotCertified",
      completed: true, critic_error_source: "fixed declared bound; independently checked by harness",
      physical_occupancy_source: "new true finite model; no value-of-new-policy input",
      estimates, errors, modelErrors, ell, detail, nu, ...bound,
      local_nonnegative_gate: pointwise, local_strict_gate: pointwise && somePositive };
  }
  return Object.freeze({ assess, signedLower, logDifferenceUpper });
};
