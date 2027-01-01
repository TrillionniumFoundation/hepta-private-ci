package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import org.json.JSONObject;

/** Explicit finite Notes profile, separate from the original numeric32/state64 ABI. */
final class LeasedStemPhoneConfig {
    static final String SCHEMA="hepta.local-runtime.leased-stem-phone.v1";
    static final String PROFILE="hepta-leased-stem-gles31-f64-state316-notally";
    static final String ARCH="hepta.leased-stem.2x64-state316-f64.v1";
    static final String FEATURE_ABI="hepta.phone-neutral32-owned-notally.v1";
    static final String STATE_ABI="hepta.leased-stem-state-owner.316f64.v1";
    static final String BACKEND="Adreno-GLES31-dense-F64-state-phone-head";
    static final String STEM_SHA="101fee84aec8868f4c41004f77f78ed385d3bb5a3ed3991c1ca101bc38107fc6";
    static final String HEAD_SHA="936d8e414eb284d1b53c3e85ef5f18238e7de266ce8da7f852c05f07970d0929";
    static final String HEAD_REVISION="masked-independent-r2";
    private LeasedStemPhoneConfig(){}
    static LocalRuntimeConfig decode(Map<String,?> v){
        need(v!=null&&new HashSet<String>(Arrays.asList("schema","model_profile","compute","stem_payload_sha256",
                "phone_head_sha256","phone_head_revision","feature_abi","state_abi","input_values","state_values",
                "state_scalar","original_outputs","phone_outputs","worker_threads","workflow_scope","backend")).equals(v.keySet()));
        need(SCHEMA.equals(v.get("schema"))&&PROFILE.equals(v.get("model_profile"))&&"gpu".equals(v.get("compute"))
                &&STEM_SHA.equals(v.get("stem_payload_sha256"))&&HEAD_SHA.equals(v.get("phone_head_sha256"))
                &&HEAD_REVISION.equals(v.get("phone_head_revision"))&&FEATURE_ABI.equals(v.get("feature_abi"))
                &&STATE_ABI.equals(v.get("state_abi"))&&Integer.valueOf(32).equals(v.get("input_values"))
                &&Integer.valueOf(316).equals(v.get("state_values"))&&"f64".equals(v.get("state_scalar"))
                &&Integer.valueOf(28).equals(v.get("original_outputs"))&&Integer.valueOf(28).equals(v.get("phone_outputs"))
                &&Integer.valueOf(1).equals(v.get("worker_threads"))&&"owned-notally-only".equals(v.get("workflow_scope"))
                &&BACKEND.equals(v.get("backend")));
        return new LocalRuntimeConfig(ModelProfile.HCSN_LEASED_PHONE,"gpu",0,1);
    }
    static byte[] encode(LocalRuntimeConfig c)throws Exception{
        need(c!=null&&c.leasedStemGlesConfiguration());
        return new JSONObject().put("schema",SCHEMA).put("model_profile",PROFILE).put("compute","gpu")
                .put("stem_payload_sha256",STEM_SHA).put("phone_head_sha256",HEAD_SHA)
                .put("phone_head_revision",HEAD_REVISION).put("feature_abi",FEATURE_ABI).put("state_abi",STATE_ABI)
                .put("input_values",32).put("state_values",316).put("state_scalar","f64")
                .put("original_outputs",28).put("phone_outputs",28).put("worker_threads",1)
                .put("workflow_scope","owned-notally-only").put("backend",BACKEND)
                .toString(2).getBytes(StandardCharsets.UTF_8);
    }
    private static void need(boolean ok){
        if(!ok)throw new IllegalArgumentException("exact separate leased-stem Notes profile required");
    }
}
