package org.trillionnium.hepta.hcsn;

import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import org.json.JSONArray;
import org.json.JSONObject;
import org.json.JSONTokener;

/** Dedicated NULL-signal retire-and-drain decoder. No action/state authority or fallback. */
public final class HcsnQnnRetireDrainReceipts {
    private HcsnQnnRetireDrainReceipts() {}
    public static final String SCHEMA="hepta.hcsn-qnn-native-retire-drain.v1";
    public static final String PROVIDER="qnn-htp-private-2.37-retire-drain";
    public static final String CANCELLATION_MODE="retire-and-drain";
    public static final String CHECKPOINT="cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced";
    public static final String QUANTIZATION="fp32-weights-to-fp16-rne-stable-sigmoid-v1";
    private static void need(boolean ok,String text) {
        if(!ok)throw new IllegalStateException("NPU receipt: "+text);
    }
    public static long integer(JSONObject obj,String key) throws Exception {
        Object value=obj.get(key);
        need(value instanceof Integer||value instanceof Long,"integer required: "+key);
        return ((Number)value).longValue();
    }
    private static long integer(JSONArray array,int index) throws Exception {
        Object value=array.get(index);
        need(value instanceof Integer||value instanceof Long,"integer array item required");
        return ((Number)value).longValue();
    }
    public static void flag(JSONObject obj,String key,boolean expected) throws Exception {
        Object value=obj.get(key);need(value instanceof Boolean&&((Boolean)value)==expected,"flag differs: "+key);
    }
    private static void exact(JSONObject obj,String key,String expected) throws Exception {
        need(obj.get(key) instanceof String&&expected.equals(obj.getString(key)),"value differs: "+key);
    }
    private static void version(JSONObject obj,String key,int[] expected) throws Exception {
        JSONArray values=obj.getJSONArray(key);need(values.length()==expected.length,"version extent differs");
        for(int i=0;i<expected.length;i++)need(integer(values,i)==expected[i],"version differs: "+key);
    }
    public static JSONObject common(String raw,String kind,long handle,int uid,int pid,int ownerTid,
            int callerTid,long taskDeadline,long operationDeadline,boolean completionMustMeetDeadline) throws Exception {
        need(raw!=null&&raw.getBytes(StandardCharsets.UTF_8).length>0
                &&raw.getBytes(StandardCharsets.UTF_8).length<=1024*1024,"bounded original native JSON required");
        JSONTokener tokens=new JSONTokener(raw);Object parsed=tokens.nextValue();
        need(parsed instanceof JSONObject&&tokens.nextClean()==0,"one complete native JSON object required");
        JSONObject obj=(JSONObject)parsed;
        exact(obj,"schema",SCHEMA);exact(obj,"kind",kind);
        exact(obj,"cancellation_mode",CANCELLATION_MODE);
        flag(obj,"signal_abort_enabled",false);flag(obj,"deadline_guarantees_call_return",false);
        flag(obj,"passed",true);need(obj.has("error")&&obj.isNull("error"),"native error is present");
        need(handle>0&&integer(obj,"handle_id")==handle,"original opaque handle differs");
        need(integer(obj,"call_id")>=0,"negative native call id");
        need(integer(obj,"uid")==uid&&integer(obj,"euid")==uid&&integer(obj,"pid")==pid,
                "actual App process identity differs");
        need(integer(obj,"owner_tid")==ownerTid&&integer(obj,"caller_tid")==callerTid,"native owner/caller differs");
        need(integer(obj,"task_deadline_ms")==taskDeadline,"original task deadline differs");
        long op=integer(obj,"operation_deadline_ms");
        if(operationDeadline>0)need(op==operationDeadline,"original operation deadline differs");
        need(op>=0&&op<=taskDeadline,"native operation extended original task deadline");
        long began=integer(obj,"started_ms"),ended=integer(obj,"finished_ms");
        need(began>=0&&ended>=began,"invalid native clock interval");
        if(completionMustMeetDeadline){need(op>0&&ended<op,"native result outside original deadline");
            flag(obj,"deadline_expired",false);exact(obj,"phase","ready");}
        need(obj.get("phase") instanceof String&&obj.getString("phase").length()>0
                &&obj.getString("phase").length()<=64,"native phase absent");
        flag(obj,"active_call",false);
        exact(obj,"compute","npu");exact(obj,"provider",PROVIDER);
        exact(obj,"clock","CLOCK_BOOTTIME-ms");
        flag(obj,"model_state_committed",false);flag(obj,"action_dispatched",false);
        flag(obj,"cpu_fallback",false);flag(obj,"production_provider_qualified",false);
        exact(obj,"weights_sha256",CHECKPOINT);exact(obj,"quantization",QUANTIZATION);
        need(integer(obj,"edit_epoch")==1&&integer(obj,"parameter_count")==4092,"original edited checkpoint differs");
        return obj;
    }
    public static void opened(JSONObject obj,File nativeDir) throws Exception {
        flag(obj,"cancel_requested",false);
        version(obj,"core_api",new int[]{2,27,0});version(obj,"backend_api",new int[]{5,37,0});
        version(obj,"system_api",new int[]{1,4,0});need(integer(obj,"backend_id")==6,"HTP backend id differs");
        exact(obj,"build_id","v2.37.0.250724175447_124859");
        JSONObject signals=obj.getJSONObject("signal_capabilities");
        flag(signals,"checked",true);
        JSONArray raw=signals.getJSONArray("raw_rc");need(raw.length()==3,"three original capability results required");
        String[] names={"abort","finalize","execute"};
        for(int i=0;i<3;i++){
            long rc=integer(raw,i);
            // Frozen QAIRT2.37 QnnCommon.h: NOT_SUPPORTED = MIN_ERROR_COMMON + 0 = 1000.
            need(rc==0||rc==1000,"unknown/error capability result cannot admit retire-and-drain");
            flag(signals,names[i],rc==0);
        }
        need(integer(obj,"graph_nodes")==174&&integer(obj,"graph_tensors")==212,"fixed full graph extent differs");
        need(obj.get("loaded_paths") instanceof JSONArray&&obj.getJSONArray("loaded_paths").length()==4,"exact four-library inventory required");
        HashSet<String> paths=new HashSet<>();JSONArray loaded=obj.getJSONArray("loaded_paths");
        for(int i=0;i<4;i++)need(loaded.get(i) instanceof String&&paths.add(loaded.getString(i)),
                "four distinct native library path strings required");
        String htp=new File(nativeDir,"libQnnHtp.so").getAbsolutePath();
        String system=new File(nativeDir,"libQnnSystem.so").getAbsolutePath();
        HashSet<String> expected=new HashSet<>(Arrays.asList(htp,system,new File(nativeDir,"libQnnHtpPrepare.so").getAbsolutePath(),new File(nativeDir,"libQnnHtpV79Stub.so").getAbsolutePath()));
        need(paths.equals(expected),"loaded QNN libraries differ from exact private inventory");
        for(String path:paths)need(path.startsWith(nativeDir.getAbsolutePath()+File.separator)
                &&new File(path).getCanonicalPath().equals(path),"loaded QNN path escaped original native directory");
        need(obj.get("finalize_profile") instanceof JSONObject,"original finalize diagnostics absent");
        flag(obj.getJSONObject("finalize_profile"),"complete",true);
    }
    public static String floatHex(float[] values) {
        StringBuilder out=new StringBuilder(values.length*8);
        for(float value:values){int bits=Float.floatToRawIntBits(value);
            for(int j=0;j<4;j++){int b=(bits>>>(8*j))&255;out.append(Character.forDigit(b>>>4,16));out.append(Character.forDigit(b&15,16));}}
        return out.toString();
    }
    public static void stepped(JSONObject obj,float[] input,float[] parent,float[] values) throws Exception {
        need(input.length==32&&parent.length==64&&values.length==92,"complete actual tensors required");
        exact(obj,"features_f32_le_hex",floatHex(input));exact(obj,"parent_f32_le_hex",floatHex(parent));
        exact(obj,"values_f32_le_hex",floatHex(values));flag(obj,"cancel_requested",false);
        flag(obj,"deadline_satisfied",true);flag(obj,"cancelled_result",false);flag(obj,"npu_graph_executed",true);
        Object elapsed=obj.get("host_execute_ms");
        need(elapsed instanceof Number,"native execute time must be numeric");
        double ms=((Number)elapsed).doubleValue();
        need(integer(obj,"graph_execute_rc")==0&&!Double.isNaN(ms)&&!Double.isInfinite(ms)&&ms>=0,"native execution did not complete");
        JSONObject profile=obj.getJSONObject("execute_profile");JSONArray events=profile.getJSONArray("events");
        flag(profile,"complete",true);flag(profile,"nested_times_summed",false);
        need(integer(profile,"event_count")==events.length(),"complete profile event inventory differs");
        need(events.length()>0&&events.length()<=2048,"bounded complete execute profile required");
        HashSet<Long> ids=new HashSet<>();ArrayList<Long> times=new ArrayList<>();
        for(int i=0;i<events.length();i++){
            JSONObject event=events.getJSONObject(i);long id=integer(event,"id"),depth=integer(event,"depth");
            need(id>=0&&ids.add(id)&&depth>=0&&depth<=8,"duplicate or invalid profile event");
            long type=integer(event,"type"),unit=integer(event,"unit"),value=integer(event,"value");
            need(type>=0&&unit>=0&&value>=0,"invalid unsigned profile value");
            need(event.has("identifier")&&(event.isNull("identifier")||event.get("identifier") instanceof String),"invalid profile identifier");
            if(type==3004&&unit==1&&value>0)times.add(value);
        }
        need(!times.isEmpty()&&integer(profile,"positive_3004_count")==times.size(),"positive HTP type-3004 evidence absent");
        JSONArray accelerator=profile.getJSONArray("accelerator_us");
        need(accelerator.length()==times.size(),"accelerator timing inventory differs");
        for(int i=0;i<times.size();i++)need(integer(accelerator,i)==times.get(i),"accelerator timing does not match raw event");
    }
    public static void cancelled(JSONObject obj) throws Exception {
        flag(obj,"cancel_requested",true);flag(obj,"cancel_drained",true);flag(obj,"call_returned",true);
        flag(obj,"permanently_retired",true);flag(obj,"signal_trigger_attempted",false);
        need(integer(obj,"signal_trigger_attempts")==0,"NULL-signal mode cannot issue a trigger");
        need(obj.has("signal_trigger_rc")&&obj.isNull("signal_trigger_rc"),"unissued signal has a result");
        flag(obj,"signal_trigger_succeeded",false);flag(obj,"in_flight_abort_evidence",false);
        Object observed=obj.get("active_call_observed"),qnnObserved=obj.get("active_qnn_call_observed"),
                returned=obj.get("qnn_call_returned"),drained=obj.get("in_flight_retire_and_drain_evidence");
        need(observed instanceof Boolean&&qnnObserved instanceof Boolean
                &&returned instanceof Boolean&&drained instanceof Boolean,"actual drain observations missing");
        need(!(Boolean)qnnObserved||(Boolean)observed,"QNN call observed without its owning operation");
        need(!(Boolean)qnnObserved||(Boolean)returned,"observed QNN call has not returned");
        need(((Boolean)drained)==((Boolean)qnnObserved&&(Boolean)returned),"drain claim differs from actual returned call");
        long began=integer(obj,"cancel_started_ms"),ended=integer(obj,"cancel_finished_ms");
        need(began>=0&&ended>=began&&ended==integer(obj,"finished_ms"),"original cancellation interval differs");
    }
    public static void closed(JSONObject obj) throws Exception {
        exact(obj,"phase","closed");
        JSONObject cleanup=obj.getJSONObject("cleanup");flag(cleanup,"all_released",true);
        flag(cleanup,"active_call_returned",true);flag(cleanup,"cancel_drained",true);
        JSONObject resources=cleanup.getJSONObject("resources");
        need(resources.has("signal")&&resources.isNull("signal"),"NULL-signal mode cannot have released a signal");
        HashSet<String> expected=new HashSet<>(Arrays.asList("signal","profile","context","device","backend","log","libraries","environment"));
        Iterator<String> keys=resources.keys();HashSet<String> actual=new HashSet<>();while(keys.hasNext())actual.add(keys.next());
        need(actual.equals(expected),"cleanup resource inventory differs");
        for(String key:expected)if(!"libraries".equals(key))
            need(resources.isNull(key)||integer(resources,key)==0,"resource cleanup failed: "+key);
        JSONArray libraries=resources.getJSONArray("libraries");need(libraries.length()==4,"four native library release results required");
        for(int i=0;i<4;i++)need(libraries.isNull(i)||integer(libraries,i)==0,"native library release failed");
    }
}
