package org.trillionnium.hepta.local;

import java.lang.reflect.*;
import java.nio.*;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneGlesMixed;

/** HOST boundary checks. Dense arithmetic is an explicit test port, never packaged. */
public final class LeasedStemStateRegression {
    private static byte[] payload,head;
    private static final List<String> checks=new ArrayList<>();
    private static int negativeControls;
    interface Checked {void run()throws Exception;}
    static void ok(boolean v,String label){if(!v)throw new AssertionError(label);checks.add(label);}
    static void reject(String label,Checked body)throws Exception{
        try{body.run();throw new AssertionError("accepted "+label);}
        catch(IllegalStateException|IllegalArgumentException expected){negativeControls++;checks.add(label);}
    }
    static Throwable unwrap(Throwable t){while(t instanceof InvocationTargetException)t=((InvocationTargetException)t).getCause();return t;}
    static String hash(byte[] b)throws Exception{
        StringBuilder s=new StringBuilder();for(byte x:MessageDigest.getInstance("SHA-256").digest(b))
            s.append(String.format(java.util.Locale.ROOT,"%02x",x&255));return s.toString();
    }
    static final class Fixture implements AutoCloseable {
        long time=1000;final AtomicBoolean live=new AtomicBoolean(true);int scopeCalls;
        volatile boolean failClose;volatile Runnable denseHook;volatile long seenDeadline;
        int denseCalls,closeCalls;double[][] parameters;double[] phone;
        final Object observation=new Object(),candidateA=new Object(),candidateB=new Object();
        final Set<Object> candidates=Collections.newSetFromMap(new IdentityHashMap<Object,Boolean>());
        final LocalInference.CurrentTask task;final LeasedStemPhoneGlesMixed model;
        final GeneralAppLeasedStemState owner;final Authority auth=new Authority(this);
        final LeasedStemNativeFencePort fence=new LeasedStemNativeFencePort();
        Fixture()throws Exception{this(UUID.randomUUID().toString().replace("-",""));}
        Fixture(String taskId)throws Exception{this(taskId,null);}
        Fixture(String taskId,LocalInference.CurrentTask original)throws Exception{
            candidates.add(candidateA);candidates.add(candidateB);
            phone=new double[28*71];ByteBuffer bb=ByteBuffer.wrap(head).order(ByteOrder.LITTLE_ENDIAN);
            for(int i=0;i<phone.length;i++)phone[i]=bb.getFloat();
            Class<?> kernel=Class.forName("org.trillionnium.hepta.hcsn.renewal.LeasedStemDenseKernel");
            Class<?> factory=Class.forName("org.trillionnium.hepta.hcsn.renewal.LeasedStemDenseKernel$Factory");
            Object dense=Proxy.newProxyInstance(kernel.getClassLoader(),new Class<?>[]{kernel},(p,m,args)->{
                switch(m.getName()){
                    case "runtimeProfile":return "HOST-SYNTHETIC-ONLY/explicit-shared-legacy-lease-v1";
                    case "diagnostics":return "HOST test port: zero EGL or device calls";
                    case "close":closeCalls++;if(failClose)throw new IllegalStateException("synthetic close failure");return null;
                    case "dense":{
                        int k=(Integer)args[0];double[] x=(double[])args[1];seenDeadline=(Long)args[2];denseCalls++;
                        Runnable hook=denseHook;if(hook!=null){denseHook=null;hook.run();}
                        int rows=k==18||k==20?28:64;double[] w=k==20?phone:parameters[k],out=new double[rows];
                        for(int r=0;r<rows;r++){float sum=k<18?(float)parameters[k+1][r]:0;
                            for(int j=0;j<x.length;j++)sum+=(float)w[r*x.length+j]*(float)x[j];out[r]=sum;}
                        return out;
                    }
                    default:throw new AssertionError(m.getName());
                }
            });
            Object fac=new org.trillionnium.hepta.hcsn.renewal.LeasedStemHostFactoryPort((values,deadline)->{
                parameters=values;return dense;
            });
            Method load=LeasedStemPhoneGlesMixed.class.getDeclaredMethod("load",byte[].class,String.class,String.class,factory,long.class);
            load.setAccessible(true);
            model=(LeasedStemPhoneGlesMixed)load.invoke(null,payload,hash(payload),hash(head),fac,System.nanoTime()+30000000000L);
            byte[] instruction="synthetic HOST ownership check".getBytes(StandardCharsets.UTF_8);
            task=original!=null?original:new LocalInference.CurrentTask(taskId,hash(instruction),UUID.randomUUID().toString(),
                    "com.philippheuer.notally",1001,601000,instruction,()->{
                        scopeCalls++;if(!live.get())throw new IllegalStateException("synthetic original task retired");
                    });
            Class<?> clock=Class.forName("org.trillionnium.hepta.local.GeneralAppLeasedStemState$Clock");
            Object clk=Proxy.newProxyInstance(clock.getClassLoader(),new Class<?>[]{clock},(p,m,args)->
                    m.getName().equals("elapsed")?time:System.nanoTime());
            Method attach=GeneralAppLeasedStemState.class.getDeclaredMethod("attachInternal",LocalInference.CurrentTask.class,
                    long.class,LeasedStemPhoneGlesMixed.class,GeneralAppLeasedStemState.Authority.class,GeneralAppLeasedStemState.TensorFence.class,clock);
            attach.setAccessible(true);
            try{owner=(GeneralAppLeasedStemState)attach.invoke(null,task,1000L,model,auth,fence,clk);}
            catch(InvocationTargetException e){model.close();Throwable cause=unwrap(e);if(cause instanceof RuntimeException)throw (RuntimeException)cause;throw e;}
        }
        double[] x(int head){double[] x=new double[32];x[1]=1;x[14]=x[15]=x[16]=x[31]=1;x[head]=1;return x;}
        GeneralAppLeasedStemState.Round begin()throws Exception{return owner.begin(observation,time,time+20000);}
        GeneralAppLeasedStemState.Candidate candidate(GeneralAppLeasedStemState.Round r)throws Exception{
            return owner.evaluate(r,candidateA,x(21));
        }
        void dispatch(GeneralAppLeasedStemState.Candidate c)throws Exception{
            owner.select(c);time+=10;auth.claim=new Object();auth.attempt=UUID.randomUUID().toString();
            auth.dispatch=new Object();auth.invokedAt=time;auth.inputDeadline=time+1000;
            owner.recordDispatched(c,auth.dispatch);
        }
        void effect(GeneralAppLeasedStemState.Round r,GeneralAppLeasedStemState.Fact fact)throws Exception{
            time+=20;auth.fact=fact;auth.readback=new Object();auth.verifiedAt=time;auth.numericDeadline=time+5000;
            auth.receiptSha=hash(("receipt-"+auth.attempt).getBytes(StandardCharsets.UTF_8));
            owner.acceptEffect(r,auth.readback);
        }
        public void close(){owner.close();}
    }

