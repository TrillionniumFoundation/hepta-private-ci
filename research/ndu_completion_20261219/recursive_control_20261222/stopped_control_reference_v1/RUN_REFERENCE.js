"use strict";
return (function stoppedControlReferenceV1() {
  const LIMITS = { operations: 20000, gcdSteps: 200000, bits: 4096, paths: 81, expTerms: 24 };
  const work = { operations: 0, gcdSteps: 0, maxBits: 0, enumeratedPaths: 0, expCalls: 0 };
  const checks = [];
  const cases = {};
  const abs = x => x < 0n ? -x : x;
  function bounded(x) {
    const bits = abs(x).toString(2).length;
    work.maxBits = Math.max(work.maxBits, bits);
    if (bits > LIMITS.bits) throw Error("integer bit budget");
    return x;
  }
  function gcd(a, b) {
    a = abs(a); b = abs(b);
    while (b) {
      if (++work.gcdSteps > LIMITS.gcdSteps) throw Error("gcd work budget");
      const next = a % b; a = b; b = next;
    }
    return a;
  }
  function q(n, d = 1n) {
    if (++work.operations > LIMITS.operations) throw Error("rational work budget");
    bounded(n); bounded(d);
    if (!d) throw Error("zero denominator");
    if (d < 0n) { n = -n; d = -d; }
    const g = gcd(n, d);
    return { n: n / g, d: d / g };
  }
  const add = (a, b) => q(a.n * b.d + b.n * a.d, a.d * b.d);
  const neg = a => q(-a.n, a.d);
  const sub = (a, b) => add(a, neg(b));
  const mul = (a, b) => q(a.n * b.n, a.d * b.d);
  const div = (a, b) => q(a.n * b.d, a.d * b.n);
  const cmp = (a, b) => {
    const diff = bounded(a.n * b.d - b.n * a.d);
    return diff < 0n ? -1 : diff > 0n ? 1 : 0;
  };
  const show = a => a.n.toString() + "/" + a.d.toString();
  function check(name, pass) {
    checks.push({ name, pass: !!pass });
    if (!pass) throw Error(name);
  }
  function expInterval(x) {
    check("exp input in [0,1] #" + work.expCalls, x.n >= 0n && cmp(x, q(1n)) <= 0);
    work.expCalls++;
    let term = q(1n), sum = q(1n);
    for (let k = 1; k <= LIMITS.expTerms; k++) {
      term = div(mul(term, x), q(BigInt(k)));
      sum = add(sum, term);
    }
    // Positive series: after term N+1 each ratio is at most x/(N+2).
    const next = div(mul(term, x), q(BigInt(LIMITS.expTerms + 1)));
    const ratio = div(x, q(BigInt(LIMITS.expTerms + 2)));
    const tail = div(next, sub(q(1n), ratio));
    return { lo: sum, hi: add(sum, tail) };
  }
  try {
    // A: deterministic forward path exits D at t=1 before T=2.
    const x0 = q(0n), upper = q(1n), drift = q(1n), horizon = q(2n);
    const hit = div(sub(upper, x0), drift);
    const tauA = cmp(hit, horizon) < 0 ? hit : horizon;
    const payoffA = q(-1n), initialA = q(-2n), boundaryA = sub(q(-2n), payoffA);
    const residualIntegralA = q(0n), directGapA = sub(initialA, payoffA);
    const identityA = sub(boundaryA, residualIntegralA);
    check("A spatial exit before horizon", cmp(tauA, q(1n)) === 0 && cmp(tauA, horizon) < 0);
    check("A retained boundary reproduces direct gap", cmp(identityA, directGapA) === 0);
    check("A boundary deletion is detected", cmp(neg(residualIntegralA), directGapA) !== 0);
    check("A zero residual cannot establish upper bound", cmp(initialA, payoffA) < 0 && cmp(boundaryA, q(0n)) < 0);
    cases.A = { tau: show(tauA), trueValue: show(payoffA), directGap: show(directGapA), retainedBoundary: show(boundaryA) };

    // B: X=0 stays inside D; the terminal-time face supplies the trace.
    const tauB = q(1n), payoffB = q(-1n), initialB = q(-2n);
    const terminalB = sub(tauB, q(2n)), boundaryB = sub(terminalB, payoffB);
    const residualIntegralB = mul(q(1n), tauB), directGapB = sub(initialB, payoffB);
    check("B time-face trace equals payoff", cmp(boundaryB, q(0n)) === 0);
    check("B negative residual integral has correct sign", cmp(sub(boundaryB, residualIntegralB), directGapB) === 0);
    check("B positive residual sign is rejected", cmp(add(boundaryB, residualIntegralB), directGapB) !== 0);
    cases.B = { tau: show(tauB), directGap: show(directGapB), boundary: show(boundaryB), residualIntegral: show(residualIntegralB) };

    // C: four time intervals, a in {0,1/2,1}; continuous budget is 1/2.
    // X_T<=1/2 gives an independent continuous upper bound, attained on the grid.
    const budget = q(1n, 2n), dt = q(1n, 4n), relaxedInitial = q(-1n);
    let feasibleCount = 0, best = null, witnessCode = null, identityFailures = 0;
    for (let code = 0; code < LIMITS.paths; code++) {
      let digits = code, x = q(0n), accumulatedResidual = q(0n);
      for (let i = 0; i < 4; i++) {
        const a = q(BigInt(digits % 3), 2n); digits = Math.floor(digits / 3);
        x = add(x, mul(a, dt));
        accumulatedResidual = add(accumulatedResidual, mul(sub(a, q(1n)), dt));
      }
      if (digits !== 0) throw Error("control enumeration range");
      work.enumeratedPaths++;
      const value = sub(x, q(2n)), directGap = sub(relaxedInitial, value);
      if (cmp(directGap, neg(accumulatedResidual)) !== 0) identityFailures++;
      if (cmp(x, budget) <= 0) {
        feasibleCount++;
        if (best === null || cmp(value, best) > 0) { best = value; witnessCode = code; }
      }
    }
    const continuousUpper = sub(budget, q(2n));
    const constantHalfValue = sub(mul(q(1n, 2n), q(1n)), q(2n));
    const greedyConsumption = mul(q(1n), q(1n));
    check("C exactly 81 local control paths", work.enumeratedPaths === 81);
    check("C all 81 residual identities", identityFailures === 0);
    check("C feasible grid reaches continuous upper bound", best !== null && cmp(best, continuousUpper) === 0 && cmp(constantHalfValue, continuousUpper) === 0);
    check("C pointwise greedy selector is globally inadmissible", cmp(greedyConsumption, budget) > 0);
    check("C strict relaxation gap is one half", cmp(sub(relaxedInitial, best), q(1n, 2n)) === 0);
    cases.C = { paths: work.enumeratedPaths, feasiblePaths: feasibleCount, bestValue: show(best), witnessCode, continuousUpper: show(continuousUpper), greedyConsumption: show(greedyConsumption), budget: show(budget), relaxationGap: show(sub(relaxedInitial, best)) };

    // D: exact two-atom law of a Brownian stopping event; no random sampling.
    const half = q(1n, 2n), etau = add(mul(half, half), mul(half, q(1n)));
    const ehalf = expInterval(half), eone = expInterval(q(1n)), emean = expInterval(etau);
    const expected = { lo: mul(half, add(ehalf.lo, eone.lo)), hi: mul(half, add(ehalf.hi, eone.hi)) };
    const strictGapLower = sub(expected.lo, emean.hi), uniformGapLower = sub(eone.lo, expected.hi);
    check("D expected stopping time equals three quarters", cmp(etau, q(3n, 4n)) === 0);
    check("D mean-time exponential bound fails with positive rational margin", cmp(strictGapLower, q(0n)) > 0);
    check("D uniform-horizon exponential bound holds with positive rational margin", cmp(uniformGapLower, q(0n)) > 0);
    cases.D = { meanTime: show(etau), expectedGammaInterval: [show(expected.lo), show(expected.hi)], wrongMeanTimeInterval: [show(emean.lo), show(emean.hi)], strictGapLower: show(strictGapLower), uniformGapLower: show(uniformGapLower) };
    return { schema: "ndu.stopped-control.reference.actual.v1", complete: true, firstError: null, limits: LIMITS, work, checks, cases, scope: "four mathematical counterexamples; 81 finite-control paths; exact rational series enclosures; no model, solver, HIA or production execution" };
  } catch (err) {
    return { schema: "ndu.stopped-control.reference.actual.v1", complete: false, firstError: String(err && err.message || err), limits: LIMITS, work, checks, cases };
  }
})();
