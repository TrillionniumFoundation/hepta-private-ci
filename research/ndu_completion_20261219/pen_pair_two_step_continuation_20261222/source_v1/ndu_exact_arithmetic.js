"use strict";
// Exact arithmetic for the finite-NDU source-only reference. No host or model IO.
function makeNduRationalV1(reduced) {
  const maxima = Object.freeze({
    integer_ops: 2000000, gcd_steps: 1000000, rational_ops: 250000,
    comparisons: 250000, input_rationals: 4096, states: 8192,
    actions: 8192, atoms: 32768, neural_units: 65536,
    q32_products: 512, policies: 256
  });
  const caps = {...maxima}, work = {...Object.fromEntries(Object.keys(maxima).map(k => [k, 0])), max_integer_bits: 0};
  function fail(code) { const e = new Error(code); e.code = code; throw e; }
  if (reduced !== undefined) {
    if (!reduced || Object.getPrototypeOf(reduced) !== Object.prototype) fail("limits_object");
    for (const k of Object.keys(reduced)) {
      const d = Object.getOwnPropertyDescriptor(reduced, k);
      if (!Object.hasOwn(maxima, k) || !d || !Object.hasOwn(d, "value") ||
          !Number.isSafeInteger(d.value) || d.value < 0 || d.value > maxima[k]) fail("limits_reduce_only");
      caps[k] = d.value;
    }
  }
  function tick(k, n = 1) {
    if (!Object.hasOwn(caps, k) || !Number.isSafeInteger(n) || n < 0) fail("counter_name_or_count");
    if (n > caps[k] - work[k]) fail("work_limit_" + k);
    work[k] += n;
  }
  function bits(v) {
    if (typeof v !== "bigint") fail("integer_type");
    const n = (v < 0n ? -v : v).toString(2).length;
    if (n > 4096) fail("integer_bit_limit");
    if (n > work.max_integer_bits) work.max_integer_bits = n;
    return n;
  }
  function I(op, a, b) {
    const ba = bits(a), bb = bits(b);
    tick("integer_ops");
    if (op === "*" && a !== 0n && b !== 0n && ba + bb > 4096) fail("integer_product_preflight");
    if ((op === "+" || op === "-") && Math.max(ba, bb) + 1 > 4096) fail("integer_sum_preflight");
    if ((op === "/" || op === "%") && b === 0n) fail("integer_zero_divisor");
    let v;
    if (op === "+") v = a + b;
    else if (op === "-") v = a - b;
    else if (op === "*") v = a * b;
    else if (op === "/") v = a / b;
    else if (op === "%") v = a % b;
    else fail("integer_operation");
    bits(v); return v;
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a; b = b < 0n ? -b : b;
    while (b !== 0n) { tick("gcd_steps"); const c = I("%", a, b); a = b; b = c; }
    return a;
  }
  function Q(n, d = 1n) {
    bits(n); bits(d); if (d === 0n) fail("rational_zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    const g = gcd(n, d); return Object.freeze([I("/", n, g), I("/", d, g)]);
  }
  const zero = Object.freeze([0n, 1n]), one = Object.freeze([1n, 1n]);
  function text(q) { return q[0].toString() + (q[1] === 1n ? "" : "/" + q[1].toString()); }
  function read(s) {
    tick("input_rationals");
    if (typeof s !== "string" || s.length > 96 || !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s)) fail("rational_syntax");
    const a = s.split("/"), n = BigInt(a[0]), d = a.length === 2 ? BigInt(a[1]) : 1n;
    if (bits(n) > 256 || bits(d) > 256) fail("input_integer_bit_limit");
    const q = Q(n, d); if (text(q) !== s) fail("rational_not_canonical"); return q;
  }
  function add(a, b) { tick("rational_ops"); return Q(I("+", I("*", a[0], b[1]), I("*", b[0], a[1])), I("*", a[1], b[1])); }
  function sub(a, b) { tick("rational_ops"); return Q(I("-", I("*", a[0], b[1]), I("*", b[0], a[1])), I("*", a[1], b[1])); }
  function mul(a, b) { tick("rational_ops"); return Q(I("*", a[0], b[0]), I("*", a[1], b[1])); }
  function div(a, b) { tick("rational_ops"); if (b[0] === 0n) fail("rational_divide_zero"); return Q(I("*", a[0], b[1]), I("*", a[1], b[0])); }
  function cmp(a, b) {
    tick("comparisons"); const x = I("*", a[0], b[1]), y = I("*", b[0], a[1]);
    return x < y ? -1 : x > y ? 1 : 0;
  }
  function abs(a) { return a[0] < 0n ? Object.freeze([-a[0], a[1]]) : a; }
  function neg(a) { return Object.freeze([-a[0], a[1]]); }
  function sum(a) { let v = zero; for (const x of a) v = add(v, x); return v; }
  function clip(a, lo, hi) { return cmp(a, lo) < 0 ? lo : cmp(a, hi) > 0 ? hi : a; }
  function exactObject(x, names) {
    if (!x || Object.getPrototypeOf(x) !== Object.prototype) fail("plain_object");
    const ks = Object.keys(x);
    if (ks.length !== names.length || ks.some(k => !names.includes(k))) fail("object_fields");
    for (const k of names) {
      const d = Object.getOwnPropertyDescriptor(x, k);
      if (!d || !Object.hasOwn(d, "value")) fail("data_fields_only");
    }
  }
  function array(x, lo, hi) {
    if (!Array.isArray(x) || x.length < lo || x.length > hi) fail("array_bound");
    if (Object.keys(x).length !== x.length) fail("dense_array");
    for (let i = 0; i < x.length; i++) {
      const d = Object.getOwnPropertyDescriptor(x, String(i));
      if (!d || !Object.hasOwn(d, "value")) fail("array_data_only");
    }
    return x;
  }
  function integer(x, lo, hi, code) { if (!Number.isSafeInteger(x) || x < lo || x > hi) fail(code); return x; }
  function name(x) { if (typeof x !== "string" || !/^[A-Za-z0-9_-]{1,64}$/.test(x)) fail("name"); return x; }
  function bool(x) { if (typeof x !== "boolean") fail("boolean"); return x; }
  return {maxima, caps, work, fail, tick, bits, I, Q, zero, one, text, read,
    add, sub, mul, div, cmp, abs, neg, sum, clip, exactObject, array, integer, name, bool};
}