    static final class Authority implements GeneralAppLeasedStemState.Authority {
        final Fixture f;Object dispatch,claim,readback,uninvoked;String attempt,receiptSha;
        long invokedAt,inputDeadline,verifiedAt,numericDeadline;
        GeneralAppLeasedStemState.Fact fact;boolean denyTask,denySelection,denyEffect;
        Authority(Fixture f){this.f=f;}
        void need(boolean v){if(!v)throw new IllegalStateException("synthetic original authority rejects");}
        public void requireTask(LocalInference.CurrentTask t,long started,long deadline){
            need(!denyTask&&t==f.task&&started==1000&&deadline<=t.taskDeadlineElapsedMillis);
        }
        public void requireObservation(LocalInference.CurrentTask t,Object o,long at,long deadline){
            need(t==f.task&&o==f.observation&&at<=f.time&&deadline>f.time);
        }
        public void requireCandidate(LocalInference.CurrentTask t,Object o,Object c,double[] x){
            need(t==f.task&&o==f.observation&&f.candidates.contains(c)&&x.length==32&&x[0]==0);
            x[0]=1;
        }
        public void requireSelection(LocalInference.CurrentTask t,Object o,Object c){
            need(!denySelection&&t==f.task&&o==f.observation&&f.candidates.contains(c));
        }
        public GeneralAppLeasedStemState.DispatchEvidence verifyDispatch(LocalInference.CurrentTask t,Object o,Object c,Object d){
            need(t==f.task&&o==f.observation&&f.candidates.contains(c)&&d==dispatch);
            return new GeneralAppLeasedStemState.DispatchEvidence(claim,attempt,invokedAt,inputDeadline);
        }
        public GeneralAppLeasedStemState.EffectEvidence verifyEffect(LocalInference.CurrentTask t,Object d,Object r){
            need(!denyEffect&&t==f.task&&d==dispatch&&r==readback);
            return new GeneralAppLeasedStemState.EffectEvidence(claim,attempt,fact,verifiedAt,numericDeadline,receiptSha);
        }
        public void requireUninvoked(LocalInference.CurrentTask t,Object o,Object c,Object attempt){
            need(t==f.task&&o==f.observation&&attempt!=null&&attempt==uninvoked);
        }
    }

