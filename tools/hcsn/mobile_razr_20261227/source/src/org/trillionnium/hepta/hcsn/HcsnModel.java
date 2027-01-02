package org.trillionnium.hepta.hcsn;

import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;

/** The fixed, captured HCSNRZR1 model. Loading never dispatches inference. */
public final class HcsnModel {
    public static final int INPUTS = 32, WIDTH = 32, HEADS = 28, STATE = 64;
    public static final int FLOATS = 4092, BYTES = 64 + FLOATS * 4;
    public static final int DRIVE_W = 0, DRIVE_B = 1024;
    public static final int TIME_W = 1056, TIME_B = 2080;
    public static final int GATE_W = 2112, GATE_B = 3136;
    public static final int HEAD_W = 3168, HEAD_B = 4064;
    private final float[] weights;
    public final String sha256;

    private HcsnModel(float[] weights, String sha256) {
        this.weights = weights;
        this.sha256 = sha256;
    }

    public static HcsnModel read(File file, String expectedSha256) throws IOException {
        if (!file.isFile() || file.length() != BYTES) {
            throw new IOException("model must be a 16432-byte regular file");
        }
        byte[] data = new byte[BYTES];
        try (FileInputStream stream = new FileInputStream(file)) {
            int offset = 0;
            while (offset < data.length) {
                int n = stream.read(data, offset, data.length - offset);
                if (n < 0) throw new IOException("short model read");
                if (n == 0) continue;
                offset += n;
            }
            if (stream.read() != -1) throw new IOException("oversized model");
        }
        return fromBytes(data, expectedSha256);
    }

    public static HcsnModel fromBytes(byte[] bytes, String expectedSha256) {
        if (bytes.length != BYTES || expectedSha256 == null
                || !expectedSha256.matches("[0-9a-f]{64}")) {
            throw new IllegalArgumentException("exact model bytes and SHA-256 required");
        }
        byte[] data = bytes.clone();
        String actual = hash(data);
        if (!actual.equals(expectedSha256)) throw new IllegalArgumentException("model SHA-256 mismatch");
        byte[] magic = new byte[] {'H','C','S','N','R','Z','R','1'};
        if (!Arrays.equals(magic, Arrays.copyOf(data, 8))) {
            throw new IllegalArgumentException("wrong model magic");
        }
        ByteBuffer b = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        b.position(8);
        int[] expected = {1, 0x01020304, 64, FLOATS, INPUTS, WIDTH, HEADS, STATE,
                          1, 1, 1, 1, 0, 0};
        for (int value : expected) {
            if (b.getInt() != value) throw new IllegalArgumentException("unsupported model header");
        }
        float[] weights = new float[FLOATS];
        for (int i = 0; i < weights.length; i++) {
            weights[i] = b.getFloat();
            if (!finite(weights[i]) || Math.abs(weights[i]) > 16f) {
                throw new IllegalArgumentException("finite model weights bounded by 16 required");
            }
        }
        return new HcsnModel(weights, actual);
    }

    public float weight(int i) { return weights[i]; }
    public float[] weightsCopy() { return weights.clone(); }

    public static float[] initialState() {
        float[] state = new float[STATE];
        Arrays.fill(state, 0.5f);
        return state;
    }

    public static void validateInput(float[] x) {
        if (x.length != INPUTS) throw new IllegalArgumentException("32 input features required");
        for (float v : x) {
            if (!finite(v) || v < 0 || v > 1) throw new IllegalArgumentException("feature outside [0,1]");
        }
        if (Float.floatToRawIntBits(x[31]) != Float.floatToRawIntBits(1f)) {
            throw new IllegalArgumentException("feature 31 must be exactly one");
        }
    }

    public static void validateState(float[] s) {
        if (s.length != STATE) throw new IllegalArgumentException("64 state values required");
        for (float v : s) {
            if (!finite(v) || v < 0 || v > 1) throw new IllegalArgumentException("state outside [0,1]");
        }
    }

    public static boolean finite(float v) { return !Float.isNaN(v) && !Float.isInfinite(v); }

    public static byte[] floatBytes(float[] values) {
        ByteBuffer b = ByteBuffer.allocate(values.length * 4).order(ByteOrder.LITTLE_ENDIAN);
        for (float f : values) b.putFloat(f);
        return b.array();
    }

    public static String floatHash(float[] values) { return hash(floatBytes(values)); }

    public static String hash(byte[] data) {
        try {
            byte[] result = MessageDigest.getInstance("SHA-256").digest(data);
            StringBuilder hex = new StringBuilder(64);
            for (byte v : result) {
                hex.append(Character.forDigit((v >>> 4) & 15, 16));
                hex.append(Character.forDigit(v & 15, 16));
            }
            return hex.toString();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException("SHA-256 unavailable", e);
        }
    }
}
