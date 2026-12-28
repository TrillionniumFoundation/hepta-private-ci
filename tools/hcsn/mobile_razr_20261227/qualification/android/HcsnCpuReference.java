package org.trillionnium.hepta.hcsn;

/** Independent Java/double reference for the frozen F32 model and state ABI. */
public final class HcsnCpuReference {
    private final HcsnModel model;

    public HcsnCpuReference(HcsnModel model) { this.model = model; }

    private double projection(int matrix, int bias, int row, float[] input) {
        double result = model.weight(bias + row);
        for (int j = 0; j < HcsnModel.INPUTS; j++) {
            result += (double) model.weight(matrix + row * HcsnModel.INPUTS + j) * input[j];
        }
        return result;
    }

    private static double sigmoid(double x) {
        if (x >= 0) return 1.0 / (1.0 + Math.exp(-x));
        double e = Math.exp(x);
        return e / (1.0 + e);
    }

    private static double unit(double x) { return Math.max(0.0, Math.min(1.0, x)); }

    public HcsnStep step(float[] input, float[] state) {
        HcsnModel.validateInput(input);
        HcsnModel.validateState(state);
        long started = System.nanoTime();
        float[] next = new float[HcsnModel.STATE];
        float[] hidden = new float[HcsnModel.WIDTH];
        for (int i = 0; i < HcsnModel.WIDTH; i++) {
            double drive = projection(HcsnModel.DRIVE_W, HcsnModel.DRIVE_B, i, input);
            double time = projection(HcsnModel.TIME_W, HcsnModel.TIME_B, i, input);
            double gate = projection(HcsnModel.GATE_W, HcsnModel.GATE_B, i, input);
            double distance = 0.825 - drive;
            double y = Math.max(distance, 0.0);
            double z = Math.exp(-y), zz = z * z, gap = -Math.expm1(-y);
            double call = unit(gap * gap * ((469.0 / 2474.0) * (2.0 + z)
                    + (2944.0 / 11133.0) * (3.0 + 2.0 * z + zz))
                    + (640.0 / 3711.0) * (y * zz * zz - gap));
            double put = unit((1.0 + 3.0 * y) * Math.exp(-3.0 * y));
            double hit = unit(distance >= 0 ? (0.625 + 0.5 * y) * zz
                    : 1.0 - 0.375 * Math.exp(2.0 * Math.min(distance, 0.0)));
            double dt = 0.05 + 0.95 * sigmoid(time);
            double rate = 0.5 + hit, equilibrium = 0.5 / rate;
            double db = Math.exp(-0.75 * dt), da = Math.exp(-rate * dt);
            double rateGap = (rate - 0.75) * dt;
            double blend = Math.abs(rateGap) < 1e-4
                    ? 1.0 + rateGap * (-0.5 + rateGap * (1.0 / 6.0 - rateGap / 24.0))
                    : -Math.expm1(-rateGap) / rateGap;
            double g = 0.75 * 0.25 * hit * dt * db * blend;
            double s = (3.0 * call + 9.0 * put + 4.0 * equilibrium * hit) / 16.0;
            double rb = -Math.expm1(-0.75 * dt) * s - g * equilibrium;
            double ra = -Math.expm1(-rate * dt) * equilibrium;
            double bn = db * state[i] + g * state[HcsnModel.WIDTH + i] + rb;
            double an = da * state[HcsnModel.WIDTH + i] + ra;
            next[i] = (float) bn;
            next[HcsnModel.WIDTH + i] = (float) an;
            hidden[i] = (float) (6.0 * (next[i] - 0.375) * sigmoid(gate));
        }
        float[] heads = new float[HcsnModel.HEADS];
        for (int h = 0; h < heads.length; h++) {
            double value = model.weight(HcsnModel.HEAD_B + h);
            for (int i = 0; i < hidden.length; i++) {
                value += (double) model.weight(HcsnModel.HEAD_W + h * HcsnModel.WIDTH + i) * hidden[i];
            }
            heads[h] = (float) value;
            if (!HcsnModel.finite(heads[h])) throw new ArithmeticException("reference nonfinite head");
        }
        HcsnModel.validateState(next);
        return new HcsnStep(next, heads, System.nanoTime() - started);
    }
}
