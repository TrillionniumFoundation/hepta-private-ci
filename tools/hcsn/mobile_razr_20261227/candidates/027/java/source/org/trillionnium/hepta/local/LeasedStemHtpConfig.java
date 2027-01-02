package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import org.json.JSONObject;

/** Explicit 316-F64 Notes configuration for the pinned custom-FP32 HTP bank. */
final class LeasedStemHtpConfig {
    static final String SCHEMA="hepta.local-runtime.leased-stem-htp316.v1";
    static final String PROFILE="hepta-leased-stem-htp-fp32-f64-state316-notally";
    static final String BACKEND="QNN237-HTP-custom-scalar-FP32";
    static final String SDK_BUILD="v2.37.0.250724175447_124859";
    static final String ARTIFACT_SCHEMA="hepta.leased316-htp-app-artifacts.v1";
    private LeasedStemHtpConfig(){}
    static LocalRuntimeConfig decode(Map<String,?> v){
        need(v!=null&&new HashSet<String>(Arrays.asList("schema","model_profile","compute","stem_payload_sha256",
                "phone_head_sha256","phone_head_revision","feature_abi","state_abi","input_values","state_values",
                "state_scalar","original_outputs","phone_outputs","worker_threads","workflow_scope","backend",
                "sdk_build","artifact_manifest_schema","cancellation")).equals(v.keySet()));
        need(SCHEMA.equals(v.get("schema"))&&PROFILE.equals(v.get("model_profile"))&&"npu".equals(v.get("compute"))
                &&LeasedStemPhoneConfig.STEM_SHA.equals(v.get("stem_payload_sha256"))
                &&LeasedStemPhoneConfig.HEAD_SHA.equals(v.get("phone_head_sha256"))
                &&LeasedStemPhoneConfig.HEAD_REVISION.equals(v.get("phone_head_revision"))
                &&LeasedStemPhoneConfig.FEATURE_ABI.equals(v.get("feature_abi"))
                &&LeasedStemPhoneConfig.STATE_ABI.equals(v.get("state_abi"))
                &&Integer.valueOf(32).equals(v.get("input_values"))&&Integer.valueOf(316).equals(v.get("state_values"))
                &&"f64".equals(v.get("state_scalar"))&&Integer.valueOf(28).equals(v.get("original_outputs"))
                &&Integer.valueOf(28).equals(v.get("phone_outputs"))&&Integer.valueOf(1).equals(v.get("worker_threads"))
                &&"owned-notally-only".equals(v.get("workflow_scope"))&&BACKEND.equals(v.get("backend"))
                &&SDK_BUILD.equals(v.get("sdk_build"))&&ARTIFACT_SCHEMA.equals(v.get("artifact_manifest_schema"))
                &&"original-owner-retire-and-drain".equals(v.get("cancellation")));
        return new LocalRuntimeConfig(ModelProfile.HCSN_LEASED_PHONE_HTP,"npu",0,1);
    }
    static byte[] encode(LocalRuntimeConfig c)throws Exception{
        need(c!=null&&c.leasedStemHtpConfiguration());
        return new JSONObject().put("schema",SCHEMA).put("model_profile",PROFILE).put("compute","npu")
                .put("stem_payload_sha256",LeasedStemPhoneConfig.STEM_SHA)
                .put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA)
                .put("phone_head_revision",LeasedStemPhoneConfig.HEAD_REVISION)
                .put("feature_abi",LeasedStemPhoneConfig.FEATURE_ABI).put("state_abi",LeasedStemPhoneConfig.STATE_ABI)
                .put("input_values",32).put("state_values",316).put("state_scalar","f64")
                .put("original_outputs",28).put("phone_outputs",28).put("worker_threads",1)
                .put("workflow_scope","owned-notally-only").put("backend",BACKEND).put("sdk_build",SDK_BUILD)
                .put("artifact_manifest_schema",ARTIFACT_SCHEMA).put("cancellation","original-owner-retire-and-drain")
                .toString(2).getBytes(StandardCharsets.UTF_8);
    }
    private static void need(boolean ok){
        if(!ok)throw new IllegalArgumentException("exact pinned leased-stem 316 HTP Notes configuration required");
    }
}
