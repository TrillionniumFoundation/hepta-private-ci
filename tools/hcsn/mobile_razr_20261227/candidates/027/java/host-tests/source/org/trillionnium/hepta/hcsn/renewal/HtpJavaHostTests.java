package org.trillionnium.hepta.hcsn.renewal;

import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import java.io.IOException;
import java.lang.reflect.Field;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.atomic.AtomicReference;
import org.json.JSONArray;
import org.json.JSONObject;
import static org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpReceipts.*;

/** HOST TESTS ONLY. Native replies are explicit failure-injection fixtures.
 * No device, QNN, inference, successful native open/dense/cleanup or business run is tested.
 * Production sources are unchanged; reflection injects only synthetic retained handles.
 */
public final class HtpJavaHostTests {
    private static final JSONArray results=new JSONArray();
    private static final AtomicInteger allocationCalls=new AtomicInteger();
    private static volatile Context fixture;
    private HtpJavaHostTests(){}
    @FunctionalInterface private interface Checked {void run()throws Exception;}
    private static void check(boolean ok,String message){if(!ok)throw new AssertionError(message);}
    private static void passed(String name)throws Exception{
        results.put(new JSONObject().put("name",name).put("passed",true));
    }
    private static void refused(String name,Checked action)throws Exception{
        try{action.run();}catch(Exception expected){passed(name);return;}
        throw new AssertionError("expected refusal: "+name);
    }
    private static void worker(Checked work)throws Exception{
        AtomicReference<Throwable> failure=new AtomicReference<>();
        Thread t=new Thread(()->{try{work.run();}catch(Throwable x){failure.set(x);}},"host-test-owner");
        t.setDaemon(true);t.start();t.join(10000);
        check(!t.isAlive(),"HOST test worker did not return");
        if(failure.get()!=null)throw new AssertionError("HOST worker failed",failure.get());
    }
    private static void field(Object object,String name,Object value)throws Exception{
        Field f=object.getClass().getDeclaredField(name);f.setAccessible(true);f.set(object,value);
    }
    private static Object field(Object object,String name)throws Exception{
        Field f=object.getClass().getDeclaredField(name);f.setAccessible(true);return f.get(object);
    }
    private static final class Scope implements LeasedStemHtpDense.TaskScope {
        final long taskDeadline=SystemClock.elapsedRealtime()+600000;
        public String taskId(){return "host-test-task";}
        public String workerGeneration(){return "host-test-worker";}
        public String runtimeBindingSha256(){return "1111111111111111111111111111111111111111111111111111111111111111";}
        public long taskDeadlineElapsedMillis(){return taskDeadline;}
        public void requireCurrent(long deadline){
            if(deadline<=0||deadline>taskDeadline||SystemClock.elapsedRealtime()>=deadline)
                throw new IllegalStateException("HOST original deadline is not current");
        }
    }
    private static final class Context {
        final LeasedStemHtpDense holder;final Identity identity;final long handle;
        final AtomicLong sequence=new AtomicLong();
        final AtomicInteger closes=new AtomicInteger(),retires=new AtomicInteger();
        final List<String> receipts=Collections.synchronizedList(new ArrayList<>());
        final List<String> order=Collections.synchronizedList(new ArrayList<>());
        final AtomicBoolean failSink=new AtomicBoolean();
        final CountDownLatch retireEntered=new CountDownLatch(1),releaseRetire=new CountDownLatch(1);
        volatile boolean blockRetire;volatile int retireTid;
        Context(long handle)throws Exception{
            this.handle=handle;
            holder=new LeasedStemHtpDense(new Scope(),"/host-test/native","/host-test/dsp",
                    LeasedStemHtpDense.STEM_SHA,LeasedStemHtpDense.HEAD_SHA,(op,seq,raw)->{
                        if(failSink.getAndSet(false))throw new IOException("HOST_FIXTURE_JOURNAL_FAILURE");
                        receipts.add(raw);
                    });
            identity=(Identity)field(holder,"identity");
            // This is not a native allocation. It injects a retained handle only
            // to exercise Java ownership when native always refuses cleanup.
            field(holder,"handle",handle);field(holder,"cleanupKnown",false);
            fixture=this;
        }
    }
    public static void recordRejectedAllocation(){allocationCalls.incrementAndGet();}
    public static String nativeFailureReceipt(long handle,String operation)throws Exception{
        Context c=fixture;check(c!=null&&c.handle==handle,"HOST fixture handle");
        long sb=SystemClock.elapsedRealtimeNanos(),sm=System.nanoTime(),seq=c.sequence.incrementAndGet();
        if("retire".equals(operation)){
            c.retires.incrementAndGet();c.retireTid=Process.myTid();c.order.add("retire_enter");
            c.retireEntered.countDown();
            if(c.blockRetire)check(c.releaseRetire.await(5,TimeUnit.SECONDS),"HOST retire release timeout");
            c.order.add("retire_return");
        }else if("close".equals(operation)){
            c.closes.incrementAndGet();c.order.add("close_enter");
        }else throw new AssertionError("HOST fixture has no successful native operation");
        return pending(c.identity,handle,operation,seq,sb,sm).toString();
    }
    private static JSONObject pending(Identity id,long handle,String operation,long seq,long sb,long sm)throws Exception{
        long fm=System.nanoTime(),fb=SystemClock.elapsedRealtimeNanos();
        JSONObject r=new JSONObject().put("host_test_failure_fixture_only",true)
                .put("schema",SCHEMA).put("operation",operation).put("success",false).put("code",10)
                .put("stage","host_fixture_cleanup_pending").put("phase","closing")
                .put("session_id",handle).put("call_sequence",seq)
                .put("task_id",id.task).put("worker_generation",id.worker)
                .put("runtime_binding_sha256",id.runtime).put("model_sha256",id.model).put("phone_head_sha256",id.head)
                .put("app_uid",id.uid).put("owner_pid",id.pid).put("owner_tid",id.tid)
                .put("caller_pid",Process.myPid()).put("caller_tid",Process.myTid())
                .put("owner_thread",Process.myPid()==id.pid&&Process.myTid()==id.tid).put("app_uid_verified",true)
                .put("task_deadline_elapsed_ms",id.taskElapsed).put("task_deadline_boottime_ns",id.taskBoot)
                .put("started_boottime_ns",sb).put("finished_boottime_ns",fb)
                .put("started_monotonic_ns",sm).put("finished_monotonic_ns",fm)
                .put("backend",BACKEND).put("sdk_build",SDK)
                .put("retired",true).put("cleanup_known",false).put("artifact_pins_verified",false)
                .put("authority_granted",false).put("business_state_committed",false).put("cpu_dense_fallback",false)
                .put("hardware_precision_observed",false).put("hardware_fp32_math_claimed",false)
                .put("nested_profile_times_summed",false).put("active_event",false)
                .put("raw_receipt_fresh",false).put("raw_receipt",JSONObject.NULL).put("output_accepted",false)
                .put("weight_index",-1).put("slot",-1);
        for(String key:new String[]{"event_sequence","next_slot","output_elements","dense_invocations",
                "dense_results_accepted","dense_events_completed","hardware_execute_receipts",
                "positive_3004_events","affine_checks_completed","affine_positive_3004_events"})r.put(key,0);
        for(String prefix:new String[]{"open","event"})
            r.put(prefix+"_deadline_monotonic_ns",0).put(prefix+"_deadline_elapsed_ms",0).put(prefix+"_deadline_boottime_ns",0);
        return r.put("cleanup",new JSONObject().put("bank_closed",false).put("control_destroyed",false)
                .put("runtime_closed",false).put("environment_released",false).put("pending",true)
                .put("backend_failure_recorded",false).put("cleanup_failure_recorded",false)
                .put("backend_failure_stage","").put("cleanup_failure_stage",""));
    }
    private static void parserTests()throws Exception{
        Identity id=new Identity("host-parser-task","host-parser-worker",
                "1111111111111111111111111111111111111111111111111111111111111111",
                LeasedStemHtpDense.STEM_SHA,LeasedStemHtpDense.HEAD_SHA,SystemClock.elapsedRealtime()+600000);
        Stamp stamp=new Stamp();
        JSONObject base=pending(id,901,"close",1,SystemClock.elapsedRealtimeNanos(),System.nanoTime());
        stamp.returned();
        JSONObject read=common(base.toString(),"close",id,901,0,stamp,true);
        check(!flag(read,"success")&&!flag(read,"cleanup_known"),"pending fixture must not become success");
        passed("actual_AOSP_JSON_parses_bounded_pending_failure_fixture");
        Object[][] mutations={
            {"schema","wrong-schema"},{"operation","dense"},{"session_id",902},
            {"call_sequence",0},{"task_id","foreign-task"},{"worker_generation","foreign-worker"},
            {"app_uid",999},{"owner_tid",id.tid+1},{"caller_tid",id.tid+1},
            {"owner_thread",false},{"app_uid_verified","true"},{"cleanup_known","false"},
            {"authority_granted",true},{"business_state_committed",true},{"cpu_dense_fallback",true},
            {"hardware_precision_observed",true},{"nested_profile_times_summed",true},
            {"backend","CPU"},{"sdk_build","other"},{"dense_invocations",-1},
            {"event_deadline_elapsed_ms",1},{"raw_receipt_fresh",true},{"output_elements",0.5},
            {"started_boottime_ns",stamp.beforeBoot-1},{"finished_monotonic_ns",stamp.afterMono+1}
        };
        for(Object[] change:mutations){
            JSONObject bad=new JSONObject(base.toString()).put((String)change[0],change[1]);
            refused("receipt_refuses_"+change[0],()->common(bad.toString(),"close",id,901,0,stamp,true));
        }
        refused("pending_receipt_cannot_be_numerical_readiness",()->success(read));
        refused("pending_receipt_cannot_be_hardware_execution",()->raw(read,0,64,id.taskBoot));
    }
    private static void wrapperTests()throws Exception{
        refused("UI_thread_cannot_construct_numerical_owner",()->new LeasedStemHtpDense(new Scope(),
                "/host/native","/host/dsp",LeasedStemHtpDense.STEM_SHA,LeasedStemHtpDense.HEAD_SHA,(op,seq,raw)->{}));
        worker(()->{
            String[] paths={"/bad:directory","/bad;directory","/bad"+(char)0+"directory","/非ASCII","/"+"x".repeat(1023)};
            for(int i=0;i<paths.length;i++){
                String path=paths[i];
                refused("native_path_refused_"+i,()->new LeasedStemHtpDense(new Scope(),path,"/host/dsp",
                        LeasedStemHtpDense.STEM_SHA,LeasedStemHtpDense.HEAD_SHA,(op,seq,raw)->{}));
            }
            LeasedStemHtpDense h=new LeasedStemHtpDense(new Scope(),"/host/native","/host/dsp",
                    LeasedStemHtpDense.STEM_SHA,LeasedStemHtpDense.HEAD_SHA,(op,seq,raw)->{});
            double[][] parameters=new double[21][];
            for(int i=0;i<21;i++)parameters[i]=new double[i==0?2048:i==18?1988:i>=19?15:i%2==1?64:4096];
            int before=allocationCalls.get();
            refused("JNI_allocate_exception_keeps_no_owner_cleanup_known",()->h.open(parameters,new double[1988],
                    System.nanoTime()+5000000000L,SystemClock.elapsedRealtime()+5000));
            check(allocationCalls.get()==before+1&&h.cleanupKnown(),"failure allocation must remain unowned");
            h.close();check(h.cleanupKnown(),"unallocated close must stay known");
            passed("unallocated_owner_close_does_not_guess_native_cleanup");
            Context c=new Context(1001);
            refused("first_pending_close_retains_wrapper_handle",c.holder::close);
            refused("same_owner_pending_close_can_enter_JNI_again",c.holder::close);
            JSONObject diagnostic=new JSONObject(c.holder.diagnostics());
            check(c.closes.get()==2&&!c.holder.cleanupKnown()&&diagnostic.getBoolean("opaque_handle_retained")
                    &&diagnostic.getBoolean("last_close_cleanup_pending")&&c.receipts.size()==2,
                    "two HOST failure JNI entries must retain owner and journal both refusals");
            passed("cleanup_pending_never_releases_or_marks_wrapper_closed");
            Context sink=new Context(1002);sink.failSink.set(true);
            refused("journal_failure_retains_native_cleanup_owner",sink.holder::close);
            refused("journal_failure_allows_new_cleanup_status_read",sink.holder::close);
            check(sink.closes.get()==2&&!sink.holder.cleanupKnown()&&sink.receipts.size()==1,
                    "failed publication cannot make cleanup known");
            passed("native_cleanup_reply_publication_is_required");
        });
    }
    /** The control fixture remains blocked until this observation. Reaching
     * close() before this point cannot pass by favourable owner scheduling. */
    private static void awaitOwnerJoin(Thread owner,Context context)throws Exception{
        long until=System.nanoTime()+TimeUnit.SECONDS.toNanos(5);
        while(System.nanoTime()<until){
            check(context.closes.get()==0,"native close entered before control borrower returned");
            check(owner.isAlive(),"owner exited before waiting for the control borrower");
            Thread.State state=owner.getState();boolean join=false,wrapper=false;
            for(StackTraceElement frame:owner.getStackTrace()){
                if(frame.getClassName().equals("java.lang.Thread")&&frame.getMethodName().equals("join"))join=true;
                if(frame.getClassName().equals(LeasedStemHtpDense.class.getName())
                        &&frame.getMethodName().equals("close"))wrapper=true;
            }
            if((state==Thread.State.WAITING||state==Thread.State.TIMED_WAITING)&&join&&wrapper){
                check(context.closes.get()==0&&context.releaseRetire.getCount()==1,
                        "owner join must be observed while retirement remains blocked");
                return;
            }
            Thread.sleep(1);
        }
        throw new AssertionError("owner did not block in the actual wrapper Thread.join");
    }
    private static void cancellationTest()throws Exception{
        CountDownLatch ready=new CountDownLatch(1),closeRequested=new CountDownLatch(1),
                ownerAboutToClose=new CountDownLatch(1),done=new CountDownLatch(1);
        AtomicReference<Context> shared=new AtomicReference<>();
        AtomicReference<Throwable> error=new AtomicReference<>();
        Thread owner=new Thread(()->{
            try{
                Context c=new Context(1003);c.blockRetire=true;shared.set(c);ready.countDown();
                check(closeRequested.await(5,TimeUnit.SECONDS),"HOST close request timeout");
                ownerAboutToClose.countDown();
                try{c.holder.close();throw new AssertionError("failure fixture cannot prove cleanup");}
                catch(IllegalStateException expected){check(!c.holder.cleanupKnown(),"pending owner retained");}
            }catch(Throwable failure){error.set(failure);ready.countDown();}
            finally{done.countDown();}
        },"host-cancellation-owner");
        owner.setDaemon(true);owner.start();check(ready.await(5,TimeUnit.SECONDS),"HOST owner readiness timeout");
        Context c=shared.get();check(c!=null,"HOST owner not constructed");
        try{
            refused("foreign_UI_thread_cannot_close_owner",c.holder::close);
            check(c.closes.get()==0,"foreign close must not enter JNI");
            c.holder.requestRetirement();
            check(c.retireEntered.await(5,TimeUnit.SECONDS),"retirement never reached control worker");
            check(c.retireTid!=Process.myTid()&&c.retires.get()==1,"native retirement must not run on UI");
            closeRequested.countDown();check(ownerAboutToClose.await(5,TimeUnit.SECONDS),"owner did not request close");
            awaitOwnerJoin(owner,c);
            check(c.closes.get()==0,"close must wait for control borrower before JNI");
        }finally{c.releaseRetire.countDown();closeRequested.countDown();}
        check(done.await(5,TimeUnit.SECONDS),"owner close did not return after HOST retirement release");
        if(error.get()!=null)throw new AssertionError("cancellation worker failed",error.get());
        check(c.closes.get()==1&&c.order.indexOf("retire_return")<c.order.indexOf("close_enter")
                &&!c.holder.cleanupKnown(),"HOST control return must precede pending close");
        passed("UI_cancellation_is_forwarded_to_owned_control_thread");
        passed("owner_close_joins_control_worker_before_native_close");
        passed("cancellation_and_pending_cleanup_never_claim_drained_success");
    }
    public static void main(String[] args)throws Exception{
        check(args.length==1,"failure-only JNI absolute path required");
        check(args[0].endsWith("/libhepta_host_failures_only.so"),"HOST test DSO name required");
        Looper.designateCurrentThreadForHostTest();System.load(args[0]);
        parserTests();wrapperTests();cancellationTest();
        System.out.println(new JSONObject().put("schema","hepta.host-java-htp-boundary-tests.v1").put("passed",true)
                .put("test_scope","HOST_ONLY_REAL_JAVA_WITH_FAILURE_INJECTION_PORTS")
                .put("cases",results).put("case_count",results.length())
                .put("qnn_calls",0).put("successful_native_dense_calls",0).put("actual_android_execution",false)
                .put("actual_htp_execution",false).put("app_integration_qualified",false)
                .put("native_failure_fixture_used",true).put("synthetic_retained_handles_used",true)
                .put("original_task_or_display_authority_granted",false).toString());
    }
}
