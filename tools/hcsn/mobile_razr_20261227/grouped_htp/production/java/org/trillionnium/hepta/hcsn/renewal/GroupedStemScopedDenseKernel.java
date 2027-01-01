package org.trillionnium.hepta.hcsn.renewal;

/** Explicit event identity is supplied by the original live App/HIA admission. */
interface GroupedStemScopedDenseKernel extends LeasedStemDenseKernel {
    void beginEvent(long admittedEventId,long originalEventMonoNanos,long originalEventElapsedMillis);
    void finishEvent(long admittedEventId,long originalEventMonoNanos,long originalEventElapsedMillis);
    void requestRetirement();
}
