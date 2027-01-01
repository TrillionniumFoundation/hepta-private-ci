package org.trillionnium.hepta.hcsn.renewal;

import android.os.Looper;
import android.os.Process;
import android.os.SystemClock;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.concurrent.atomic.AtomicLong;
import org.json.JSONObject;
import static org.trillionnium.hepta.hcsn.renewal.GroupedStemHtpReceipts.*;

/**
 * Explicit real-JNI dense provider. The original App Binding owns this object
 * before loadGrouped can allocate/open, including all partial-failure paths.
 * It has no CPU dense implementation, Android input method or state commit.
 */
public final class GroupedStemHtpDense implements GroupedStemScopedDenseKernel {
    public static final String STEM_SHA="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
    public static final String HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
    /** Implemented only by the original live App task/runtime/slot binding. */
    public interface TaskScope {
        String taskId();
        String workerGeneration();
        String runtimeBindingSha256();
        long taskDeadlineElapsedMillis();
        void requireCurrent(long originalDeadlineElapsedMillis)throws Exception;
        /** Validate the exact already-admitted HIA event and both original bounds. */
        void requireAdmittedEvent(long admittedEventId,long originalMonoNanos,long originalElapsedMillis)throws Exception;
    }
    /** Store the exact reply under the original owned task; implementation must be thread-safe. */
    public interface ReceiptSink {
        void record(String operation,long nativeCallSequence,String exactNativeJson)throws Exception;
    }
    private final TaskScope original;
    private final ReceiptSink sink;
    private final String nativeDir,dspDir,jniSha,manifestSha;
    private final Identity identity;
    private final Thread owner=Thread.currentThread();
    private final Object cleanupLock=new Object();
    private final AtomicLong publishedReceipts=new AtomicLong();
    private volatile long handle,lastOwnerCall,lastRetireCall;
    private volatile boolean retired,cleanupKnown=true,closed;
    private volatile String openReceipt,lastReceipt,retireReceipt,closeReceipt;
    private volatile String retirementFailure;
    private boolean allocationAttempted,allocationReturnedNoOwner,openAttempted,opened,closeAttempted;
    private boolean closeInFlight,closePending;
    private Thread retirementThread;
    private boolean retireAttempted,retireValidated,eventActive;
    private long openMono,openElapsed,eventMono,eventElapsed,eventSequence,denseAccepted,eventsCompleted,positiveEvents;
    private int nextSlot;
    private long admittedEventId,hardwareExecutions;
    private final GroupedStemReceiptLedger ledger=new GroupedStemReceiptLedger();

