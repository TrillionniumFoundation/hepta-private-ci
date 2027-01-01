/* Pure source-only V8 BigInt port. No I/O, clock, model, sampling or floating-point approximation.
 * Instantiate explicitly: createBrownianLaplaceV8().
 * Python reference remains separately frozen and unexecuted.
 */
function createBrownianLaplaceV8() {
  "use strict";
  const SCHEMA = "hepta.brownian.unconditional-laplace-box.v1";
  const CONTRACT = "continuous_unconditional_first_hit_laplace";
  const VERSION = "hepta.brownian.laplace-v8-bigint.v1";
  const LOG_BITS = 256, LOG_TERMS = 96, INPUT_BITS = 128;
  const FRACTION_BITS = 8192, INTEGER_BITS = 32768;
  const TEMPORARY_BITS = 65537, WORK_CAP = 20000;
  const HELPER_STEP_CAP = 1000000;
  const SCALE = 1n << 256n;
  class InputRejected extends Error {
    constructor(reason) { super(reason); this.name = "InputRejected"; }
  }
  class BoundNotEstablished extends Error {
    constructor(reason) { super(reason); this.name = "BoundNotEstablished"; }
  }
  class ArithmeticBudgetExceeded extends Error {
    constructor(reason) { super(reason); this.name = "ArithmeticBudgetExceeded"; }
  }
  function need(ok, reason) {
    if (!ok) throw new InputRejected(reason);
  }
  function plain(x) {
    return x !== null && typeof x === "object" &&
      Object.getPrototypeOf(x) === Object.prototype;
  }
  function bitLength(n) {
    if (n < 0n) n = -n;
    return n === 0n ? 0 : n.toString(2).length;
  }
  class Work {
    constructor(trace) {
      this.data = {attempted: 0, admitted: 0, returned: 0, validated: 0,
        counts: {}, maximum_integer_bits: 0, maximum_fraction_bits: 0};
      this.helpers = {attempted: 0, admitted: 0, returned: 0, validated: 0,
        counts: {}, maximum_temporary_integer_bits: 0};
      trace.arithmetic = this.data;
      trace.helper_steps = this.helpers;
    }
    temp(value) {
      if (typeof value !== "bigint")
        throw new ArithmeticBudgetExceeded("INTERNAL_BIGINT_REQUIRED");
      const bits = bitLength(value);
      this.helpers.maximum_temporary_integer_bits =
        Math.max(this.helpers.maximum_temporary_integer_bits, bits);
      if (bits > TEMPORARY_BITS)
        throw new ArithmeticBudgetExceeded("TEMPORARY_INTEGER_BITS");
      return value;
    }
    step(name, body) {
      const d = this.helpers;
      d.attempted += 1;
      if (d.attempted > HELPER_STEP_CAP)
        throw new ArithmeticBudgetExceeded("HELPER_STEP_CAP");
      d.admitted += 1;
      d.counts[name] = (d.counts[name] || 0) + 1;
      const value = body();
      d.returned += 1;
      this.temp(value);
      d.validated += 1;
      return value;
    }
    gcd(a, b) {
      if (a < 0n) a = -a;
      if (b < 0n) b = -b;
      this.temp(a); this.temp(b);
      while (b !== 0n) {
        const rem = this.step("gcd.remainder", () => a % b);
        a = b; b = rem;
      }
      return a;
    }
    canonical(n, d) {
      need(d !== 0n, "NONZERO_DENOMINATOR");
      this.temp(n); this.temp(d);
      if (d < 0n) { n = -n; d = -d; }
      const g = this.gcd(n, d);
      return {n: n / g, d: d / g};
    }
    compare(a, b) {
      const left = this.step("comparison.cross_product",
        () => a.n * b.d);
      const right = this.step("comparison.cross_product",
        () => b.n * a.d);
      return left < right ? -1 : left > right ? 1 : 0;
    }
    isqrt(n) {
      need(n >= 0n, "NONNEGATIVE_SQRT");
      this.temp(n);
      // Exactly ceil(bitLength(n)/2) restoring base-4 steps.
      // prefix = root^2 + remainder; 0 <= remainder < 2*root + 1.
      const pairs = Math.ceil(bitLength(n) / 2);
      let root = 0n, remainder = 0n;
      for (let pos = pairs - 1; pos >= 0; pos -= 1) {
        this.step("isqrt.base4_pair", () => {
          remainder = this.temp((remainder << 2n) |
            ((n >> BigInt(2 * pos)) & 3n));
          root = this.temp(root << 1n);
          const trial = this.temp((root << 1n) + 1n);
          if (remainder >= trial) {
            remainder = this.temp(remainder - trial);
            root = this.temp(root + 1n);
          }
          return root;
        });
      }
      return root;
    }
    call(name, body, rational = false) {
      const d = this.data;
      d.attempted += 1;
      if (d.attempted > WORK_CAP)
        throw new ArithmeticBudgetExceeded("EXPLICIT_WORK_CAP");
      d.admitted += 1;
      d.counts[name] = (d.counts[name] || 0) + 1;
      const value = body();
      d.returned += 1;
      if (rational) {
        need(value && typeof value.n === "bigint" &&
          typeof value.d === "bigint" && value.d > 0n, "INTERNAL_RATIONAL");
        const bits = Math.max(bitLength(value.n), bitLength(value.d));
        d.maximum_fraction_bits = Math.max(d.maximum_fraction_bits, bits);
        if (bits > FRACTION_BITS)
          throw new ArithmeticBudgetExceeded("CANONICAL_FRACTION_BITS");
      } else {
        this.temp(value);
        const bits = bitLength(value);
        d.maximum_integer_bits = Math.max(d.maximum_integer_bits, bits);
        if (bits > INTEGER_BITS)
          throw new ArithmeticBudgetExceeded("RETAINED_INTEGER_BITS");
      }
      d.validated += 1;
      return value;
    }
    add(a, b) { return this.call("integer.add", () => a + b); }
    sub(a, b) { return this.call("integer.subtract", () => a - b); }
    mul(a, b) { return this.call("integer.multiply", () => a * b); }
    shift(a, b) {
      need(Number.isInteger(b) && b >= 0 && b <= 512, "SHIFT_RANGE");
      return this.call("integer.left_shift", () => a << BigInt(b));
    }
    floorDiv(a, b) {
      need(a >= 0n && b > 0n, "NONNEGATIVE_DIVISION");
      return this.call("integer.floor_divide", () => a / b);
    }
    ceilDiv(a, b) {
      need(a >= 0n && b > 0n, "NONNEGATIVE_DIVISION");
      return this.call("integer.ceil_divide", () =>
        this.temp(this.temp(a + b) - 1n) / b);
    }
    root(a) { return this.call("integer.isqrt", () => this.isqrt(a)); }
    fraction(n, d = 1n) {
      need(d > 0n, "POSITIVE_DENOMINATOR");
      return this.call("fraction.construct", () => this.canonical(n, d), true);
    }
    fadd(a, b) {
      return this.call("fraction.add", () => this.canonical(
        this.temp(this.temp(a.n * b.d) + this.temp(b.n * a.d)),
        this.temp(a.d * b.d)), true);
    }
    fsub(a, b) {
      return this.call("fraction.subtract", () => this.canonical(
        this.temp(this.temp(a.n * b.d) - this.temp(b.n * a.d)),
        this.temp(a.d * b.d)), true);
    }
    fmul(a, b) {
      return this.call("fraction.multiply", () =>
        this.canonical(this.temp(a.n * b.n), this.temp(a.d * b.d)), true);
    }
    fdiv(a, b) {
      need(b.n !== 0n, "NONZERO_DIVISOR");
      return this.call("fraction.divide", () =>
        this.canonical(this.temp(a.n * b.d), this.temp(a.d * b.n)), true);
    }
  }
  function inputFraction(pair, work) {
    need(Array.isArray(pair) && pair.length === 2, "RATIONAL_PAIR");
    for (const token of pair) {
      need(typeof token === "string" && token.length >= 1 &&
        token.length <= 39 && /^[0-9]+$/.test(token), "INTEGER_DECIMAL_TOKEN");
      need(token === "0" || token[0] !== "0", "CANONICAL_INTEGER_TOKEN");
    }
    const n = BigInt(pair[0]), d = BigInt(pair[1]);
    need(d > 0n, "POSITIVE_INPUT_DENOMINATOR");
    need(bitLength(n) <= INPUT_BITS && bitLength(d) <= INPUT_BITS, "INPUT_BIT_CAP");
    const common = work.call("input.gcd", () => work.gcd(n, d));
    need(common === 1n, "CANONICAL_RATIONAL_REQUIRED");
    return work.fraction(n, d);
  }
  function rat(value) {
    return {numerator: value.n.toString(), denominator: value.d.toString()};
  }
  function interval(lo, hi, work) {
    need(work.compare(lo, hi) <= 0, "INTERNAL_INTERVAL_ORDER");
    return {lower: rat(lo), upper: rat(hi)};
  }
  function logFromAtanhRatio(n, d, work, trace) {
    need(n >= 0n && d > 0n && work.mul(3n, n) <= d, "ATANH_DOMAIN");
    trace.log_series_attempted += 1;
    const scaled = work.mul(SCALE, n);
    const zlo = work.floorDiv(scaled, d), zhi = work.ceilDiv(scaled, d);
    const squareLo = work.floorDiv(work.mul(zlo, zlo), SCALE);
    const squareHi = work.ceilDiv(work.mul(zhi, zhi), SCALE);
    let powerLo = zlo, powerHi = zhi, sumLo = 0n, sumHi = 0n;
    for (let j = 0; j < LOG_TERMS; j += 1) {
      trace.series_terms_attempted += 1;
      const odd = BigInt(2 * j + 1);
      const termLo = work.floorDiv(powerLo, odd);
      const termHi = work.ceilDiv(powerHi, odd);
      sumLo = work.add(sumLo, termLo);
      sumHi = work.add(sumHi, termHi);
      trace.series_terms_completed += 1;
      if (j + 1 < LOG_TERMS) {
        powerLo = work.floorDiv(work.mul(powerLo, squareLo), SCALE);
        powerHi = work.ceilDiv(work.mul(powerHi, squareHi), SCALE);
      }
    }
    const lower = work.mul(2n, sumLo);
    const upper = work.add(work.mul(2n, sumHi), n === 0n ? 0n : 1n);
    need(0n <= lower && lower <= upper, "INTERNAL_LOG_ORDER");
    trace.log_series_completed += 1;
    return [lower, upper];
  }
  function minusLog(q, logTwo, work, trace) {
    const n = q.n, d = q.d;
    need(0n < n && n < d, "STRICT_Q_DOMAIN");
    trace.range_reductions_attempted += 1;
    let exponent = Math.max(0, bitLength(d) - bitLength(n));
    let shifted = work.shift(n, exponent);
    if (shifted < d) {
      exponent += 1;
      shifted = work.shift(n, exponent);
    }
    need(d <= shifted && shifted < work.mul(2n, d), "RANGE_REDUCTION");
    const [logLo, logHi] = logFromAtanhRatio(
      work.sub(shifted, d), work.add(shifted, d), work, trace);
    let lower = work.sub(work.mul(BigInt(exponent), logTwo[0]), logHi);
    const upper = work.sub(work.mul(BigInt(exponent), logTwo[1]), logLo);
    if (lower < 0n) lower = 0n;
    need(lower <= upper, "INTERNAL_MINUS_LOG_ORDER");
    trace.range_reductions_completed += 1;
    trace.log_witnesses.push({q: rat(q), dyadic_exponent: exponent,
      negative_log_lower_units: lower.toString(),
      negative_log_upper_units: upper.toString(), scale_bits: LOG_BITS});
    return [work.fraction(lower, SCALE), work.fraction(upper, SCALE)];
  }
  function sqrtInterval(lo, hi, work, trace) {
    need(lo.n > 0n && work.compare(lo, hi) <= 0, "POSITIVE_VARIANCE_INTERVAL");
    const answers = [];
    for (const [value, upper] of [[lo, false], [hi, true]]) {
      trace.sqrt_attempted += 1;
      const scaledN = work.shift(value.n, 2 * LOG_BITS);
      const quotient = work.floorDiv(scaledN, value.d);
      let root = work.root(quotient);
      const rootSquareScaled = work.mul(work.mul(root, root), value.d);
      const successor = work.add(root, 1n);
      const successorSquareScaled = work.mul(
        work.mul(successor, successor), value.d);
      need(rootSquareScaled <= scaledN && scaledN < successorSquareScaled,
        "ISQRT_ENDPOINT_WITNESS");
      if (upper && rootSquareScaled !== scaledN) root = successor;
      answers.push(work.fraction(root, SCALE));
      trace.sqrt_completed += 1;
    }
    return answers;
  }
  function invertLaplaceBox(request, trace) {
    if (!plain(trace) || Reflect.ownKeys(trace).length !== 0)
      throw new InputRejected("EMPTY_PLAIN_TRACE_REQUIRED");
    Object.assign(trace, {schema: SCHEMA, implementation: VERSION,
      status: "entered", attempted: 1, returned: 0, validated: 0,
      enclosure_completed: 0, log_series_attempted: 0, log_series_completed: 0,
      series_terms_attempted: 0, series_terms_completed: 0,
      range_reductions_attempted: 0, range_reductions_completed: 0,
      sqrt_attempted: 0, sqrt_completed: 0, log_witnesses: [], partial: {}});
    try {
      const work = new Work(trace);
      const fields = ["schema", "observation_contract", "law_id", "source_id",
        "rho1", "rho2", "distance", "q1", "q2"];
      need(plain(request) && Reflect.ownKeys(request).length === fields.length &&
        Reflect.ownKeys(request).every(k => typeof k === "string" &&
          k.length <= 32 && fields.includes(k)), "REQUEST_FIELDS");
      need(request.schema === SCHEMA, "SCHEMA_VERSION");
      need(request.observation_contract === CONTRACT,
        "UNCONDITIONAL_CONTINUOUS_CONTRACT_REQUIRED");
      for (const name of ["law_id", "source_id"]) {
        const value = request[name];
        need(typeof value === "string" && value.length >= 1 && value.length <= 128 &&
          /^[\x20-\x7e]+$/.test(value), "DECLARED_ID_FORMAT");
      }
      const rho1 = inputFraction(request.rho1, work);
      const rho2 = inputFraction(request.rho2, work);
      const distance = inputFraction(request.distance, work);
      need(rho1.n > 0n && work.compare(rho1, rho2) < 0 &&
        distance.n > 0n, "POSITIVE_ORDERED_GEOMETRY");
      const boxes = [];
      for (const name of ["q1", "q2"]) {
        const box = request[name];
        need(Array.isArray(box) && box.length === 2, "Q_INTERVAL_SHAPE");
        const lo = inputFraction(box[0], work), hi = inputFraction(box[1], work);
        need(lo.n > 0n && work.compare(lo, hi) <= 0 && hi.n < hi.d,
          "STRICT_Q_INTERVAL");
        boxes.push([lo, hi]);
      }
      trace.status = "enclosing_logs";
      const logTwo = logFromAtanhRatio(1n, 3n, work, trace);
      trace.log_two = {lower_units: logTwo[0].toString(),
        upper_units: logTwo[1].toString(), scale_bits: LOG_BITS};
      const roots = [];
      for (const [lo, hi] of boxes) {
        const loNegativeLog = minusLog(lo, logTwo, work, trace);
        const hiNegativeLog = minusLog(hi, logTwo, work, trace);
        const lower = work.fdiv(hiNegativeLog[0], distance);
        const upper = work.fdiv(loNegativeLog[1], distance);
        roots.push([lower, upper]);
      }
      trace.partial.root_intervals = roots.map(b => interval(b[0], b[1], work));
      if (!roots.every(b => b[0].n > 0n && work.compare(b[0], b[1]) <= 0))
        throw new BoundNotEstablished("POSITIVE_ROOT_LOWER_NOT_RESOLVED");
      const [[l1, u1], [l2, u2]] = roots;
      if (work.compare(l2, u1) <= 0)
        throw new BoundNotEstablished("ROOT_BOXES_NOT_STRICTLY_SEPARATED");
      const nlo = work.fsub(work.fdiv(rho2, u2), work.fdiv(rho1, l1));
      if (nlo.n <= 0n)
        throw new BoundNotEstablished("UNIFORM_POSITIVE_VARIANCE_NOT_ESTABLISHED");
      const nhi = work.fsub(work.fdiv(rho2, l2), work.fdiv(rho1, u1));
      const dlo = work.fsub(l2, u1), dhi = work.fsub(u2, l1);
      const two = work.fraction(2n);
      const vlo = work.fdiv(work.fmul(two, nlo), dhi);
      const vhi = work.fdiv(work.fmul(two, nhi), dlo);
      need(vlo.n > 0n && work.compare(vlo, vhi) <= 0, "INTERNAL_VARIANCE_ORDER");
      const mulo = work.fsub(work.fdiv(rho1, u1),
        work.fdiv(work.fmul(vhi, u1), two));
      const muhi = work.fsub(work.fdiv(rho1, l1),
        work.fdiv(work.fmul(vlo, l1), two));
      const [sigmaLo, sigmaHi] = sqrtInterval(vlo, vhi, work, trace);
      need(sigmaLo.n >= 0n && work.compare(sigmaLo, sigmaHi) <= 0,
        "INTERNAL_SIGMA_ORDER");
      const result = {schema: SCHEMA, implementation: VERSION, status: "enclosed",
        observation_contract: CONTRACT, law_id: request.law_id,
        source_id: request.source_id,
        identity_scope: "caller declarations; not authenticated provenance",
        known: {rho1: rat(rho1), rho2: rat(rho2), distance: rat(distance)},
        q_intervals: boxes.map(b => interval(b[0], b[1], work)),
        root_intervals: roots.map(b => interval(b[0], b[1], work)),
        mu: interval(mulo, muhi, work), variance: interval(vlo, vhi, work),
        sigma: interval(sigmaLo, sigmaHi, work),
        sigma_strictly_positive_from_variance: true,
        sigma_reported_lower_is_positive: sigmaLo.n > 0n,
        precision: {log_bits: LOG_BITS, log_terms: LOG_TERMS, sqrt_bits: LOG_BITS},
        scope: "common constant drift and positive variance; exact " +
          "unconditional continuous first-hit Laplace intervals",
        statistical_confidence_constructed: false,
        general_parameter_field_identification: false};
      trace.enclosure_completed = 1;
      trace.returned = 1;
      trace.validated = 1;
      trace.status = "enclosed";
      return result;
    } catch (error) {
      if (error instanceof BoundNotEstablished) {
        trace.status = "not_established";
        trace.reason = error.message;
        const result = {schema: SCHEMA, implementation: VERSION,
          status: "not_established", reason: error.message, enclosure: null,
          partial: trace.partial,
          meaning: "the fixed sufficient box method did not establish " +
            "the enclosure; compatible models may still exist"};
        trace.returned = 1;
        trace.validated = 1;
        return result;
      }
      trace.status = error instanceof InputRejected ? "input_rejected" :
        error instanceof ArithmeticBudgetExceeded ? "arithmetic_budget_rejected" :
        "failed";
      trace.error_type = error && typeof error.name === "string" ?
        error.name : "UnknownThrownValue";
      trace.reason = String(error && error.message !== undefined ?
        error.message : error).slice(0, 256);
      throw error;
    }
  }
  return Object.freeze({
    version: VERSION, schema: SCHEMA, observationContract: CONTRACT,
    limits: Object.freeze({log_bits: LOG_BITS, log_terms: LOG_TERMS,
      input_bits: INPUT_BITS, canonical_fraction_bits: FRACTION_BITS,
      retained_integer_bits: INTEGER_BITS, temporary_integer_bits: TEMPORARY_BITS,
      arithmetic_work_cap: WORK_CAP, helper_step_cap: HELPER_STEP_CAP}),
    invertLaplaceBox: invertLaplaceBox
  });
}
