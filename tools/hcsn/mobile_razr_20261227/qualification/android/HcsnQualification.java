package org.trillionnium.hepta.hcsn;

import android.os.Build;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.io.PrintWriter;
import java.io.StringWriter;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.StandardOpenOption;
import java.util.LinkedHashMap;
import java.util.Map;
import org.json.JSONArray;
import org.json.JSONObject;

/** Device-only numerical qualification. It has no Android UI or action API. */
public final class HcsnQualification {
    private static final double STATE_TOLERANCE = 5e-6, HEAD_TOLERANCE = 1e-4;
    private static final double PYTHON_CPU_TOLERANCE = 1e-6;
    private static final int MAX_TRACE_BYTES = 4 * 1024 * 1024, MAX_STEPS = 2048;
    private HcsnQualification() {}

    public static void main(String[] args) {
        final long started = System.nanoTime();
        JSONObject report = new JSONObject(); JSONArray rows = new JSONArray();
        HcsnGpuForward gpu = null; File output = null;
        boolean succeeded = false, cleanupSucceeded = false;
        try {
            Map<String,String> options = options(args);
            output = new File(required(options, "--out"));
            if (output.exists()) throw new IllegalArgumentException("report path already exists");
            long timeoutMs = Long.parseLong(required(options, "--timeout-ms"));
            if (timeoutMs < 1 || timeoutMs > 120000) throw new IllegalArgumentException("timeout-ms must be 1..120000");
            long deadline = started + timeoutMs * 1000000L;
            report.put("schema", "hepta.razr.gles-qualification.v1");
            report.put("architecture", "hepta.razr.hcsn-renewal.v1");
            report.put("cpu_profile", "cpu-f64-prepare-f32-state-head.v1");
            report.put("gpu_profile", "gles31-highp-f32-two-pass.v1");
            report.put("state_absolute_tolerance", STATE_TOLERANCE);
            report.put("head_absolute_tolerance", HEAD_TOLERANCE);
            report.put("python_cpu_absolute_tolerance", PYTHON_CPU_TOLERANCE);
            report.put("deadline_ms", timeoutMs); report.put("cpu_fallback", false);
            report.put("npu_execution_claimed", false); report.put("creates_window_or_reads_screen", false);
            report.put("timing_scope", "host-visible upload + two GPU dispatches + synchronization + readback");
            report.put("device", device()); report.put("steps", rows);
            report.put("model_path", required(options, "--model"));
            report.put("trace_path", required(options, "--trace"));
            HcsnModel model = HcsnModel.read(new File(required(options, "--model")), required(options, "--model-sha256"));
            report.put("model_sha256", model.sha256);
            byte[] traceBytes = readBounded(new File(required(options, "--trace")), MAX_TRACE_BYTES);
            String traceSha = HcsnModel.hash(traceBytes);
            if (!traceSha.equals(required(options, "--trace-sha256"))) throw new IllegalArgumentException("trace SHA-256 mismatch");
            report.put("trace_sha256", traceSha);
            JSONObject trace = new JSONObject(new String(traceBytes, StandardCharsets.UTF_8));
            if (!model.sha256.equals(trace.getString("weights_sha256"))) throw new IllegalArgumentException("trace belongs to another model generation");
            float[] initial = vector(trace.getJSONArray("initial_state"), HcsnModel.STATE);
            HcsnModel.validateState(initial);
            JSONArray steps = trace.getJSONArray("steps");
            if (steps.length() < 1 || steps.length() > MAX_STEPS) throw new IllegalArgumentException("trace requires 1..2048 steps");
            report.put("requested_steps", steps.length());
            report.put("initial_state_sha256", HcsnModel.floatHash(initial));
            report.put("initial_state64", array(initial));
            for (int i = 0; i < steps.length(); i++) HcsnModel.validateInput(vector(steps.getJSONObject(i).getJSONArray("features"), HcsnModel.INPUTS));
            requireRemaining(deadline);
            long initializedAt = System.nanoTime(); gpu = new HcsnGpuForward(model);
            report.put("gpu_initialization_ns", System.nanoTime() - initializedAt);
            report.put("gpu", gpuMetadata(gpu)); requireRemaining(deadline);
            runTrace(report, rows, steps, initial, model, gpu, deadline);
            requireRemaining(deadline); succeeded = true;
        } catch (Throwable failure) {
            safePut(report, "failure", stack(failure)); safePut(report, "failure_type", failure.getClass().getName());
            if (failure instanceof HcsnGpuForward.InitializationFailure) {
                HcsnGpuForward.InitializationFailure observed = (HcsnGpuForward.InitializationFailure)failure;
                JSONObject partial = new JSONObject();
                safePut(partial,"vendor",observed.vendor); safePut(partial,"renderer",observed.renderer);
                safePut(partial,"version",observed.version); safePut(partial,"shading_language",observed.shadingLanguage);
                safePut(partial,"major",observed.major); safePut(partial,"minor",observed.minor);
                safePut(partial,"max_ssbo_bytes",observed.maxSsboBytes); safePut(partial,"max_ssbo_bindings",observed.maxSsboBindings);
                safePut(partial,"transition_shader_sha256",observed.transitionShaderSha256); safePut(partial,"head_shader_sha256",observed.headShaderSha256);
                safePut(report,"gpu_initialization_observation",partial);
            }
        } finally {
            if (gpu != null) {
                try { gpu.close(); cleanupSucceeded = true; }
                catch (Throwable cleanup) { succeeded = false; safePut(report, "cleanup_failure", stack(cleanup)); }
            }
            safePut(report, "completed_steps", rows.length()); safePut(report, "gpu_cleanup_succeeded", cleanupSucceeded);
            safePut(report, "pass", succeeded && cleanupSucceeded); safePut(report, "elapsed_ns", System.nanoTime() - started);
            safePut(report, "scope", "numeric forward qualification only; no app action or foundation capability claim");
            try {
                if (output == null) throw new IOException("no output path was parsed");
                writeNew(output, report.toString(2) + "\n");
            } catch (Throwable writeFailure) {
                succeeded = false; System.err.println("Qualification report was not persisted: " + writeFailure);
            }
            System.out.println("HCSN_GPU_QUALIFICATION " + (succeeded && cleanupSucceeded ? "PASS" : "FAIL")
                    + " completed_steps=" + rows.length() + " report=" + output);
            if (!succeeded || !cleanupSucceeded) System.exit(1);
        }
    }

