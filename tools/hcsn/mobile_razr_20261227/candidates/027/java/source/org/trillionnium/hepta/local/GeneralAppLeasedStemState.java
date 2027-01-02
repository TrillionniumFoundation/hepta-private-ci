package org.trillionnium.hepta.local;

import android.os.SystemClock;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.HashMap;
import java.util.Iterator;
import java.util.Map;
import java.util.IdentityHashMap;
import java.util.List;
import java.util.Set;
import java.util.UUID;
import org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneGlesMixed;

/**
 * Single-task ownership of the distinct 316-F64 mixed-GLES state.
 * This class neither invokes input nor decodes authority from saved JSON.
 * Authority is implemented by the original live workflow, after its own checks.
 */
final class GeneralAppLeasedStemState implements AutoCloseable {
    static final String ABI="hepta.leased-stem-state-owner.316f64.v1";
    static final String CORE_SHA="58271c3b2e804d9e6724a97ed5aea2a0c21459144a26b5c234e58169ae4d8b09";
    static final String HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
    private static final int MAX_ROUNDS=40,MAX_CANDIDATES=64;
    private static final IdentityHashMap<LeasedStemPhoneGlesMixed,GeneralAppLeasedStemState> MODELS=new IdentityHashMap<>();
    private static final Set<String> TASKS=new HashSet<>();
    // Successful cleanup frees a backend, never the original task's retired history.
    private static final Map<String,Long> RETIRED_TASKS=new HashMap<>();
    /** Numeric validation only; never an authority, dispatcher, or state owner. */
    interface TensorFence { void require(double[] values,int kind); }
    enum Fact { VERIFIED_SUCCESS, VERIFIED_FAILURE, UNKNOWN, NOT_EXECUTED }
    interface Authority {
        void requireTask(LocalInference.CurrentTask task,long started,long deadline)throws Exception;
        void requireObservation(LocalInference.CurrentTask task,Object observation,long observedAt,long deadline)throws Exception;
        void requireCandidate(LocalInference.CurrentTask task,Object observation,Object candidate,double[] neutralInput)throws Exception;
        void requireSelection(LocalInference.CurrentTask task,Object observation,Object candidate)throws Exception;
        DispatchEvidence verifyDispatch(LocalInference.CurrentTask task,Object observation,Object candidate,Object originalDispatch)throws Exception;
        EffectEvidence verifyEffect(LocalInference.CurrentTask task,Object originalDispatch,Object actualReadback)throws Exception;
        void requireUninvoked(LocalInference.CurrentTask task,Object observation,Object candidate,Object originalAttempt)throws Exception;
    }
    /** Only the original workflow issues these objects after verifying live evidence. */
    static final class DispatchEvidence {
        final Object claim;final String attempt;final long invokedAt,inputDeadline;
        DispatchEvidence(Object claim,String attempt,long invokedAt,long inputDeadline){
            need(claim!=null&&canonicalUuid(attempt)&&invokedAt>=0&&inputDeadline>invokedAt,"DISPATCH_FIELDS");
            this.claim=claim;this.attempt=attempt;this.invokedAt=invokedAt;this.inputDeadline=inputDeadline;
        }
    }
    static final class EffectEvidence {
        final Object claim;final String attempt,receiptSha;final Fact fact;
        final long verifiedAt,numericDeadline;
        EffectEvidence(Object claim,String attempt,Fact fact,long verifiedAt,long numericDeadline,String receiptSha){
            need(claim!=null&&canonicalUuid(attempt)&&fact!=null&&verifiedAt>=0
                    &&numericDeadline>verifiedAt&&sha(receiptSha),"EFFECT_FIELDS");
            this.claim=claim;this.attempt=attempt;this.fact=fact;this.verifiedAt=verifiedAt;
            this.numericDeadline=numericDeadline;this.receiptSha=receiptSha;
        }
    }
    private interface Clock {long elapsed();long nano();}
    private static final Clock REAL_CLOCK=new Clock(){
        public long elapsed(){return SystemClock.elapsedRealtime();}
        public long nano(){return System.nanoTime();}
    };
    private enum Phase { EVALUATING, SELECTED, DISPATCHED, COMMITTED, DISCARDED, RETIRED }
    static final class Candidate {
        final Round round;final Object original;final String id;
        private final double[] input;private final LeasedStemPhoneGlesMixed.Result numeric;
        private Candidate(Round r,Object original,double[] input,LeasedStemPhoneGlesMixed.Result numeric){
            round=r;this.original=original;this.input=input.clone();this.numeric=numeric;id=uuid();
        }
        double[] phoneSupport(){return numeric.phoneOutput();}
        double[] features(){return numeric.features();}
        String stateSha(){return stateHash(numeric.state());}
        double[] neutralInput(){return input.clone();}
    }
    static final class Round {
        final GeneralAppLeasedStemState owner;final Object observation;final String id,parentSha;
        final long revision,observedAt,deadline,nanoDeadline;
        final LeasedStemPhoneGlesMixed.State parent;
        private final List<Candidate> candidates=new ArrayList<>();
        private Phase phase=Phase.EVALUATING;private Candidate selected;
        private Object dispatch;private DispatchEvidence dispatchEvidence;
        private Round(GeneralAppLeasedStemState o,Object v,long at,long deadline,long nanoDeadline){
            owner=o;observation=v;id=uuid();revision=o.revision;parent=o.committed;
            parentSha=stateHash(parent);observedAt=at;this.deadline=deadline;this.nanoDeadline=nanoDeadline;
        }
    }
    static final class Event {
        final String kind,round,candidate,parentSha,stateSha,attempt,receiptSha;
        final long revision,cursor,elapsed;final int fact;
        Event(String kind,Round r,Candidate c,LeasedStemPhoneGlesMixed.State s,long revision,
                long elapsed,int fact,String attempt,String receiptSha){
            this.kind=kind;round=r==null?null:r.id;candidate=c==null?null:c.id;
            parentSha=r==null?null:r.parentSha;stateSha=stateHash(s);this.revision=revision;
            cursor=s.cursor();this.elapsed=elapsed;this.fact=fact;this.attempt=attempt;this.receiptSha=receiptSha;
        }
    }

