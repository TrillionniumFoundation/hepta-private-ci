package org.trillionnium.hepta.hcsn.renewal;

import java.io.IOException;
import java.lang.reflect.Field;
import java.lang.reflect.Method;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.LinkedHashMap;
import java.util.Map;

/**
 * HOST-only observation of the unchanged Java parser and identity functions.
 * This class is never an APK input. Its distinct capture kernel cannot infer.
 * Compile with the actual pinned four production sources and real android.jar.
 */
public final class HostReadoutIdentityCapture {
    private static final String STEM_SHA =
        "101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
    private static final String CORE_SHA =
        "58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09";
    private static final String PROFILE = "host-parameter-capture-no-inference-v1";
    private static final int TOTAL_BYTES = 158188;
    private static final int[] ROWS = {64,64,64,64,64,64,64,64,64,28,28};
    private static final int[] COLS = {32,64,64,64,64,64,64,64,64,71,71};

    private HostReadoutIdentityCapture() { }

    private static final class CaptureOnlyDenseKernel implements LeasedStemDenseKernel {
        final double[][] values;
        boolean closed;
        CaptureOnlyDenseKernel(double[][] original) {
            require(original != null && original.length == 21, "ORIGINAL_ARRAY_MANIFEST");
            values = new double[original.length][];
            for (int i = 0; i < original.length; i++) values[i] = original[i].clone();
        }
        @Override public double[] dense(int weightIndex, double[] input, long deadline) {
            throw new UnsupportedOperationException("HOST_CAPTURE_ONLY_NO_INFERENCE");
        }
        @Override public String runtimeProfile() { return PROFILE; }
        @Override public String diagnostics() { return "host_capture_only;dense_calls=0"; }
        @Override public void close() { closed = true; }
    }

    private static void require(boolean condition, String code) {
        if (!condition) throw new IllegalArgumentException(code);
    }

    private static String sha(byte[] bytes) throws Exception {
        byte[] digest = MessageDigest.getInstance("SHA-256").digest(bytes);
        StringBuilder out = new StringBuilder(64);
        for (byte b : digest) out.append(String.format(java.util.Locale.ROOT, "%02x", b & 255));
        return out.toString();
    }

    private static byte[] bounded(Path path, int expected) throws IOException {
        require(Files.isRegularFile(path) && Files.size(path) == expected, "INPUT_FILE_SIZE");
        byte[] bytes = Files.readAllBytes(path);
        require(bytes.length == expected, "INPUT_CHANGED_DURING_READ");
        return bytes;
    }

    private static Object originalField(LeasedStemPhoneGlesMixed model, String name) throws Exception {
        Field f = LeasedStemPhoneGlesMixed.class.getDeclaredField(name);
        f.setAccessible(true);
        return f.get(model);
    }

    private static void f32(ByteBuffer out, double value) {
        float stored = (float)value;
        require(Double.isFinite(value) && Float.isFinite(stored) && value == (double)stored,
                "EXACT_STORED_F32_REQUIRED");
        out.putInt(Float.floatToRawIntBits(stored));
    }

    private static byte[] bindings(LeasedStemPhoneGlesMixed model,
                                   CaptureOnlyDenseKernel capture, double[] phone) throws Exception {
        ByteBuffer out = ByteBuffer.allocate(TOTAL_BYTES).order(ByteOrder.LITTLE_ENDIAN);
        out.put("HCSNBND1".getBytes(StandardCharsets.US_ASCII));
        out.putInt(1).putInt(11).putInt(39368).putInt(56);
        out.putInt((Boolean)originalField(model, "exactReceipt") ? 1 : 0);
        for (String name : new String[]{"dtMin","dtMax","eps","initialBoundary","initialReady","residualScale"})
            out.putLong(Double.doubleToRawLongBits((Double)originalField(model, name)));
        for (int index : new int[]{19,20}) {
            require(capture.values[index].length == 15, "MEMORY_SHAPE");
            for (double value : capture.values[index]) out.putLong(Double.doubleToRawLongBits(value));
        }
        int originalCount = 0;
        for (int slot = 0; slot < 11; slot++) {
            int rows = ROWS[slot], cols = COLS[slot];
            out.putInt(slot).putInt(rows).putInt(cols).putInt(rows);
            double[] weights = slot == 10 ? phone : capture.values[slot * 2];
            require(weights.length == rows * cols, "ORIGINAL_WEIGHT_SHAPE");
            for (double value : weights) { f32(out, value); originalCount++; }
            if (slot < 9) {
                double[] bias = capture.values[slot * 2 + 1];
                require(bias.length == rows, "ORIGINAL_BIAS_SHAPE");
                for (double value : bias) { f32(out, value); originalCount++; }
            } else {
                // Native graph ABI has two extra zero biases, not learned parameters.
                for (int i = 0; i < rows; i++) out.putInt(0);
            }
        }
        require(originalCount == 39368 && out.position() == TOTAL_BYTES, "COMPLETE_BINDING_BYTES");
        return out.array();
    }

