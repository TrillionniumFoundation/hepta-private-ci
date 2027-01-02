package org.trillionnium.hepta.hcsn.hia;

import java.util.Arrays;
import org.trillionnium.hepta.hcsn.HcsnQnnNative;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.policy.HcsnPolicyEngine;

/** HIA pre/post tensor checks under the same original App task witness.
 * The business runtime has its own exact identity and no GLES parent dependency.
 * A returned numeric value does not commit state or authorize any input. */
public final class HiaCheckedRetireDrainNpuBusinessProvider {
    public static final String PROFILE="hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business";
    public static final String NATIVE_LIBRARY_SHA256="05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922";
    public static final String CANCELLATION_MODE="retire-and-drain";
    public static final String CHECKPOINT="cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced";

    public static final class Identity {
        public final String nativeLibrarySha256,artifactManifestSha256;
        public Identity(String nativeSha,String manifestSha) {
            sha(nativeSha);sha(manifestSha);
            if(!NATIVE_LIBRARY_SHA256.equals(nativeSha))
                throw new IllegalArgumentException("exact retire-and-drain native build required");
            nativeLibrarySha256=nativeSha;artifactManifestSha256=manifestSha;
        }
        private static void sha(String value) {
            if(value==null||!value.matches("[0-9a-f]{64}"))
                throw new IllegalArgumentException("exact native and runtime artifact identities required");
        }
        boolean same(Identity other) {
            return other!=null&&nativeLibrarySha256.equals(other.nativeLibrarySha256)
                    &&artifactManifestSha256.equals(other.artifactManifestSha256);
        }
    }
    /** Implemented by the actual adapter closure over its original Binding and CurrentTask. */
    public static final class RuntimeIdentity {
        public final String profile,architecture,checkpointSha256,runtimeGeneration,configurationSha256;
        public final long editEpoch;
        public RuntimeIdentity(String profile,String architecture,String checkpoint,long epoch,String runtime,String configuration) {
            if(!PROFILE.equals(profile)||!"hepta.razr.hcsn-renewal.v1".equals(architecture)
                    ||!CHECKPOINT.equals(checkpoint)||epoch!=1||runtime==null||!runtime.matches("[0-9a-f]{32}")
                    ||configuration==null||!configuration.matches("[0-9a-f]{64}"))
                throw new IllegalArgumentException("exact NPU business model/runtime/configuration required");
            this.profile=profile;this.architecture=architecture;checkpointSha256=checkpoint;editEpoch=epoch;
            runtimeGeneration=runtime;configurationSha256=configuration;
        }
        boolean same(RuntimeIdentity other) {
            return other!=null&&profile.equals(other.profile)&&architecture.equals(other.architecture)
                    &&checkpointSha256.equals(other.checkpointSha256)&&editEpoch==other.editEpoch
                    &&runtimeGeneration.equals(other.runtimeGeneration)&&configurationSha256.equals(other.configurationSha256);
        }
    }
    public interface CurrentTask {
        RuntimeIdentity runtimeIdentity();
        String boundTaskId();
        void requireCurrent(long originalDeadlineElapsedMillis) throws Exception;
    }
    /** Implemented only by the pinned native provider; no CPU or GLES fallback. */
    public interface NativeEngine {
        Identity identity();
        HcsnQnnNative.NativeStep step(float[] input,float[] parent,long originalDeadlineElapsedMillis) throws Exception;
    }
    public static final class Result {
        public final HcsnStep step;
        public final String nativeEvidenceJson;
        Result(HcsnStep step,String receipt) {this.step=step;nativeEvidenceJson=receipt;}
    }
    private final CurrentTask original;
    private final NativeEngine engine;
    private final RuntimeIdentity runtimeIdentity;
    private final Identity npuIdentity;
    private final HcsnPolicyEngine.Clock clock;
    private final Thread owner=Thread.currentThread();
    private final String task;
    private long attemptedForwards,inputChecks,outputChecks;

    public HiaCheckedRetireDrainNpuBusinessProvider(CurrentTask original,NativeEngine engine,HcsnPolicyEngine.Clock clock) {
        if(original==null||engine==null||clock==null||original.runtimeIdentity()==null
                ||engine.identity()==null||original.boundTaskId()==null
                ||!original.boundTaskId().matches("[0-9a-f]{32}"))
            throw new IllegalArgumentException("original task witness and exact native engine required");
        this.original=original;this.engine=engine;this.clock=clock;
        runtimeIdentity=original.runtimeIdentity();npuIdentity=engine.identity();task=original.boundTaskId();
    }
    private void current(long deadline) throws Exception {
        RuntimeIdentity now=original.runtimeIdentity();
        if(Thread.currentThread()!=owner||!task.equals(original.boundTaskId())||now==null
                ||!runtimeIdentity.same(now)
                ||!npuIdentity.same(engine.identity()))
            throw new IllegalStateException("original task or parent/runtime/native identity changed");
        long value=clock.elapsedMillis();
        if(value<0||value>=deadline)throw new IllegalStateException("original NPU operation deadline expired");
        original.requireCurrent(deadline);
        value=clock.elapsedMillis();
        if(value<0||value>=deadline)throw new IllegalStateException("original deadline expired during verification");
    }
    public Result step(float[] features,float[] parent,long originalDeadlineElapsedMillis) throws Exception {
        current(originalDeadlineElapsedMillis);
        if(features==null||parent==null)throw new IllegalArgumentException("original tensor absent");
        float[] input=features.clone(),before=parent.clone();
        inputChecks++;HiaTensorGate.require(input,HiaTensorGate.FEATURES);
        inputChecks++;HiaTensorGate.require(before,HiaTensorGate.STATE);
        current(originalDeadlineElapsedMillis);
        long began=System.nanoTime();attemptedForwards++;
        HcsnQnnNative.NativeStep nativeStep=engine.step(input,before,originalDeadlineElapsedMillis);
        long ended=System.nanoTime();
        current(originalDeadlineElapsedMillis);
        if(nativeStep==null||nativeStep.values==null||nativeStep.values.length!=92
                ||nativeStep.evidenceJson==null||ended<began)
            throw new IllegalStateException("complete same-call native result absent");
        float[] values=nativeStep.values.clone();
        float[] state=Arrays.copyOfRange(values,0,64),heads=Arrays.copyOfRange(values,64,92);
        outputChecks++;HiaTensorGate.require(state,HiaTensorGate.STATE);
        outputChecks++;HiaTensorGate.require(heads,HiaTensorGate.HEADS);
        current(originalDeadlineElapsedMillis);
        return new Result(new HcsnStep(state,heads,ended-began),nativeStep.evidenceJson);
    }
    public long attemptedForwards(){return attemptedForwards;}
    public long inputGuardCalls(){return inputChecks;}
    public long outputGuardCalls(){return outputChecks;}
}
