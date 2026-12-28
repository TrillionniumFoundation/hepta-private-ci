"use strict";
return function makeArithmetic() {
  const limits = Object.freeze({ rational: 200000, integer: 2000000,
    gcd: 1000000, compare: 100000, structure: 200000, bits: 2048, millis: 10000 });
  const counts = { rational: 0, returns: 0, integer: 0, gcd: 0, compare: 0,
    structure: 0, maximum_bits: 0, maximum_preflight_bits: 0 };
  const started = Date.now(); let lastClock = started;
  function fail(code, detail) { const e = new Error(code); e.code = code;
    e.detail = detail; throw e; }
  function time() {
    const now = Date.now();
    if (now < lastClock || now - started > limits.millis)
      fail("ClockOrTimeLimit", { elapsed: now - started });
    lastClock = now; return now - started;
  }
  function tick(kind, units = 1) {
    if (!Number.isSafeInteger(units) || units < 0 || !(kind in limits))
      fail("InvalidWork", { kind, units });
    const next = counts[kind] + units;
    if (!Number.isSafeInteger(next)) fail("CounterOverflow", { kind });
    counts[kind] = next; time();
    if (next > limits[kind]) fail("BudgetExceeded", { kind, observed: next });
  }
  function bits(x) { return (x < 0n ? -x : x).toString(2).replace(/^0$/, "").length; }
  function observe(x) {
    if (typeof x !== "bigint") fail("IntegerType", {});
    const n = bits(x); counts.maximum_bits = Math.max(counts.maximum_bits, n);
    if (n > limits.bits) fail("BitLimit", { bits: n });
  }
  function integer(op, a, b = 0n) {
    tick("integer"); observe(a); observe(b);
    let pre = Math.max(bits(a), bits(b));
    if (op === "add" || op === "sub") pre += 1;
    if (op === "mul") pre = a === 0n || b === 0n ? 0 : bits(a) + bits(b);
    counts.maximum_preflight_bits = Math.max(counts.maximum_preflight_bits, pre);
    if (pre > limits.bits) fail("PreflightBitLimit", { op, bits: pre });
    let r;
    if (op === "cmp") return a < b ? -1 : a > b ? 1 : 0;
    if (op === "add") r = a + b;
    else if (op === "sub") r = a - b;
    else if (op === "mul") r = a * b;
    else if (op === "neg") r = -a;
    else if (op === "div" || op === "mod") {
      if (b === 0n) fail("ZeroDivisor", { op });
      r = op === "div" ? a / b : a % b;
    } else fail("IntegerOperation", { op });
    observe(r); return r;
  }
  function gcd(a, b) {
    if (integer("cmp", a, 0n) < 0) a = integer("neg", a);
    if (integer("cmp", b, 0n) < 0) b = integer("neg", b);
    while (integer("cmp", b, 0n) !== 0) {
      tick("gcd"); const r = integer("mod", a, b); a = b; b = r;
    }
    return a;
  }
  function reduced(n, d) {
    observe(n); observe(d);
    if (integer("cmp", d, 0n) <= 0) fail("ReducedDenominator", {});
    counts.returns++; return Object.freeze([n, d]);
  }
  function q(n, d = 1n) {
    tick("rational");
    if (typeof n === "number") {
      if (!Number.isSafeInteger(n)) fail("NonIntegerInput", {}); n = BigInt(n);
    }
    if (typeof d === "number") {
      if (!Number.isSafeInteger(d)) fail("NonIntegerInput", {}); d = BigInt(d);
    }
    observe(n); observe(d);
    if (integer("cmp", d, 0n) === 0) fail("ZeroDenominator", {});
    if (integer("cmp", d, 0n) < 0) { n = integer("neg", n); d = integer("neg", d); }
    const g = gcd(n, d); return reduced(integer("div", n, g), integer("div", d, g));
  }
  function add(a, b) {
    tick("rational");
    const g = gcd(a[1], b[1]), ad = integer("div", a[1], g);
    const bd = integer("div", b[1], g);
    const n = integer("add", integer("mul", a[0], bd), integer("mul", b[0], ad));
    const h = gcd(n, g);
    return reduced(integer("div", n, h), integer("mul", ad, integer("div", b[1], h)));
  }
  function mul(a, b) {
    tick("rational");
    const g = gcd(a[0], b[1]), h = gcd(b[0], a[1]);
    return reduced(integer("mul", integer("div", a[0], g), integer("div", b[0], h)),
      integer("mul", integer("div", a[1], h), integer("div", b[1], g)));
  }
  function neg(a) { tick("rational"); return reduced(integer("neg", a[0]), a[1]); }
  const sub = (a, b) => add(a, neg(b));
  function div(a, b) {
    if (integer("cmp", b[0], 0n) === 0) fail("ZeroRationalDivisor", {});
    return mul(a, q(b[1], b[0]));
  }
  function cmp(a, b) {
    tick("compare");
    return integer("cmp", integer("mul", a[0], b[1]), integer("mul", b[0], a[1]));
  }
  const abs = a => cmp(a, zero) < 0 ? neg(a) : a;
  function read(s) {
    tick("structure");
    if (typeof s !== "string" || s.length > 80 || !/^-?\d+(\/\d+)?$/.test(s))
      fail("FractionText", {});
    const p = s.split("/"); return q(BigInt(p[0]), BigInt(p[1] || "1"));
  }
  const show = a => a[1] === 1n ? a[0].toString() : a[0]+"/"+a[1];
  const zero = q(0), one = q(1), four = q(4), minusFour = q(-4), sixteen = q(16);
  function denominator(E, m) {
    tick("structure");
    if (cmp(E, one) < 0 || cmp(E, four) > 0 || cmp(m, minusFour) < 0 || cmp(m, zero) > 0)
      fail("FlowDomain", { E: show(E), m: show(m) });
    const d = add(four, mul(sub(one, E), m));
    if (cmp(d, zero) <= 0) fail("FlowDenominator", {});
    return d;
  }
  function flow(E, m) {
    const d = denominator(E, m), y = div(mul(mul(four, E), m), d);
    if (cmp(y, minusFour) < 0 || cmp(y, zero) > 0) fail("FlowRange", {});
    return y;
  }
  function secant(E, a, b) {
    return div(mul(sixteen, E), mul(denominator(E, a), denominator(E, b)));
  }
  return Object.freeze({ limits, q, read, add, sub, mul, div, neg, cmp, abs, show,
    flow, secant, zero, one, four, minusFour, fail,
    work: (n = 1) => tick("structure", n),
    snapshot: () => Object.freeze({ ...counts, elapsed_millis: Date.now() - started }),
    checkTime: time });
};
