"use strict";
return function makeArithmetic() {
  const limits = Object.freeze({
    rational: 2000000, integer: 30000000, gcd: 10000000,
    compare: 2000000, structure: 10000000, bits: 4096, millis: 30000
  });
  const counts = { rational: 0, returns: 0, integer: 0, gcd: 0,
    compare: 0, structure: 0, maximum_bits: 0, maximum_preflight_bits: 0 };
  const started = Date.now();
  let lastClock = started;
  function fail(code, detail) {
    const e = new Error(code); e.code = code; e.detail = detail; throw e;
  }
  function tick(kind, units = 1) {
    if (!Number.isSafeInteger(units) || units < 0) fail("InvalidWork", {kind, units});
    if (counts[kind] + units > limits[kind]) fail("BudgetExceeded", {kind, units});
    const now = Date.now();
    if (now < lastClock || now - started > limits.millis)
      fail("ClockOrTimeLimit", {elapsed: now - started});
    lastClock = now; counts[kind] += units;
  }
  function bits(x) { return (x < 0n ? -x : x).toString(2).replace(/^0$/, "").length; }
  function observe(x) {
    const n = bits(x); counts.maximum_bits = Math.max(counts.maximum_bits, n);
    if (n > limits.bits) fail("BitLimit", {bits: n});
  }
  function integer(op, a, b = 0n) {
    tick("integer"); observe(a); observe(b);
    let pre = Math.max(bits(a), bits(b));
    if (op === "add" || op === "sub") pre += 1;
    if (op === "mul") pre = a === 0n || b === 0n ? 0 : bits(a) + bits(b);
    counts.maximum_preflight_bits = Math.max(counts.maximum_preflight_bits, pre);
    if (pre > limits.bits) fail("PreflightBitLimit", {op, bits: pre});
    let r;
    if (op === "cmp") return a < b ? -1 : a > b ? 1 : 0;
    if (op === "add") r = a + b;
    else if (op === "sub") r = a - b;
    else if (op === "mul") r = a * b;
    else if (op === "neg") r = -a;
    else if (op === "div" || op === "mod") {
      if (b === 0n) fail("ZeroDivisor", {op});
      r = op === "div" ? a / b : a % b;
    } else fail("IntegerOperation", {op});
    observe(r); return r;
  }
  function gcd(a, b) {
    if (integer("cmp", a, 0n) < 0) a = integer("neg", a);
    while (integer("cmp", b, 0n) !== 0) {
      tick("gcd"); const r = integer("mod", a, b); a = b; b = r;
    }
    return a;
  }
  function normalized(n, d = 1n) {
    if (typeof n === "number") {
      if (!Number.isSafeInteger(n)) fail("NonIntegerInput", {n}); n = BigInt(n);
    }
    if (typeof d === "number") {
      if (!Number.isSafeInteger(d)) fail("NonIntegerInput", {d}); d = BigInt(d);
    }
    if (typeof n !== "bigint" || typeof d !== "bigint") fail("RationalType", {});
    observe(n); observe(d);
    const sign = integer("cmp", d, 0n);
    if (sign === 0) fail("ZeroDenominator", {});
    if (sign < 0) { n = integer("neg", n); d = integer("neg", d); }
    const g = gcd(n, d);
    const out = Object.freeze([integer("div", n, g), integer("div", d, g)]);
    counts.returns++; return out;
  }
  function q(n,d=1n) { tick("rational"); return normalized(n,d); }
  function add(a,b) {
    tick("rational");
    return normalized(integer("add",integer("mul",a[0],b[1]),
      integer("mul",b[0],a[1])),integer("mul",a[1],b[1]));
  }
  function sub(a,b) {
    tick("rational");
    return normalized(integer("sub",integer("mul",a[0],b[1]),
      integer("mul",b[0],a[1])),integer("mul",a[1],b[1]));
  }
  function mul(a,b) {
    tick("rational");
    return normalized(integer("mul",a[0],b[0]),integer("mul",a[1],b[1]));
  }
  function div(a,b) {
    tick("rational");
    return normalized(integer("mul",a[0],b[1]),integer("mul",a[1],b[0]));
  }
  function cmp(a,b) {
    tick("compare");
    return integer("cmp",integer("mul",a[0],b[1]),integer("mul",b[0],a[1]));
  }
  function abs(a) {
    tick("rational");
    const n = integer("cmp",a[0],0n) < 0 ? integer("neg",a[0]) : a[0];
    return normalized(n,a[1]);
  }
  function read(s) {
    if (typeof s !== "string" || s.length > 80 || !/^-?\d+(\/\d+)?$/.test(s))
      fail("FractionText", {s});
    const p = s.split("/"); return q(BigInt(p[0]),BigInt(p[1] || "1"));
  }
  const show = a => a[1] === 1n ? a[0].toString() : a[0]+"/"+a[1];
  const zero = q(0), one = q(1), four = q(4), minusFour = q(-4);
  function flow(E, m) {
    tick("structure");
    if (![1,2,4,8].includes(E) || cmp(m,minusFour)<0 || cmp(m,zero)>0)
      fail("FlowDomain", {E,m:show(m)});
    const den = add(four,mul(q(1-E),m));
    if (cmp(den,zero)<=0) fail("FlowDenominator", {E,m:show(m)});
    const y = div(mul(q(4*E),m),den);
    if (cmp(y,minusFour)<0 || cmp(y,zero)>0) fail("FlowRange", {E,y:show(y)});
    return y;
  }
  return Object.freeze({limits,counts,q,read,add,sub,mul,div,cmp,abs,show,flow,
    zero,one,fail,work:(n=1)=>tick("structure",n),
    elapsed:()=>Date.now()-started});
};