    private static void runTrace(JSONObject report, JSONArray rows, JSONArray steps, float[] initial,
            HcsnModel model, HcsnGpuForward gpu, long deadline) throws Exception {
        HcsnCpuReference reference = new HcsnCpuReference(model);
        float[] cpuState = initial.clone(), gpuState = initial.clone();
        double maxStateError = 0, maxHeadError = 0, maxPythonStateError = 0, maxPythonHeadError = 0;
        int pythonChecks = 0; long gpuNsTotal = 0, cpuNsTotal = 0;
        for (int i = 0; i < steps.length(); i++) {
            requireRemaining(deadline);
            JSONObject expected = steps.getJSONObject(i);
            float[] features = vector(expected.getJSONArray("features"), HcsnModel.INPUTS);
            JSONObject row = new JSONObject(); row.put("step", i); row.put("features32", array(features));
            row.put("input_sha256", HcsnModel.floatHash(features));
            row.put("cpu_state_in_sha256", HcsnModel.floatHash(cpuState));
            row.put("gpu_state_in_sha256", HcsnModel.floatHash(gpuState));
            HcsnStep cpu = reference.step(features, cpuState), device = gpu.step(features, gpuState, deadline);
            double stateError = maxError(cpu.state, device.state), headError = maxError(cpu.heads, device.heads);
            maxStateError = Math.max(maxStateError, stateError); maxHeadError = Math.max(maxHeadError, headError);
            gpuNsTotal += device.elapsedNanos; cpuNsTotal += cpu.elapsedNanos;
            row.put("cpu_state_out_sha256", HcsnModel.floatHash(cpu.state)); row.put("gpu_state_out_sha256", HcsnModel.floatHash(device.state));
            row.put("cpu_heads_sha256", HcsnModel.floatHash(cpu.heads)); row.put("gpu_heads_sha256", HcsnModel.floatHash(device.heads));
            row.put("cpu_state64", array(cpu.state)); row.put("gpu_state64", array(device.state));
            row.put("cpu_heads28", array(cpu.heads)); row.put("gpu_heads28", array(device.heads));
            row.put("state_max_absolute_error", stateError); row.put("head_max_absolute_error", headError);
            row.put("cpu_ns", cpu.elapsedNanos); row.put("gpu_ns", device.elapsedNanos);
            boolean numericPass = stateError <= STATE_TOLERANCE && headError <= HEAD_TOLERANCE;
            boolean expectedState = expected.has("expected_cpu_state"), expectedHeads = expected.has("expected_cpu_heads");
            if (expectedState != expectedHeads) throw new IllegalArgumentException("both Python CPU outputs or neither required");
            if (expectedState) {
                float[] ps = vector(expected.getJSONArray("expected_cpu_state"), HcsnModel.STATE);
                float[] ph = vector(expected.getJSONArray("expected_cpu_heads"), HcsnModel.HEADS);
                HcsnModel.validateState(ps);
                double pStateError = maxError(ps, cpu.state), pHeadError = maxError(ph, cpu.heads);
                maxPythonStateError = Math.max(maxPythonStateError, pStateError); maxPythonHeadError = Math.max(maxPythonHeadError, pHeadError);
                row.put("python_state_sha256", HcsnModel.floatHash(ps)); row.put("python_heads_sha256", HcsnModel.floatHash(ph));
                row.put("python_java_state_max_absolute_error", pStateError); row.put("python_java_head_max_absolute_error", pHeadError);
                numericPass &= pStateError <= PYTHON_CPU_TOLERANCE && pHeadError <= PYTHON_CPU_TOLERANCE; pythonChecks++;
            }
            row.put("numeric_pass", numericPass); rows.put(row);
            if (!numericPass) throw new ArithmeticException("numeric qualification failed at step " + i);
            // Advance independent trajectories; never feed GPU state to the CPU reference.
            cpuState = cpu.state; gpuState = device.state;
        }
        report.put("max_state_absolute_error", maxStateError); report.put("max_head_absolute_error", maxHeadError);
        report.put("python_checked_steps", pythonChecks);
        report.put("python_java_max_state_absolute_error", maxPythonStateError); report.put("python_java_max_head_absolute_error", maxPythonHeadError);
        report.put("total_gpu_ns", gpuNsTotal); report.put("total_cpu_ns", cpuNsTotal);
        report.put("final_cpu_state_sha256", HcsnModel.floatHash(cpuState)); report.put("final_gpu_state_sha256", HcsnModel.floatHash(gpuState));
    }


