package org.trillionnium.hepta.hcsn.renewal;

/**
 * Independent grouped JNI boundary derived from 027 for the leased 316-F64 Java model.
 * The App must load its verified new JNI artifact before calling this class.
 * Native declarations are not a HOST implementation or a hardware qualification.
 */
final class GroupedStemHtpNative {
    private GroupedStemHtpNative() {}

    static native long nativeAllocate(String nativeDir, String dspDir,
            float[] weights39368, String stemSha, String headSha,
            String runtimeBindingSha, int expectedAppUid,
            String taskId, String workerGeneration,
            long originalTaskDeadlineElapsedMillis);

    static native String nativeOpen(long id, long originalOpenMonoNanos,
            long originalOpenElapsedMillis);

    static native String nativeBeginEvent(long id,long admittedEventId, long originalEventMonoNanos,
            long originalEventElapsedMillis);

    static native String nativeFinishEvent(long id,long admittedEventId,long originalEventMonoNanos,
            long originalEventElapsedMillis);

    static native NativeDense nativeDense(long id,long admittedEventId, int weightIndex,
            double[] input, long originalEventMonoNanos);

    static native String nativeRetire(long id);
    static native String nativeClose(long id);

    /** Values and evidence are produced by the same actual native call. */
    static final class NativeDense {
        final double[] values;
        final String evidenceJson;
        NativeDense(double[] values, String evidenceJson) {
            if (values == null || evidenceJson == null)
                throw new IllegalArgumentException("same-call native values and evidence required");
            this.values = values.clone();
            this.evidenceJson = evidenceJson;
        }
    }
}
