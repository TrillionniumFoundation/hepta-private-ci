"use strict";

// Exact finite reference for an explicit stochastic-rounding training profile.
// Run: node quantized_encoder_reference.cjs
// This executes no Encoder, model forward, optimizer, native backend or network.
function runQuantizedEncoderReference() {
  const meter = { rationalOperations: 0, gcdSteps: 0, maxIntegerBits: 0, branchValues: 0, checks: 0 };
  const need = (condition, reason) => { if (!condition) throw new Error(reason); };
  function bound(x) {
    const bits = (x < 0n ? -x : x).toString(2).length;
    meter.maxIntegerBits = Math.max(meter.maxIntegerBits, bits);
    need(bits <= 2048, "integer bit cap");
    return x;
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a;
    while (b !== 0n) {
      need(++meter.gcdSteps <= 2000000, "GCD step cap");
      [a, b] = [b, a % b];
    }
    return a;
  }
  class Q {
    constructor(n, d = 1n) {
      need(++meter.rationalOperations <= 200000, "rational operation cap");
      if (typeof n === "number") { need(Number.isSafeInteger(n), "exact numerator"); n = BigInt(n); }
      if (typeof d === "number") { need(Number.isSafeInteger(d), "exact denominator"); d = BigInt(d); }
      need(d !== 0n, "nonzero denominator");
      bound(n); bound(d);
      if (d < 0n) { n = -n; d = -d; }
      const g = gcd(n, d);
      this.n = n / g; this.d = d / g;
    }
    add(b) { return new Q(bound(this.n * b.d + b.n * this.d), bound(this.d * b.d)); }
    neg() { return new Q(-this.n, this.d); }
    sub(b) { return this.add(b.neg()); }
    mul(b) { return new Q(bound(this.n * b.n), bound(this.d * b.d)); }
    div(b) { return new Q(bound(this.n * b.d), bound(this.d * b.n)); }
    cmp(b) { const d = bound(this.n * b.d - b.n * this.d); return d < 0n ? -1 : d > 0n ? 1 : 0; }
    abs() { return this.n < 0n ? this.neg() : this; }
    eq(b) { return this.n === b.n && this.d === b.d; }
    text() { return this.n.toString() + "/" + this.d.toString(); }
  }
  const q = (n, d = 1) => new Q(n, d), zero = q(0), one = q(1), four = q(4);
  const check = (condition, reason) => { ++meter.checks; need(condition, reason); };
  const sum = xs => xs.reduce((a, b) => a.add(b), zero);
  const min = (a, b) => a.cmp(b) <= 0 ? a : b;
  const max = (a, b) => a.cmp(b) >= 0 ? a : b;
  const domain = x => { need(x.cmp(q(-4)) >= 0 && x.cmp(zero) <= 0, "NDU profile domain"); return x; };
  function phi(E, m) { domain(m); return domain(four.mul(E).mul(m).div(four.add(one.sub(E).mul(m)))); }
  function chi(E, m) { const d = four.add(one.sub(E).mul(domain(m))); return q(16).mul(E).div(d.mul(d)); }

  // Forward dual arithmetic is independent of the paired-difference/adjoint code.
  const dual = (v, d = zero) => ({ v, d });
  const da = (a, b) => dual(a.v.add(b.v), a.d.add(b.d));
  const dn = a => dual(a.v.neg(), a.d.neg());
  const ds = (a, b) => da(a, dn(b));
  const dm = (a, b) => dual(a.v.mul(b.v), a.d.mul(b.v).add(a.v.mul(b.d)));
  const dd = (a, b) => dual(a.v.div(b.v), a.d.mul(b.v).sub(a.v.mul(b.d)).div(b.v.mul(b.v)));
  function dp(E, m) {
    domain(m.v);
    const result = dd(dm(dual(four.mul(E)), m), da(dual(four), dm(dual(one.sub(E)), m)));
    domain(result.v);
    return result;
  }
  function bits(mask, width) { return Array.from({ length: width }, (_, i) => (mask >> i) & 1); }
  function value(kind, b) {
    need(++meter.branchValues <= 20000, "branch-value cap");
    const [a, c, d, e] = b;
    const out = kind === "A"
      ? q(-2).add(q(2 * a - c + 3 * d + e + a * c - d * e, 16))
      : q(-5, 2).add(q(3 * a - c + 2 * d - 2 * e, 16)).add(q(a * d - 2 * c * e, 32));
    return domain(out);
  }
  function meanDual(probabilities, kind) {
    let out = dual(zero);
    for (let mask = 0; mask < 16; ++mask) {
      const b = bits(mask, 4);
      let mass = dual(one);
      for (let i = 0; i < 4; ++i) mass = dm(mass, b[i] ? probabilities[i] : ds(dual(one), probabilities[i]));
      out = da(out, dm(mass, dual(value(kind, b))));
    }
    return out;
  }
  function pairedDistribution(p, slopes, kind, rho) {
    check(sum(rho).eq(one) && rho.every(x => x.cmp(zero) > 0), "positive coordinate probabilities");
    let expectation = zero, second = zero;
    const coordinate = [], lipschitz = [];
    for (let i = 0; i < 4; ++i) {
      let derivative = zero, maxDifference = zero;
      const others = [0, 1, 2, 3].filter(j => j !== i);
      for (let mask = 0; mask < 8; ++mask) {
        const b = [0, 0, 0, 0], sampled = bits(mask, 3);
        let mass = one;
        for (let k = 0; k < 3; ++k) {
          const j = others[k]; b[j] = sampled[k];
          mass = mass.mul(b[j] ? p[j] : one.sub(p[j]));
        }
        b[i] = 0; const f0 = value(kind, b);
        b[i] = 1; const f1 = value(kind, b);
        const difference = f1.sub(f0);
        maxDifference = max(maxDifference, difference.abs());
        const term = difference.mul(slopes[i]); // All four grid spacings are one.
        derivative = derivative.add(mass.mul(term));
        const estimator = term.div(rho[i]), jointMass = rho[i].mul(mass);
        expectation = expectation.add(jointMass.mul(estimator));
        second = second.add(jointMass.mul(estimator.mul(estimator)));
      }
      coordinate.push(derivative); lipschitz.push(maxDifference);
    }
    check(expectation.eq(sum(coordinate)), "coordinate-sampled paired mean equals full derivative");
    const variance = second.sub(expectation.mul(expectation));
    check(variance.cmp(zero) >= 0, "nonnegative exact conditional variance");
    return { expectation, variance, coordinate, lipschitz };
  }
  const bases = [q(1, 16), q(3, 8), q(5, 8), q(15, 16)];
  const slopes = [q(1), q(-2), q(1, 2), q(3, 2)];
  const uniform = [q(1, 4), q(1, 4), q(1, 4), q(1, 4)];
  const nonuniform = [q(1, 8), q(1, 4), q(1, 8), q(1, 2)];
  function rnBit(p) {
    need(p.cmp(zero) >= 0 && p.cmp(one) <= 0, "unit grid cell");
    // At the only half-way tie, integer zero is the even neighbor.
    return p.cmp(q(1, 2)) > 0 ? 1 : 0;
  }
  const graphCases = [], internal = [];
  for (const theta of [q(-1, 100), zero, q(1, 100)]) {
    const td = dual(theta, one);
    const probabilities = bases.map((base, i) => da(dual(base), dm(dual(slopes[i]), td)));
    const p = probabilities.map(x => x.v);
    check(p.every(x => x.cmp(zero) > 0 && x.cmp(one) < 0), "fixed open grid cells");
    const means = ["A", "B"].map(kind => meanDual(probabilities, kind));
    const children = [dp(q(2), means[0]), dp(q(3), means[1])];
    const route = da(dual(q(1, 4)), dm(dual(q(1, 10)), td));
    const cost = ds(dual(q(-1, 32)), dm(dual(q(1, 64)), td));
    const rootMean = da(da(dm(route, children[0]), dm(ds(dual(one), route), children[1])), cost);
    const root = dp(q(2), rootMean), rootChi = chi(q(2), rootMean.v);
    const paired = ["A", "B"].map(kind => pairedDistribution(p, slopes, kind, uniform));
    const reweighted = ["A", "B"].map(kind => pairedDistribution(p, slopes, kind, nonuniform));
    for (let j = 0; j < 2; ++j) {
      check(means[j].d.eq(paired[j].expectation), "paired local derivative versus independent dual");
      check(paired[j].expectation.eq(reweighted[j].expectation), "coordinate law leaves gradient unchanged");
    }
    const childLocal = paired.map((x, j) => chi(q(j + 2), means[j].v).mul(x.expectation));
    const mu = [rootChi.mul(route.v), rootChi.mul(one.sub(route.v))];
    const direct = rootChi.mul(route.d.mul(children[0].v.sub(children[1].v)).add(cost.d));
    const adjoint = direct.add(mu[0].mul(childLocal[0])).add(mu[1].mul(childLocal[1]));
    check(root.d.eq(adjoint), "global shared-parameter recursive adjoint versus dual");
    const probabilityOnly = direct.add(route.v.mul(childLocal[0])).add(one.sub(route.v).mul(childLocal[1]));
    check(!root.d.eq(probabilityOnly), "ordinary occupancy loses NDU chain factors");
    const rounded = p.map(rnBit);
    const rnChildren = [phi(q(2), value("A", rounded)), phi(q(3), value("B", rounded))];
    const rnRoot = phi(q(2), route.v.mul(rnChildren[0]).add(one.sub(route.v).mul(rnChildren[1])).add(cost.v));
    const localBounds = paired.map((x, j) => q(j + 2).mul(sum(
      x.lipschitz.map((L, i) => L.mul(min(p[i], one.sub(p[i])))))));
    const epsilon = q(2).mul(route.v.mul(localBounds[0]).add(one.sub(route.v).mul(localBounds[1])));
    check(root.v.sub(rnRoot).abs().cmp(epsilon) <= 0, "two-level SR/RNE defect propagation");
    internal.push({ theta, sr: root.v, rn: rnRoot, epsilon });
    graphCases.push({
      theta: theta.text(), srValue: root.v.text(), rnValue: rnRoot.text(),
      exactGradient: root.d.text(), pairedAdjoint: adjoint.text(),
      probabilityOnlyIncorrect: probabilityOnly.text(), deploymentErrorBound: epsilon.text(),
      uniformConditionalVariances: paired.map(x => x.variance.text()),
      nonuniformConditionalVariances: reweighted.map(x => x.variance.text())
    });
  }
  for (const before of internal) for (const after of internal) {
    const lower = after.sr.sub(before.sr).sub(after.epsilon).sub(before.epsilon);
    check(after.rn.sub(before.rn).cmp(lower) >= 0, "two-model deployment improvement lower bound");
  }
  function deployment(theta) {
    const p1 = q(49, 100).add(theta), p2 = q(1, 10).add(theta);
    const mean = q(-3).sub(p1).add(q(-4).add(q(4).mul(p2))).div(q(2));
    const rnMean = q(rnBit(p1) ? -4 : -3).add(q(rnBit(p2) ? 0 : -4)).div(q(2));
    const sr = phi(q(2), mean), rn = phi(q(2), rnMean);
    const epsilon = min(p1, one.sub(p1)).add(q(4).mul(min(p2, one.sub(p2))));
    check(sr.sub(rn).abs().cmp(epsilon) <= 0, "counterexample mode-gap bound");
    return { mean, sr, rn, epsilon };
  }
  const before = deployment(zero), after = deployment(q(1, 50));
  const srGain = after.sr.sub(before.sr), rnGain = after.rn.sub(before.rn);
  check(before.mean.eq(q(-709, 200)) && after.mean.eq(q(-703, 200)), "counterexample exact conditional means");
  check(srGain.eq(q(12800, 756009)) && srGain.cmp(zero) > 0, "stochastic objective strictly improves");
  check(rnGain.eq(q(-4, 15)) && rnGain.cmp(zero) < 0, "deterministic deployment strictly degrades");
  const lower = srGain.sub(before.epsilon).sub(after.epsilon);
  check(rnGain.cmp(lower) >= 0 && lower.cmp(zero) < 0, "mode-aware rule rejects unsupported positive claim");
  check(phi(q(2), q(-2)).eq(q(-8, 3)), "risk after conditional expectation");
  check(phi(q(2), q(-4)).add(phi(q(2), zero)).div(q(2)).eq(q(-2)), "expectation after risk is different");
  return {
    schema: "hepta.ndu.quantized-encoder-exact-reference.v1",
    complete: true, profile: "real-arithmetic finite causal DAG; explicit Bernoulli SR and RNE comparison",
    graphCases, deploymentCounterexample: {
      thetaBefore: "0/1", thetaAfter: "1/50", srGain: srGain.text(), rnGain: rnGain.text(),
      beforeErrorBound: before.epsilon.text(), afterErrorBound: after.epsilon.text(),
      deterministicGainLowerBound: lower.text()
    }, meter,
    actualModelForwards: 0, optimizerSteps: 0, nativeExecutions: 0, networkRequests: 0,
    scope: "Exact finite mathematical reference; no learned critic, sampled-adjoint unbiasedness claim, finite-bit implementation proof, model quality or runtime speedup claim."
  };
}

if (typeof module !== "undefined") {
  module.exports = { runQuantizedEncoderReference };
  if (require.main === module) process.stdout.write(JSON.stringify(runQuantizedEncoderReference(), null, 2) + "\n");
}