    private final LocalInference.CurrentTask task;private final Authority authority;
    private final LeasedStemPhoneGlesMixed model;private final Clock clock;private final TensorFence fence;
    private final Thread worker=Thread.currentThread();private final Object commitLock=new Object();
    private final long taskStarted;private volatile boolean retired,closed;
    private LeasedStemPhoneGlesMixed.State committed;private Round active;
    private long revision,lastElapsed,committedAt;private int rounds,forwards,commits;
    private final List<Event> events=new ArrayList<>();
    private final Set<String> attempts=new HashSet<>(),receipts=new HashSet<>();
    private final IdentityHashMap<Object,Boolean> claims=new IdentityHashMap<>();
    private final IdentityHashMap<Object,Boolean> dispatches=new IdentityHashMap<>();

    static GeneralAppLeasedStemState attach(LocalInference.CurrentTask task,long taskStarted,
            LeasedStemPhoneGlesMixed model,Authority authority,LeasedStemHiaGate gate)throws Exception{
        need(gate!=null,"EXACT_HIA316_REQUIRED");gate.requireIdentity();
        return attachInternal(task,taskStarted,model,authority,gate,REAL_CLOCK);
    }
    /** Private test seams only; production requires the pinned native gate and Android clock. */
    private static GeneralAppLeasedStemState attachInternal(LocalInference.CurrentTask task,long taskStarted,
            LeasedStemPhoneGlesMixed model,Authority authority,TensorFence fence,Clock clock)throws Exception{
        need(task!=null&&model!=null&&authority!=null&&fence!=null&&clock!=null&&taskStarted>=0
                &&task.taskDeadlineElapsedMillis>taskStarted
                &&task.taskDeadlineElapsedMillis-taskStarted<=600000L,"ORIGINAL_TASK_WINDOW");
        need(CORE_SHA.equals(model.portableCorePayloadSha256())&&HEAD_SHA.equals(model.phoneHeadSha256())
                &&(model.usesHtpDense()
                    ? model.runtimeProfile().startsWith("htp-custom-scalar-f32-input-and-dense-f64-state-StrictMath-v1\n")
                    : model.runtimeProfile().contains("explicit-shared-legacy-lease-v1"))
                &&!model.retired()&&!model.closed(),"EXACT_OWNED_MIXED_RUNTIME");
        GeneralAppLeasedStemState result=new GeneralAppLeasedStemState(task,taskStarted,model,authority,fence,clock);
        result.current(task.taskDeadlineElapsedMillis);
        synchronized(MODELS){
            for(Iterator<Map.Entry<String,Long>> it=RETIRED_TASKS.entrySet().iterator();it.hasNext();)
                if(it.next().getValue()<=result.lastElapsed)it.remove();
            need(!MODELS.containsKey(model)&&!TASKS.contains(task.taskId)
                    &&!RETIRED_TASKS.containsKey(task.taskId),"TASK_OR_MODEL_ALREADY_OWNED");
            MODELS.put(model,result);TASKS.add(task.taskId);
        }
        return result;
    }
    private GeneralAppLeasedStemState(LocalInference.CurrentTask task,long started,
            LeasedStemPhoneGlesMixed model,Authority authority,TensorFence fence,Clock clock){
        this.task=task;taskStarted=started;this.model=model;this.authority=authority;this.fence=fence;this.clock=clock;
        lastElapsed=started;committedAt=started;committed=model.initial();validate(committed);
        need(committed.cursor()==0&&committed.physicalTime()==0&&committed.receipt()==0
                &&committed.receiptCursor()==-1,"INITIAL_STATE_ONLY");
    }
    private long now(){
        long n=clock.elapsed();need(n>=lastElapsed,"ELAPSED_CLOCK_REGRESSION");lastElapsed=n;return n;
    }
    private void worker(){need(Thread.currentThread()==worker,"ORIGINAL_WORKER_REQUIRED");}
    private long current(long deadline)throws Exception{
        worker();need(!retired&&!closed&&!model.retired()&&!model.closed()
                &&deadline>0&&deadline<=task.taskDeadlineElapsedMillis,"TASK_RETIRED_OR_DEADLINE_CHANGED");
        long n=now();need(n>=taskStarted&&n<deadline,"ORIGINAL_DEADLINE_EXPIRED");
        task.requireCurrent();authority.requireTask(task,taskStarted,deadline);
        n=now();need(!retired&&!closed&&!model.retired()&&!model.closed()&&n<deadline,"LATE_OR_RETIRED_TASK");
        return n;
    }
    private long nanoDeadline(long elapsedDeadline){
        // nano is sampled first; a slow elapsed read can only shorten this interval.
        long nano=clock.nano(),elapsed=now();
        need(elapsedDeadline>elapsed,"ORIGINAL_NUMERIC_DEADLINE_EXPIRED");
        return Math.addExact(nano,Math.multiplyExact(elapsedDeadline-elapsed,1000000L));
    }
    Round begin(Object liveObservation,long observedAt,long originalNumericDeadline)throws Exception{
        current(originalNumericDeadline);
        need(liveObservation!=null&&active==null&&rounds<MAX_ROUNDS
                &&observedAt>=taskStarted&&observedAt<=lastElapsed,"ROUND_OR_OBSERVATION_BOUNDARY");
        authority.requireObservation(task,liveObservation,observedAt,originalNumericDeadline);
        current(originalNumericDeadline);
        need(observedAt>=committedAt,"OBSERVATION_BEFORE_COMMITTED_FACT");
        Round r=new Round(this,liveObservation,observedAt,originalNumericDeadline,nanoDeadline(originalNumericDeadline));
        synchronized(commitLock){need(!retired&&active==null,"ROUND_RETIRED_OR_BUSY");active=r;rounds++;}
        events.add(new Event("round_open",r,null,committed,revision,lastElapsed,0,null,null));return r;
    }
    private void round(Round r,Phase expected,long deadline)throws Exception{
        current(deadline);
        need(r!=null&&r.owner==this&&active==r&&r.phase==expected&&r.revision==revision
                &&r.parent==committed&&r.parentSha.equals(stateHash(committed)),"ORIGINAL_ROUND_AND_PARENT");
    }
    Candidate evaluate(Round r,Object originalCandidate,double[] neutralInput)throws Exception{
        need(r!=null,"ROUND_REQUIRED");round(r,Phase.EVALUATING,r.deadline);
        need(originalCandidate!=null&&r.candidates.size()<MAX_CANDIDATES,"CANDIDATE_BOUND");
        for(Candidate c:r.candidates)need(c.original!=originalCandidate,"DUPLICATE_CANDIDATE");
        double[] x=input(neutralInput);
        authority.requireObservation(task,r.observation,r.observedAt,r.deadline);
        authority.requireCandidate(task,r.observation,originalCandidate,x.clone());
        round(r,Phase.EVALUATING,r.deadline);
        double elapsed=(r.observedAt-committedAt)/1000.0;
        need(elapsed>=0&&elapsed<=600,"CANDIDATE_PHYSICAL_TIME");
        fence.require(x,0);validate(r.parent);
        LeasedStemPhoneGlesMixed.Result numeric=model.usesHtpDense()
                ?model.stepOwned(x,r.parent,elapsed,r.nanoDeadline,r.deadline)
                :model.step(x,r.parent,elapsed,r.nanoDeadline);forwards++;
        round(r,Phase.EVALUATING,r.deadline);validateResult(numeric);
        requireAdvance(r.parent,numeric.state(),elapsed,0);
        Candidate c=new Candidate(r,originalCandidate,x,numeric);
        synchronized(commitLock){
            need(!retired&&active==r&&r.phase==Phase.EVALUATING,"CANDIDATE_RETIRED");
            r.candidates.add(c);
        }
        events.add(new Event("candidate_uncommitted",r,c,numeric.state(),revision,lastElapsed,0,null,null));return c;
    }
    void select(Candidate c)throws Exception{
        need(c!=null,"CANDIDATE_REQUIRED");Round r=c.round;round(r,Phase.EVALUATING,r.deadline);
        need(r.candidates.contains(c),"ORIGINAL_CANDIDATE");
        authority.requireSelection(task,r.observation,c.original);round(r,Phase.EVALUATING,r.deadline);
        synchronized(commitLock){need(!retired&&r.phase==Phase.EVALUATING,"SELECTION_RETIRED");
            r.selected=c;r.phase=Phase.SELECTED;}
        events.add(new Event("selection_uncommitted",r,c,committed,revision,lastElapsed,0,null,null));
    }

