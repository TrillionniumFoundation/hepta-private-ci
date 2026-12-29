"use strict";

// Exact rational reference for clock credit and the fixed-policy DAG estimator.
// The arithmetic helpers are copied from riccati_coin_reference.cjs; that
// reference is never loaded or executed by this program.
const LIMITS = Object.freeze({
  q: 100000, integer: 2000000, integerCompare: 2000000, gcd: 1000000,
  structure: 20000, checks: 10000, callbacks: 0, bits: 8192,
  recordBytes: 65536, outputBytes: 262144, millis: 10000
});
const INPUTS = {
  clockE: ["1", "2", "4"], clockP: ["0", "1/4", "1/2", "1"],
  theta: ["-1/2", "0", "1/2"], leafCaps: [0, 1, 8, 64, 256],
  nodes: [
    { id: "root", E: ["3/2", "1/4"], p: ["1/2", "1/8"], children: [1, 2] },
    { id: "left", E: ["2", "1/2"], p: ["1/3", "1/10"], children: [3, 4] },
    { id: "right", E: ["5/4", "1/5"], p: ["3/5", "-1/8"], children: [4, 5] },
    { id: "leaf_a", g: ["-3", "1/8"] },
    { id: "leaf_b", g: ["-1", "1/10"] },
    { id: "leaf_c", g: ["-2", "1/6"] }
  ]
};
let consumed = false, retained = null, originalFailure = null;
function snapshot() { return retained === null ? null : JSON.parse(JSON.stringify(retained)); }
function failure() { return originalFailure; }
function runOnce() {
  if (consumed) throw new Error("ENTRY_CONSUMED");
  consumed = true;
  const start = Date.now();
  const meter = {
    qRequested: 0, qCompleted: 0, integer: 0, integerCompare: 0, gcd: 0,
    structure: 0, checks: 0, callbacks: 0, maxBits: 0, maxPreflightBits: 0, outputBytes: 0
  };
  retained = {
    schema: "hepta.riccati-clock-dag-reference.actual.v1",
    state: "RUNNING", complete: false, meter, clockProfiles: [], dagModels: [],
    active: null, firstError: null, randomCalls: 0, modelCalls: 0, H: 0
  };
  function need(ok, label) { if (!ok) throw new Error(label); }
  function tick(name, limit = name) {
    meter[name] += 1;
    need(meter[name] <= LIMITS[limit], "CAP_" + name);
    need(Date.now() - start <= LIMITS.millis, "CAP_millis");
  }
  function bits(a) { return (a < 0n ? -a : a).toString(2).length; }
  function observed(a) {
    need(typeof a === "bigint", "BIGINT_TYPE");
    const n = bits(a); meter.maxBits = Math.max(meter.maxBits, n);
    need(n <= LIMITS.bits, "CAP_observed_bits");
    return a;
  }
  function icmp(a, b) {
    tick("integerCompare"); observed(a); observed(b);
    return a < b ? -1 : a > b ? 1 : 0;
  }
  function op(kind, a, b) {
    tick("integer"); observed(a); if (b !== undefined) observed(b);
    const estimate = kind === "mul" ? bits(a) + bits(b)
      : kind === "add" || kind === "sub" ? Math.max(bits(a), bits(b)) + 1 : bits(a);
    meter.maxPreflightBits = Math.max(meter.maxPreflightBits, estimate);
    retained.lastInteger = { kind, a: a.toString(), b: b === undefined ? null : b.toString(), estimate };
    need(estimate <= LIMITS.bits, "CAP_preflight_bits");
    let v;
    if (kind === "add") v = a + b;
    else if (kind === "sub") v = a - b;
    else if (kind === "mul") v = a * b;
    else if (kind === "neg") v = -a;
    else {
      need(icmp(b, 0n) !== 0, "INTEGER_DIV_ZERO");
      if (kind === "div") v = a / b;
      else if (kind === "rem") v = a % b;
      else throw new Error("INTEGER_OPCODE");
    }
    return observed(v);
  }
  function gcd(a, b) {
    if (icmp(a, 0n) < 0) a = op("neg", a);
    if (icmp(b, 0n) < 0) b = op("neg", b);
    while (icmp(b, 0n) !== 0) {
      tick("gcd"); const r = op("rem", a, b); a = b; b = r;
    }
    return a;
  }
  class Q {
    constructor(n, d = 1n) {
      tick("qRequested", "q");
      if (typeof n === "number") { need(Number.isSafeInteger(n), "EXACT_INTEGER"); n = BigInt(n); }
      if (typeof d === "number") { need(Number.isSafeInteger(d), "EXACT_INTEGER"); d = BigInt(d); }
      observed(n); observed(d); need(icmp(d, 0n) !== 0, "RATIONAL_DIV_ZERO");
      if (icmp(d, 0n) < 0) { n = op("neg", n); d = op("neg", d); }
      const g = gcd(n, d);
      this.n = op("div", n, g); this.d = op("div", d, g);
      meter.qCompleted += 1;
    }
    add(b) { return new Q(op("add", op("mul", this.n, b.d), op("mul", b.n, this.d)), op("mul", this.d, b.d)); }
    neg() { return new Q(op("neg", this.n), this.d); }
    sub(b) { return this.add(b.neg()); }
    mul(b) { return new Q(op("mul", this.n, b.n), op("mul", this.d, b.d)); }
    div(b) { return new Q(op("mul", this.n, b.d), op("mul", this.d, b.n)); }
    cmp(b) { return icmp(op("mul", this.n, b.d), op("mul", b.n, this.d)); }
    eq(b) { return icmp(this.n, b.n) === 0 && icmp(this.d, b.d) === 0; }
    text() { return this.n.toString() + "/" + this.d.toString(); }
  }
  const qi = (n, d = 1) => new Q(n, d);
  function parse(s) {
    need(typeof s === "string" && s.length <= 64 && /^-?[0-9]+(?:\/[0-9]+)?$/.test(s), "RATIONAL_LITERAL");
    const a = s.split("/"); return new Q(BigInt(a[0]), a.length === 2 ? BigInt(a[1]) : 1n);
  }
  function check(ok, label) { tick("checks"); need(ok, "ASSERT_" + label); }
  function append(list, row, cap) {
    tick("structure"); need(list.length < cap, "CAP_rows");
    const text = JSON.stringify(row);
    need(/^[\x00-\x7f]*$/.test(text) && text.length <= LIMITS.recordBytes, "CAP_record");
    need(meter.outputBytes + text.length + 1 <= LIMITS.outputBytes - 16384, "CAP_output");
    meter.outputBytes += text.length + 1; list.push(row);
  }
  function power(a, n) {
    need(Number.isInteger(n) && n >= 0 && n <= 16, "POWER_DOMAIN");
    let out = qi(1);
    for (let i = 0; i < n; ++i) { tick("structure"); out = out.mul(a); }
    return out;
  }
  try {
    const zero = qi(0), one = qi(1), two = qi(2), four = qi(4);
    const abs = x => x.cmp(zero) < 0 ? x.neg() : x;
    const square = x => x.mul(x);
    const dual = (v, d = zero) => ({ v, d });
    const da = (a, b) => dual(a.v.add(b.v), a.d.add(b.d));
    const dm = (a, b) => dual(a.v.mul(b.v), a.d.mul(b.v).add(a.v.mul(b.d)));
    const dd = (a, b) => dual(a.v.div(b.v), a.d.mul(b.v).sub(a.v.mul(b.d)).div(square(b.v)));
    const dneg = a => dual(a.v.neg(), a.d.neg());
    function flow(e, m) {
      return dd(dm(dual(four), dm(e, m)), da(dual(four), dm(da(dual(one), dneg(e)), m)));
    }
    function factory(E, m) {
      check(E.cmp(one) >= 0 && m.cmp(qi(-4)) >= 0 && m.cmp(zero) <= 0, "factory_domain");
      const p = m.div(qi(-4)), r = one.sub(p).mul(one.sub(one.div(E))), s = one.sub(r);
      const q = p.div(s), c = one.div(E.mul(square(s)));
      const c2 = square(c).mul(one.add(qi(4).mul(r)).add(square(r)));
      const d = qi(-4).mul(q).mul(one.sub(q));
      return { p, r, s, q, c, c2, d, d2: qi(8).mul(q).mul(one.sub(q)) };
    }
    for (const et of INPUTS.clockE) for (const pt of INPUTS.clockP) {
      tick("structure");
      const E = parse(et), p = parse(pt), m = qi(-4).mul(p), f = factory(E, m);
      retained.active = { phase: "clock", E: et, p: pt };
      let mean = zero, second = zero, mass = zero;
      for (const y1 of [0, 1]) for (const y2 of [0, 1]) {
        tick("structure");
        const probability = (y1 ? f.q : one.sub(f.q)).mul(y2 ? f.q : one.sub(f.q));
        const D = qi(y1 === y2 ? 0 : -2);
        mass = mass.add(probability);
        mean = mean.add(probability.mul(D));
        second = second.add(probability.mul(square(D)));
      }
      const dE = flow(dual(E, E), dual(m));
      check(mass.eq(one) && mean.eq(dE.d) && mean.eq(f.d), "clock_mean_forward_dual");
      check(second.eq(f.d2) && second.cmp(two) <= 0, "clock_second_moment");
      const variance = second.sub(square(mean));
      check(variance.cmp(zero) >= 0 && variance.cmp(one) <= 0, "clock_variance_bound");
      // Original joint masses, three complete trials, then the exact C tail.
      let prefixCD = zero, rPower = one;
      for (let t = 1; t <= 3; ++t) {
        tick("structure");
        const C = qi(t).mul(qi(t + 1)).div(two.mul(E));
        for (const y1 of [0, 1]) for (const y2 of [0, 1]) {
          tick("structure");
          const joint1 = rPower.mul(y1 ? p : one.sub(p).div(E));
          const probability = joint1.mul(y2 ? f.q : one.sub(f.q));
          prefixCD = prefixCD.add(probability.mul(C).mul(qi(y1 === y2 ? 0 : -2)));
        }
        rPower = rPower.mul(f.r);
      }
      const tailC = rPower.div(E).mul(qi(6).add(qi(3).div(f.s)).add(one.div(square(f.s))));
      const mixed = prefixCD.add(tailC.mul(mean));
      check(mixed.eq(f.c.mul(mean)), "shared_factory_T_final_Y_independence");
      append(retained.clockProfiles, {
        E: et, p: pt, outputCoinMean: f.q.text(), mean: mean.text(), second: second.text(),
        variance: variance.text(), sensitivityMean: f.c.text(), mixedCD: mixed.text()
      }, 12);
    }
    for (const tt of INPUTS.theta) {
      tick("structure");
      const theta = parse(tt), values = new Array(INPUTS.nodes.length);
      const model = { theta: tt, nodes: [], caps: [] };
      retained.active = { phase: "dag", theta: tt, model };
      const affine = pair => dual(parse(pair[0]).add(parse(pair[1]).mul(theta)), parse(pair[1]));
      for (let index = INPUTS.nodes.length - 1; index >= 0; --index) {
        tick("structure");
        const node = INPUTS.nodes[index];
        if (node.g) {
          const g = affine(node.g);
          check(g.v.cmp(qi(-4)) >= 0 && g.v.cmp(zero) <= 0, "terminal_range");
          values[index] = {
            J: g, G: g.d, G2: square(g.d), upper2: square(g.d), upper1: abs(g.d),
            L: one, H: one, noLaw: g.d, noClock: g.d, noLeaf: zero
          };
          append(model.nodes, {
            index, id: node.id, terminal: true, value: g.v.text(), gradient: g.d.text(),
            gradientSecond: square(g.d).text(), valueLeafWork: "1/1", gradientLeafWork: "1/1"
          }, 6);
          continue;
        }
        const E = affine(node.E), p = affine(node.p), np = one.sub(p.v);
        check(E.v.cmp(one) >= 0 && p.v.cmp(zero) > 0 && p.v.cmp(one) < 0, "fixed_support");
        const a = values[node.children[0]], b = values[node.children[1]];
        const average = (x, y) => p.v.mul(x).add(np.mul(y));
        const m = da(dm(p, a.J), dm(da(dual(one), dneg(p)), b.J));
        const J = flow(E, m), f = factory(E.v, m.v), k = E.d.div(E.v);
        const la = p.d.div(p.v), lb = p.d.neg().div(np);
        const law = p.d.mul(a.J.v).sub(p.d.mul(b.J.v));
        const S = average(a.G, b.G).add(law);
        const Z2a = qi(-4).mul(a.J.v), Z2b = qi(-4).mul(b.J.v);
        // G_child and Z_child use independent fresh calls conditional on W.
        const Sa2 = a.G2.add(two.mul(la).mul(a.G).mul(a.J.v)).add(square(la).mul(Z2a));
        const Sb2 = b.G2.add(two.mul(lb).mul(b.G).mul(b.J.v)).add(square(lb).mul(Z2b));
        const S2 = average(Sa2, Sb2);
        const G = f.c.mul(S).add(f.d.mul(k));
        // C is independent of S and D; D is independent of S in this implementation.
        const G2 = f.c2.mul(S2).add(two.mul(f.c).mul(S).mul(f.d).mul(k)).add(f.d2.mul(square(k)));
        const upper1 = E.v.mul(average(a.upper1, b.upper1))
          .add(four.mul(E.v).mul(average(abs(la), abs(lb)))).add(abs(k));
        const upper2 = qi(24).mul(square(E.v)).mul(average(a.upper2, b.upper2))
          .add(qi(384).mul(square(E.v)).mul(average(square(la), square(lb))))
          .add(four.mul(square(k)));
        const L = average(a.L, b.L).div(f.s);
        const H = two.mul(L).add(average(a.H.add(a.L), b.H.add(b.L)));
        const noLaw = f.c.mul(average(a.noLaw, b.noLaw)).add(f.d.mul(k));
        const noClock = f.c.mul(average(a.noClock, b.noClock).add(law));
        const noLeaf = f.c.mul(average(a.noLeaf, b.noLeaf).add(law)).add(f.d.mul(k));
        check(J.v.eq(qi(-4).mul(f.q)) && J.d.eq(G), "full_estimator_matches_independent_dual");
        check(S2.cmp(square(S)) >= 0 && G2.cmp(square(G)) >= 0, "second_moments");
        check(G2.cmp(upper2) <= 0 && abs(G).cmp(upper1) <= 0, "recursive_moment_bounds");
        check(H.cmp(L) >= 0 && L.cmp(one) >= 0, "counted_leaf_work");
        values[index] = { J, G, G2, upper1, upper2, L, H, noLaw, noClock, noLeaf };
        append(model.nodes, {
          index, id: node.id, terminal: false, value: J.v.text(), gradient: G.text(),
          gradientSecond: G2.text(), gradientVariance: G2.sub(square(G)).text(),
          firstMomentBound: upper1.text(), secondMomentBound: upper2.text(),
          valueLeafWork: L.text(), gradientLeafWork: H.text(),
          omittedLaw: noLaw.text(), omittedClock: noClock.text(), omittedTerminal: noLeaf.text()
        }, 6);
      }
      const root = values[0];
      check(!root.G.eq(root.noLaw), "law_omission_is_detected");
      check(!root.G.eq(root.noClock), "clock_omission_is_detected");
      check(!root.G.eq(root.noLeaf), "terminal_omission_is_detected");
      let previous = one;
      for (const B of INPUTS.leafCaps) {
        tick("structure");
        const ratio = root.H.div(qi(B + 1)), probabilityBound = ratio.cmp(one) > 0 ? one : ratio;
        const biasSquaredBound = root.upper2.mul(probabilityBound);
        check(probabilityBound.cmp(zero) > 0 && probabilityBound.cmp(previous) <= 0, "cap_bound_monotone");
        check(biasSquaredBound.cmp(root.upper2) <= 0, "cauchy_bound");
        if (B === 0) check(square(root.G).cmp(biasSquaredBound) <= 0, "zero_budget_bias_bound");
        append(model.caps, {
          B, censorProbabilityUpperBound: probabilityBound.text(),
          zeroImputationBiasSquaredUpperBound: biasSquaredBound.text(),
          status: "ANALYTIC_BOUND_ONLY_NO_CAPPED_SAMPLER_EXECUTED"
        }, 5);
        previous = probabilityBound;
      }
      append(retained.dagModels, model, 3);
    }
    check(retained.clockProfiles.length === 12 && retained.dagModels.length === 3, "complete_grid");
    check(meter.qRequested === meter.qCompleted, "all_rationals_completed");
    retained.state = "COMPLETED"; retained.complete = true; retained.active = null;
    retained.elapsedMillis = Date.now() - start;
    const out = snapshot();
    need(JSON.stringify(out).length <= LIMITS.outputBytes, "CAP_final_output");
    return out;
  } catch (error) {
    originalFailure = error; retained.state = "FAILED"; retained.complete = false;
    retained.firstError = { name: error.name, message: error.message, stack: error.stack };
    retained.elapsedMillis = Date.now() - start;
    throw error;
  }
}
if (typeof module !== "undefined") {
  module.exports = { runOnce, snapshot, failure, LIMITS };
  if (typeof require === "function" && require.main === module) {
    try { process.stdout.write(JSON.stringify(runOnce()) + "\n"); }
    catch (error) { process.stderr.write(JSON.stringify(snapshot()) + "\n"); throw error; }
  }
}