    /** Paths and both hashes must come from the App's already-verified exact artifact bundle. */
    public GroupedStemHtpDense(TaskScope original,String nativeDir,String dspDir,
            String jniSha256,String artifactManifestSha256,ReceiptSink sink) {
        need(original!=null&&sink!=null,"original task and actual receipt sink required");
        workerOnly();
        need(path(nativeDir)&&path(dspDir)&&sha(jniSha256)&&sha(artifactManifestSha256),
                "verified absolute artifact identities required");
        String task=original.taskId(),generation=original.workerGeneration(),runtime=original.runtimeBindingSha256();
        need(identityText(task)&&identityText(generation)&&sha(runtime),"original task/runtime identity");
        long deadline=original.taskDeadlineElapsedMillis();
        need(deadline>SystemClock.elapsedRealtime()&&deadline<=Long.MAX_VALUE/1000000L,"original task lifetime");
        this.original=original;this.sink=sink;this.nativeDir=nativeDir;this.dspDir=dspDir;
        jniSha=jniSha256;manifestSha=artifactManifestSha256;
        identity=new Identity(task,generation,runtime,STEM_SHA,HEAD_SHA,deadline);
    }
    private static boolean path(String s){
        if(s==null||!s.startsWith("/")||s.length()>=1024)return false;
        for(int i=0;i<s.length();i++)if(s.charAt(i)<32||s.charAt(i)>126
                ||s.charAt(i)==';'||s.charAt(i)==':')return false;
        return true;
    }
    private static boolean sha(String s){return s!=null&&s.matches("[0-9a-f]{64}");}
    private static boolean identityText(String s){
        if(s==null||s.isEmpty()||s.length()>128)return false;
        for(int i=0;i<s.length();i++)if(s.charAt(i)<32||s.charAt(i)==127)return false;
        return true;
    }
    private static void workerOnly(){
        need(Looper.getMainLooper()==null||Looper.myLooper()!=Looper.getMainLooper(),"numerical worker, not UI looper");
    }
    private void owner(){
        workerOnly();need(Thread.currentThread()==owner&&Process.myPid()==identity.pid
                &&Process.myTid()==identity.tid&&Process.myUid()==identity.uid,"original Java/native owner");
    }
    private void numericCurrent(long mono,long elapsed) {
        owner();need(!retired&&!closed&&!closeAttempted&&elapsed>0&&elapsed<=identity.taskElapsed
                &&mono>0&&System.nanoTime()<mono
                &&SystemClock.elapsedRealtimeNanos()<Math.multiplyExact(elapsed,1000000L),
                "original task/event deadline retired");
    }
    private void current(long mono,long elapsed)throws Exception {
        numericCurrent(mono,elapsed);
        need(identity.task.equals(original.taskId())&&identity.worker.equals(original.workerGeneration())
                &&identity.runtime.equals(original.runtimeBindingSha256())
                &&identity.taskElapsed==original.taskDeadlineElapsedMillis(),"original live binding changed");
        original.requireCurrent(elapsed);numericCurrent(mono,elapsed);
    }
    private static RuntimeException failure(Throwable value){
        if(value instanceof Error)throw (Error)value;
        return value instanceof RuntimeException?(RuntimeException)value:new IllegalStateException("HTP316 native boundary",value);
    }
    private JSONObject reply(String raw,String operation,Stamp stamp,boolean requireOwner,long minimum)throws Exception {
        lastReceipt=raw;
        JSONObject r=common(raw,operation,identity,handle,minimum,stamp,requireOwner);
        sink.record(operation,integer(r,"call_sequence"),raw);publishedReceipts.incrementAndGet();
        return r;
    }
    private static float[] flatten(double[][] values,double[] phone) {
        need(values!=null&&values.length==21&&phone!=null&&phone.length==1988,"complete original parameter arrays");
        float[] all=new float[39368];int p=0;
        for(int i=0;i<19;i++){
            int expected=i==0?2048:i==18?1988:(i%2==1?64:4096);
            need(values[i]!=null&&values[i].length==expected,"exact parameter dimensions "+i);
            for(double x:values[i]){
                float f=(float)x;
                need(!Double.isNaN(x)&&!Double.isInfinite(x)&&!Float.isInfinite(f)&&x==(double)f,"exact finite FP32 parameter");
                all[p++]=f;
            }
        }
        for(double x:phone){
            float f=(float)x;need(!Double.isNaN(x)&&!Double.isInfinite(x)&&!Float.isInfinite(f)&&x==(double)f,"exact finite phone coefficient");
            all[p++]=f;
        }
        need(p==all.length,"exact fixed native parameter count");return all;
    }

