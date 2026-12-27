"use strict";

/* Independent verification arithmetic; no dependency on the solver meter. */
function createJointCheckArithmetic() {
  const caps = Object.freeze({operations: 600000, gcd_steps: 4000000,
    reduced_bits: 2048, intermediate_bits: 4097});
  const work = {operations: 0, rational: 0, comparisons: 0, gcd_steps: 0,
    max_reduced_bits: 0, max_intermediate_bits: 0};
  const bits = x => (x < 0n ? -x : x).toString(2).length;
  function bound(x) {
    work.max_intermediate_bits = Math.max(work.max_intermediate_bits, bits(x));
    if (bits(x) > caps.intermediate_bits) throw new Error("verification_intermediate_bits");
    return x;
  }
  function charge(kind) {
    if (work.operations >= caps.operations) throw new Error("verification_operation_cap");
    work.operations += 1;
    work[kind] += 1;
  }
  function q(n, d = 1n) {
    charge("rational");
    bound(n); bound(d);
    if (d === 0n) throw new Error("verification_zero_denominator");
    if (d < 0n) { n = -n; d = -d; }
    let a = n < 0n ? -n : n, b = d;
    while (b !== 0n) {
      if (work.gcd_steps >= caps.gcd_steps) throw new Error("verification_gcd_cap");
      work.gcd_steps += 1;
      const t = a % b; a = b; b = t;
    }
    n /= a; d /= a;
    const width = Math.max(bits(n), bits(d));
    work.max_reduced_bits = Math.max(work.max_reduced_bits, width);
    if (width > caps.reduced_bits) throw new Error("verification_reduced_bits");
    return {n, d};
  }
  const text = a => a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d);
  function read(s) {
    if (typeof s !== "string" || s.length > 1500 ||
        !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s)) {
      throw new Error("verification_fraction_text");
    }
    const p = s.split("/"), a = q(BigInt(p[0]), p.length === 2 ? BigInt(p[1]) : 1n);
    if (text(a) !== s) throw new Error("verification_noncanonical_fraction");
    return a;
  }
  const add = (a, b) => q(bound(a.n * b.d + b.n * a.d), bound(a.d * b.d));
  const sub = (a, b) => q(bound(a.n * b.d - b.n * a.d), bound(a.d * b.d));
  const mul = (a, b) => q(bound(a.n * b.n), bound(a.d * b.d));
  const div = (a, b) => q(bound(a.n * b.d), bound(a.d * b.n));
  function cmp(a, b) {
    charge("comparisons");
    const x = bound(a.n * b.d), y = bound(b.n * a.d);
    return x < y ? -1 : x > y ? 1 : 0;
  }
  const sum = xs => xs.reduce(add, q(0n));
  const dot = (a, b) => sum(a.map((x, i) => mul(x, b[i])));
  return Object.freeze({q, read, text, add, sub, mul, div, cmp, sum, dot,
    snapshot: () => Object.freeze({...work}), caps});
}
