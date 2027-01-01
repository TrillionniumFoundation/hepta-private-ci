/* Source-only independent reference. No production quantizer is imported.
   Decode binary32 exactly in units 2^-149; round U/2^133 by quotient/remainder. */
function createCellGateReferenceQuantizerV1() {
  "use strict";
  const SCHEMA = "pft.cell-gate.independent-reference.v1";
  const DEN = 1n << 133n, MAX_UNITS = 1n << 157n, MAX_Q = 1n << 24n;
  function quantizeWord(wordHex, trace) {
    if (trace === null || typeof trace !== "object" ||
        Object.getPrototypeOf(trace) !== Object.prototype || Reflect.ownKeys(trace).length !== 0) {
      throw new TypeError("REFERENCE_TRACE_MUST_BE_EMPTY_PLAIN_OBJECT");
    }
    Object.assign(trace, {schema: SCHEMA, attempted: 1, result_ready: 0,
      word_decode_attempted: 0, word_decode_returned: 0, status: "entered"});
    try {
      if (typeof wordHex !== "string" || wordHex.length !== 8 || !/^[0-9a-f]{8}$/.test(wordHex)) {
        throw new TypeError("REFERENCE_WORD_MUST_BE_CANONICAL_U32_HEX");
      }
      trace.word_decode_attempted = 1;
      const word = BigInt("0x" + wordHex);
      trace.word_decode_returned = 1;
      const negative = (word & 0x80000000n) !== 0n;
      const magnitude = word & 0x7fffffffn;
      let reason = null;
      if (magnitude >= 0x7f800000n) reason = "nonfinite";
      else if (magnitude > 0x43800000n) reason = "outside_abs_256";
      if (reason !== null) {
        const result = Object.freeze({schema: SCHEMA, raw_word_hex: wordHex,
          valid: false, integer_decimal: null, reason: reason, witness: null});
        Object.assign(trace, {status: "classified_invalid", invalid_value_words: 1,
          quantized_words: 0, result_ready: 1});
        return result;
      }
      const exponent = (magnitude >> 23n) & 255n;
      const fraction = magnitude & 0x7fffffn;
      let units;
      if (exponent === 0n) units = fraction;
      else units = ((1n << 23n) + fraction) << (exponent - 1n);
      if (units < 0n || units > MAX_UNITS) throw new RangeError("REFERENCE_UNITS_BOUND");
      const quotient = units / DEN, remainder = units % DEN;
      const twice = 2n * remainder;
      const up = twice > DEN || (twice === DEN && (quotient % 2n) === 1n);
      const absolute = quotient + (up ? 1n : 0n);
      if (quotient < 0n || remainder < 0n || remainder >= DEN || absolute > MAX_Q) {
        throw new RangeError("REFERENCE_INTEGER_BOUND");
      }
      const signed = negative ? -absolute : absolute;
      const witness = Object.freeze({
        sign_bit: negative ? 1 : 0, exponent_field_decimal: exponent.toString(10),
        exact_unsigned_f32_units_decimal: units.toString(10),
        unit_exponent: -149, scaled_round_denominator_exponent: 133,
        quotient_decimal: quotient.toString(10), remainder_decimal: remainder.toString(10),
        increment: up
      });
      const result = Object.freeze({schema: SCHEMA, raw_word_hex: wordHex, valid: true,
        integer_decimal: signed.toString(10), reason: null, witness: witness});
      Object.assign(trace, {status: "quantized", invalid_value_words: 0,
        quantized_words: 1, quotient_remainder_pairs: 1, result_ready: 1});
      return result;
    } catch (error) {
      trace.status = "failed";
      trace.error_type = error && typeof error.name === "string" ? error.name : "Error";
      throw error;
    }
  }
  return Object.freeze({
    schema: SCHEMA, quantizeWord: quantizeWord,
    constants: Object.freeze({
      scale_decimal: "65536", domain_abs_decimal: "256",
      raw_domain_max_hex: "43800000", coordinate_abs_max_decimal: "16777216",
      exact_units_abs_max_power_of_two: 157, scaled_denominator_power_of_two: 133,
      per_call_loops: 0, production_quantizer_reused: false,
      scientific_float_conversion_or_arithmetic_used: false
    })
  });
}
