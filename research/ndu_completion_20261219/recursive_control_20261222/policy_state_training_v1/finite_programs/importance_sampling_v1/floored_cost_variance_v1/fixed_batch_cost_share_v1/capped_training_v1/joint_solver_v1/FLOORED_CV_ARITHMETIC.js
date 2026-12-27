"use strict";

/* Bounded exact arithmetic. No numerical entry point is invoked on import. */
function createFlooredCvArithmetic() {
  const limits = Object.freeze({
    rationalBits: 2048, intermediateBits: 4097, shiftedBits: 4097,
    operations: 600000, gcdSteps: 4000000,
    isqrtCalls: 60000, isqrtSteps: 4000000
  });
  const work = {
    operations: 0, rational_constructions: 0, comparisons: 0,
    gcd_steps: 0, isqrt_calls: 0, isqrt_steps: 0,
    max_reduced_bits: 0, max_intermediate_bits: 0, max_shifted_bits: 0
  };
  class BudgetStop extends Error {
    constructor(reason) {
      super(reason);
      this.name = "FlooredCvBudgetStop";
      this.reason = reason;
    }
  }
  function bits(x) {
    const y = x < 0n ? -x : x;
    return y === 0n ? 0 : y.toString(2).length;
  }
  function bounded(x) {
    const b = bits(x);
    work.max_intermediate_bits = Math.max(work.max_intermediate_bits, b);
    if (b > limits.intermediateBits) throw new BudgetStop("intermediate_bits");
    return x;
  }
  function operation(kind) {
    if (work.operations >= limits.operations) throw new BudgetStop("operations");
    work.operations += 1;
    work[kind] += 1;
  }
  function gcd(a, b) {
    a = a < 0n ? -a : a;
    b = b < 0n ? -b : b;
    while (b !== 0n) {
      if (work.gcd_steps >= limits.gcdSteps) throw new BudgetStop("gcd_steps");
      work.gcd_steps += 1;
      const t = a % b;
      a = b;
      b = t;
    }
    return a;
  }
  function make(n, d) {
    operation("rational_constructions");
    if (typeof n !== "bigint" || typeof d !== "bigint" || d === 0n) {
      throw new Error("invalid_internal_rational");
    }
    bounded(n);
    bounded(d);
    if (d < 0n) { n = -n; d = -d; }
    const g = gcd(n, d);
    n /= g;
    d /= g;
    const b = Math.max(bits(n), bits(d));
    work.max_reduced_bits = Math.max(work.max_reduced_bits, b);
    if (b > limits.rationalBits) throw new BudgetStop("rational_bits");
    return Object.freeze({n, d});
  }
  const ZERO = Object.freeze({n: 0n, d: 1n});
  const ONE = Object.freeze({n: 1n, d: 1n});
  const TWO = Object.freeze({n: 2n, d: 1n});
  function parseInput(s) {
    if (typeof s !== "string" || s.length > 24 ||
        !/^-?(0|[1-9][0-9]*)(\/[1-9][0-9]*)?$/.test(s)) {
      throw new Error("input_rational_syntax");
    }
    const parts = s.split("/");
    const n = BigInt(parts[0]);
    const d = parts.length === 2 ? BigInt(parts[1]) : 1n;
    if (bits(n) > 32 || bits(d) > 32) throw new Error("input_coefficient_bits");
    return make(n, d);
  }

  function cmp(a, b) {
    operation("comparisons");
    const l = bounded(a.n * b.d);
    const r = bounded(b.n * a.d);
    return l < r ? -1 : l > r ? 1 : 0;
  }
  function add(a, b) {
    return make(bounded(bounded(a.n * b.d) + bounded(b.n * a.d)),
                bounded(a.d * b.d));
  }
  function neg(a) { return make(-a.n, a.d); }
  function sub(a, b) { return add(a, neg(b)); }
  function mul(a, b) {
    return make(bounded(a.n * b.n), bounded(a.d * b.d));
  }
  function div(a, b) {
    if (b.n === 0n) throw new Error("zero_division");
    return make(bounded(a.n * b.d), bounded(a.d * b.n));
  }
  function square(a) { return mul(a, a); }
  function min(a, b) { return cmp(a, b) <= 0 ? a : b; }
  function max(a, b) { return cmp(a, b) >= 0 ? a : b; }
  function abs(a) { return a.n < 0n ? neg(a) : a; }
  function sum(xs) {
    let answer = ZERO;
    for (const x of xs) answer = add(answer, x);
    return answer;
  }
  function text(a) {
    return a.d === 1n ? String(a.n) : String(a.n) + "/" + String(a.d);
  }
  function floorDiv(n, d) {
    if (d <= 0n) throw new Error("positive_integer_denominator");
    const q = n / d;
    return n < 0n && n % d !== 0n ? q - 1n : q;
  }
  function ceilDiv(n, d) { return -floorDiv(-n, d); }
  function gridFloor(a) {
    const scale = 1n << 40n;
    return make(floorDiv(bounded(a.n * scale), a.d), scale);
  }
  function gridCeil(a) {
    const scale = 1n << 40n;
    return make(ceilDiv(bounded(a.n * scale), a.d), scale);
  }
  function mid(a, b) { return div(add(a, b), TWO); }

  function isqrt(n) {
    if (typeof n !== "bigint" || n < 0n) throw new Error("isqrt_domain");
    bounded(n);
    if (work.isqrt_calls >= limits.isqrtCalls) throw new BudgetStop("isqrt_calls");
    work.isqrt_calls += 1;
    if (n < 2n) return n;
    let lo = 0n;
    let hi = 1n << BigInt(Math.ceil(bits(n) / 2));
    while (hi - lo > 1n) {
      if (work.isqrt_steps >= limits.isqrtSteps) throw new BudgetStop("isqrt_steps");
      work.isqrt_steps += 1;
      const m = (hi + lo) / 2n;
      if (m <= n / m) lo = m;
      else hi = m;
    }
    return lo;
  }
  function sqrtBounds(a, precision) {
    if (a.n < 0n || !Number.isInteger(precision) ||
        precision < 0 || precision > 72) throw new Error("sqrt_domain");
    if (a.n === 0n) return [ZERO, ZERO];
    const shift = 2 * precision;
    const shiftedBits = bits(a.n) + shift;
    work.max_shifted_bits = Math.max(work.max_shifted_bits, shiftedBits);
    if (shiftedBits > limits.shiftedBits) throw new BudgetStop("shifted_bits");
    const numerator = bounded(a.n << BigInt(shift));
    const k = isqrt(numerator / a.d);
    const scale = 1n << BigInt(precision);
    const lo = make(k, scale);
    const exact = bounded(bounded(k * k) * a.d) === numerator;
    return [lo, exact ? lo : make(k + 1n, scale)];
  }
  function exactSqrt(a) {
    if (a.n < 0n) throw new Error("sqrt_domain");
    const n = isqrt(a.n);
    const d = isqrt(a.d);
    return bounded(n * n) === a.n && bounded(d * d) === a.d ? make(n, d) : null;
  }
  function iadd(a, b) { return [add(a[0], b[0]), add(a[1], b[1])]; }
  function isub(a, b) { return [sub(a[0], b[1]), sub(a[1], b[0])]; }
  function imul(a, b) {
    const xs = [mul(a[0], b[0]), mul(a[0], b[1]),
                mul(a[1], b[0]), mul(a[1], b[1])];
    let lo = xs[0], hi = xs[0];
    for (let i = 1; i < xs.length; i += 1) {
      lo = min(lo, xs[i]);
      hi = max(hi, xs[i]);
    }
    return [lo, hi];
  }
  function intersect(a, b) {
    const answer = [max(a[0], b[0]), min(a[1], b[1])];
    if (cmp(answer[0], answer[1]) > 0) throw new Error("empty_valid_interval");
    return answer;
  }
  function outward(a) { return [gridFloor(a[0]), gridCeil(a[1])]; }
  function intervalText(a) { return a.map(text); }
  function snapshot() { return Object.freeze({...work}); }
  return Object.freeze({
    limits, BudgetStop, ZERO, ONE, TWO, make, parseInput, cmp, add, sub, neg,
    mul, div, square, min, max, abs, sum, text, mid, gridFloor, gridCeil,
    exactSqrt, sqrtBounds, iadd, isub, imul, intersect, outward,
    intervalText, snapshot
  });
}
