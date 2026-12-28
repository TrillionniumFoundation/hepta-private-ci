package org.trillionnium.hepta.hcsn;

import java.io.File;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;

/** Pure Java reference fixture runner; never serves as a GPU fallback. */
public final class HcsnCpuTrace {
    private static final double TOLERANCE = 1e-6;
    private static float[] vector(ByteBuffer bytes, int width) {
        float[] v = new float[width];
        for (int i = 0; i < width; i++) {
            v[i] = bytes.getFloat();
            if (!HcsnModel.finite(v[i])) throw new IllegalArgumentException("nonfinite fixture value");
        }
        return v;
    }
    private static double error(float[] a, float[] b) {
        double e = 0;
        for (int i = 0; i < a.length; i++) e = Math.max(e, Math.abs((double)a[i]-b[i]));
        return e;
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 5) throw new IllegalArgumentException("model model_sha256 fixture fixture_sha256 new_report_path");
        HcsnModel model = HcsnModel.read(new File(args[0]), args[1]);
        File fixture = new File(args[2]);
        if (!fixture.isFile() || fixture.length() > 4*1024*1024) throw new IllegalArgumentException("fixture size");
        byte[] bytes = Files.readAllBytes(fixture.toPath());
        if (!HcsnModel.hash(bytes).equals(args[3])) throw new IllegalArgumentException("fixture SHA-256 mismatch");
        ByteBuffer input = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
        byte[] magic = new byte[8]; input.get(magic);
        if (!Arrays.equals(magic, "HCSNCPU1".getBytes(StandardCharsets.US_ASCII)) || input.getInt()!=1) throw new IllegalArgumentException("fixture header");
        int steps = input.getInt(), recordWords = input.getInt();
        if (steps<1 || steps>2048 || recordWords!=124 || bytes.length != 20+64*4+steps*124*4) throw new IllegalArgumentException("fixture dimensions");
        float[] state = vector(input, 64); HcsnModel.validateState(state);
        HcsnCpuReference cpu = new HcsnCpuReference(model);
        StringBuilder report = new StringBuilder();
        report.append("{\"schema\":\"hepta.razr.java-cpu-qualification.v1\",\"model_sha256\":\"").append(model.sha256)
            .append("\",\"fixture_sha256\":\"").append(args[3]).append("\",\"initial_state_sha256\":\"")
            .append(HcsnModel.floatHash(state)).append("\",\"steps\":[");
        double stateError=0, headError=0;
        for (int i=0; i<steps; i++) {
            float[] x=vector(input,32), es=vector(input,64), eh=vector(input,28);
            HcsnModel.validateInput(x); HcsnModel.validateState(es);
            HcsnStep result=cpu.step(x,state);
            double se=error(result.state,es), he=error(result.heads,eh);
            stateError=Math.max(stateError,se); headError=Math.max(headError,he);
            if(i>0)report.append(',');
            report.append("{\"index\":").append(i).append(",\"input_sha256\":\"").append(HcsnModel.floatHash(x))
                .append("\",\"state_sha256\":\"").append(HcsnModel.floatHash(result.state))
                .append("\",\"heads_sha256\":\"").append(HcsnModel.floatHash(result.heads))
                .append("\",\"state_error\":").append(se).append(",\"head_error\":").append(he).append('}');
            state=result.state;
        }
        boolean pass=stateError<=TOLERANCE && headError<=TOLERANCE;
        report.append("],\"max_state_absolute_error\":").append(stateError).append(",\"max_head_absolute_error\":").append(headError)
            .append(",\"tolerance\":").append(TOLERANCE).append(",\"pass\":").append(pass).append("}\n");
        Files.write(new File(args[4]).toPath(),report.toString().getBytes(StandardCharsets.UTF_8),StandardOpenOption.CREATE_NEW,StandardOpenOption.WRITE);
        System.out.println("HCSN_JAVA_CPU_QUALIFICATION "+(pass?"PASS":"FAIL")+" steps="+steps+" state_error="+stateError+" head_error="+headError);
        if(!pass)System.exit(1);
    }
}