    private static void requireRemaining(long deadline) {
        if (System.nanoTime() >= deadline) throw new IllegalStateException("original qualification deadline expired");
    }
    private static Map<String,String> options(String[] args) {
        if (args.length != 12) throw new IllegalArgumentException("required: --model --model-sha256 --trace --trace-sha256 --out --timeout-ms");
        Map<String,String> values = new LinkedHashMap<>();
        for (int i = 0; i < args.length; i += 2) {
            String key = args[i];
            if (!(key.equals("--model") || key.equals("--model-sha256") || key.equals("--trace")
                    || key.equals("--trace-sha256") || key.equals("--out") || key.equals("--timeout-ms"))) throw new IllegalArgumentException("unknown option " + key);
            if (values.put(key, args[i+1]) != null) throw new IllegalArgumentException("duplicate option " + key);
        }
        return values;
    }
    private static String required(Map<String,String> values, String key) {
        String value = values.get(key);
        if (value == null || value.isEmpty()) throw new IllegalArgumentException("missing " + key);
        return value;
    }
    private static byte[] readBounded(File path, int maxBytes) throws IOException {
        long length = path.length();
        if (!path.isFile() || length < 2 || length > maxBytes) throw new IOException("trace size outside declared bounds");
        byte[] bytes = new byte[(int)length];
        try (FileInputStream input = new FileInputStream(path)) {
            int offset = 0;
            while (offset < bytes.length) {
                int read = input.read(bytes, offset, bytes.length - offset);
                if (read < 0) throw new IOException("trace truncated"); offset += read;
            }
            if (input.read() != -1) throw new IOException("trace grew during capture");
        }
        return bytes;
    }
    private static float[] vector(JSONArray data, int count) throws Exception {
        if (data.length() != count) throw new IllegalArgumentException("wrong numeric vector width");
        float[] values = new float[count];
        for (int i = 0; i < count; i++) {
            Object value = data.get(i);
            if (!(value instanceof Number)) throw new IllegalArgumentException("numeric JSON value required");
            double d = ((Number)value).doubleValue(); values[i] = (float)d;
            if (Double.isNaN(d) || Double.isInfinite(d) || !HcsnModel.finite(values[i])) throw new IllegalArgumentException("finite F32 coordinate required");
        }
        return values;
    }
    private static JSONArray array(float[] values) throws Exception {
        JSONArray result = new JSONArray(); for (float v : values) result.put((double)v); return result;
    }
    private static double maxError(float[] a, float[] b) {
        if (a.length != b.length) throw new IllegalArgumentException("comparison widths differ");
        double maximum = 0;
        for (int i = 0; i < a.length; i++) maximum = Math.max(maximum, Math.abs((double)a[i]-b[i]));
        return maximum;
    }
    private static JSONObject device() throws Exception {
        JSONObject r = new JSONObject();
        r.put("manufacturer", Build.MANUFACTURER); r.put("model", Build.MODEL); r.put("board", Build.BOARD); r.put("hardware", Build.HARDWARE);
        r.put("fingerprint", Build.FINGERPRINT); r.put("sdk_int", Build.VERSION.SDK_INT); r.put("security_patch", Build.VERSION.SECURITY_PATCH);
        JSONArray abis = new JSONArray(); for (String abi : Build.SUPPORTED_ABIS) abis.put(abi); r.put("supported_abis", abis); return r;
    }
    private static JSONObject gpuMetadata(HcsnGpuForward g) throws Exception {
        JSONObject r = new JSONObject();
        r.put("vendor", g.vendor); r.put("renderer", g.renderer); r.put("version", g.version); r.put("shading_language", g.shadingLanguage);
        r.put("major", g.major); r.put("minor", g.minor); r.put("max_ssbo_bytes", g.maxSsboBytes); r.put("max_ssbo_bindings", g.maxSsboBindings);
        r.put("transition_shader_sha256", g.transitionShaderSha256); r.put("head_shader_sha256", g.headShaderSha256);
        r.put("surface", "1x1 EGL PBUFFER; no native window"); return r;
    }
    private static String stack(Throwable t) {
        StringWriter writer = new StringWriter(); t.printStackTrace(new PrintWriter(writer)); return writer.toString();
    }
    private static void safePut(JSONObject target, String key, Object value) {
        try { target.put(key, value); } catch (Exception ignored) { System.err.println("Report field failed: " + key); }
    }
    private static void writeNew(File output, String text) throws IOException {
        byte[] bytes = text.getBytes(StandardCharsets.UTF_8);
        try (FileChannel channel = FileChannel.open(output.toPath(), StandardOpenOption.CREATE_NEW, StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes); while (buffer.hasRemaining()) channel.write(buffer); channel.force(true);
        }
    }
}
