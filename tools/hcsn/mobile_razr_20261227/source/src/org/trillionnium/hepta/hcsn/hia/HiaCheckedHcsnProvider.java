package org.trillionnium.hepta.hcsn.hia;
import org.trillionnium.hepta.hcsn.policy.HcsnPolicyEngine;
import org.trillionnium.hepta.hcsn.HcsnStep;

/** Optional adapter around the original task-owned Provider; no new authority. */
public final class HiaCheckedHcsnProvider implements HcsnPolicyEngine.Provider {
    /** The deployed adapter uses its real runtime profile, not the research policy profile. */
    public static final class RuntimeIdentity {
        public final String profile,architecture,checkpointSha256;
        public final long editEpoch;
        public RuntimeIdentity(String p,String a,String s,long e) {
            if(!"hepta-hcsn-razr-edit1-gles".equals(p)||!"hepta.razr.hcsn-renewal.v1".equals(a)
                    ||!"cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced".equals(s)||e!=1)
                throw new IllegalArgumentException("exact original deployed HCSN identity required");
            profile=p;architecture=a;checkpointSha256=s;editEpoch=e;
        }
        boolean same(RuntimeIdentity v) {
            return v!=null&&profile.equals(v.profile)&&architecture.equals(v.architecture)
                    &&checkpointSha256.equals(v.checkpointSha256)&&editEpoch==v.editEpoch;
        }
    }
    public interface CurrentProvider {
        RuntimeIdentity identity();
        String boundTaskId();
        void requireCurrent(long originalDeadlineElapsedMillis) throws Exception;
        HcsnStep forward(float[] input,float[] state,long originalDeadlineElapsedMillis) throws Exception;
    }
    /** Wrap the adapter's same original task/lease/GPU; it cannot dispatch or commit state. */
    public static final class Bound {
        private final CurrentProvider original;
        private final RuntimeIdentity identity;
        private final String task;
        private final HcsnPolicyEngine.Clock clock;
        private final Thread owner=Thread.currentThread();
        private long forwards,inputGuards,outputGuards;
        public Bound(CurrentProvider p,HcsnPolicyEngine.Clock c) {
            if(p==null||c==null||p.identity()==null||p.boundTaskId()==null
                    ||!p.boundTaskId().matches("[0-9a-f]{32}"))
                throw new IllegalArgumentException("original deployed provider and clock required");
            original=p;clock=c;identity=p.identity();task=p.boundTaskId();
        }
        private void current(long deadline) throws Exception {
            if(Thread.currentThread()!=owner||!task.equals(original.boundTaskId())
                    ||!identity.same(original.identity()))throw new IllegalStateException("original deployed provider changed");
            long now=clock.elapsedMillis();
            if(now<0||now>=deadline)throw new IllegalStateException("original deployed deadline expired");
            original.requireCurrent(deadline);
            now=clock.elapsedMillis();
            if(now<0||now>=deadline)throw new IllegalStateException("original deployed deadline expired during verification");
        }
        public HcsnStep step(float[] input,float[] state,long originalDeadlineElapsedMillis) throws Exception {
            current(originalDeadlineElapsedMillis);
            if(input==null||state==null)throw new IllegalArgumentException("original tensor absent");
            float[] x=input.clone(),before=state.clone();
            inputGuards++;HiaTensorGate.require(x,HiaTensorGate.FEATURES);
            inputGuards++;HiaTensorGate.require(before,HiaTensorGate.STATE);
            current(originalDeadlineElapsedMillis);
            forwards++;HcsnStep result=original.forward(x,before,originalDeadlineElapsedMillis);
            current(originalDeadlineElapsedMillis);
            if(result==null||result.state==null||result.heads==null)throw new IllegalStateException("original deployed result absent");
            float[] next=result.state.clone(),heads=result.heads.clone();
            outputGuards++;HiaTensorGate.require(next,HiaTensorGate.STATE);
            outputGuards++;HiaTensorGate.require(heads,HiaTensorGate.HEADS);
            current(originalDeadlineElapsedMillis);
            return new HcsnStep(next,heads,result.elapsedNanos);
        }
        public long attemptedForwards(){return forwards;}
        public long inputGuardCalls(){return inputGuards;}
        public long outputGuardCalls(){return outputGuards;}
    }

    private final HcsnPolicyEngine.Provider original;
    private final HcsnPolicyEngine.Identity identity;
    private final HcsnPolicyEngine.Clock clock;
    private final String task;
    private final Thread owner=Thread.currentThread();
    public HiaCheckedHcsnProvider(HcsnPolicyEngine.Provider original,HcsnPolicyEngine.Clock originalClock) {
        if(original==null||originalClock==null||original.identity()==null||original.boundTaskId()==null||!original.boundTaskId().matches("[0-9a-f]{32}"))throw new IllegalArgumentException("original task-owned provider and clock required");
        this.original=original;clock=originalClock;identity=original.identity();task=original.boundTaskId();
    }
    private void current() {
        HcsnPolicyEngine.Identity now=original.identity();
        if(Thread.currentThread()!=owner||!task.equals(original.boundTaskId())||now==null
                ||!identity.profile.equals(now.profile)||!identity.architecture.equals(now.architecture)
                ||!identity.checkpointSha256.equals(now.checkpointSha256)||identity.editEpoch!=now.editEpoch)
            throw new IllegalStateException("original task/model identity changed");
    }
    public HcsnPolicyEngine.Identity identity(){current();return identity;}
    public String boundTaskId(){current();return task;}
    private void deadline(long original){long now=clock.elapsedMillis();if(now<0||now>=original)throw new IllegalStateException("original provider deadline exhausted");}
    public HcsnPolicyEngine.Step step(float[] features,float[] state,long originalDeadlineElapsedMillis) throws Exception {
        current();deadline(originalDeadlineElapsedMillis);if(features==null||state==null)throw new IllegalArgumentException("null original tensor");
        float[] input=features.clone(),previous=state.clone();
        HiaTensorGate.require(input,HiaTensorGate.FEATURES);HiaTensorGate.require(previous,HiaTensorGate.STATE);current();deadline(originalDeadlineElapsedMillis);
        HcsnPolicyEngine.Step result=original.step(input,previous,originalDeadlineElapsedMillis);current();
        if(result==null)throw new IllegalStateException("provider result absent");
        float[] next=result.state(),heads=result.heads();
        HiaTensorGate.require(next,HiaTensorGate.STATE);HiaTensorGate.require(heads,HiaTensorGate.HEADS);current();deadline(originalDeadlineElapsedMillis);
        return new HcsnPolicyEngine.Step(next,heads);
    }
}
