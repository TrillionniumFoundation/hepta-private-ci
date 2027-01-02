package org.trillionnium.hepta.hcsn;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import org.json.JSONObject;
import org.json.JSONTokener;

/** Explicit version-2 retire-and-drain opt-in selector. It never creates a task or grants business authority.
 * The actual App adapter supplies every task/runtime/target identity after original admission. */
public final class HcsnRetireDrainNpuSelector {
    public static final String SCHEMA="hepta.hcsn-qnn-app-diagnostic-selector.v2";
    public static final String CANCEL_MODE="retire-and-drain";
    public static final String PROVIDER=HcsnQnnRetireDrainReceipts.PROVIDER;
    public static final String PROFILE=org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider.PROFILE;
    public static final String NATIVE_SCHEMA=HcsnQnnRetireDrainReceipts.SCHEMA;
    public static final String JNI_SHA256=org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider.NATIVE_LIBRARY_SHA256;
    public final String nonce,mode,apkSha256;
    public final long createdElapsedMillis,expiresElapsedMillis;
    private HcsnRetireDrainNpuSelector(String nonce,String mode,String apk,long created,long expires) {
        this.nonce=nonce;this.mode=mode;apkSha256=apk;createdElapsedMillis=created;expiresElapsedMillis=expires;
    }
    private static void need(boolean value,String why) {
        if(!value)throw new IllegalArgumentException("retire-and-drain NPU selector: "+why);
    }
    private static String text(JSONObject obj,String key)throws Exception {
        Object value=obj.get(key);need(value instanceof String,"string required: "+key);return (String)value;
    }
    public static JSONObject template(String ownerSha,String targetPackage,String runtimeGeneration,
            String runtimeConfigSha,String nonce,String mode,String apkSha,long created,long expires)throws Exception {
        need(ownerSha!=null&&ownerSha.matches("[0-9a-f]{64}")&&runtimeConfigSha!=null
                &&runtimeConfigSha.matches("[0-9a-f]{64}")&&apkSha!=null&&apkSha.matches("[0-9a-f]{64}"),
                "exact original owner/runtime/APK SHA256 values required");
        need(targetPackage!=null&&targetPackage.matches("[A-Za-z][A-Za-z0-9_]*(\\.[A-Za-z][A-Za-z0-9_]*)+")
                &&runtimeGeneration!=null&&runtimeGeneration.matches("[A-Za-z0-9_.:-]{1,128}"),
                "original target and runtime generation required");
        need(nonce!=null&&nonce.matches("[0-9a-f]{32}")&&("probe".equals(mode)||"shadow".equals(mode)),
                "unique nonce and bounded diagnostic mode required");
        need(created>=0&&expires>created&&expires-created<=120000,"original opt-in interval must be at most 120 seconds");
        return new JSONObject().put("schema",SCHEMA)
                .put("owner_sha256",ownerSha).put("package_name",targetPackage)
                .put("runtime_generation",runtimeGeneration).put("runtime_config_sha256",runtimeConfigSha)
                .put("nonce",nonce).put("mode",mode)
                .put("cancel_mode",CANCEL_MODE).put("provider",PROVIDER).put("provider_profile",PROFILE)
                .put("native_receipt_schema",NATIVE_SCHEMA).put("native_library_sha256",JNI_SHA256)
                .put("expected_app_apk_sha256",apkSha)
                .put("created_elapsed_ms",created).put("expires_elapsed_ms",expires)
                .put("model_sha256",HcsnQnnRetireDrainReceipts.CHECKPOINT).put("edit_epoch",1)
                .put("selected_for_business",false).put("grants_action_authority",false);
    }
    public static byte[] canonical(String ownerSha,String targetPackage,String runtimeGeneration,
            String runtimeConfigSha,String nonce,String mode,String apkSha,long created,long expires)throws Exception {
        JSONObject obj=template(ownerSha,targetPackage,runtimeGeneration,runtimeConfigSha,nonce,mode,apkSha,created,expires);
        String[] keys={"schema","owner_sha256","package_name","runtime_generation","runtime_config_sha256",
                "nonce","mode","cancel_mode","provider","provider_profile","native_receipt_schema",
                "native_library_sha256","expected_app_apk_sha256","created_elapsed_ms","expires_elapsed_ms",
                "model_sha256","edit_epoch","selected_for_business","grants_action_authority"};
        StringBuilder out=new StringBuilder("{");
        for(int i=0;i<keys.length;i++){
            if(i>0)out.append(',');String key=keys[i];Object value=obj.get(key);
            out.append(JSONObject.quote(key)).append(':');
            if(value instanceof String)out.append(JSONObject.quote((String)value));
            else if(value instanceof Integer||value instanceof Long||value instanceof Boolean)out.append(value.toString());
            else throw new IllegalStateException("unexpected canonical selector field type");
        }
        return out.append('}').toString().getBytes(StandardCharsets.UTF_8);
    }
    public static HcsnRetireDrainNpuSelector parse(byte[] raw,String ownerSha,String targetPackage,
            String runtimeGeneration,String runtimeConfigSha,long nowElapsedMillis)throws Exception {
        need(raw!=null&&raw.length>0&&raw.length<=8192,"bounded original opt-in bytes required");
        JSONTokener tokens=new JSONTokener(new String(raw,StandardCharsets.UTF_8));Object parsed=tokens.nextValue();
        need(parsed instanceof JSONObject&&tokens.nextClean()==0,"one complete selector object required");
        JSONObject obj=(JSONObject)parsed;
        String nonce=text(obj,"nonce"),mode=text(obj,"mode"),apk=text(obj,"expected_app_apk_sha256");
        long created=HcsnQnnRetireDrainReceipts.integer(obj,"created_elapsed_ms"),expires=HcsnQnnRetireDrainReceipts.integer(obj,"expires_elapsed_ms");
        byte[] expected=canonical(ownerSha,targetPackage,runtimeGeneration,runtimeConfigSha,nonce,mode,apk,created,expires);
        need(Arrays.equals(raw,expected),"selector bytes do not exactly match original owner/runtime/target and diagnostic-only contract");
        need(nowElapsedMillis>=created&&nowElapsedMillis<expires,"original opt-in interval is not current");
        return new HcsnRetireDrainNpuSelector(nonce,mode,apk,created,expires);
    }
}
