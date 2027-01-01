package org.trillionnium.hepta.hcsn.renewal;

import android.os.Process;
import android.os.SystemClock;
import org.json.JSONArray;
import org.json.JSONObject;

/** Strict decoder of independent grouped JNI replies, never an evidence producer. */
final class GroupedStemHtpReceipts {
    static final String SCHEMA="hepta.htp-grouped-jni.receipt.v2";
    static final String BACKEND="QNN237-HTP-custom-scalar-FP32-six-group";
    static final String SDK="v2.37.0.250724175447_124859";
    static final int MAX_RAW_BYTES=65536;
    private GroupedStemHtpReceipts() {}
    static final class Identity {
        final String task,worker,runtime,model,head;
        final int uid,pid,tid;
        final long taskElapsed,taskBoot;
        Identity(String task,String worker,String runtime,String model,String head,long taskElapsed) {
            this.task=task;this.worker=worker;this.runtime=runtime;this.model=model;this.head=head;
            uid=Process.myUid();pid=Process.myPid();tid=Process.myTid();
            this.taskElapsed=taskElapsed;taskBoot=Math.multiplyExact(taskElapsed,1000000L);
        }
    }
    static final class Stamp {
        final int pid=Process.myPid(),tid=Process.myTid();
        final long beforeBoot=SystemClock.elapsedRealtimeNanos(),beforeMono=System.nanoTime();
        long afterMono,afterBoot;
        void returned(){afterMono=System.nanoTime();afterBoot=SystemClock.elapsedRealtimeNanos();}
    }
    static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("HTP316: "+why);}
    static long integer(JSONObject o,String key)throws Exception {
        Object v=o.get(key);need(v instanceof Integer||v instanceof Long,"integer field "+key);
        return ((Number)v).longValue();
    }
    static boolean flag(JSONObject o,String key)throws Exception {
        Object v=o.get(key);need(v instanceof Boolean,"boolean field "+key);return (Boolean)v;
    }
    static String text(JSONObject o,String key)throws Exception {
        Object v=o.get(key);need(v instanceof String,"text field "+key);return (String)v;
    }
    static JSONObject common(String raw,String operation,Identity id,long handle,long minimumSequence,
                             Stamp stamp,boolean requireOwner)throws Exception {
        need(raw!=null&&raw.getBytes(java.nio.charset.StandardCharsets.UTF_8).length<=MAX_RAW_BYTES,
                "bounded actual native receipt required");
        JSONObject r=new JSONObject(raw);
        need(SCHEMA.equals(text(r,"schema"))&&operation.equals(text(r,"operation")),"exact receipt operation/schema");
        need(integer(r,"session_id")==handle&&handle>0&&integer(r,"call_sequence")>minimumSequence,
                "same session and fresh call sequence");
        need(id.task.equals(text(r,"task_id"))&&id.worker.equals(text(r,"worker_generation"))
                &&id.runtime.equals(text(r,"runtime_binding_sha256"))&&id.model.equals(text(r,"model_sha256"))
                &&id.head.equals(text(r,"phone_head_sha256")),"original task/runtime/model identity");
        need(integer(r,"app_uid")==id.uid&&integer(r,"owner_pid")==id.pid&&integer(r,"owner_tid")==id.tid
                &&integer(r,"caller_pid")==stamp.pid&&integer(r,"caller_tid")==stamp.tid
                &&stamp.pid==id.pid&&flag(r,"app_uid_verified"),"actual UID/PID/TID binding");
        boolean isOwner=stamp.pid==id.pid&&stamp.tid==id.tid;
        need(flag(r,"owner_thread")==isOwner&&(!requireOwner||isOwner),"original owner thread");
        need(integer(r,"task_deadline_elapsed_ms")==id.taskElapsed
                &&integer(r,"task_deadline_boottime_ns")==id.taskBoot,"unchanged original task deadline");
        long sb=integer(r,"started_boottime_ns"),fb=integer(r,"finished_boottime_ns");
        long sm=integer(r,"started_monotonic_ns"),fm=integer(r,"finished_monotonic_ns");
        need(stamp.beforeBoot<=sb&&sb<=fb&&fb<=stamp.afterBoot
                &&stamp.beforeMono<=sm&&sm<=fm&&fm<=stamp.afterMono,"same actual Java call bracket");
        need(!flag(r,"authority_granted")&&!flag(r,"business_state_committed")
                &&!flag(r,"cpu_dense_fallback")&&!flag(r,"hardware_precision_observed")
                &&!flag(r,"hardware_fp32_math_claimed")&&!flag(r,"nested_profile_times_summed"),
                "numerical-only evidence without false hardware/authority claims");
        need(BACKEND.equals(text(r,"backend"))&&SDK.equals(text(r,"sdk_build")),"exact backend/SDK");
        flag(r,"success");integer(r,"code");text(r,"stage");text(r,"phase");
        flag(r,"retired");flag(r,"cleanup_known");flag(r,"artifact_pins_verified");
        flag(r,"active_event");flag(r,"output_accepted");
        for(String name:new String[]{"event_sequence","next_slot","output_elements","dense_invocations",
                "dense_results_accepted","dense_events_completed","hardware_execute_receipts",
                "positive_3004_events","affine_checks_completed","affine_positive_3004_events"})
            need(integer(r,name)>=0,"nonnegative "+name);
        for(String prefix:new String[]{"open","event"}){
            long mono=integer(r,prefix+"_deadline_monotonic_ns");
            long elapsed=integer(r,prefix+"_deadline_elapsed_ms");
            long boot=integer(r,prefix+"_deadline_boottime_ns");
            need(mono>=0&&elapsed>=0&&elapsed<=id.taskElapsed
                    &&boot==Math.multiplyExact(elapsed,1000000L),"fixed clock fields "+prefix);
        }
        integer(r,"weight_index");integer(r,"slot");
        boolean fresh=flag(r,"physical_receipt_fresh");
        need(fresh?r.get("physical_receipt") instanceof JSONObject:r.isNull("physical_receipt"),"fresh raw receipt or null");
        boolean slice=flag(r,"slice_present");
        need(slice?r.get("slice") instanceof JSONObject:r.isNull("slice"),"typed slice or null");
        flag(r,"event_finished");
        for(String name:new String[]{"admitted_event_id","physical_sequence","last_physical_sequence","event_logical_slices","event_physical_executions"})
            need(integer(r,name)>=0,"nonnegative grouped field "+name);
        need(fresh?integer(r,"physical_sequence")>0:integer(r,"physical_sequence")==0,"physical sequence belongs only to a fresh receipt");
        need(r.get("cleanup") instanceof JSONObject,"actual cleanup object");
        return r;
    }
    static void clocks(JSONObject r,String kind,long mono,long elapsed)throws Exception {
        need(integer(r,kind+"_deadline_monotonic_ns")==mono
                &&integer(r,kind+"_deadline_elapsed_ms")==elapsed
                &&integer(r,kind+"_deadline_boottime_ns")==Math.multiplyExact(elapsed,1000000L),
                "unchanged original "+kind+" deadline");
    }
    static void success(JSONObject r)throws Exception {
        need(flag(r,"success")&&integer(r,"code")==0&&!flag(r,"retired")
                &&!flag(r,"cleanup_known")&&"open".equals(text(r,"phase"))
                &&flag(r,"artifact_pins_verified"),"actual current open backend");
    }
    static GroupedStemReceiptLedger.Physical physical(JSONObject r,long eventId,int group,int elements,long originalBootDeadline)throws Exception {
        need(flag(r,"physical_receipt_fresh"),"new native raw receipt required");
        JSONObject q=r.getJSONObject("physical_receipt");
        need(integer(q,"group")==group&&integer(q,"requested_profile")==3232
                &&integer(q,"tensor_bits")==32&&integer(q,"math_bits")==32
                &&integer(q,"graph_nodes")==1&&integer(q,"graph_tensors")==4,"actual fixed dense graph");
        need(flag(q,"math_contract_documented")&&!flag(q,"hardware_precision_observed")
                &&flag(q,"hardware_execute_observed")&&flag(q,"profile_complete")
                &&flag(q,"output_payload_finite")&&flag(q,"output_accepted")
                &&!flag(q,"output_discarded")&&!flag(q,"retired")&&!flag(q,"deadline_expired"),
                "accepted actual HTP execution without precision inference");
        need(integer(q,"execute_rc")==0&&integer(q,"profile_rc")==0
                &&integer(q,"output_elements")==elements&&integer(q,"finite_output_elements")==elements,
                "QNN return and output dimensions");
        long started=integer(q,"started_ns"),returned=integer(q,"returned_ns");
        long admitted=integer(q,"admission_ns"),finished=integer(q,"finished_ns");
        need(integer(r,"started_boottime_ns")<=started&&started<=returned&&returned<=admitted
                &&admitted<=finished&&finished<=integer(r,"finished_boottime_ns")
                &&finished<originalBootDeadline,"raw receipt within this call and original deadline");
        long count=integer(q,"positive_3004_count");
        need(count>0&&count<=128&&integer(q,"profile_events")>=count,"complete positive BASIC profile");
        JSONArray values=q.getJSONArray("positive_3004_us");need(values.length()==count,"actual profile lengths");
        for(int i=0;i<values.length();i++){
            Object v=values.get(i);need(v instanceof Integer||v instanceof Long,"integer profile duration");
            need(((Number)v).longValue()>0,"positive profile duration");
        }
        need(integer(r,"admitted_event_id")==eventId,"physical receipt admitted event identity");
        return new GroupedStemReceiptLedger.Physical(eventId,integer(r,"physical_sequence"),group,elements,count);
    }
    static GroupedStemReceiptLedger.Slice slice(JSONObject r,long eventId,int slot,long deadline)throws Exception {
        need(flag(r,"slice_present"),"actual logical slice receipt required");
        JSONObject s=r.getJSONObject("slice");
        need(integer(s,"event_id")==eventId&&integer(r,"admitted_event_id")==eventId
                &&integer(s,"logical_slot")==slot&&flag(s,"output_admitted")&&integer(s,"code")==0,"admitted ordered logical slice");
        long admission=integer(s,"admission_ns");
        need(integer(r,"started_boottime_ns")<=admission&&admission<=integer(r,"finished_boottime_ns")&&admission<deadline,"fresh slice publication inside this call");
        int group=Math.toIntExact(integer(s,"group")),offset=Math.toIntExact(integer(s,"row_offset")),rows=Math.toIntExact(integer(s,"rows"));
        return new GroupedStemReceiptLedger.Slice(eventId,integer(s,"physical_sequence"),admission,slot,group,offset,rows,flag(s,"physical_fresh"));
    }
}
