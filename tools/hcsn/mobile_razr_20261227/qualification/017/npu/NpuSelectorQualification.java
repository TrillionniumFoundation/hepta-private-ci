package org.trillionnium.hepta.hcsn;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;

/** Synthetic selector-parser boundaries; no file claim, App, JNI, QNN or input is executed. */
public final class NpuSelectorQualification {
    interface Checked {void run()throws Exception;}
    static final String OWNER=repeat('a',64),CONFIG=repeat('b',64),APK=repeat('c',64),NONCE=repeat('d',32);
    static final String TARGET="com.philkes.notallyx",RUNTIME="original-runtime-013";
    static final JSONArray rows=new JSONArray();
    static String repeat(char c,int n){char[] chars=new char[n];Arrays.fill(chars,c);return new String(chars);}
    static byte[] bytes(String s){return s.getBytes(StandardCharsets.UTF_8);}
    static String fixture(String mode,long created,long expires) {
        return "{\"schema\":\"hepta.hcsn-qnn-app-diagnostic-selector.v1\",\"owner_sha256\":\""+OWNER
            +"\",\"package_name\":\""+TARGET+"\",\"runtime_generation\":\""+RUNTIME
            +"\",\"runtime_config_sha256\":\""+CONFIG+"\",\"nonce\":\""+NONCE+"\",\"mode\":\""+mode
            +"\",\"expected_app_apk_sha256\":\""+APK+"\",\"created_elapsed_ms\":"+created
            +",\"expires_elapsed_ms\":"+expires+",\"model_sha256\":\""+HcsnQnnReceipts.CHECKPOINT
            +"\",\"edit_epoch\":1,\"selected_for_business\":false,\"grants_action_authority\":false}";
    }
    static HcsnNpuSelector parse(String raw,long now)throws Exception {
        return HcsnNpuSelector.parse(bytes(raw),OWNER,TARGET,RUNTIME,CONFIG,now);
    }
    static void pass(String id,Checked check)throws Exception {
        check.run();rows.put(new JSONObject().put("id",id).put("passed",true).put("fixture_kind","synthetic"));
    }
    static void reject(String id,Checked check)throws Exception {
        try{check.run();}catch(Exception expected){rows.put(new JSONObject().put("id",id).put("passed",true)
            .put("fixture_kind","synthetic").put("rejection_class",expected.getClass().getName()));return;}
        throw new AssertionError("selector accepted "+id);
    }
    public static void main(String[] args)throws Exception {
        final String base=fixture("probe",1000,2000);
        pass("independent_canonical_bytes",()->{
            if(!Arrays.equals(bytes(base),HcsnNpuSelector.canonical(OWNER,TARGET,RUNTIME,CONFIG,NONCE,"probe",APK,1000,2000)))
                throw new AssertionError("Android/JVM independent canonical field order differs");});
        pass("probe_current",()->{HcsnNpuSelector x=parse(base,1500);if(!x.mode.equals("probe")||!x.apkSha256.equals(APK))throw new AssertionError();});
        pass("shadow_current",()->parse(fixture("shadow",1000,2000),1500));
        pass("created_boundary_inclusive",()->parse(base,1000));
        pass("last_millisecond",()->parse(base,1999));
        pass("maximum_optin_interval",()->parse(fixture("probe",1000,121000),1000));
        reject("before_created",()->parse(base,999));
        reject("at_expiration",()->parse(base,2000));
        reject("negative_clock",()->parse(base,-1));
        reject("zero_interval",()->parse(fixture("probe",1000,1000),1000));
        reject("extended_interval",()->parse(fixture("probe",1000,121001),1000));
        reject("negative_created",()->parse(fixture("probe",-1,1000),0));
        reject("wrong_original_owner",()->HcsnNpuSelector.parse(bytes(base),repeat('e',64),TARGET,RUNTIME,CONFIG,1500));
        reject("wrong_original_target",()->HcsnNpuSelector.parse(bytes(base),OWNER,"ctrip.android.view",RUNTIME,CONFIG,1500));
        reject("wrong_runtime_generation",()->HcsnNpuSelector.parse(bytes(base),OWNER,TARGET,"replacement-runtime",CONFIG,1500));
        reject("wrong_runtime_config",()->HcsnNpuSelector.parse(bytes(base),OWNER,TARGET,RUNTIME,repeat('e',64),1500));
        reject("unsupported_mode",()->parse(fixture("automatic",1000,2000),1500));
        reject("input_authority_true",()->parse(base.replace("\"grants_action_authority\":false","\"grants_action_authority\":true"),1500));
        reject("business_selection_true",()->parse(base.replace("\"selected_for_business\":false","\"selected_for_business\":true"),1500));
        reject("string_false",()->parse(base.replace("\"selected_for_business\":false","\"selected_for_business\":\"false\""),1500));
        reject("different_checkpoint",()->parse(base.replace(HcsnQnnReceipts.CHECKPOINT,repeat('e',64)),1500));
        reject("different_epoch",()->parse(base.replace("\"edit_epoch\":1","\"edit_epoch\":2"),1500));
        reject("fractional_epoch",()->parse(base.replace("\"edit_epoch\":1","\"edit_epoch\":1.0"),1500));
        reject("floating_clock",()->parse(base.replace("\"created_elapsed_ms\":1000","\"created_elapsed_ms\":1000.0"),1500));
        reject("boolean_clock",()->parse(base.replace("\"created_elapsed_ms\":1000","\"created_elapsed_ms\":true"),1500));
        reject("malformed_apk_identity",()->parse(base.replace(APK,"bad"),1500));
        reject("noncanonical_nonce",()->parse(base.replace(NONCE,repeat('D',32)),1500));
        reject("path_nonce",()->parse(base.replace(NONCE,"../../different"),1500));
        reject("extra_action",()->parse(base.substring(0,base.length()-1)+",\"action\":\"tap\"}",1500));
        reject("trailing_json",()->parse(base+"{}",1500));
        reject("trailing_newline",()->parse(base+"\n",1500));
        reject("invalid_utf8",()->{byte[] raw=bytes(base);raw[2]=(byte)0xff;HcsnNpuSelector.parse(raw,OWNER,TARGET,RUNTIME,CONFIG,1500);});
        reject("oversized",()->HcsnNpuSelector.parse(new byte[8193],OWNER,TARGET,RUNTIME,CONFIG,1500));
        reject("null",()->HcsnNpuSelector.parse(null,OWNER,TARGET,RUNTIME,CONFIG,1500));
        System.out.println(new JSONObject().put("schema","hepta.npu-app-selector-qualification.v1")
            .put("pass",true).put("fixtures",rows.length()).put("fixture_kind","synthetic")
            .put("file_claim_executed",false).put("app_execution_qualified",false).put("qnn_executed",false)
            .put("phone_operations",0).put("records",rows).toString());
    }
}
