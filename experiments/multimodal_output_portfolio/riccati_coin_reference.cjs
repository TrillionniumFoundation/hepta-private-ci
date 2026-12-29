"use strict";

// SOURCE_ONLY: loading defines an entry; only runOnce() executes the reference.
const LIMITS = Object.freeze({
  q: 100000, integer: 2000000, integerCompare: 2000000, gcd: 1000000,
  structure: 20000, checks: 10000, callbacks: 128, bits: 1024,
  profiles: 20, rows: 100, recordBytes: 32768, outputBytes: 262144, millis: 10000
});
const INPUTS = {"schema":"hepta.riccati-coin-reference.inputs.v1","profile":"Fixed-E Riccati mean factory; exact mathematical coins; no model, physical sampling or runtime experiment","profiles":[["E1_p0","1","0","0","1","1"],["E1_p1_4","1","1/4","-1","1","1"],["E1_p1_2","1","1/2","-2","1","1"],["E1_p3_4","1","3/4","-3","1","1"],["E1_p1","1","1","-4","1","1"],["E3_2_p0","3/2","0","0","3/2","3/2"],["E3_2_p1_4","3/2","1/4","-4/3","32/27","4/3"],["E3_2_p1_2","3/2","1/2","-12/5","24/25","6/5"],["E3_2_p3_4","3/2","3/4","-36/11","96/121","12/11"],["E3_2_p1","3/2","1","-4","2/3","1"],["E2_p0","2","0","0","2","2"],["E2_p1_4","2","1/4","-8/5","32/25","8/5"],["E2_p1_2","2","1/2","-8/3","8/9","4/3"],["E2_p3_4","2","3/4","-24/7","32/49","8/7"],["E2_p1","2","1","-4","1/2","1"],["E4_p0","4","0","0","4","4"],["E4_p1_4","4","1/4","-16/7","64/49","16/7"],["E4_p1_2","4","1/2","-16/5","16/25","8/5"],["E4_p3_4","4","3/4","-48/13","64/169","16/13"],["E4_p1","4","1","-4","1/4","1"]],"columns":["id","E","p","hand_phi","hand_chi","hand_mean_T"],"caps":[0,1,2,8,16],"independent_counterexample":{"E":"2","p":"1/2","m":"-2","phi":"-8/3","chi":"8/9","plugin_chi":"5/4","plugin_bias":"13/36","seed_mean":"-4","independent_gradient":"-32/9","correlated_gradient":"-2","correlation_bias":"14/9","reused_coin_value":"-2"},"scripted":[{"id":"zero_cap","E":"2","K":0,"B":[],"A":[],"state":"CENSORED","trials":0},{"id":"first_success","E":"2","K":1,"B":[true],"A":[],"state":"DONE","trials":1,"y":1,"C":"1/2"},{"id":"first_gate","E":"2","K":1,"B":[false],"A":[true],"state":"DONE","trials":1,"y":0,"C":"1/2"},{"id":"second_success","E":"2","K":2,"B":[false,true],"A":[false],"state":"DONE","trials":2,"y":1,"C":"3/2"},{"id":"second_gate","E":"2","K":2,"B":[false,false],"A":[false,true],"state":"DONE","trials":2,"y":0,"C":"3/2"},{"id":"two_retries","E":"2","K":2,"B":[false,false],"A":[false,false],"state":"CENSORED","trials":2},{"id":"E1_failure","E":"1","K":1,"B":[false],"A":[true],"state":"DONE","trials":1,"y":0,"C":"1"},{"id":"sixteen_retries","E":"4","K":16,"B":[false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false],"A":[false,false,false,false,false,false,false,false,false,false,false,false,false,false,false,false],"state":"CENSORED","trials":16}],"expected_rejections":["E_less_than_one","negative_cap","cap_above_16","nonboolean_B","same_callback_error_preserved"],"actual":null};
let consumed = false, retained = null, originalFailure = null;
function snapshot() {
  return retained === null ? null : JSON.parse(JSON.stringify(retained));
}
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
    schema: "hepta.riccati-coin-reference.actual.v1", state: "RUNNING", complete: false,
    meter, profiles: [], caps: [], scripts: [], rejections: [], counterexample: null,
    active: null, firstError: null, modelCalls: 0, randomCalls: 0, H: 0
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
    const z = qi(0), one = qi(1), two = qi(2), four = qi(4);
    const domain = m => { need(m.cmp(qi(-4)) >= 0 && m.cmp(z) <= 0, "MEAN_DOMAIN"); return m; };
    function phi(E, m) {
      need(E.cmp(one) >= 0, "E_DOMAIN"); domain(m);
      return four.mul(E).mul(m).div(four.add(one.sub(E).mul(m)));
    }
    function chi(E, m) {
      const d = four.add(one.sub(E).mul(domain(m)));
      return qi(16).mul(E).div(d.mul(d));
    }
    const dual = (v, d = z) => ({ v, d });
    const da = (a, b) => dual(a.v.add(b.v), a.d.add(b.d));
    const dm = (a, b) => dual(a.v.mul(b.v), a.d.mul(b.v).add(a.v.mul(b.d)));
    const dd = (a, b) => dual(a.v.div(b.v), a.d.mul(b.v).sub(a.v.mul(b.d)).div(b.v.mul(b.v)));
    function quotientDual(E, m) {
      const x = dual(m, one);
      return dd(dm(dual(four.mul(E)), x), da(dual(four), dm(dual(one.sub(E)), x)));
    }
    for (const row of INPUTS.profiles) {
      tick("structure");
      const [id, et, pt, handV, handChi, handT] = row;
      retained.active = { id, phase: "moments" };
      const E = parse(et), p = parse(pt), m = qi(-4).mul(p);
      check(E.cmp(one) >= 0 && p.cmp(z) >= 0 && p.cmp(one) <= 0, "profile_domain");
      const r = one.sub(p).mul(one.sub(one.div(E))), s = one.sub(r);
      const r2 = r.mul(r), r3 = r2.mul(r);
      check(s.cmp(z) > 0 && s.cmp(one.div(E)) >= 0, "termination");
      const mu = [one, one.div(s), one.add(r).div(power(s, 2)),
        one.add(qi(4).mul(r)).add(r2).div(power(s, 3)),
        one.add(qi(11).mul(r)).add(qi(11).mul(r2)).add(r3).div(power(s, 4))];
      const factorial = [one, one.div(s), two.mul(r).div(power(s, 2)),
        qi(6).mul(r2).div(power(s, 3)), qi(24).mul(r3).div(power(s, 4))];
      check(mu[2].eq(factorial[2].add(factorial[1])), "second_moment_factorials");
      check(mu[3].eq(factorial[3].add(qi(3).mul(factorial[2])).add(factorial[1])), "third_moment_factorials");
      check(mu[4].eq(factorial[4].add(qi(6).mul(factorial[3])).add(qi(7).mul(factorial[2])).add(factorial[1])), "fourth_moment_factorials");
      const value = qi(-4).mul(p).div(s), sensitivity = one.div(E.mul(s).mul(s));
      const secondC = one.add(qi(4).mul(r)).add(r2).div(E.mul(E).mul(power(s, 4)));
      const directC = mu[2].add(mu[1]).div(two.mul(E));
      const directC2 = mu[4].add(two.mul(mu[3])).add(mu[2]).div(four.mul(E).mul(E));
      const qdual = quotientDual(E, m);
      check(value.eq(parse(handV)) && phi(E, m).eq(value), "independent_value");
      check(sensitivity.eq(parse(handChi)) && chi(E, m).eq(sensitivity), "independent_chi");
      check(mu[1].eq(parse(handT)) && mu[1].cmp(E) <= 0, "independent_work");
      check(qdual.v.eq(value) && qdual.d.eq(sensitivity), "quotient_dual");
      check(directC.eq(sensitivity) && directC2.eq(secondC), "geometric_estimator_moments");
      const variance = secondC.sub(sensitivity.mul(sensitivity));
      const variance2 = mu[2].mul(mu[2]).div(E.mul(E)).sub(sensitivity.mul(sensitivity));
      check(variance.eq(sensitivity.mul(sensitivity).mul(qi(4).mul(r).add(r2))), "single_relative_variance");
      check(variance2.eq(sensitivity.mul(sensitivity).mul(two.mul(r).add(r2))), "two_independent_variance");
      const proxyDifference = variance2.mul(two.div(s)).sub(variance.mul(mu[1]));
      check(proxyDifference.eq(sensitivity.mul(sensitivity).mul(r2).div(s)), "variance_work_difference");
      check(proxyDifference.cmp(z) >= 0 && qi(4).mul(r).add(r2).cmp(qi(5)) <= 0, "variance_bounds");
      append(retained.profiles, {
        id, E: E.text(), p: p.text(), r: r.text(), s: s.text(), value: value.text(),
        chi: sensitivity.text(), meanT: mu[1].text(), secondC: secondC.text(),
        variance: variance.text(), productVariance: variance2.text(), proxyDifference: proxyDifference.text()
      }, LIMITS.profiles);
      for (const K of INPUTS.caps) {
        tick("structure");
        retained.active = { id, K, phase: "prefix", completedTrials: 0 };
        let a = one, mass = z, firstT = z, secondT = z, firstC = z, squareC = z, prefixValue = z;
        for (let t = 1; t <= K; ++t) {
          tick("structure");
          const qt = qi(t), c = qt.mul(qi(t + 1)).div(two.mul(E));
          const py = a.mul(p), pn = a.mul(one.sub(p)).div(E), stop = a.mul(s);
          check(py.add(pn).eq(stop), "joint_stop_partition");
          mass = mass.add(stop); firstT = firstT.add(stop.mul(qt));
          secondT = secondT.add(stop.mul(qt).mul(qt));
          firstC = firstC.add(stop.mul(c)); squareC = squareC.add(stop.mul(c).mul(c));
          prefixValue = prefixValue.add(qi(-4).mul(py));
          a = a.mul(r);
          retained.active = { id, K, phase: "prefix", completedTrials: t,
            mass: mass.text(), firstC: firstC.text(), squareC: squareC.text() };
        }
        const tailMass = power(r, K), k = qi(K), ka = k.mul(qi(K + 1)), kb = two.mul(k).add(one);
        const tailT = tailMass.mul(k.add(mu[1]));
        const tailT2 = tailMass.mul(k.mul(k).add(two.mul(k).mul(mu[1])).add(mu[2]));
        const tailC = tailMass.div(E).mul(ka.div(two).add(k.div(s)).add(one.div(s.mul(s))));
        const tailC2 = tailMass.div(four.mul(E).mul(E)).mul(
          ka.mul(ka).add(two.mul(ka).mul(kb).mul(mu[1]))
            .add(kb.mul(kb).add(two.mul(ka)).mul(mu[2]))
            .add(two.mul(kb).mul(mu[3])).add(mu[4]));
        const tailValue = value.mul(tailMass);
        check(a.eq(tailMass) && mass.add(tailMass).eq(one), "prefix_tail_probability");
        check(firstT.add(tailT).eq(mu[1]) && secondT.add(tailT2).eq(mu[2]), "prefix_tail_T_moments");
        check(firstC.add(tailC).eq(sensitivity), "prefix_tail_C_mean");
        check(squareC.add(tailC2).eq(secondC), "prefix_tail_C_second");
        check(prefixValue.add(tailValue).eq(value), "prefix_tail_value");
        check(prefixValue.sub(value).eq(value.neg().mul(tailMass)), "zero_impute_value_bias");
        check(tailC.cmp(z) >= 0 && tailC2.cmp(z) >= 0, "nonnegative_tail");
        append(retained.caps, {
          id, K, prefixMass: mass.text(), censorMass: tailMass.text(),
          prefixT: firstT.text(), tailT: tailT.text(), prefixT2: secondT.text(), tailT2: tailT2.text(),
          prefixC: firstC.text(), tailC: tailC.text(), prefixC2: squareC.text(), tailC2: tailC2.text(),
          prefixValue: prefixValue.text(), tailValue: tailValue.text(), zeroImputeLoss: tailC.text()
        }, LIMITS.rows);
      }
    }
    retained.active = { phase: "counterexample" };
    const E = qi(2), p = qi(1, 2), m = qi(-2), sensitivity = chi(E, m);
    const plugin = p.mul(chi(E, qi(-4))).add(one.sub(p).mul(chi(E, z)));
    const seed = p.mul(qi(-4).div(p));
    const correlated = p.mul(one.div(E)).mul(qi(-4).div(p));
    const gradient = quotientDual(E, m).d.mul(qi(-4));
    const independent = sensitivity.mul(seed), reusedValue = qi(-4).mul(p);
    const truth = INPUTS.independent_counterexample;
    for (const [label, value, expected] of [
      ["value", phi(E, m), truth.phi], ["chi", sensitivity, truth.chi],
      ["plugin", plugin, truth.plugin_chi], ["plugin_bias", plugin.sub(sensitivity), truth.plugin_bias],
      ["seed", seed, truth.seed_mean], ["gradient", gradient, truth.independent_gradient],
      ["independent", independent, truth.independent_gradient], ["correlated", correlated, truth.correlated_gradient],
      ["correlation_bias", correlated.sub(gradient), truth.correlation_bias], ["reused", reusedValue, truth.reused_coin_value]
    ]) { tick("structure"); check(value.eq(parse(expected)), "hand_counterexample_" + label); }
    check(!correlated.eq(gradient) && !plugin.eq(sensitivity) && !reusedValue.eq(phi(E, m)), "negative_controls_distinguish");
    retained.counterexample = {
      plugin: plugin.text(), chi: sensitivity.text(), trueGradient: gradient.text(),
      independentGradient: independent.text(), correlatedGradient: correlated.text(),
      reusedCoinValue: reusedValue.text(), trueValue: phi(E, m).text()
    };
    function cappedFactory(e, K, nextB, nextA, trace) {
      trace.state = "RUNNING"; trace.events = []; trace.Bcalls = 0; trace.Acalls = 0;
      try {
        need(e.cmp(one) >= 0, "E_DOMAIN");
        need(Number.isInteger(K) && K >= 0 && K <= 16, "CAP_DOMAIN");
        for (let t = 1; t <= K; ++t) {
          tick("structure");
          const event = { trial: t, B: "PENDING", A: "NOT_REQUESTED" }; trace.events.push(event);
          tick("callbacks"); trace.Bcalls += 1;
          const b = nextB(); event.B = b;
          need(typeof b === "boolean", "B_BOOLEAN");
          let y = b ? 1 : null;
          if (!b) {
            event.A = "PENDING"; tick("callbacks"); trace.Acalls += 1;
            const a = nextA(one.div(e)); event.A = a;
            need(typeof a === "boolean", "A_BOOLEAN");
            if (a) y = 0;
          }
          if (y !== null) {
            const C = qi(t).mul(qi(t + 1)).div(two.mul(e));
            trace.state = "DONE";
            return { state: "DONE", trials: t, y, value: qi(-4 * y).text(), C: C.text() };
          }
        }
        trace.state = "CENSORED"; return { state: "CENSORED", trials: K };
      } catch (error) {
        trace.state = "ERROR"; trace.firstError = { name: error.name, message: error.message };
        throw error;
      }
    }
    for (const item of INPUTS.scripted) {
      tick("structure"); const trace = {}; let bi = 0, ai = 0;
      retained.active = { phase: "script", id: item.id, trace };
      const e = parse(item.E), result = cappedFactory(e, item.K,
        () => { need(bi < item.B.length, "SCRIPT_B_EXHAUSTED"); return item.B[bi++]; },
        probability => {
          check(probability.eq(one.div(e)), "gate_probability");
          need(ai < item.A.length, "SCRIPT_A_EXHAUSTED"); return item.A[ai++];
        }, trace);
      check(result.state === item.state && result.trials === item.trials, "script_state");
      check(bi === item.B.length && ai === item.A.length, "script_consumption");
      if (result.state === "DONE") {
        check(result.y === item.y && parse(result.C).eq(parse(item.C)), "script_result");
      } else {
        check(!("C" in result) && !("value" in result) && !("y" in result), "censor_not_imputed");
      }
      append(retained.scripts, { id: item.id, result, trace }, 8);
    }
    function rejection(id, expected, call) {
      const trace = {}; retained.active = { phase: "rejection", id, trace };
      let caught = null;
      try { call(trace); } catch (error) { caught = error; }
      check(caught !== null && caught.message === expected, "expected_rejection_" + id);
      append(retained.rejections, { id, name: caught.name, message: caught.message, trace }, 5);
    }
    const never = () => { throw new Error("UNEXPECTED_CALLBACK"); };
    rejection("E_less_than_one", "E_DOMAIN", t => cappedFactory(qi(1, 2), 1, never, never, t));
    rejection("negative_cap", "CAP_DOMAIN", t => cappedFactory(two, -1, never, never, t));
    rejection("cap_above_16", "CAP_DOMAIN", t => cappedFactory(two, 17, never, never, t));
    rejection("nonboolean_B", "B_BOOLEAN", t => cappedFactory(two, 1, () => 2, never, t));
    const injected = new Error("SCRIPT_CALLBACK_FAILURE"), trace = {}; let beforeFailure = 0, caught = null;
    retained.active = { phase: "callback_failure", trace };
    try {
      cappedFactory(two, 2, () => {
        if (beforeFailure++ === 0) return false;
        throw injected;
      }, () => false, trace);
    } catch (error) { caught = error; }
    check(caught === injected, "original_callback_error_identity");
    check(trace.state === "ERROR" && trace.events.length === 2 && trace.events[0].A === false
      && trace.events[1].B === "PENDING" && trace.Bcalls === 2 && trace.Acalls === 1, "callback_failure_prefix");
    append(retained.rejections, { id: "same_callback_error_preserved", name: caught.name,
      message: caught.message, sameObject: true, trace }, 5);
    check(retained.profiles.length === 20 && retained.caps.length === 100, "complete_profile_grid");
    check(retained.scripts.length === 8 && retained.rejections.length === 5, "complete_script_grid");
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
    catch (error) {
      process.stderr.write(JSON.stringify(snapshot()) + "\n");
      throw error;
    }
  }
}