    /** Called only by the explicit model factory after full model/head parsing. */
    LeasedStemDenseKernel open(double[][] values,double[] phone,long mono,long elapsed) {
        try{
            current(mono,elapsed);need(!openAttempted&&!allocationAttempted&&handle==0,"one original native open");
            openAttempted=true;openMono=mono;openElapsed=elapsed;
            float[] all=flatten(values,phone);current(mono,elapsed);
            allocationAttempted=true;cleanupKnown=false;
            long id;
            try{
                id=GroupedStemHtpNative.nativeAllocate(nativeDir,dspDir,all,STEM_SHA,HEAD_SHA,
                        identity.runtime,identity.uid,identity.task,identity.worker,identity.taskElapsed);
            }catch(RuntimeException|Error noOwner){
                // The pinned Allocate contract rolls back before throwing and never starts QNN.
                allocationReturnedNoOwner=true;cleanupKnown=true;throw noOwner;
            }
            if(id<=0){allocationReturnedNoOwner=true;cleanupKnown=true;
                throw new IllegalStateException("HTP316 allocation returned no registered owner");}
            handle=id; // Retain before any open or subsequent currentness check can fail.
            current(mono,elapsed);
            Stamp stamp=new Stamp();
            try{openReceipt=GroupedStemHtpNative.nativeOpen(id,mono,elapsed);}
            finally{stamp.returned();}
            JSONObject r=reply(openReceipt,"open",stamp,true,lastOwnerCall);
            success(r);clocks(r,"open",mono,elapsed);
            need(integer(r,"event_sequence")==0&&!flag(r,"active_event")
                    &&integer(r,"dense_invocations")==0&&integer(r,"dense_results_accepted")==0
                    &&integer(r,"dense_events_completed")==0&&integer(r,"hardware_execute_receipts")==0
                    &&integer(r,"positive_3004_events")==0&&integer(r,"affine_checks_completed")==1,
                    "real affine readiness before business dense calls");
            GroupedStemReceiptLedger.Physical affine=physical(r,0,6,32,Math.multiplyExact(elapsed,1000000L));
            ledger.affine(affine);long positive=affine.positiveEvents;
            need(integer(r,"last_physical_sequence")==ledger.lastPhysical(),"real affine physical sequence");
            need(integer(r,"affine_positive_3004_events")==positive,"actual affine profile count");
            current(mono,elapsed);lastOwnerCall=integer(r,"call_sequence");opened=true;
            return this;
        }catch(Exception|Error e){retired=true;throw failure(e);}
    }

