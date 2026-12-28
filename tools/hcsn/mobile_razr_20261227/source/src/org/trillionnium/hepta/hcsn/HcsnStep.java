package org.trillionnium.hepta.hcsn;

/** Numeric output only: no task, tool, model-adoption or input-dispatch authority. */
public final class HcsnStep {
    public final float[] state;
    public final float[] heads;
    public final long elapsedNanos;

    public HcsnStep(float[] state, float[] heads, long elapsedNanos) {
        if (state.length != HcsnModel.STATE || heads.length != HcsnModel.HEADS) {
            throw new IllegalArgumentException("wrong numeric output width");
        }
        this.state = state.clone();
        this.heads = heads.clone();
        this.elapsedNanos = elapsedNanos;
    }
}
