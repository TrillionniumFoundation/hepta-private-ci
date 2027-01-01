"use strict";

// SOURCE ONLY. Declaring this function does not evaluate any numerical claim.
// The caller must separately authorize one invocation and retain its result.
function verifyFirstHitZeroCountV1() {
  const limits = Object.freeze({
    power_calls: 24,
    relation_calls: 12,
    claims: 7,
    exponent: 45176,
    exponent_iterations_per_call: 16,
    exponent_iterations_total: 384,
    multiplications: 1024,
    integer_bits: 600000,
    bit_inspections: 4096,
    serialized_result_ascii_bytes_bound: 16384
  });
  const result = {
    schema: "pft.first_hit.zero_count_reference.v1",
    status: "entered",
    scope: "fixed integer claims; no data, model, sampling, or CP root computation",
    limits,
    counts: {
      claims_attempted: 0, claims_returned: 0, claims_validated: 0,
      power_attempted: 0, power_returned: 0, exponent_iterations: 0,
      multiplication_attempted: 0, multiplication_returned: 0,
      relation_attempted: 0, relation_returned: 0,
      bit_inspections: 0, max_integer_bits: 0,
      plan_checks_attempted: 0, plan_checks_validated: 0
    },
    claims: [],
    plan_counts_validated: false,
    error: null
  };
  const c = result.counts;
  const knownCodes = new Set([
    "CLAIM_CAP", "POWER_CAP", "RELATION_CAP", "MULTIPLICATION_CAP",
    "BIT_INSPECTION_CAP", "INTEGER_DOMAIN", "INTEGER_BIT_CAP",
    "MULTIPLICATION_PRE_BIT_CAP", "POWER_INPUT",
    "POWER_ITERATION_CAP", "TOTAL_ITERATION_CAP",
    "RELATION_INPUT", "PLAN_COUNTS"
  ]);
  function reject(code) {
    const error = new Error(code);
    error.name = "FirstHitReferenceRejected";
    error.code = code;
    throw error;
  }
  function attempted(field, cap, code) {
    c[field] += 1;
    if (c[field] > cap) reject(code);
  }
  function bits(value) {
    attempted("bit_inspections", limits.bit_inspections, "BIT_INSPECTION_CAP");
    if (typeof value !== "bigint" || value < 0n) reject("INTEGER_DOMAIN");
    const size = value === 0n ? 0 : value.toString(2).length;
    if (size > c.max_integer_bits) c.max_integer_bits = size;
    if (size > limits.integer_bits) reject("INTEGER_BIT_CAP");
    return size;
  }
  function multiply(a, b) {
    attempted("multiplication_attempted", limits.multiplications, "MULTIPLICATION_CAP");
    const aBits = bits(a);
    const bBits = bits(b);
    // This sufficient bound is checked BEFORE allocating the product.
    if (aBits + bBits > limits.integer_bits) reject("MULTIPLICATION_PRE_BIT_CAP");
    const product = a * b;
    c.multiplication_returned += 1;
    bits(product);
    return product;
  }
  function power(base, exponent) {
    attempted("power_attempted", limits.power_calls, "POWER_CAP");
    if (!Number.isSafeInteger(base) || base < 1 || base > 10000 ||
        !Number.isSafeInteger(exponent) || exponent < 0 ||
        exponent > limits.exponent) reject("POWER_INPUT");
    let factor = BigInt(base);
    let accumulator = 1n;
    let remaining = exponent;
    let iterations = 0;
    bits(factor);
    while (remaining > 0) {
      iterations += 1;
      if (iterations > limits.exponent_iterations_per_call) reject("POWER_ITERATION_CAP");
      attempted("exponent_iterations", limits.exponent_iterations_total, "TOTAL_ITERATION_CAP");
      if (remaining % 2 === 1) accumulator = multiply(accumulator, factor);
      remaining = Math.floor(remaining / 2); // Exact integer control, not a log estimate.
      // Never compute the unused next square after remaining becomes zero.
      if (remaining > 0) factor = multiply(factor, factor);
    }
    bits(accumulator);
    c.power_returned += 1;
    return accumulator;
  }
  function relation(record, label, scale, baseLeft, baseRight, exponent, operator) {
    const item = {
      label,
      left: {scale, base: baseLeft, exponent},
      relation: operator,
      right: {scale: 1, base: baseRight, exponent},
      left_bits: null, right_bits: null, holds: null
    };
    record.inequalities.push(item); // Preserve the planned/current item before work.
    if (!Number.isSafeInteger(scale) || scale < 1 || scale > 8400 ||
        (operator !== "<=" && operator !== ">" && operator !== "<")) reject("RELATION_INPUT");
    const left = multiply(BigInt(scale), power(baseLeft, exponent));
    const right = power(baseRight, exponent);
    item.left_bits = bits(left);
    item.right_bits = bits(right);
    attempted("relation_attempted", limits.relation_calls, "RELATION_CAP");
    if (operator === "<=") item.holds = left <= right;
    else if (operator === ">") item.holds = left > right;
    else item.holds = left < right;
    c.relation_returned += 1;
    return item.holds;
  }
  function beginClaim(id, kind, data) {
    attempted("claims_attempted", limits.claims, "CLAIM_CAP");
    const record = {id, kind, ...data, inequalities: [], validated: false};
    result.claims.push(record);
    return record;
  }
  function finishClaim(record) {
    c.claims_returned += 1;
    record.validated = record.inequalities.every(item => item.holds === true);
    if (record.validated) c.claims_validated += 1;
  }
  try {
    const minimumCases = [
      ["epsilon_1_100_delta_1_20", 100, 20, 299],
      ["epsilon_1_5000_delta_1_20", 5000, 20, 14978],
      ["epsilon_1_100_delta_1_40", 100, 40, 368],
      ["epsilon_1_5000_delta_1_40", 5000, 40, 18443],
      ["round_20_epsilon_1_5000_delta_1_8400", 5000, 8400, 45176]
    ];
    for (const [id, denominator, deltaDenominator, n] of minimumCases) {
      const record = beginClaim(id, "minimum_zero_hit_sample_size", {
        epsilon: {numerator: 1, denominator},
        delta: {numerator: 1, denominator: deltaDenominator},
        proposed_n: n
      });
      relation(record, "n_suffices", deltaDenominator, denominator - 1, denominator, n, "<=");
      relation(record, "n_minus_one_fails", deltaDenominator, denominator - 1, denominator, n - 1, ">");
      finishClaim(record);
    }
    const lower = beginClaim("fresh_64_zero_hits_lower", "strict_cp_upper_bracket", {
      n: 64, k: 0, delta: {numerator: 1, denominator: 20},
      statement: "U(0;64,1/20) > 457/10000"
    });
    relation(lower, "strict_lower", 20, 9543, 10000, 64, ">");
    finishClaim(lower);
    const upper = beginClaim("fresh_64_zero_hits_upper", "strict_cp_upper_bracket", {
      n: 64, k: 0, delta: {numerator: 1, denominator: 20},
      statement: "U(0;64,1/20) < 229/5000"
    });
    relation(upper, "strict_upper", 20, 4771, 5000, 64, "<");
    finishClaim(upper);
    c.plan_checks_attempted += 1;
    if (c.claims_returned !== 7 || c.power_returned !== 24 ||
        c.relation_returned !== 12 ||
        c.multiplication_attempted !== c.multiplication_returned) reject("PLAN_COUNTS");
    c.plan_checks_validated += 1;
    result.plan_counts_validated = true;
    result.status = c.claims_validated === 7 ? "completed_passed" : "completed_failed";
  } catch (error) {
    result.status = "not_established";
    const name = error && typeof error.name === "string" ? error.name : "UnknownError";
    const permittedNames = new Set([
      "FirstHitReferenceRejected", "Error", "TypeError", "RangeError",
      "ReferenceError", "SyntaxError"
    ]);
    result.error = {
      name: permittedNames.has(name) ? name : "OtherOrdinaryError",
      code: error && knownCodes.has(error.code) ? error.code : "ORDINARY_EXCEPTION_NO_RAW_DETAIL"
    };
  }
  // All returned strings are fixed ASCII. No computed large integer is serialized.
  // The field-count proof in the protocol bounds ordinary results below 16 KiB.
  // Process termination/OOM cannot be converted into a successful return by this code.
  return result;
}