    static void sameParentAndFacts()throws Exception{
        try(Fixture f=new Fixture()){
            String initial=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();
            double[] x=f.x(21);GeneralAppLeasedStemState.Candidate a=f.owner.evaluate(r,f.candidateA,x);
            x[0]=1;x[31]=0;
            GeneralAppLeasedStemState.Candidate b=f.owner.evaluate(r,f.candidateB,f.x(22));
            ok(a.round.parent==b.round.parent,"all candidates share original immutable parent object");
            ok(a.round.parentSha.equals(initial)&&f.owner.stateSha().equals(initial),"candidates do not commit state");
            ok(!a.stateSha().equals(b.stateSha()),"different options produce distinct uncommitted states");
            ok(a.neutralInput()[0]==0&&a.neutralInput()[31]==1,"input and authority argument mutation cannot change candidate");
            double[] leaked=a.phoneSupport();leaked[21]=Double.NaN;
            ok(!Double.isNaN(a.phoneSupport()[21]),"phone scores are copied");
            f.dispatch(a);
            ok(f.owner.stateSha().equals(initial)&&f.owner.cursor()==0,"selection and accepted invocation do not commit");
            f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS);
            ok(f.owner.cursor()==2&&f.owner.revision()==1&&f.owner.commitCount()==1,"candidate and actual receipt commit once together");
            ok(f.owner.receipt()==1&&f.owner.receiptCursor()==1,"verified success alone adds positive exact receipt");
            ok(f.owner.forwardCount()==3&&f.denseCalls==33,"two candidate and one receipt forwards use actual model lifecycle");
            ok(f.owner.roundCount()==1&&f.owner.state().length==316,"distinct F64 state and cumulative round count");
            double[] leakedState=f.owner.state();leakedState[0]=Double.NaN;
            ok(!Double.isNaN(f.owner.state()[0]),"committed state is not externally mutable");
            reject("repeat effect never commits twice",()->f.owner.acceptEffect(r,f.auth.readback));
            ok(f.owner.commitCount()==1&&f.owner.cursor()==2,"replayed effect retains prior committed state");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
            f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_FAILURE);
            ok(f.owner.receipt()==-1&&f.owner.receiptCursor()==1&&f.owner.commitCount()==1,
                    "only independently verified failure adds negative fact");
        }
        for(GeneralAppLeasedStemState.Fact fact:new GeneralAppLeasedStemState.Fact[]{
                GeneralAppLeasedStemState.Fact.UNKNOWN,GeneralAppLeasedStemState.Fact.NOT_EXECUTED}){
            try(Fixture f=new Fixture()){
                String before=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
                int count=f.denseCalls;f.effect(r,fact);
                ok(f.owner.retired()&&f.owner.stateSha().equals(before)&&f.owner.cursor()==0,"unknown or unexecuted effect never commits "+fact);
                ok(f.denseCalls==count&&f.owner.receipt()==0,"unknown or unexecuted is not a negative example "+fact);
            }
        }
    }

    static void candidateAndDiscardBoundaries()throws Exception{
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();
            for(double value:new double[]{-1,1,-0.0,Double.NaN}){
                double[] x=f.x(21);x[0]=value;
                reject("candidate fact coordinate rejected "+value,()->f.owner.evaluate(r,f.candidateA,x));
            }
            double[] shortInput=new double[31];
            reject("old or truncated input refused",()->f.owner.evaluate(r,f.candidateA,shortInput));
            double[] bad=f.x(21);bad[7]=-0.1;
            reject("negative nonreceipt input refused",()->f.owner.evaluate(r,f.candidateA,bad));
            GeneralAppLeasedStemState.Candidate c=f.candidate(r);
            reject("same option object cannot be evaluated twice",()->f.candidate(r));
            reject("foreign candidate identity refused",()->f.owner.evaluate(r,new Object(),f.x(21)));
            f.owner.select(c);f.auth.uninvoked=new Object();String before=f.owner.stateSha();
            f.owner.discardUninvoked(r,f.auth.uninvoked);
            ok(f.owner.stateSha().equals(before)&&f.owner.cursor()==0&&f.owner.roundCount()==1,
                    "verified uninvoked discard preserves state and consumed round");
            reject("discarded candidate cannot be selected again",()->f.owner.select(c));
            GeneralAppLeasedStemState.Round next=f.begin();
            ok(next.parent==r.parent&&!next.id.equals(r.id),"new round retains same parent and new identity");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));f.auth.uninvoked=new Object();
            reject("invoked action cannot be discarded as uninvoked",()->f.owner.discardUninvoked(r,f.auth.uninvoked));
        }
        try(Fixture f=new Fixture()){
            for(int i=0;i<40;i++){GeneralAppLeasedStemState.Round r=f.begin();f.auth.uninvoked=new Object();f.owner.discardUninvoked(r,f.auth.uninvoked);}
            reject("no-input discards cannot reset forty-round bound",()->f.begin());
            ok(f.owner.roundCount()==40&&f.owner.cursor()==0,"discard budget is cumulative without fabricated facts");
        }
    }

    static void timeAndIdentity()throws Exception{
        try(Fixture f=new Fixture()){
            reject("foreign observation cannot open round",()->f.owner.begin(new Object(),f.time,f.time+1000));
            reject("future observation cannot open round",()->f.owner.begin(f.observation,f.time+1,f.time+1000));
            reject("round cannot exceed original task deadline",()->f.owner.begin(f.observation,f.time,601001));
            f.time=900;
            reject("monotonic regression refused",()->f.begin());
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();String before=f.owner.stateSha();
            f.denseHook=()->f.time+=30000;
            reject("late candidate after actual model call discarded",()->f.candidate(r));
            ok(f.owner.cursor()==0&&f.owner.stateSha().equals(before),"late numeric return never commits");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();
            f.denseHook=()->f.live.set(false);
            reject("original task retirement during dense call refused",()->f.candidate(r));
            ok(f.owner.cursor()==0,"changed original scope cannot commit");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();GeneralAppLeasedStemState.Candidate c=f.candidate(r);
            f.auth.denySelection=true;
            reject("live candidate-role authority remains mandatory",()->f.owner.select(c));
        }
        try(Fixture f=new Fixture()){
            reject("second owner of exact task is rejected",()->{try(Fixture duplicate=new Fixture(f.task.taskId)){}});
            ok(!f.owner.retired()&&f.owner.cursor()==0,"duplicate attach does not disturb original owner");
        }
        try(Fixture a=new Fixture();Fixture b=new Fixture()){
            GeneralAppLeasedStemState.Round ra=a.begin();GeneralAppLeasedStemState.Candidate ca=a.candidate(ra);
            GeneralAppLeasedStemState.Round rb=b.begin();
            reject("candidate from another task cannot be selected",()->b.owner.select(ca));
            ok(a.owner.cursor()==0&&b.owner.cursor()==0&&rb.parent!=ra.parent,"task states remain distinct objects");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();GeneralAppLeasedStemState.Candidate c=f.candidate(r);
            AtomicReference<Throwable> wrong=new AtomicReference<>();
            Thread t=new Thread(()->{try{f.owner.select(c);}catch(Throwable e){wrong.set(e);}});
            t.start();t.join();
            ok(wrong.get() instanceof IllegalStateException&&f.owner.cursor()==0,"selection requires original worker thread");
        }
    }
    static void effectBindings()throws Exception{
        for(int mutation=0;mutation<6;mutation++){
            try(Fixture f=new Fixture()){
                GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
                f.time+=20;f.auth.readback=new Object();f.auth.fact=GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS;
                f.auth.verifiedAt=f.time;f.auth.numericDeadline=f.time+5000;f.auth.receiptSha=hash(("fact"+mutation).getBytes(StandardCharsets.UTF_8));
                if(mutation==0)f.auth.claim=new Object();
                if(mutation==1)f.auth.attempt=UUID.randomUUID().toString();
                if(mutation==2)f.auth.verifiedAt=f.auth.invokedAt-1;
                if(mutation==3)f.auth.numericDeadline=601001;
                if(mutation==4)f.auth.denyEffect=true;
                if(mutation==5)f.auth.receiptSha="not-a-digest";
                final int which=mutation;
                reject("effect identity or scope mutation "+which,()->f.owner.acceptEffect(r,f.auth.readback));
                ok(f.owner.retired()&&f.owner.cursor()==0,"invalid actual receipt does not become state "+which);
            }
        }
    }

    static void continuousAndCancellation()throws Exception{
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round first=f.begin();f.dispatch(f.candidate(first));
            f.effect(first,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS);
            String before=f.owner.stateSha();Object oldClaim=f.auth.claim;String oldAttempt=f.auth.attempt;
            f.time+=100;GeneralAppLeasedStemState.Round second=f.begin();
            GeneralAppLeasedStemState.Candidate c=f.candidate(second);
            ok(second.parent.cursor()==2&&second.parent.receipt()==1,"next round consumes original committed 316 state");
            f.owner.select(c);f.time+=10;f.auth.claim=oldClaim;f.auth.attempt=oldAttempt;
            f.auth.dispatch=new Object();f.auth.invokedAt=f.time;f.auth.inputDeadline=f.time+1000;
            reject("old actual claim and attempt cannot cross rounds",()->f.owner.recordDispatched(c,f.auth.dispatch));
            ok(f.owner.stateSha().equals(before)&&f.owner.cursor()==2,"duplicate claim leaves prior committed fact unchanged");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
            f.time+=20;f.auth.fact=GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS;f.auth.readback=new Object();
            f.auth.verifiedAt=f.time;f.auth.numericDeadline=f.time+5000;f.auth.receiptSha=hash("late".getBytes(StandardCharsets.UTF_8));
            f.denseHook=()->f.time+=5001;
            reject("late receipt computation cannot commit",()->f.owner.acceptEffect(r,f.auth.readback));
            ok(f.owner.retired()&&f.owner.cursor()==0,"late verified receipt does not leak partial candidate state");
        }
        try(Fixture f=new Fixture()){
            GeneralAppLeasedStemState.Round r=f.begin();CountDownLatch entered=new CountDownLatch(1),cancelled=new CountDownLatch(1);
            f.denseHook=()->{
                entered.countDown();try{if(!cancelled.await(5,TimeUnit.SECONDS))throw new AssertionError("cancel did not run");}
                catch(InterruptedException e){throw new AssertionError(e);}
            };
            AtomicReference<Throwable> error=new AtomicReference<>();
            Thread cancel=new Thread(()->{try{if(!entered.await(5,TimeUnit.SECONDS))throw new AssertionError("dense not reached");
                    f.owner.requestRetirement();ok(f.closeCalls==0,"cancellation thread does not free running GL backend");}
                catch(Throwable e){error.set(e);}finally{cancelled.countDown();}});
            cancel.start();
            reject("cancel while actual model running discards late output",()->f.candidate(r));
            cancel.join();if(error.get()!=null)throw new AssertionError(error.get());
            ok(f.owner.retired()&&f.owner.cursor()==0&&f.closeCalls==1,"return to owner drains exact backend once");
            f.owner.close();ok(f.owner.cleanupKnown(),"cleanup requires actual model close proof");
        }
        String taskId=UUID.randomUUID().toString().replace("-","");
        Fixture f=new Fixture(taskId);f.failClose=true;
        reject("native close failure is observable",()->f.owner.close());
        ok(!f.owner.cleanupKnown()&&f.owner.retired(),"close failure never becomes known cleanup");
        reject("unknown cleanup retains task ownership",()->{try(Fixture forbidden=new Fixture(taskId)){}});
    }
    static void retiredTaskCannotRestart()throws Exception{
        for(boolean commit:new boolean[]{false,true}){
            Fixture first=new Fixture();
            GeneralAppLeasedStemState.Round round=first.begin();
            if(commit){first.dispatch(first.candidate(round));first.effect(round,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS);}
            else first.owner.requestRetirement();
            first.owner.close();
            ok(first.owner.cleanupKnown()&&first.owner.retired(),"actual close confirms cleanup but task stays retired "+commit);
            first.task.requireCurrent();
            ok(first.live.get()&&first.time<first.task.taskDeadlineElapsedMillis,"original CurrentTask is deliberately still live "+commit);
            reject("same original CurrentTask cannot attach a new model after close "+commit,()->{
                try(Fixture reset=new Fixture(first.task.taskId,first.task)){}
            });
            ok(first.owner.cursor()==(commit?2:0),"retired task history cannot be reset "+commit);
        }
        try(Fixture other=new Fixture()){
            ok(other.owner.cursor()==0&&!other.owner.retired(),"different fresh task still attaches after prior cleanup");
        }
    }

    static void actualNativeFenceBoundaries()throws Exception{
        double[] candidate=new double[32];candidate[31]=1;
        double[][] valid={candidate,new double[316],new double[28],new double[28],new double[71],new double[32]};
        valid[5][0]=-1;
        for(int kind=0;kind<valid.length;kind++){
            byte[] raw=LeasedStemNativeFencePort.pack(valid[kind]);
            ok(LeasedStemNativeFencePort.checkNative(raw,kind)==0,"actual JNI/HIA accepts exact binary64 kind "+kind);
            ok(LeasedStemNativeFencePort.checkNative(Arrays.copyOf(raw,raw.length-1),kind)==2,
                    "actual JNI/HIA rejects short binary64 kind "+kind);
        }
        candidate[0]=-0.0;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(candidate),0)==5,
                "actual HIA rejects signed-zero neutral fact");
        valid[1][315]=-1e-12;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==0,
                "actual HIA retains exact R2 lower state tolerance");
        valid[1][315]=Math.nextDown(-1e-12);
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==4,
                "actual HIA rejects one-ULP below declared state tolerance");
        valid[1][315]=1+1e-12;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==0,
                "actual HIA retains exact R2 upper state tolerance");
        valid[1][315]=Math.nextUp(1+1e-12);
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[1]),1)==4,
                "actual HIA rejects one-ULP above declared state tolerance");
        valid[5][1]=-0.0;
        ok(LeasedStemNativeFencePort.checkNative(LeasedStemNativeFencePort.pack(valid[5]),5)==6,
                "actual HIA receipt contains exact positive-zero unused coordinates");
        ok(LeasedStemNativeFencePort.checkNative(new byte[2529],1)!=0,
                "actual JNI bounds oversized input before HIA memory access");
        try(Fixture f=new Fixture()){
            reject("production attach requires exact gate",()->GeneralAppLeasedStemState.attach(f.task,1000L,f.model,f.auth,null));
            java.io.File wrong=java.io.File.createTempFile("hia316-wrong-", ".so");
            try{
                Files.write(wrong.toPath(),new byte[]{0,1,2,3});
                reject("production native loader rejects unrelated artifact bytes",()->LeasedStemHiaGate.open(wrong));
            }finally{Files.deleteIfExists(wrong.toPath());}
            GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
            f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS);
            for(int kind=0;kind<6;kind++)ok(f.fence.calls[kind]>0,"owner actually executes native HIA kind "+kind);
        }
    }
    static void nativeFailureCannotCommit()throws Exception{
        for(int kind:new int[]{0,1,4,2,3}){
            try(Fixture f=new Fixture()){
                String before=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();
                f.fence.rejectKind=kind;f.fence.passBeforeReject=kind==1?1:0;
                final int k=kind;
                reject("actual HIA candidate boundary refusal kind "+k,()->f.candidate(r));
                ok(f.fence.lastStatus==3,"candidate failure came from actual native nonfinite fence "+k);
                ok(f.owner.stateSha().equals(before)&&f.owner.cursor()==0&&f.owner.commitCount()==0,
                        "HIA candidate refusal preserves exact committed bytes "+k);
                ok(f.denseCalls==(kind==0?0:11),"candidate HIA boundary runs at intended model edge "+k);
            }
        }
        for(int kind:new int[]{5,1,4,2,3}){
            try(Fixture f=new Fixture()){
                String before=f.owner.stateSha();GeneralAppLeasedStemState.Round r=f.begin();f.dispatch(f.candidate(r));
                int count=f.denseCalls;f.fence.rejectKind=kind;f.fence.passBeforeReject=kind==1?1:0;
                final int k=kind;
                reject("actual HIA receipt boundary refusal kind "+k,
                        ()->f.effect(r,GeneralAppLeasedStemState.Fact.VERIFIED_SUCCESS));
                ok(f.fence.lastStatus==3,"receipt failure came from actual native nonfinite fence "+k);
                ok(f.owner.retired()&&f.owner.stateSha().equals(before)&&f.owner.cursor()==0&&f.owner.commitCount()==0,
                        "HIA receipt refusal retires without partial state commit "+k);
                ok(f.denseCalls==count+(kind==5?0:11),"receipt HIA boundary runs at intended model edge "+k);
            }
        }
    }

    public static void main(String[] args)throws Exception{
        if(args.length!=2&&args.length!=3)throw new IllegalArgumentException("original payload and phone readout paths required");
        payload=Files.readAllBytes(Paths.get(args[0]));head=Files.readAllBytes(Paths.get(args[1]));
        ok(hash(payload).equals("101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6"),"actual portable payload pin");
        ok(hash(head).equals(GeneralAppLeasedStemState.HEAD_SHA),"actual independent phone head pin");
        if(args.length==3){if(!"retired-task-only".equals(args[2]))throw new IllegalArgumentException("unknown mode");retiredTaskCannotRestart();}
        else {sameParentAndFacts();candidateAndDiscardBoundaries();timeAndIdentity();effectBindings();continuousAndCancellation();retiredTaskCannotRestart();actualNativeFenceBoundaries();nativeFailureCannotCommit();}
        ok(!LocalInference.class.isAssignableFrom(GeneralAppLeasedStemState.class),"new 316 owner never impersonates old LocalInference64");
        StringBuilder out=new StringBuilder("{\"pass\":true,\"scope\":\"HOST actual classes and native HIA with synthetic dense and live-authority ports\",\"phone_operations\":0,\"egl_calls\":0,\"hardware_numeric_claim\":false,\"negative_controls\":");
        out.append(negativeControls).append(",\"checks\":[");
        for(int i=0;i<checks.size();i++){if(i>0)out.append(',');out.append("{\"pass\":true,\"name\":\"").append(checks.get(i)).append("\"}");}
        System.out.println(out.append("]}").toString());
    }
}
