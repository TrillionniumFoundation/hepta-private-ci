package org.trillionnium.hepta.hcsn;

/** Exact JNI contract for the optional App-process QNN diagnostic feature.
 * This class does not load a library, reserve a task, dispatch input or select a provider. */
public final class HcsnQnnNative {
    private HcsnQnnNative() {}

    /** The native call returns its values and its own immutable receipt together. */
    public static final class NativeStep {
        public final float[] values;
        public final String evidenceJson;
        public NativeStep(float[] values92,String evidenceJson) {
            if(values92==null||(values92.length!=0&&values92.length!=92)||evidenceJson==null
                    ||evidenceJson.length()==0||evidenceJson.length()>1024*1024)
                throw new IllegalArgumentException("native failure or complete tensor and same-call receipt required");
            this.values=values92.clone();this.evidenceJson=evidenceJson;
        }
    }
    public static native long nativeAllocate(String nativeLibDir,String dspDir,float[] weights4092,
            String checkpointSha256,long editEpoch,int expectedAppUid,long taskDeadlineElapsedMs);
    /** Explicit immutable retire-and-drain mode; never a strict-mode fallback. */
    public static native long nativeAllocateRetireAndDrain(String nativeLibDir,String dspDir,float[] weights4092,
            String checkpointSha256,long editEpoch,int expectedAppUid,long taskDeadlineElapsedMs);
    public static native String nativeOpen(long id,long operationDeadlineElapsedMs);
    public static native NativeStep nativeStep(long id,float[] features32,float[] parent64,
            long operationDeadlineElapsedMs);
    /** Must run on the existing cancellation worker; signalTrigger or the original call drain may block. */
    public static native String nativeCancel(long id);
    /** Original owner thread; a successful receipt must prove all resources released. */
    public static native String nativeClose(long id);
    public static native String nativeSnapshot(long id);
}