    @Override public void beginEvent(long eventId,long mono,long elapsed) {
        try{
            current(mono,elapsed);need(opened&&handle>0&&!eventActive&&eventId>0,"one admitted event at a time");
            original.requireAdmittedEvent(eventId,mono,elapsed);current(mono,elapsed);
            long next=Math.addExact(eventSequence,1L);
            Stamp stamp=new Stamp();String raw;
            try{raw=GroupedStemHtpNative.nativeBeginEvent(handle,eventId,mono,elapsed);}finally{stamp.returned();}
            JSONObject r=reply(raw,"begin_event",stamp,true,lastOwnerCall);success(r);clocks(r,"open",openMono,openElapsed);clocks(r,"event",mono,elapsed);
            need(integer(r,"admitted_event_id")==eventId&&!flag(r,"physical_receipt_fresh")&&!flag(r,"slice_present")&&!flag(r,"event_finished")
                    &&flag(r,"active_event")&&integer(r,"next_slot")==0&&integer(r,"event_sequence")==next
                    &&integer(r,"event_logical_slices")==0&&integer(r,"event_physical_executions")==0
                    &&integer(r,"dense_invocations")==denseAccepted&&integer(r,"dense_results_accepted")==denseAccepted
                    &&integer(r,"dense_events_completed")==eventsCompleted&&integer(r,"hardware_execute_receipts")==hardwareExecutions
                    &&integer(r,"positive_3004_events")==positiveEvents&&integer(r,"last_physical_sequence")==ledger.lastPhysical(),
                    "new admitted event without fabricated physical execution");
            current(mono,elapsed);original.requireAdmittedEvent(eventId,mono,elapsed);
            ledger.begin(eventId);admittedEventId=eventId;eventMono=mono;eventElapsed=elapsed;eventSequence=next;nextSlot=0;eventActive=true;lastOwnerCall=integer(r,"call_sequence");
        }catch(Exception|Error e){retired=true;throw failure(e);}
    }
    @Override public double[] dense(int weightIndex,double[] input,long mono){
        try{
            numericCurrent(mono,eventElapsed);
            need(opened&&handle>0&&eventActive&&nextSlot>=0&&nextSlot<=10&&weightIndex==nextSlot*2&&mono==eventMono,"ordered admitted logical slice");
            int slot=nextSlot,n=slot==0?32:slot>=9?71:64,rows=slot>=9?28:64,group=GroupedStemReceiptLedger.GROUP[slot];
            need(input!=null&&input.length==n,"exact dense input shape");double[] values=input.clone();
            for(double x:values)need(!Double.isNaN(x)&&!Double.isInfinite(x)&&!Float.isInfinite((float)x),"finite dense input");
            Stamp stamp=new Stamp();GroupedStemHtpNative.NativeDense result;
            try{result=GroupedStemHtpNative.nativeDense(handle,admittedEventId,weightIndex,values,mono);}finally{stamp.returned();}
            need(result!=null,"same-call values and evidence");JSONObject r=reply(result.evidenceJson,"dense",stamp,true,lastOwnerCall);
            if(!flag(r,"success"))need(result.values.length==0,"no failed partial output");
            success(r);clocks(r,"open",openMono,openElapsed);clocks(r,"event",eventMono,eventElapsed);
            need(integer(r,"event_sequence")==eventSequence&&integer(r,"admitted_event_id")==admittedEventId
                    &&integer(r,"slot")==slot&&integer(r,"weight_index")==weightIndex&&integer(r,"next_slot")==slot+1
                    &&flag(r,"active_event")&&!flag(r,"event_finished")&&flag(r,"output_accepted")&&integer(r,"output_elements")==rows&&result.values.length==rows,
                    "logical result keeps event active until explicit finish");
            long boot=Math.multiplyExact(eventElapsed,1000000L);
            GroupedStemReceiptLedger.Slice slice=slice(r,admittedEventId,slot,boot);
            GroupedStemReceiptLedger.Physical physical=flag(r,"physical_receipt_fresh")
                    ?physical(r,admittedEventId,group,GroupedStemReceiptLedger.PHYSICAL_ROWS[group],boot):null;
            ledger.accept(slice,physical);
            need(integer(r,"dense_invocations")==ledger.logicalTotal()&&integer(r,"dense_results_accepted")==ledger.logicalTotal()
                    &&integer(r,"hardware_execute_receipts")==ledger.physicalTotal()&&integer(r,"positive_3004_events")==ledger.positiveTotal()
                    &&integer(r,"dense_events_completed")==ledger.completed()&&integer(r,"event_logical_slices")==ledger.logical()
                    &&integer(r,"event_physical_executions")==ledger.physical()&&integer(r,"last_physical_sequence")==ledger.lastPhysical()
                    &&integer(r,"affine_checks_completed")==1,"separate logical and physical counters");
            for(double x:result.values)need(!Double.isNaN(x)&&!Double.isInfinite(x)&&x==(double)(float)x,"finite actual FP32 output");
            numericCurrent(mono,eventElapsed);denseAccepted=ledger.logicalTotal();hardwareExecutions=ledger.physicalTotal();positiveEvents=ledger.positiveTotal();
            nextSlot=slot+1;lastOwnerCall=integer(r,"call_sequence");return result.values.clone();
        }catch(Exception|Error e){retired=true;throw failure(e);}
    }
    @Override public void finishEvent(long eventId,long mono,long elapsed){
        try{
            current(mono,elapsed);need(eventActive&&eventId==admittedEventId&&mono==eventMono&&elapsed==eventElapsed&&nextSlot==11,"exact complete admitted event");
            original.requireAdmittedEvent(eventId,mono,elapsed);
            Stamp stamp=new Stamp();String raw;
            try{raw=GroupedStemHtpNative.nativeFinishEvent(handle,eventId,mono,elapsed);}finally{stamp.returned();}
            JSONObject r=reply(raw,"finish_event",stamp,true,lastOwnerCall);success(r);clocks(r,"open",openMono,openElapsed);clocks(r,"event",eventMono,eventElapsed);
            need(integer(r,"admitted_event_id")==eventId&&integer(r,"event_sequence")==eventSequence&&!flag(r,"active_event")
                    &&flag(r,"event_finished")&&!flag(r,"physical_receipt_fresh")&&!flag(r,"slice_present")&&!flag(r,"output_accepted")
                    &&integer(r,"event_logical_slices")==11&&integer(r,"event_physical_executions")==6&&integer(r,"next_slot")==11
                    &&integer(r,"dense_invocations")==ledger.logicalTotal()&&integer(r,"dense_results_accepted")==ledger.logicalTotal()
                    &&integer(r,"hardware_execute_receipts")==ledger.physicalTotal()&&integer(r,"positive_3004_events")==ledger.positiveTotal()
                    &&integer(r,"last_physical_sequence")==ledger.lastPhysical()&&integer(r,"dense_events_completed")==Math.addExact(ledger.completed(),1),
                    "explicit finish confirms eleven slices and six physical executions");
            current(mono,elapsed);original.requireAdmittedEvent(eventId,mono,elapsed);ledger.finish(eventId);
            eventActive=false;eventsCompleted=ledger.completed();lastOwnerCall=integer(r,"call_sequence");
        }catch(Exception|Error e){retired=true;throw failure(e);}
    }

