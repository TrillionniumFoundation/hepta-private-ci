package org.trillionnium.hepta.local;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.HashSet;
import java.util.Map;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuBusinessProvider;

/** Explicit internal business backend; old GPU and diagnostic settings stay separate. */
final class HcsnNpuBusinessConfig {
    static final String SCHEMA="hepta.local-runtime.hcsn-npu-business.v1";
    static final String BACKEND="Qualcomm-HTP-QNN237-FP16-retire-drain";
    static final String PROVIDER="qnn-htp-private-2.37-retire-drain";
    static final String CANCELLATION_MODE="retire-and-drain";
    static final String NATIVE_SCHEMA="hepta.hcsn-qnn-native-retire-drain.v1";
    static final String ARTIFACT_MANIFEST_SHA256="48a9ca6df5969225ec6ca889d9f3a8b6ff031c292b10345aa2617b93e1c1f653";
    private HcsnNpuBusinessConfig(){}
    private static void need(boolean ok){if(!ok)throw new IllegalArgumentException("exact HCSN NPU business configuration required");}
    static LocalRuntimeConfig decode(Map<String,?> value){
        need(value!=null&&new HashSet<String>(Arrays.asList("schema","model_profile","compute",
                "checkpoint_sha256","edit_epoch","feature_abi","input_features","state_values",
                "output_heads","worker_threads","provider","native_schema","native_library_sha256",
                "artifact_manifest_sha256","cancellation_mode")).equals(value.keySet()));
        need(SCHEMA.equals(value.get("schema"))&&ModelProfile.HCSN_RAZR_EDIT1_NPU.id.equals(value.get("model_profile"))
                &&"npu".equals(value.get("compute"))&&LocalRuntimeConfig.MODEL_SHA256.equals(value.get("checkpoint_sha256"))
                &&LocalRuntimeConfig.HCSN_FEATURE_ABI.equals(value.get("feature_abi"))
                &&Integer.valueOf(1).equals(value.get("edit_epoch"))&&Integer.valueOf(32).equals(value.get("input_features"))
                &&Integer.valueOf(64).equals(value.get("state_values"))&&Integer.valueOf(28).equals(value.get("output_heads"))
                &&Integer.valueOf(1).equals(value.get("worker_threads"))&&PROVIDER.equals(value.get("provider"))
                &&NATIVE_SCHEMA.equals(value.get("native_schema"))&&CANCELLATION_MODE.equals(value.get("cancellation_mode"))
                &&HiaCheckedRetireDrainNpuBusinessProvider.NATIVE_LIBRARY_SHA256.equals(value.get("native_library_sha256"))
                &&ARTIFACT_MANIFEST_SHA256.equals(value.get("artifact_manifest_sha256")));
        return new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1_NPU,"npu",0,1);
    }
    static byte[] encode(LocalRuntimeConfig config)throws Exception{
        need(config!=null&&config.hcsnNpuBusinessConfiguration());
        return new JSONObject().put("schema",SCHEMA).put("model_profile",config.profile.id).put("compute","npu")
                .put("checkpoint_sha256",LocalRuntimeConfig.MODEL_SHA256).put("edit_epoch",1)
                .put("feature_abi",LocalRuntimeConfig.HCSN_FEATURE_ABI).put("input_features",32)
                .put("state_values",64).put("output_heads",28).put("worker_threads",1)
                .put("provider",PROVIDER).put("native_schema",NATIVE_SCHEMA)
                .put("native_library_sha256",HiaCheckedRetireDrainNpuBusinessProvider.NATIVE_LIBRARY_SHA256)
                .put("artifact_manifest_sha256",ARTIFACT_MANIFEST_SHA256).put("cancellation_mode",CANCELLATION_MODE)
                .toString(2).getBytes(StandardCharsets.UTF_8);
    }
}
