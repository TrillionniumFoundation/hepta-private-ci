package org.trillionnium.hepta.local;
import android.os.SystemClock;
import java.io.File;
import java.lang.reflect.Array;
import java.lang.reflect.Field;
import java.util.Arrays;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.*;
import org.trillionnium.hepta.hcsn.hia.*;

/** Actual final provider/factory/HIA Java classes. Platform and JNI transport are HOST fixtures.
 * Artifact snapshots below are explicitly synthetic; APK verification is not claimed. */
public final class RetireDrainProviderQualification {
    interface Checked{void run()throws Exception;}
    static JSONArray rows=new JSONArray();static HcsnModel model;static File dir;static String APK=repeat('a'),MANIFEST=repeat('b');
    static String repeat(char c){char[] b=new char[64];Arrays.fill(b,c);return new String(b);}
    static void check(boolean yes){if(!yes)throw new AssertionError();}
    static void pass(String id,Checked c)throws Exception{c.run();rows.put(new JSONObject().put("id",id).put("passed",true));}
    static void reject(String id,Checked c)throws Exception{try{c.run();}catch(Exception expected){rows.put(new JSONObject().put("id",id).put("passed",true).put("rejection",expected.getClass().getName()));return;}throw new AssertionError("accepted "+id);}
    static void put(Object o,String name,Object value)throws Exception{Field f=o.getClass().getDeclaredField(name);f.setAccessible(true);f.set(o,value);}
    static final class Task implements HiaCheckedRetireDrainNpuProvider.CurrentTask{
        String id="0123456789abcdef0123456789abcdef";boolean retired;
        HiaCheckedHcsnProvider.RuntimeIdentity identity=new HiaCheckedHcsnProvider.RuntimeIdentity("hepta-hcsn-razr-edit1-gles","hepta.razr.hcsn-renewal.v1",HcsnQnnReceipts.CHECKPOINT,1);
        public HiaCheckedHcsnProvider.RuntimeIdentity parentIdentity(){return identity;}
        public String boundTaskId(){return id;}
        public void requireCurrent(long d){if(retired||d<=SystemClock.now||d>5000)throw new IllegalStateException("original task/deadline retired");}
    }
    static HcsnQnnAppArtifacts artifacts()throws Exception{
        Class<?> type=Class.forName("sun.misc.Unsafe");Field f=type.getDeclaredField("theUnsafe");f.setAccessible(true);Object u=f.get(null);
        HcsnQnnAppArtifacts a=(HcsnQnnAppArtifacts)type.getMethod("allocateInstance",Class.class).invoke(u,HcsnQnnAppArtifacts.class);
        put(a,"nativeDirectory",dir);put(a,"dspDirectory",dir);put(a,"jniFile",new File(dir,"libhepta_qnn_app.so"));
        put(a,"identity",new HiaCheckedNpuProvider.Identity(HiaCheckedRetireDrainNpuProvider.NATIVE_LIBRARY_SHA256,MANIFEST));
        put(a,"apkSha256",APK);put(a,"manifestSha256",MANIFEST);put(a,"processName","org.trillionnium.hepta.local");
        put(a,"uid",10481);put(a,"pid",12345);put(a,"pinnedFiles",new File[0]);put(a,"pinnedStats",Array.newInstance(Class.forName("android.system.StructStat"),0));return a;
    }
    static HcsnQnnRetireDrainAppProvider ready(Task t)throws Exception{
        NativeBridgeHooks.reset();HcsnQnnRetireDrainAppProvider p=HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(t,model,5000,APK);
        put(p,"artifacts",artifacts());put(p,"handle",7L);put(p,"allocationAttempted",true);put(p,"cleanupKnown",false);put(p,"opened",true);put(p,"lastAcceptedCall",1L);return p;
    }
    static void worker(Checked body)throws Exception{
        AtomicReference<Throwable> error=new AtomicReference<>();Thread t=new Thread(()->{try{body.run();}catch(Throwable x){error.set(x);}},"HOST original cancellation fixture");
        t.start();t.join(5000);check(!t.isAlive());if(error.get()!=null){if(error.get() instanceof Exception)throw (Exception)error.get();throw new AssertionError(error.get());}
    }
    public static void main(String[] args)throws Exception{
        dir=new File(args[0]).getCanonicalFile();model=HcsnModel.read(new File(args[1]),HcsnQnnReceipts.CHECKPOINT);System.load(new File(args[2]).getCanonicalPath());
        File finalJar=new File(args[3]).getCanonicalFile();
        for(Class<?> c:new Class<?>[]{HcsnQnnNative.class,HcsnQnnNative.NativeStep.class,HcsnQnnRetireDrainReceipts.class,HiaCheckedRetireDrainNpuProvider.class,
                HcsnQnnRetireDrainAppProvider.class,HcsnQnnDiagnosticFactory.class,HcsnQnnAppProvider.class,HcsnQnnReceipts.class,HcsnQnnAppArtifacts.class,HcsnModel.class}){
            pass("final_jar_code_source_"+c.getSimpleName(),()->check(new File(c.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalFile().equals(finalJar)));
        }
        float[] input=new float[32],parent=HcsnModel.initialState();input[31]=1;
        pass("separate_factories_no_native_call",()->{NativeBridgeHooks.reset();Task t=new Task();
            check(HcsnQnnDiagnosticFactory.strictDiagnostic(t,model,5000,APK).getClass()==HcsnQnnAppProvider.class);
            HcsnQnnRetireDrainAppProvider p=HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(t,model,5000,APK);
            check(p.getClass()==HcsnQnnRetireDrainAppProvider.class&&NativeBridgeHooks.calls==0&&p.cleanupKnown());
            check(!HiaCheckedNpuProvider.NativeEngine.class.isAssignableFrom(p.getClass()));
        });
        reject("missing_explicit_task",()->HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(null,model,5000,APK));
        reject("invalid_explicit_task",()->{Task t=new Task();t.id="bad";HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(t,model,5000,APK);});
        reject("missing_exact_apk",()->HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(new Task(),model,5000,"bad"));
        reject("wrong_native_artifact_identity",()->new HiaCheckedRetireDrainNpuProvider.Identity(repeat('0'),MANIFEST));
        pass("distinct_native_allocator_symbols",()->{NativeBridgeHooks.reset();
            check(HcsnQnnNative.nativeAllocate("x","y",model.weightsCopy(),model.sha256,1,10481,5000)==7);
            check(HcsnQnnNative.nativeAllocateRetireAndDrain("x","y",model.weightsCopy(),model.sha256,1,10481,5000)==7);
            check(NativeBridgeHooks.strictAllocations==1&&NativeBridgeHooks.retireAllocations==1&&NativeBridgeHooks.calls==2);
        });
        reject("unopened_graph_cannot_execute",()->{NativeBridgeHooks.reset();HcsnQnnRetireDrainAppProvider p=HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(new Task(),model,5000,APK);try{p.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0);}});
        pass("same_call_numeric_result_and_cloned_input",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);HcsnQnnNative.NativeStep out=p.step(input,parent,2000);
            check(out.values.length==92&&out.values[0]==.25f&&out.values[64]==-.125f);check(NativeBridgeHooks.stepCalls==1&&NativeBridgeHooks.strictAllocations==0);
            check(NativeBridgeHooks.lastFeatures!=input&&NativeBridgeHooks.lastParent!=parent);check(p.lastStepReceipt().equals(out.evidenceJson)&&!p.cleanupKnown());});
        for(String fault:new String[]{"schema","provider","uid","deadline","replay","old_bracket","future_bracket","failed","tensor"}){
            reject("step_rejects_"+fault,()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());NativeBridgeHooks.fault=fault;
                try{p.step(input,parent,2000);}finally{check(NativeBridgeHooks.stepCalls==1&&NativeBridgeHooks.strictAllocations==0&&p.lastStepReceipt()!=null&&!p.cleanupKnown());}});
        }
        reject("extended_original_task_deadline",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());try{p.step(input,parent,5001);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("expired_original_operation",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());try{p.step(input,parent,1000);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("late_java_delivery",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());NativeBridgeHooks.after=()->SystemClock.now=2000;p.step(input,parent,2000);});
        reject("retired_task_after_native_return",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);NativeBridgeHooks.after=()->t.retired=true;p.step(input,parent,2000);});
        reject("wrong_owner_step",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());try{worker(()->p.step(input,parent,2000));}finally{check(NativeBridgeHooks.calls==0);}});
        reject("wrong_owner_close",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());try{worker(p::close);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("swapped_native_hash_before_call",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());put(p.artifacts(),"identity",new HiaCheckedNpuProvider.Identity(repeat('0'),MANIFEST));try{p.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("swapped_apk_before_call",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());put(p.artifacts(),"apkSha256",repeat('e'));try{p.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0);}});
        pass("cancel_permanent_no_reexecute_and_close_once",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());worker(p::cancel);worker(p::cancel);check(NativeBridgeHooks.cancelCalls==1&&!p.cleanupKnown());
            boolean denied=false;try{p.step(input,parent,2000);}catch(Exception expected){denied=true;}check(denied&&NativeBridgeHooks.stepCalls==0);
            p.close();p.close();check(NativeBridgeHooks.closeCalls==1&&p.cleanupKnown());});
        for(String fault:new String[]{"schema","cancel_unreturned","cancel_abort","cancel_old_bracket"}){
            pass("invalid_cancel_never_reissued_"+fault,()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());NativeBridgeHooks.fault=fault;
                for(int i=0;i<2;i++){boolean denied=false;try{worker(p::cancel);}catch(Exception expected){denied=true;}check(denied);}
                check(NativeBridgeHooks.cancelCalls==1&&!p.cleanupKnown());});
        }
        pass("ui_cancel_retires_without_blocking_native",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());android.os.Looper.onMain=true;boolean rejected=false;
            try{p.cancel();}catch(Exception expected){rejected=true;}check(rejected&&NativeBridgeHooks.cancelCalls==0);android.os.Looper.onMain=false;
            rejected=false;try{p.step(input,parent,2000);}catch(Exception expected){rejected=true;}check(rejected&&NativeBridgeHooks.stepCalls==0);worker(p::cancel);check(NativeBridgeHooks.cancelCalls==1);});
        for(String fault:new String[]{"schema","close_unreleased","close_signal","old_bracket","future_bracket"}){
            pass("invalid_close_retains_unknown_"+fault,()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());NativeBridgeHooks.fault=fault;
                for(int i=0;i<2;i++){boolean rejected=false;try{p.close();}catch(Exception expected){rejected=true;}check(rejected);}
                check(!p.cleanupKnown()&&NativeBridgeHooks.closeCalls==1&&p.cleanupReceipt()!=null);});
        }
        pass("close_waits_for_original_cancellation",()->{HcsnQnnRetireDrainAppProvider p=ready(new Task());
            NativeBridgeHooks.cancelEntered=new CountDownLatch(1);NativeBridgeHooks.cancelRelease=new CountDownLatch(1);
            AtomicReference<Throwable> failure=new AtomicReference<>();Thread owner=Thread.currentThread();
            Thread cancel=new Thread(()->{try{p.cancel();}catch(Throwable e){failure.set(e);}},"HOST cancel");cancel.start();
            check(NativeBridgeHooks.cancelEntered.await(2,java.util.concurrent.TimeUnit.SECONDS));
            Thread release=new Thread(()->{try{long until=System.nanoTime()+2_000_000_000L;while(owner.getState()!=Thread.State.BLOCKED&&System.nanoTime()<until)Thread.yield();
                check(owner.getState()==Thread.State.BLOCKED&&NativeBridgeHooks.closeCalls==0);NativeBridgeHooks.cancelRelease.countDown();}catch(Throwable e){failure.set(e);NativeBridgeHooks.cancelRelease.countDown();}},"HOST drain barrier");
            release.start();p.close();cancel.join(3000);release.join(3000);check(!cancel.isAlive()&&!release.isAlive()&&failure.get()==null&&p.cleanupKnown());
        });
        reject("HIA_original_deadline_before_native",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);HiaCheckedRetireDrainNpuProvider h=new HiaCheckedRetireDrainNpuProvider(t,p,()->SystemClock.now);
            try{h.step(input,parent,1000);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("HIA_changed_task_before_native",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);HiaCheckedRetireDrainNpuProvider h=new HiaCheckedRetireDrainNpuProvider(t,p,()->SystemClock.now);t.id="fedcba9876543210fedcba9876543210";
            try{h.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("HIA_changed_native_manifest_before_native",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);HiaCheckedRetireDrainNpuProvider h=new HiaCheckedRetireDrainNpuProvider(t,p,()->SystemClock.now);
            put(p.artifacts(),"identity",new HiaCheckedNpuProvider.Identity(HiaCheckedRetireDrainNpuProvider.NATIVE_LIBRARY_SHA256,repeat('d')));try{h.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0);}});
        reject("HIA_actual_unloaded_guard_is_not_bypassed",()->{Task t=new Task();HcsnQnnRetireDrainAppProvider p=ready(t);HiaCheckedRetireDrainNpuProvider h=new HiaCheckedRetireDrainNpuProvider(t,p,()->SystemClock.now);
            try{h.step(input,parent,2000);}finally{check(NativeBridgeHooks.calls==0&&h.attemptedForwards()==0);}});
        System.out.println(new JSONObject().put("schema","hepta.retire-java-provider-qualification.v1").put("passed",true).put("checks",rows.length()).put("records",rows)
            .put("producer_class_source",HcsnQnnRetireDrainAppProvider.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("synthetic_android_platform",true).put("synthetic_jni_result_transport",true).put("synthetic_artifact_snapshot",true)
            .put("actual_apk_artifact_verification_executed",false).put("HIA_native_guard_executed",false).put("qnn_executed",false).put("app_qualified",false));
    }
}