package org.trillionnium.hepta.hcsn.renewal;

/**
 * Additional lifecycle and original-clock bounds for the explicit HTP factory.
 * Existing DenseKernel implementations and binary signatures remain unchanged.
 */
interface LeasedStemScopedDenseKernel extends LeasedStemDenseKernel {
    void beginEvent(long originalEventMonoNanos, long originalEventElapsedMillis);
    /** May retire publication from the cancellation thread; never frees resources. */
    void requestRetirement();
}
