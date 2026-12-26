"use strict";

/*
 * Finite complete-policy selector. Pure exact arithmetic, not policy execution.
 * Bound/data/operator/resource provenance remains an external premise.
 * The original crediblePortfolioRule is neither imported nor called.
 */
function constrainedEnglishFamily(inputText) {
  const limits = Object.freeze({
    input_bytes: 65536, input_bits: 256, bits: 1024,
    guards: 50000, rational: 10000, integer: 50000,
    gcd: 50000, comparisons: 10000, prefix: 128
  });
  const work = {guards:0, rational:0, integer:0, gcd:0, comparisons:0,
    policies:0, laws:0, gain_cells:0, risk_cells:0,
    resource_cells:0, max_bits:0};
  const prefix = [];
  let phase = "admission";
  function need(ok, name) {
    work.guards++;
    if (work.guards > limits.guards) throw new Error("guard_budget");
    if (!ok) throw new Error(name);
  }
  function tick(name, amount=1) {
    work[name] += amount;
    need(work[name] <= limits[name], name + "_budget");
  }
  function bits(x) {
    const n = (x < 0n ? -x : x).toString(2).length;
    work.max_bits = Math.max(work.max_bits, n);
    need(n <= limits.bits, "integer_bit_budget");
    return n;
  }
  function multiply(a, b) {
    tick("integer");
    if (a === 0n || b === 0n) return 0n;
    need(bits(a) + bits(b) <= limits.bits, "multiply_bit_budget");
    const c = a * b;
    bits(c);
    return c;
  }
  function rational(n, d) {
    tick("rational");
    bits(n); bits(d);
    need(d > 0n, "positive_denominator");
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      tick("gcd");
      const remainder = a % b;
      a = b; b = remainder;
    }
    tick("integer", 2);
    return {n:n/a, d:d/a};
  }
  function parse(value) {
    need(typeof value === "string" && value.length <= 160 &&
      /^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(value), "rational_string");
    const parts = value.split("/");
    const n = BigInt(parts[0]), d = parts.length === 2 ? BigInt(parts[1]) : 1n;
    need(bits(n) <= limits.input_bits && bits(d) <= limits.input_bits,
      "input_rational_bits");
    return rational(n, d);
  }
  function put(q) { return q.d === 1n ? q.n.toString() : q.n + "/" + q.d; }
  function cmp(a, b) {
    tick("comparisons");
    const left = multiply(a.n, b.d), right = multiply(b.n, a.d);
    return left < right ? -1 : left > right ? 1 : 0;
  }
  const Z = {n:0n,d:1n}, O = {n:1n,d:1n};
  const NEG = {n:-1n,d:1n}, LOW = {n:-4n,d:1n}, HIGH = {n:4n,d:1n};
  function bounded(q, lo, hi, name) {
    need(cmp(q, lo) >= 0 && cmp(q, hi) <= 0, name);
    return q;
  }
  function identifier(s) {
    need(typeof s === "string" && /^[A-Za-z0-9_.-]{1,96}$/.test(s), "identifier");
    return s;
  }
  function identifiers(xs, lower, upper, name) {
    need(Array.isArray(xs) && xs.length >= lower && xs.length <= upper, name);
    xs.forEach(identifier);
    need(new Set(xs).size === xs.length, "unique_" + name);
    return xs;
  }
  function u64(s) {
    need(typeof s === "string" && /^(0|[1-9][0-9]*)$/.test(s) &&
      s.length <= 20, "resource_integer_string");
    const x = BigInt(s);
    bits(x);
    need(x <= 18446744073709551615n, "resource_u64");
    return x;
  }
  function note(value) {
    need(prefix.length < limits.prefix, "prefix_budget");
    prefix.push(value);
  }
  try {