    /** Called only after the original dispatcher has returned its accepted invocation. */
    void recordDispatched(Candidate c,Object originalDispatch)throws Exception{
        try{
            need(c!=null,"CANDIDATE_REQUIRED");Round r=c.round;
            round(r,Phase.SELECTED,task.taskDeadlineElapsedMillis);
            need(r.selected==c&&originalDispatch!=null,"EXACT_SELECTED_DISPATCH");
            DispatchEvidence d=authority.verifyDispatch(task,r.observation,c.original,originalDispatch);
            current(task.taskDeadlineElapsedMillis);
            need(d!=null&&d.invokedAt>=r.observedAt&&d.invokedAt<=lastElapsed
                    &&d.inputDeadline<=task.taskDeadlineElapsedMillis
                    &&!attempts.contains(d.attempt)&&!claims.containsKey(d.claim)
                    &&!dispatches.containsKey(originalDispatch),"ORIGINAL_UNIQUE_DISPATCH");
            synchronized(commitLock){
                need(!retired&&active==r&&r.phase==Phase.SELECTED,"DISPATCH_RETIRED");
                attempts.add(d.attempt);claims.put(d.claim,Boolean.TRUE);
                dispatches.put(originalDispatch,Boolean.TRUE);r.dispatch=originalDispatch;
                r.dispatchEvidence=d;r.phase=Phase.DISPATCHED;
            }
            events.add(new Event("actual_dispatch_uncommitted",r,c,committed,revision,lastElapsed,0,d.attempt,null));
        }catch(Exception|Error failure){requestRetirement();throw failure;}
    }
    /** The readback authority, not a model score or JSON boolean, supplies a fact. */
    boolean acceptEffect(Round r,Object actualReadback)throws Exception{
        try{
            need(r!=null&&actualReadback!=null,"ACTUAL_READBACK_REQUIRED");
            round(r,Phase.DISPATCHED,task.taskDeadlineElapsedMillis);
            EffectEvidence e=authority.verifyEffect(task,r.dispatch,actualReadback);
            current(task.taskDeadlineElapsedMillis);
            DispatchEvidence d=r.dispatchEvidence;
            need(e!=null&&e.claim==d.claim&&e.attempt.equals(d.attempt)
                    &&e.verifiedAt>=d.invokedAt&&e.verifiedAt<=lastElapsed
                    &&e.numericDeadline<=task.taskDeadlineElapsedMillis
                    &&!receipts.contains(e.receiptSha),"SAME_DISPATCH_INDEPENDENT_EFFECT");
            if(e.fact==Fact.UNKNOWN||e.fact==Fact.NOT_EXECUTED){
                events.add(new Event("effect_unknown_no_state_commit",r,r.selected,committed,revision,
                        lastElapsed,0,d.attempt,e.receiptSha));
                requestRetirement();return false;
            }
            int fact=e.fact==Fact.VERIFIED_SUCCESS?1:-1;
            current(e.numericDeadline);long nano=nanoDeadline(e.numericDeadline);
            LeasedStemPhoneGlesMixed.State parent=r.selected.numeric.state();
            double elapsed=(e.verifiedAt-r.observedAt)/1000.0;
            double[] receiptInput=new double[32];receiptInput[0]=fact;
            fence.require(receiptInput,5);validate(parent);
        LeasedStemPhoneGlesMixed.Result result=model.usesHtpDense()
                ?model.stepOwned(receiptInput,parent,elapsed,nano,e.numericDeadline)
                :model.step(receiptInput,parent,elapsed,nano);forwards++;
            current(e.numericDeadline);validateResult(result);requireAdvance(parent,result.state(),elapsed,fact);
            synchronized(commitLock){
                need(!retired&&now()<e.numericDeadline&&active==r&&r.phase==Phase.DISPATCHED&&r.parent==committed
                        &&r.revision==revision&&!receipts.contains(e.receiptSha),"EFFECT_RETIRED_OR_REPLAYED");
                // Selected candidate and its independently verified receipt commit together.
                committed=result.state();committedAt=e.verifiedAt;revision++;commits++;
                receipts.add(e.receiptSha);r.phase=Phase.COMMITTED;active=null;
            }
            events.add(new Event("verified_effect_commit",r,r.selected,committed,revision,
                    lastElapsed,fact,d.attempt,e.receiptSha));return true;
        }catch(Exception|Error failure){requestRetirement();throw failure;}
    }
    /** No-input retirement uses the original gate proof; never used after invocation. */
    void discardUninvoked(Round r,Object originalAttempt)throws Exception{
        need(r!=null,"ROUND_REQUIRED");current(task.taskDeadlineElapsedMillis);
        need(r.owner==this&&active==r&&(r.phase==Phase.EVALUATING||r.phase==Phase.SELECTED)
                &&r.dispatch==null&&r.parent==committed&&r.revision==revision,"UNINVOKED_ROUND_ONLY");
        authority.requireUninvoked(task,r.observation,r.selected==null?null:r.selected.original,originalAttempt);
        current(task.taskDeadlineElapsedMillis);
        synchronized(commitLock){
            need(!retired&&active==r&&(r.phase==Phase.EVALUATING||r.phase==Phase.SELECTED)
                    &&r.dispatch==null,"DISCARD_AFTER_INVOCATION_OR_RETIREMENT");
            r.phase=Phase.DISCARDED;active=null;
        }
        events.add(new Event("uninvoked_discard_no_state_commit",r,r.selected,committed,revision,lastElapsed,0,null,null));
    }
    /** May run on the cancellation thread; never frees a live GL context. */
    void requestRetirement(){
        synchronized(commitLock){retired=true;if(active!=null)active.phase=Phase.RETIRED;}
        model.requestRetirement();
    }
    boolean usesHtpDense(){worker();return model.usesHtpDense();}
    boolean retired(){return retired;}
    boolean cleanupKnown(){return closed&&model.cleanupKnown();}
    double[] state(){worker();return committed.packed();}
    String stateSha(){worker();return stateHash(committed);}
    long cursor(){worker();return committed.cursor();}
    long revision(){worker();return revision;}
    int roundCount(){worker();return rounds;}
    int forwardCount(){worker();return forwards;}
    int commitCount(){worker();return commits;}
    int receipt(){worker();return committed.receipt();}
    long receiptCursor(){worker();return committed.receiptCursor();}
    String coreId(){return model.coreId();}
    String modelId(){return model.modelId();}
    String phoneHeadId(){return model.phoneHeadId();}
    String runtimeProfile(){return model.runtimeProfile();}
    Event[] events(){worker();return events.toArray(new Event[events.size()]);}
    @Override public void close(){
        worker();requestRetirement();
        if(closed&&(model.cleanupKnown()||!model.usesHtpDense()))return;
        try{model.close();}finally{
            closed=true;
            if(model.cleanupKnown())synchronized(MODELS){
                if(MODELS.get(model)==this){
                    RETIRED_TASKS.put(task.taskId,task.taskDeadlineElapsedMillis);
                    MODELS.remove(model);TASKS.remove(task.taskId);
                }
            }
        }
    }