    private static String quote(String text) {
        StringBuilder out = new StringBuilder("\"");
        for (int i = 0; i < text.length(); i++) {
            char c = text.charAt(i);
            switch (c) {
                case '\\': out.append("\\\\"); break;
                case '"': out.append("\\\""); break;
                case '\n': out.append("\\n"); break;
                case '\r': out.append("\\r"); break;
                case '\t': out.append("\\t"); break;
                default:
                    if (c < 32) out.append(String.format(java.util.Locale.ROOT, "\\u%04x", (int)c));
                    else out.append(c);
            }
        }
        return out.append('"').toString();
    }

    private static String json(Map<String,Object> values) {
        StringBuilder out = new StringBuilder("{\n");
        boolean first = true;
        for (Map.Entry<String,Object> row : values.entrySet()) {
            if (!first) out.append(",\n");
            first = false;
            out.append("  ").append(quote(row.getKey())).append(": ");
            Object v = row.getValue();
            out.append(v instanceof String ? quote((String)v) : String.valueOf(v));
        }
        return out.append("\n}\n").toString();
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 5, "USAGE_STEM_HEAD_HEADSHA_BINDINGS_JSON");
        Path stemPath = Path.of(args[0]), headPath = Path.of(args[1]);
        String headSha = args[2];
        require(headSha.matches("[0-9a-f]{64}"), "EXPLICIT_HEAD_SHA");
        byte[] stem = bounded(stemPath, 151768), head = bounded(headPath, 7952);
        require(sha(stem).equals(STEM_SHA) && sha(head).equals(headSha), "INPUT_SHA_MISMATCH");

        Method readPhone = LeasedStemPhoneGlesMixed.class.getDeclaredMethod(
            "readPhone", byte[].class, String.class);
        readPhone.setAccessible(true);
        double[] phone = (double[])readPhone.invoke(null, head, headSha);
        final CaptureOnlyDenseKernel[] captured = new CaptureOnlyDenseKernel[1];
        LeasedStemDenseKernel.Factory factory = new LeasedStemDenseKernel.Factory() {
            @Override public LeasedStemDenseKernel create(double[][] values, long deadline) {
                require(captured[0] == null, "ONE_ORIGINAL_FACTORY_CALL");
                captured[0] = new CaptureOnlyDenseKernel(values);
                return captured[0];
            }
        };
        Method load = LeasedStemPhoneGlesMixed.class.getDeclaredMethod(
            "load", byte[].class, String.class, String.class,
            LeasedStemDenseKernel.Factory.class, long.class);
        load.setAccessible(true);
        // HOST parsing budget only; this is not an Android/QNN opening or task deadline.
        long hostParseDeadline = System.nanoTime() + 20_000_000_000L;
        LeasedStemPhoneGlesMixed model = (LeasedStemPhoneGlesMixed)load.invoke(
            null, stem, STEM_SHA, headSha, factory, hostParseDeadline);
        byte[] binding;
        Map<String,Object> record = new LinkedHashMap<>();
        try {
            require(captured[0] != null, "ORIGINAL_FACTORY_NOT_CALLED");
            require(model.portableCorePayloadSha256().equals(CORE_SHA), "ORIGINAL_CORE_SHA");
            binding = bindings(model, captured[0], phone);
            record.put("schema", "hepta.phone-stem.host-parser-capture.v1");
            record.put("identity_scope", "HOST_ONLY_CAPTURE_PROFILE_NOT_PHONE_RUNTIME");
            record.put("stem_sha256", STEM_SHA);
            record.put("phone_head_sha256", headSha);
            record.put("core_payload_sha256", model.portableCorePayloadSha256());
            record.put("host_core_id", model.coreId());
            record.put("host_phone_head_id", model.phoneHeadId());
            record.put("host_combined_model_id", model.modelId());
            record.put("host_runtime_profile", model.runtimeProfile());
            record.put("bindings_sha256", sha(binding));
            record.put("bindings_bytes", binding.length);
            record.put("original_model_f32_count", 39368);
            record.put("extra_graph_zero_bias_f32_count", 56);
            record.put("memory_f64_count", 30);
            record.put("config_f64_count", 6);
            record.put("dense_calls", 0);
            record.put("inference_executed", false);
            record.put("gpu_or_npu_executed", false);
            record.put("phone_runtime_identity_claimed", false);
            record.put("business_adoption_allowed", false);
        } finally {
            model.close();
        }
        require(model.closed() && model.cleanupKnown() && captured[0].closed, "CAPTURE_CLOSE");
        record.put("capture_closed", true);
        Files.write(Path.of(args[3]), binding, StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
        Files.writeString(Path.of(args[4]), json(record), StandardCharsets.UTF_8,
            StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE);
        System.out.println("{\"host_capture_complete\":true,\"dense_calls\":0,\"phone_calls\":0}");
    }
}