    /** May be called by the UI. Only the owned control worker enters native retirement. */
    @Override public void requestRetirement() {
        retired=true;
        synchronized(cleanupLock){
            if(cleanupKnown||handle==0||retireAttempted||closeAttempted)return;
            retireAttempted=true;
            final long originalHandle=handle;
            retirementThread=new Thread(()->retireOnWorker(originalHandle),"hepta-htp316-retire");
            try{retirementThread.start();}
            catch(RuntimeException|Error failure){retirementThread=null;recordRetirementFailure(failure);}
        }
    }
    private void recordRetirementFailure(Throwable failure){
        retirementFailure=failure.getClass().getName()+": "+String.valueOf(failure.getMessage());
    }
    private void retireOnWorker(long originalHandle){
        try{
            workerOnly();need(originalHandle>0&&originalHandle==handle,"retained original retirement handle");
            Stamp stamp=new Stamp();
            try{retireReceipt=GroupedStemHtpNative.nativeRetire(originalHandle);}
            finally{stamp.returned();}
            JSONObject r=reply(retireReceipt,"retire",stamp,false,Math.max(lastOwnerCall,lastRetireCall));
            need(flag(r,"success")&&integer(r,"code")==0&&flag(r,"retired")
                    &&!flag(r,"physical_receipt_fresh")&&!flag(r,"output_accepted"),
                    "actual retirement without cleanup/output claim");
            lastRetireCall=integer(r,"call_sequence");retireValidated=true;
        }catch(Exception|Error failure){
            // Retirement cannot free storage. The original owner remains responsible for close.
            recordRetirementFailure(failure);
        }
    }

    @Override public void close() {
        owner();retired=true;
        Thread retireWorker;
        synchronized(cleanupLock){
            if(cleanupKnown){closed=true;return;}
            need(!closeInFlight&&handle>0,"original retained owner required for sequential cleanup");
            closeAttempted=true;closeInFlight=true;retireWorker=retirementThread;
        }
        boolean interrupted=false;
        try{
            // Do not hold cleanupLock while joining or entering native code. UI cancellation
            // may mark Java retirement without waiting for a native operation to return.
            if(retireWorker!=null)for(;;){
                try{retireWorker.join();break;}
                catch(InterruptedException pending){interrupted=true;}
            }
            Stamp stamp=new Stamp();
            try{closeReceipt=GroupedStemHtpNative.nativeClose(handle);}
            finally{stamp.returned();}
            JSONObject r=reply(closeReceipt,"close",stamp,true,Math.max(lastOwnerCall,lastRetireCall));
            lastOwnerCall=integer(r,"call_sequence");
            closePending=!flag(r,"success")&&integer(r,"code")==10&&!flag(r,"cleanup_known");
            JSONObject cleanup=r.getJSONObject("cleanup");
            need(flag(r,"success")&&integer(r,"code")==0&&flag(r,"cleanup_known")
                    &&flag(r,"retired")&&"closed".equals(text(r,"phase"))
                    &&!flag(r,"physical_receipt_fresh")&&!flag(r,"output_accepted")
                    &&flag(cleanup,"bank_closed")&&flag(cleanup,"control_destroyed")
                    &&flag(cleanup,"runtime_closed")&&flag(cleanup,"environment_released")
                    &&!flag(cleanup,"pending"),
                    "actual owner cleanup incomplete; retain original session/model slot");
            handle=0;cleanupKnown=true;closed=true;closePending=false;
            opened=false;eventActive=false;
        }catch(Exception|Error e){throw failure(e);}
        finally{
            synchronized(cleanupLock){closeInFlight=false;}
            if(interrupted)Thread.currentThread().interrupt();
        }
    }
    public boolean cleanupKnown(){return cleanupKnown;}
    public boolean retired(){return retired;}
    public String actualCloseReceipt(){return closeReceipt;}
    public String actualOpenReceipt(){return openReceipt;}
    public long acceptedDenseCalls(){owner();return denseAccepted;}
    public long completedNumericEvents(){owner();return eventsCompleted;}