    private void validateResult(LeasedStemPhoneGlesMixed.Result r){
        need(r!=null,"NUMERIC_RESULT_REQUIRED");validate(r.state());
        finiteArray(r.features(),71,"FEATURES71");finiteArray(r.output(),28,"ORIGINAL_READOUT28");
        finiteArray(r.phoneOutput(),28,"INDEPENDENT_PHONE_READOUT28");
        fence.require(r.features(),4);fence.require(r.output(),2);fence.require(r.phoneOutput(),3);
    }
    private void validate(LeasedStemPhoneGlesMixed.State s){
        need(s!=null&&model.coreId().equals(s.coreId())&&s.cursor()>=0
                &&finite(s.physicalTime())&&s.physicalTime()>=0,"STATE_CORE_AND_CLOCK");
        double[] p=s.packed();need(p.length==316,"DISTINCT_STATE316_REQUIRED");
        for(double x:p)need(finite(x)&&x>=-1e-12&&x<=1+1e-12,"STATE316_FINITE_BOX");
        fence.require(p,1);
        need(s.receipt()>=-1&&s.receipt()<=1&&(s.receipt()==0?s.receiptCursor()==-1:
                s.receiptCursor()>=0&&s.receiptCursor()<s.cursor()),"RECEIPT_FRONTIER");
    }
    private void requireAdvance(LeasedStemPhoneGlesMixed.State parent,LeasedStemPhoneGlesMixed.State next,
            double elapsed,int fact){
        validate(parent);validate(next);
        need(next.cursor()==Math.addExact(parent.cursor(),1)
                &&Double.doubleToLongBits(next.physicalTime())==Double.doubleToLongBits(parent.physicalTime()+elapsed)
                &&next.receipt()==(fact==0?parent.receipt():fact)
                &&next.receiptCursor()==(fact==0?parent.receiptCursor():parent.cursor()),"EXACT_EVENT_AND_RECEIPT_ADVANCE");
    }
    private static double[] input(double[] original){
        need(original!=null&&original.length==32,"NEUTRAL_INPUT32");double[] x=original.clone();
        for(double n:x)need(finite(n)&&n>=0&&n<=1,"NEUTRAL_INPUT_BOX");
        need(Double.doubleToLongBits(x[0])==0L&&x[31]==1,"CANDIDATE_IS_NOT_A_FACT");
        return x;
    }
    private static void finiteArray(double[] a,int size,String reason){
        need(a!=null&&a.length==size,reason);for(double x:a)need(finite(x),reason);
    }
    private static String stateHash(LeasedStemPhoneGlesMixed.State s){
        try{
            MessageDigest h=MessageDigest.getInstance("SHA-256");
            h.update("hepta.leased-state316-f64.v1\n".getBytes(StandardCharsets.US_ASCII));
            byte[] core=s.coreId().getBytes(StandardCharsets.UTF_8);
            ByteBuffer b=ByteBuffer.allocate(4+core.length+8+8+4+8+316*8).order(ByteOrder.LITTLE_ENDIAN);
            b.putInt(core.length).put(core).putLong(s.cursor()).putDouble(s.physicalTime())
                    .putInt(s.receipt()).putLong(s.receiptCursor());
            for(double x:s.packed())b.putDouble(x);
            byte[] raw=h.digest(b.array());char[] hex="0123456789abcdef".toCharArray(),out=new char[64];
            for(int i=0;i<raw.length;i++){out[2*i]=hex[(raw[i]&255)>>>4];out[2*i+1]=hex[raw[i]&15];}
            return new String(out);
        }catch(java.security.NoSuchAlgorithmException impossible){throw new IllegalStateException(impossible);}
    }
    private static boolean finite(double x){return !Double.isNaN(x)&&!Double.isInfinite(x);}
    private static boolean sha(String s){return s!=null&&s.matches("[0-9a-f]{64}");}
    private static boolean canonicalUuid(String s){
        if(s==null||!s.matches("[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"))return false;
        return UUID.fromString(s).toString().equals(s);
    }
    private static String uuid(){return UUID.randomUUID().toString();}
    private static void need(boolean good,String reason){
        if(!good)throw new IllegalStateException("LEASED_STATE_"+reason);
    }
}
