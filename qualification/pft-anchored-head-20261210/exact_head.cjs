/* Exact arithmetic reference for a separately evaluated output-head residual.
 * All tensor entries arrive as little-endian decoded binary32 words (uint32).
 * No NumPy, model, filesystem, transport or third-party dependency. This
 * reference does not authorize a write to a model. The caller must separately
 * bind model, owner/column ranges, version, session, and the actual context.
 */
"use strict";
const F32_UNIT_BITS = 149n;
const F32_MAX_INT = ((1n << 24n) - 1n) << 253n;
const F32_MAX_SCALED = F32_MAX_INT << F32_UNIT_BITS;
const DUAL_UNIT = 1n << 298n;
const DEAD_ZONE = DUAL_UNIT >> 17n;
function need(ok, msg) { if (!ok) throw new RangeError(msg); }
function absInt(x) { return x < 0n ? -x : x; }
function integerOfF32(word) {
    need(Number.isInteger(word) && word >= 0 && word <= 0xffffffff, "uint32 required");
    const exponent = (word >>> 23) & 255;
    need(exponent !== 255, "nonfinite binary32");
    const fraction = BigInt(word & 0x7fffff);
    const v = exponent === 0 ? fraction : ((1n << 23n) + fraction) << BigInt(exponent - 1);
    return word >>> 31 ? -v : v;
}
function f32AtScale298(word) { return integerOfF32(word) << F32_UNIT_BITS; }
function nearestF32(raw) {
    need(typeof raw === "bigint", "dyadic numerator required");
    const sign = raw < 0n ? 0x80000000 : 0;
    const magnitude = absInt(raw);
    if (magnitude === 0n) return 0;
    const shift = BigInt(Math.max(149, magnitude.toString(2).length - 24));
    const divisor = 1n << shift;
    let q = magnitude >> shift;
    const rem2 = (magnitude & (divisor - 1n)) << 1n;
    if (rem2 > divisor || (rem2 === divisor && (q & 1n) === 1n)) q++;
    const units = q << (shift - F32_UNIT_BITS);
    need(units <= F32_MAX_INT, "rounding would overflow binary32");
    if (units < 1n << 23n) return sign + Number(units);
    const exponent = units.toString(2).length - 23;
    const significand = units >> BigInt(exponent - 1);
    need(exponent >= 1 && exponent <= 254 && significand >= 1n << 23n &&
         significand < 1n << 24n, "invalid normalized result");
    return sign + exponent * 0x800000 + Number(significand - (1n << 23n));
}
function ownerDot(owner, original, replacement, hidden) {
    need(owner === 0 || owner === 1, "owner");
    need(original.length === 256 && replacement.length === 256 && hidden.length === 256,
         "one contiguous 256-column owner slice required");
    let result = 0n;
    for (let k = 0; k < 256; k++) {
        const diff = integerOfF32(replacement[k]) - integerOfF32(original[k]);
        result += diff * integerOfF32(hidden[k]);
    }
    need(absInt(result) <= 512n * F32_MAX_INT * F32_MAX_INT, "impossible local sum");
    return {owner, numerator:result};
}
function encodePartial(partial) {
    need(typeof partial === "bigint" && absInt(partial) <= 512n * F32_MAX_INT * F32_MAX_INT,
         "out of range local numerator");
    let u = BigInt.asUintN(568, partial);
    const buf = new Uint8Array(71);
    for (let j = 0; j < 71; j++) { buf[j] = Number(u & 255n); u >>= 8n; }
    return buf;
}
function decodePartial(buf) {
    need(buf instanceof Uint8Array && buf.length === 71, "exactly 71 little-endian bytes required");
    let u = 0n;
    for (let j = 70; j >= 0; j--) u = (u << 8n) + BigInt(buf[j]);
    const x = BigInt.asIntN(568, u);
    need(absInt(x) <= 512n * F32_MAX_INT * F32_MAX_INT, "out of range local numerator");
    return x;
}
function anchoredOutput(baseWord, left, right, mode) {
    need(left.owner === 0 && right.owner === 1, "ordered disjoint owners required");
    need(mode === "linear" || mode === "deadzone_2^-17", "explicit fixed evaluation profile required");
    for (const part of [left.numerator, right.numerator]) {
        need(typeof part === "bigint" && absInt(part) <= 512n * F32_MAX_INT * F32_MAX_INT,
             "local partial bound");
    }
    const baseline = f32AtScale298(baseWord);
    const correction = left.numerator + right.numerator;
    // A literal word copy preserves the sign of a zero baseline.
    if (correction === 0n || (mode === "deadzone_2^-17" && absInt(correction) <= DEAD_ZONE))
        return baseWord;
    const out = nearestF32(baseline + correction);
    need(absInt(f32AtScale298(out)-baseline) <= 2n * absInt(correction), "nearest result bound");
    return out;
}
function joinedBlock(baseWords, original, replacement, hidden, mode) {
    need(Array.isArray(original) && Array.isArray(replacement) &&
         original.length === replacement.length && original.length === baseWords.length &&
         original.length > 0 && original.length <= 4096 && hidden.length === 512, "head dimensions");
    const out = new Uint32Array(baseWords.length);
    let transmitted = 0;
    for (let i = 0; i < out.length; i++) {
        need(original[i].length === 512 && replacement[i].length === 512, "row width");
        const pieces = [0,1].map(owner => {
            const start = owner*256, end = start+256;
            const part = ownerDot(owner,original[i].slice(start,end),replacement[i].slice(start,end),
                                  hidden.slice(start,end));
            const encoded = encodePartial(part.numerator);
            transmitted += encoded.length;
            return {owner, numerator:decodePartial(encoded)};
        });
        out[i] = anchoredOutput(baseWords[i],pieces[0],pieces[1],mode);
    }
    return {words:out, partialPayloadBytes:transmitted, exactTerms:512*out.length};
}
const AnchoredHead = {integerOfF32, f32AtScale298, nearestF32, ownerDot, encodePartial,
    decodePartial, anchoredOutput, joinedBlock, F32_MAX_INT, F32_MAX_SCALED, DUAL_UNIT, DEAD_ZONE};
if (typeof module !== "undefined" && module.exports) module.exports = AnchoredHead;
