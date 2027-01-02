package org.trillionnium.hepta.local;
import java.io.File;
import java.lang.reflect.Field;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.*;

/** HOST-only boundary fixtures; no Android filesystem, task admission or native call. */
public final class Npu018ModeBoundaryQualification {
    interface Checked {void run()throws Exception;}
    static final JSONArray rows=new JSONArray();
    static final String OWNER=repeat('a'),CONFIG=repeat('b'),APK=repeat('c'),RUNTIME="fixture-runtime",TARGET="com.philkes.notallyx";
    static final String NONCE="0123456789abcdef0123456789abcdef";
    static String repeat(char c){char[] b=new char[64];Arrays.fill(b,c);return new String(b);}
    static void check(boolean b){if(!b)throw new AssertionError();}
    static void pass(String id,Checked c)throws Exception{c.run();rows.put(new JSONObject().put("id",id).put("passed",true));}
    static void reject(String id,Checked c)throws Exception{
        try{c.run();}catch(Exception expected){rows.put(new JSONObject().put("id",id).put("passed",true).put("rejection",expected.getClass().getName()));return;}
        throw new AssertionError("accepted "+id);
    }
    static byte[] raw(String mode)throws Exception{return HcsnRetireDrainNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,NONCE,mode,APK,1000,121000);}
    static HcsnRetireDrainNpuSelector parse(byte[] b,long now)throws Exception{return HcsnRetireDrainNpuSelector.parse(b,OWNER,TARGET,RUNTIME,CONFIG,now);}
    static byte[] changed(String key,Object value)throws Exception{
        JSONObject obj=new JSONObject(new String(raw("probe"),StandardCharsets.UTF_8));obj.put(key,value);return obj.toString().getBytes(StandardCharsets.UTF_8);
    }
    static Object empty(Class<?> c)throws Exception{
        Class<?> unsafe=Class.forName("sun.misc.Unsafe");Field f=unsafe.getDeclaredField("theUnsafe");f.setAccessible(true);
        return unsafe.getMethod("allocateInstance",Class.class).invoke(f.get(null),c);
    }
    static void put(Object obj,String name,Object value)throws Exception{Field f=obj.getClass().getDeclaredField(name);f.setAccessible(true);f.set(obj,value);}
    public static void main(String[] args)throws Exception{
        File finalJar=new File(args[0]).getCanonicalFile();
        for(Class<?> c:new Class<?>[]{HcsnRetireDrainNpuSelector.class,HcsnNpuSelector.class,HcsnQnnDiagnosticSelection.class,
                HcsnQnnFailureSummary.class,HcsnQnnRetireDrainAppDiagnostic.class,HcsnQnnAppDiagnostic.class,
                HcsnQnnReceipts.class,HcsnQnnRetireDrainReceipts.class}){
            pass("actual_final_class_"+c.getSimpleName(),()->check(new File(c.getProtectionDomain().getCodeSource().getLocation().toURI()).getCanonicalFile().equals(finalJar)));
        }
        for(String mode:new String[]{"probe","shadow"}){
            pass("new_explicit_mode_"+mode,()->{
                HcsnRetireDrainNpuSelector s=parse(raw(mode),2000);check(s.mode.equals(mode)&&s.nonce.equals(NONCE)&&s.apkSha256.equals(APK));
                JSONObject j=new JSONObject(new String(raw(mode),StandardCharsets.UTF_8));
                check(j.getString("cancel_mode").equals("retire-and-drain"));
                check(j.getString("provider").equals(HcsnQnnRetireDrainReceipts.PROVIDER));
                check(j.getString("native_receipt_schema").equals(HcsnQnnRetireDrainReceipts.SCHEMA));
                check(j.getString("native_library_sha256").equals("05cec491f47f9ea0b40090825d9560ce8dd1ac8ecb1d8176593d54356955a922"));
                check(!j.getBoolean("selected_for_business")&&!j.getBoolean("grants_action_authority"));
            });
        }
        reject("old_selector_cannot_authorize_new_mode",()->parse(HcsnNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,NONCE,"probe",APK,1000,121000),2000));
        reject("new_selector_cannot_authorize_old_mode",()->HcsnNpuSelector.parse(raw("probe"),OWNER,TARGET,RUNTIME,CONFIG,2000));
        Object[][] edits={
            {"schema","hepta.hcsn-qnn-app-diagnostic-selector.v1"},{"cancel_mode","abort-signal"},
            {"provider","qnn-htp-private-2.37"},{"provider_profile","hepta-hcsn-razr-edit1-qnn237-htp-fp16-diagnostic"},
            {"native_receipt_schema","hepta.hcsn-qnn-native.v1"},{"native_library_sha256","4734af3f939635e395476e3fa136944643505bee0605eaca8f90f43b8f18fb10"},
            {"native_library_sha256",repeat('d')},{"mode","business"},{"selected_for_business",true},{"grants_action_authority",true},
            {"model_sha256",repeat('e')},{"edit_epoch",2},{"owner_sha256",repeat('f')},{"runtime_generation","other-runtime"},
            {"runtime_config_sha256",repeat('f')},{"package_name","com.other.app"},{"created_elapsed_ms",1000.5},{"expires_elapsed_ms",121000.5}};
        for(Object[] row:edits){String id=String.valueOf(row[0])+"_"+String.valueOf(row[1]);reject("changed_binding_"+id,()->parse(changed((String)row[0],row[1]),2000));}
        for(String key:new String[]{"cancel_mode","provider","provider_profile","native_receipt_schema","native_library_sha256","nonce"}){
            reject("missing_explicit_"+key,()->{JSONObject j=new JSONObject(new String(raw("probe"),StandardCharsets.UTF_8));j.remove(key);parse(j.toString().getBytes(StandardCharsets.UTF_8),2000);});
        }
        reject("additional_field",()->parse(changed("fallback",true),2000));
        reject("noncanonical_whitespace",()->parse((" "+new String(raw("probe"),StandardCharsets.UTF_8)).getBytes(StandardCharsets.UTF_8),2000));
        reject("trailing_object",()->parse((new String(raw("probe"),StandardCharsets.UTF_8)+"{}").getBytes(StandardCharsets.UTF_8),2000));
        reject("oversized_input",()->parse(new byte[8193],2000));
        reject("future_not_current",()->parse(raw("probe"),999));
        pass("created_boundary",()->check(parse(raw("probe"),1000)!=null));
        pass("last_current_millisecond",()->check(parse(raw("probe"),120999)!=null));
        reject("expires_boundary",()->parse(raw("probe"),121000));
        reject("ttl_extended",()->HcsnRetireDrainNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,NONCE,"probe",APK,1000,121001));
        reject("ttl_empty",()->HcsnRetireDrainNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,NONCE,"probe",APK,1000,1000));
        reject("nonce_invalid",()->HcsnRetireDrainNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,"ABC","probe",APK,1000,121000));
        for(int bits=0;bits<16;bits++){
            final int b=bits;boolean valid=(b&2)==0&&(b&8)==0&&!((b&1)!=0&&(b&4)!=0);
            Checked c=()->{
                HcsnQnnDiagnosticSelection.Route got=HcsnQnnDiagnosticSelection.selectRoute((b&1)!=0,(b&2)!=0,(b&4)!=0,(b&8)!=0);
                HcsnQnnDiagnosticSelection.Route expected=(b&1)!=0?HcsnQnnDiagnosticSelection.Route.STRICT:(b&4)!=0?HcsnQnnDiagnosticSelection.Route.RETIRE_DRAIN:HcsnQnnDiagnosticSelection.Route.NONE;
                check(got==expected);
            };
            if(valid)pass("explicit_route_"+b,c);else reject("ambiguous_or_replayed_route_"+b,c);
        }
        LocalInference.CurrentTask exact=(LocalInference.CurrentTask)empty(LocalInference.CurrentTask.class);
        put(exact,"taskId","fedcba9876543210fedcba9876543210");put(exact,"ownerSha256",OWNER);put(exact,"backgroundGeneration","fixture-background");
        put(exact,"displayId",976);put(exact,"displayLeaseSha256",repeat('d'));put(exact,"packageName",TARGET);put(exact,"taskDeadlineElapsedMillis",5000L);
        JSONObject parent=new JSONObject().put("runtime_generation",RUNTIME).put("runtime_config_sha256",CONFIG);
        for(String mode:new String[]{"probe","shadow"}){
            pass("actual_request_binds_original_"+mode,()->{
                JSONObject q=HcsnQnnRetireDrainAppDiagnostic.requestTemplate(exact,parent,parse(raw(mode),2000));
                check(q.getString("schema").equals("hepta.hcsn-qnn-app-diagnostic-request.v2")&&q.getString("task_id").equals(exact.taskId));
                check(q.getLong("original_task_deadline_elapsed_ms")==5000&&q.getInt("display_id")==976);
                check(q.getString("selector_nonce").equals(NONCE)&&q.getString("expected_app_apk_sha256").equals(APK));
                check(q.getString("cancel_mode").equals("retire-and-drain")&&q.getString("provider").equals(HcsnRetireDrainNpuSelector.PROVIDER));
                check(q.getString("provider_profile").equals(HcsnRetireDrainNpuSelector.PROFILE));
                check(q.getString("native_receipt_schema").equals(HcsnRetireDrainNpuSelector.NATIVE_SCHEMA));
                check(q.getString("native_library_sha256").equals(HcsnRetireDrainNpuSelector.JNI_SHA256));
                check(!q.getBoolean("selected_for_business")&&!q.getBoolean("numeric_state_committed")&&!q.getBoolean("grants_action_authority"));
            });
        }
        reject("actual_request_requires_new_typed_selector",()->HcsnQnnRetireDrainAppDiagnostic.requestTemplate(exact,parent,null));
        String original=new String(Files.readAllBytes(new File(args[1]).toPath()),StandardCharsets.UTF_8);
        JSONObject actual=new JSONObject(original);
        pass("original_caps_display_individually",()->{
            String message=HcsnQnnFailureSummary.describe(actual,"hepta.hcsn-qnn-native.v1");
            check(message.contains("stage=signal_capability")&&message.contains("error=REQUIRED_ABORT_SIGNAL_UNSUPPORTED"));
            check(message.contains("signal.abort=true(rc=0)")&&message.contains("signal.finalize=false(rc=1000)")
                    &&message.contains("signal.execute=true(rc=0)")&&message.contains("last_qnn_rc=1000"));
        });
        reject("original_strict_failure_still_rejected",()->HcsnQnnReceipts.common(original,"open",1,10481,26793,18866,18866,748068024,747536058,true));
        reject("original_strict_failure_not_retire_receipt",()->HcsnQnnRetireDrainReceipts.common(original,"open",1,10481,26793,18866,18866,748068024,747536058,true));
        pass("foreign_schema_not_explained_as_selected",()->check(HcsnQnnFailureSummary.describe(actual,HcsnQnnRetireDrainReceipts.SCHEMA)==null));
        pass("success_receipt_not_explained_as_failure",()->check(HcsnQnnFailureSummary.describe(new JSONObject(original).put("passed",true),"hepta.hcsn-qnn-native.v1")==null));
        pass("malformed_capability_not_reported_as_fact",()->{
            JSONObject j=new JSONObject(original);j.getJSONObject("signal_capabilities").put("abort","false");
            check(HcsnQnnFailureSummary.describe(j,"hepta.hcsn-qnn-native.v1")==null);
        });
        pass("unrecorded_stage_stays_unrecorded",()->{
            JSONObject j=new JSONObject(original);j.remove("failure_stage");
            check(HcsnQnnFailureSummary.describe(j,"hepta.hcsn-qnn-native.v1").contains("stage=not_recorded"));
        });
        byte[] oldSelector=Files.readAllBytes(new File(args[2]).toPath());JSONObject old=new JSONObject(new String(oldSelector,StandardCharsets.UTF_8));
        pass("real_old_selector_original_bytes_preserved",()->{
            byte[] canonical=HcsnNpuSelector.canonical(old.getString("owner_sha256"),old.getString("package_name"),old.getString("runtime_generation"),
                    old.getString("runtime_config_sha256"),old.getString("nonce"),old.getString("mode"),old.getString("expected_app_apk_sha256"),
                    old.getLong("created_elapsed_ms"),old.getLong("expires_elapsed_ms"));
            check(Arrays.equals(canonical,oldSelector));
        });
        if(args.length>3)Files.write(new File(args[3]).toPath(),raw("probe"),java.nio.file.StandardOpenOption.CREATE_NEW);
        System.out.println(new JSONObject().put("schema","hepta.npu018.mode-boundary-qualification.v1").put("passed",true)
            .put("checks",rows.length()).put("records",rows).put("producer_class_source",HcsnQnnDiagnosticSelection.class.getProtectionDomain().getCodeSource().getLocation().toString())
            .put("host_only",true).put("android_admission_executed",false).put("native_executed",false).put("phone_operations",0));
    }
}