    @Override public String runtimeProfile() {
        owner();need(opened&&!retired&&!closed&&!cleanupKnown,"actual initialized HTP runtime required");
        return "explicit-htp-six-group-scalar-f32-owner-v2\nbackend="+BACKEND+"\nsdk="+SDK
                +"\njni_sha256="+jniSha+"\nartifact_manifest_sha256="+manifestSha
                +"\nruntime_binding_sha256="+identity.runtime;
    }
    private static String hash(String value)throws Exception {
        if(value==null)return null;
        byte[] d=MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8));
        StringBuilder s=new StringBuilder(64);for(byte b:d)s.append(String.format(java.util.Locale.ROOT,"%02x",b&255));
        return s.toString();
    }
    @Override public String diagnostics() {
        owner();
        try{
            return new JSONObject().put("schema","hepta.htp-grouped-java-owner.v2")
                    .put("task_id",identity.task).put("worker_generation",identity.worker)
                    .put("runtime_binding_sha256",identity.runtime).put("backend",BACKEND)
                    .put("jni_sha256",jniSha).put("artifact_manifest_sha256",manifestSha)
                    .put("owner_uid",identity.uid).put("owner_pid",identity.pid).put("owner_tid",identity.tid)
                    .put("allocation_attempted",allocationAttempted).put("allocation_returned_no_owner",allocationReturnedNoOwner)
                    .put("open_attempted",openAttempted).put("open_validated",opened)
                    .put("retired",retired).put("retire_validated",retireValidated)
                    .put("retirement_error",retirementFailure==null?JSONObject.NULL:retirementFailure)
                    .put("close_attempted",closeAttempted).put("close_in_flight",closeInFlight)
                    .put("last_close_cleanup_pending",closePending).put("cleanup_known",cleanupKnown).put("closed",closed)
                    .put("opaque_handle_retained",handle>0).put("actual_dense_results_accepted",denseAccepted)
                    .put("actual_numeric_events_completed",eventsCompleted).put("actual_physical_executions",hardwareExecutions).put("admitted_event_id",admittedEventId).put("actual_positive_3004_events",positiveEvents)
                    .put("native_receipts_published",publishedReceipts.get())
                    .put("open_receipt_sha256",openReceipt==null?JSONObject.NULL:hash(openReceipt))
                    .put("last_receipt_sha256",lastReceipt==null?JSONObject.NULL:hash(lastReceipt))
                    .put("retire_receipt_sha256",retireReceipt==null?JSONObject.NULL:hash(retireReceipt))
                    .put("close_receipt_sha256",closeReceipt==null?JSONObject.NULL:hash(closeReceipt))
                    .put("hardware_precision_observed",false).put("deadline_guarantees_call_return",false)
                    .put("cpu_dense_fallback",false).put("grants_action_authority",false)
                    .put("business_state_committed",false).toString();
        }catch(Exception e){throw failure(e);}
    }
}
