package org.trillionnium.hepta.local;

import java.math.BigInteger;
import java.security.MessageDigest;

/** Local Java interpretation of one build-admitted official Core v8 scalar
 * program. It is not an arbitrary-Core verifier or a native ELF executor.
 * New programs must first pass the unchanged original compiler/verifier and
 * Android scalar profile, then receive a new generated product binding. */
final class HiaScalarInterpreter {
    private HiaScalarInterpreter() { }
    static final class Program {
        final String coreSha256, function;
        final int coreBytes, parameterCount, resultSlot, resultWidth;
        private final int[] widths, codes, left, right;
        private final long[] constants;
        Program(String hash, int bytes, String function, int parameters,
                int resultSlot, int resultWidth, int[] widths, int[] codes,
                int[] left, int[] right, long[] constants) {
            need(hash != null && hash.matches("[0-9a-f]{64}") && bytes > 0 && bytes <= 1048576,
                    "fixed admitted Core identity");
            need(function != null && function.length() > 0 && function.length() <= 256,
                    "fixed scalar entry");
            need(parameters >= 0 && parameters <= 6 && codes != null && codes.length <= 64,
                    "bounded original scalar profile");
            need(widths != null && widths.length == parameters + codes.length && left != null
                    && right != null && constants != null && left.length == codes.length
                    && right.length == codes.length && constants.length == codes.length,
                    "complete fixed instruction table");
            this.widths = widths.clone(); this.codes = codes.clone();
            this.left = left.clone(); this.right = right.clone(); this.constants = constants.clone();
            for (int width : this.widths) need(width == 8 || width == 32 || width == 64, "unsigned width");
            need(resultSlot >= 0 && resultSlot < this.widths.length && this.widths[resultSlot] == resultWidth,
                    "original scalar return slot and width");
            for (int i = 0; i < this.codes.length; i++) {
                int destination = parameters + i, width = this.widths[destination], code = this.codes[i];
                need(code >= 0 && code <= 3, "only const/add/sub/mul");
                if (code == 0) {
                    need(this.left[i] == -1 && this.right[i] == -1 &&
                            normalize(this.constants[i], width) == this.constants[i], "constant binding");
                } else {
                    need(this.left[i] >= 0 && this.right[i] >= 0 && this.left[i] < destination &&
                            this.right[i] < destination, "already-defined scalar operands");
                    need(this.widths[this.left[i]] == width && this.widths[this.right[i]] == width,
                            "same verified operand widths");
                }
            }
            coreSha256 = hash; coreBytes = bytes; this.function = function;
            parameterCount = parameters; this.resultSlot = resultSlot; this.resultWidth = resultWidth;
        }
    }
    static final class Result {
        final String coreSha256, function, executionKind, vmName;
        final long bits;
        final int width, steps;
        private Result(Program p, long bits) {
            coreSha256 = p.coreSha256; function = p.function; this.bits = bits;
            width = p.resultWidth; steps = p.codes.length + 2;
            executionKind = "java_scalar_interpreter";
            vmName = System.getProperty("java.vm.name", "unknown");
        }
        String unsignedDecimal() {
            if (bits >= 0) return Long.toString(bits);
            return BigInteger.valueOf(bits & Long.MAX_VALUE).setBit(63).toString();
        }
    }
    static Result evaluate(byte[] canonicalCore, String[] unsignedArguments) {
        // All program tables come from the fixed generated class, never from a
        // caller-supplied checked=true, budget ID, receipt or instruction array.
        Program p = HiaCompiledScalar.program();
        need(canonicalCore != null && canonicalCore.length == p.coreBytes,
                "exact build-admitted canonical Core bytes");
        need(hash(canonicalCore.clone()).equals(p.coreSha256), "canonical Core changed");
        need(unsignedArguments != null && unsignedArguments.length == p.parameterCount,
                "original scalar arity");
        String[] arguments = unsignedArguments.clone();
        long[] values = new long[p.widths.length];
        for (int i = 0; i < arguments.length; i++) {
            String text = arguments[i];
            need(text != null && text.matches("0|[1-9][0-9]{0,19}"), "canonical unsigned decimal argument");
            BigInteger integer = new BigInteger(text);
            need(integer.signum() >= 0 && integer.bitLength() <= p.widths[i], "unsigned argument range");
            values[i] = integer.longValue();
        }
        for (int i = 0; i < p.codes.length; i++) {
            long value;
            switch (p.codes[i]) {
                case 0: value = p.constants[i]; break;
                case 1: value = values[p.left[i]] + values[p.right[i]]; break;
                case 2: value = values[p.left[i]] - values[p.right[i]]; break;
                case 3: value = values[p.left[i]] * values[p.right[i]]; break;
                default: throw new IllegalStateException("unreachable scalar opcode");
            }
            values[p.parameterCount + i] = normalize(value, p.widths[p.parameterCount + i]);
        }
        return new Result(p, normalize(values[p.resultSlot], p.resultWidth));
    }
    private static long normalize(long value, int width) {
        return width == 64 ? value : value & ((1L << width) - 1);
    }
    private static String hash(byte[] raw) {
        try {
            StringBuilder out = new StringBuilder(64);
            for (byte b : MessageDigest.getInstance("SHA-256").digest(raw)) {
                out.append(Character.forDigit((b >>> 4) & 15, 16));
                out.append(Character.forDigit(b & 15, 16));
            }
            return out.toString();
        } catch (java.security.NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
    static void need(boolean value, String reason) {
        if (!value) throw new IllegalArgumentException("hia_scalar_interpreter: " + reason);
    }
}
