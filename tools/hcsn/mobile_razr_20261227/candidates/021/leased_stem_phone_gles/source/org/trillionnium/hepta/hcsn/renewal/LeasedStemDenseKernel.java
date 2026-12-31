package org.trillionnium.hepta.hcsn.renewal;

/** Internal dense boundary. The released public loaders instantiate only Adreno. */
interface LeasedStemDenseKernel extends AutoCloseable {
    interface Factory {
        LeasedStemDenseKernel create(double[][] parameters,long originalDeadlineNanos);
    }
    double[] dense(int weightIndex,double[] input,long originalDeadlineNanos);
    String runtimeProfile();
    String diagnostics();
    @Override void close();
}
