package org.trillionnium.hepta.hcsn;

import java.io.File;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;

/** Synthetic receipt/ABI controls only: this never loads JNI, QNN or Android. */
public final class NpuReceiptQualification {
    interface Checked {void run()throws Exception;}
    private static final JSONArray rows=new JSONArray();
    private static void pass(String id,Checked test)throws Exception {
        test.run();rows.put(new JSONObject().put("id",id).put("passed",true).put("fixture_kind","synthetic"));
    }
    private static void reject(String id,Checked test)throws Exception {
        try{test.run();}catch(Exception expected){
            rows.put(new JSONObject().put("id",id).put("passed",true).put("fixture_kind","synthetic")
                    .put("rejection_class",expected.getClass().getName()));return;}
        throw new AssertionError("accepted invalid receipt: "+id);
    }
    private static JSONObject cloneJson(JSONObject value)throws Exception{return new JSONObject(value.toString());}
    private static JSONObject common(String kind)throws Exception {
        return new JSONObject().put("schema","hepta.hcsn-qnn-native.v1").put("kind",kind)
                .put("passed",true).put("error",JSONObject.NULL).put("handle_id",7).put("call_id",1)
                .put("uid",10481).put("euid",10481).put("pid",12345).put("owner_tid",12346).put("caller_tid",12346)
                .put("task_deadline_ms",10000).put("operation_deadline_ms",2000)
                .put("started_ms",100).put("finished_ms",101).put("phase","ready")
                .put("cancel_requested",false).put("active_call",false).put("deadline_expired",false)
                .put("compute","npu").put("provider","qnn-htp-private-2.37")
                .put("weights_sha256",HcsnQnnReceipts.CHECKPOINT).put("edit_epoch",1).put("parameter_count",4092)
                .put("quantization",HcsnQnnReceipts.QUANTIZATION).put("clock","CLOCK_BOOTTIME-ms")
                .put("model_state_committed",false).put("action_dispatched",false)
                .put("cpu_fallback",false).put("production_provider_qualified",false);
    }
    private static JSONObject checked(JSONObject obj,String kind)throws Exception {
        return HcsnQnnReceipts.common(obj.toString(),kind,7,10481,12345,12346,12346,10000,
                kind.equals("cancel")||kind.equals("close")?0:2000,!kind.equals("cancel")&&!kind.equals("close"));
    }
    private static JSONObject step(float[] input,float[] state,float[] values)throws Exception {
        JSONObject event=new JSONObject().put("id",11).put("type",3004).put("unit",1).put("value",27)
                .put("identifier","synthetic accelerator event").put("depth",0);
        return common("step").put("features_f32_le_hex",HcsnQnnReceipts.floatHex(input))
                .put("parent_f32_le_hex",HcsnQnnReceipts.floatHex(state))
                .put("values_f32_le_hex",HcsnQnnReceipts.floatHex(values))
                .put("graph_execute_rc",0).put("host_execute_ms",0.125)
                .put("deadline_satisfied",true).put("cancelled_result",false)
                .put("execute_profile",new JSONObject().put("events",new JSONArray().put(event))
                        .put("complete",true).put("event_count",1).put("nested_times_summed",false)
                        .put("positive_3004_count",1).put("accelerator_us",new JSONArray().put(27)));
    }
    private static JSONObject close()throws Exception {
        JSONObject resources=new JSONObject();
        for(String key:new String[]{"signal","profile","context","device","backend","log","environment"})resources.put(key,0);
        resources.put("libraries",new JSONArray().put(0).put(0).put(0).put(0));
        return common("close").put("phase","closed").put("cleanup",new JSONObject().put("all_released",true)
                .put("active_call_returned",true).put("cancel_drained",true).put("resources",resources));
    }
    private static JSONObject cancel(boolean idle)throws Exception {
        return common("cancel").put("cancel_requested",true).put("cancel_drained",true).put("call_returned",true)
                .put("permanently_retired",true).put("signal_trigger_attempted",true).put("signal_trigger_attempts",1)
                .put("active_call_observed",true).put("active_qnn_call_observed",true).put("qnn_call_returned",true)
                .put("signal_trigger_rc",idle?9001:0).put("signal_trigger_succeeded",!idle)
                .put("in_flight_abort_evidence",!idle);
    }
    private static JSONObject open(File dir)throws Exception {
        JSONArray paths=new JSONArray();
        for(String name:new String[]{"libQnnSystem.so","libQnnHtpPrepare.so","libQnnHtpV79Stub.so","libQnnHtp.so"})
            paths.put(new File(dir,name).getAbsolutePath());
        return common("open").put("core_api",new JSONArray().put(2).put(27).put(0))
                .put("backend_api",new JSONArray().put(5).put(37).put(0))
                .put("system_api",new JSONArray().put(1).put(4).put(0)).put("backend_id",6)
                .put("build_id","v2.37.0.250724175447_124859").put("loaded_paths",paths)
                .put("signal_capabilities",new JSONObject().put("abort",true).put("finalize",true).put("execute",true)
                        .put("checked",true).put("raw_rc",new JSONArray().put(0).put(0).put(0)))
                .put("finalize_profile",new JSONObject());
    }
    public static void main(String[] args)throws Exception {
        final File dir=new File(args[0]).getCanonicalFile();
        final float[] input=new float[32],state=new float[64],values=new float[92];
        input[0]=-0.0f;input[31]=1.0f;Arrays.fill(state,0.5f);state[0]=-0.0f;
        Arrays.fill(values,0,64,0.5f);values[64]=-0.25f;
        final JSONObject s=step(input,state,values),o=open(dir),c=close();
        pass("fractional_native_milliseconds",()->HcsnQnnReceipts.stepped(checked(s,"step"),input,state,values));
        pass("same_four_library_close_array",()->HcsnQnnReceipts.closed(checked(c,"close")));
        pass("private_sdk_versions_and_signal_caps",()->HcsnQnnReceipts.opened(checked(o,"open"),dir));
        pass("synthetic_active_abort_receipt",()->HcsnQnnReceipts.cancelled(checked(cancel(false),"cancel")));
        pass("signal_idle_is_only_retired_drained",()->HcsnQnnReceipts.cancelled(checked(cancel(true),"cancel")));
        pass("NativeStep_atomically_copies_values",()->{
            float[] source=values.clone();HcsnQnnNative.NativeStep n=new HcsnQnnNative.NativeStep(source,s.toString());
            source[0]=0; if(n.values[0]!=0.5f)throw new AssertionError("native result aliases source");});
        pass("NativeStep_failure_empty_values",()->new HcsnQnnNative.NativeStep(new float[0],"{\"passed\":false}"));

        for(String key:new String[]{"uid","euid","pid","owner_tid","caller_tid","handle_id","task_deadline_ms","operation_deadline_ms",
                "edit_epoch","parameter_count"})reject("changed_"+key,()->{JSONObject x=cloneJson(s);x.put(key,x.getLong(key)+1);checked(x,"step");});
        for(String key:new String[]{"uid","owner_tid","handle_id","call_id","edit_epoch"})
            reject("noninteger_"+key,()->{JSONObject x=cloneJson(s);x.put(key,1.5);checked(x,"step");});
        for(String key:new String[]{"model_state_committed","action_dispatched","cpu_fallback","production_provider_qualified","active_call"})
            reject("forbidden_"+key,()->{JSONObject x=cloneJson(s);x.put(key,true);checked(x,"step");});
        reject("trailing_native_json_object",()->HcsnQnnReceipts.common(s.toString()+"{}", "step",7,10481,12345,12346,12346,10000,2000,true));
        reject("native_deadline_expired_flag",()->{JSONObject x=cloneJson(s);x.put("deadline_expired",true);checked(x,"step");});
        reject("unfinished_native_phase",()->{JSONObject x=cloneJson(s);x.put("phase","executing");checked(x,"step");});
        reject("negative_call_id",()->{JSONObject x=cloneJson(s);x.put("call_id",-1);checked(x,"step");});
        reject("deadline_equal_return",()->{JSONObject x=cloneJson(s);x.put("finished_ms",2000);checked(x,"step");});
        reject("reversed_clock",()->{JSONObject x=cloneJson(s);x.put("started_ms",102);checked(x,"step");});
        reject("wrong_clock_domain",()->{JSONObject x=cloneJson(s);x.put("clock","CLOCK_MONOTONIC");checked(x,"step");});
        reject("wrong_model_checkpoint",()->{JSONObject x=cloneJson(s);x.put("weights_sha256",new String(new char[64]).replace('\0','0'));checked(x,"step");});
        reject("missing_native_error_field",()->{JSONObject x=cloneJson(s);x.remove("error");checked(x,"step");});
        reject("failed_native_result",()->{JSONObject x=cloneJson(s);x.put("passed",false).put("error","CANCELLED_OR_ORIGINAL_DEADLINE");checked(x,"step");});
        reject("string_boolean",()->{JSONObject x=cloneJson(s);x.put("passed","true");checked(x,"step");});
        reject("NativeStep_bad_extent",()->new HcsnQnnNative.NativeStep(new float[91],s.toString()));
        reject("NativeStep_above_one_MiB",()->new HcsnQnnNative.NativeStep(new float[92],new String(new char[1048577])));
        for(String key:new String[]{"features_f32_le_hex","parent_f32_le_hex","values_f32_le_hex"})
            reject("changed_actual_bits_"+key,()->{JSONObject x=cloneJson(s);x.put(key,"00");HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("fractional_execute_rc",()->{JSONObject x=cloneJson(s);x.put("graph_execute_rc",0.125);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("negative_execute_duration",()->{JSONObject x=cloneJson(s);x.put("host_execute_ms",-0.125);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("nonnumeric_execute_duration",()->{JSONObject x=cloneJson(s);x.put("host_execute_ms","NaN");HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("deadline_flag_false",()->{JSONObject x=cloneJson(s);x.put("deadline_satisfied",false);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("cancelled_native_output",()->{JSONObject x=cloneJson(s);x.put("cancelled_result",true);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("incomplete_native_profile",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").put("complete",false);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("profile_inventory_mismatch",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").put("event_count",2);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("nested_profile_sum",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").put("nested_times_summed",true);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("zero_accelerator_profile",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").getJSONArray("events").getJSONObject(0).put("value",0);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("wrong_accelerator_unit",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").getJSONArray("events").getJSONObject(0).put("unit",2);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("wrong_accelerator_count",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").put("positive_3004_count",2);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("forged_accelerator_duration",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").getJSONArray("accelerator_us").put(0,28);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("duplicate_profile_id",()->{JSONObject x=cloneJson(s);JSONArray a=x.getJSONObject("execute_profile").getJSONArray("events");a.put(cloneJson(a.getJSONObject(0)));HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("profile_depth_overflow",()->{JSONObject x=cloneJson(s);x.getJSONObject("execute_profile").getJSONArray("events").getJSONObject(0).put("depth",9);HcsnQnnReceipts.stepped(x,input,state,values);});
        reject("changed_sdk_version",()->{JSONObject x=cloneJson(o);x.getJSONArray("backend_api").put(1,38);HcsnQnnReceipts.opened(x,dir);});
        reject("changed_sdk_build",()->{JSONObject x=cloneJson(o);x.put("build_id","different");HcsnQnnReceipts.opened(x,dir);});
        for(String key:new String[]{"abort","finalize","execute","checked"})
            reject("missing_signal_"+key,()->{JSONObject x=cloneJson(o);x.getJSONObject("signal_capabilities").put(key,false);HcsnQnnReceipts.opened(x,dir);});
        reject("vendor_qnn_substitution",()->{JSONObject x=cloneJson(o);x.getJSONArray("loaded_paths").put(0,"/vendor/lib64/libQnnSystem.so");HcsnQnnReceipts.opened(x,dir);});
        reject("duplicate_private_library",()->{JSONObject x=cloneJson(o);x.getJSONArray("loaded_paths").put(0,new File(dir,"libQnnHtp.so").getAbsolutePath());HcsnQnnReceipts.opened(x,dir);});
        reject("nested_private_library_path",()->{JSONObject x=cloneJson(o);x.getJSONArray("loaded_paths").put(0,new JSONObject().put("path",new File(dir,"libQnnSystem.so").getAbsolutePath()));HcsnQnnReceipts.opened(x,dir);});
        reject("scalar_library_cleanup",()->{JSONObject x=cloneJson(c);x.getJSONObject("cleanup").getJSONObject("resources").put("libraries",0);HcsnQnnReceipts.closed(x);});
        reject("missing_library_cleanup",()->{JSONObject x=cloneJson(c);x.getJSONObject("cleanup").getJSONObject("resources").put("libraries",new JSONArray().put(0).put(0).put(0));HcsnQnnReceipts.closed(x);});
        reject("failed_library_cleanup",()->{JSONObject x=cloneJson(c);x.getJSONObject("cleanup").getJSONObject("resources").getJSONArray("libraries").put(2,1);HcsnQnnReceipts.closed(x);});
        reject("failed_context_cleanup",()->{JSONObject x=cloneJson(c);x.getJSONObject("cleanup").getJSONObject("resources").put("context",1);HcsnQnnReceipts.closed(x);});
        reject("cleanup_phase_not_closed",()->{JSONObject x=cloneJson(c);x.put("phase","ready");HcsnQnnReceipts.closed(x);});
        reject("cleanup_not_released",()->{JSONObject x=cloneJson(c);x.getJSONObject("cleanup").put("all_released",false);HcsnQnnReceipts.closed(x);});
        reject("cancel_not_drained",()->{JSONObject x=cancel(false);x.put("cancel_drained",false);HcsnQnnReceipts.cancelled(x);});
        reject("unrecognized_signal_error",()->{JSONObject x=cancel(false);x.put("signal_trigger_rc",9002);HcsnQnnReceipts.cancelled(x);});
        reject("idle_not_actual_abort",()->{JSONObject x=cancel(true);x.put("in_flight_abort_evidence",true);HcsnQnnReceipts.cancelled(x);});
        reject("idle_call_not_returned",()->{JSONObject x=cancel(true);x.put("qnn_call_returned",false);HcsnQnnReceipts.cancelled(x);});
        reject("cancel_attempt_counter_mismatch",()->{JSONObject x=cancel(false);x.put("signal_trigger_attempts",0);HcsnQnnReceipts.cancelled(x);});
        System.out.println(new JSONObject().put("schema","hepta.npu-app-native-receipt-qualification.v1")
                .put("pass",true).put("fixtures",rows.length()).put("fixture_kind","synthetic")
                .put("native_library_loaded",false).put("qnn_executed",false).put("phone_operations",0)
                .put("records",rows).toString());
    }
}
