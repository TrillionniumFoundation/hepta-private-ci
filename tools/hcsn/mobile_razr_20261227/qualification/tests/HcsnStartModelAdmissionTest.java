package org.trillionnium.hepta.local;

import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.util.Arrays;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;

/** Executes the actual production gate with actual checkpoint bytes. Does not
 * instantiate Android UI, simulate an engine identity, or grant a task lease. */
public final class HcsnStartModelAdmissionTest {
    static int checks,cases;static final JSONArray records=new JSONArray();
    interface Checked {void run()throws Exception;}
    static void check(boolean ok,String why){checks++;if(!ok)throw new AssertionError(why);}
    static void rejected(String name,Checked action)throws Exception{
        cases++;boolean refused=false;try{action.run();}catch(IllegalArgumentException|IllegalStateException expected){refused=true;}
        check(refused,name);records.put(new JSONObject().put("case",name).put("refused",true));
    }
    public static void main(String[] args)throws Exception{
        Path edited=Paths.get(args[0]),base=Paths.get(args[1]),merged=Paths.get(args[2]).toRealPath();
        byte[] bytes=Files.readAllBytes(edited);LocalRuntimeConfig config=LocalRuntimeConfig.defaults();
        check(bytes.length==16432&&LocalRuntimeConfig.MODEL_SHA256.equals(HcsnModel.hash(bytes)),"exact production asset size and SHA");
        for(Class<?> c:new Class<?>[]{GeneralAppStartModelAdmission.class,MainActivity.class,HcsnModel.class,LocalRuntimeConfig.class}){
            check(Paths.get(c.getProtectionDomain().getCodeSource().getLocation().toURI()).toRealPath().equals(merged),"actual candidate CodeSource:"+c.getName());
        }
        final int[] calls={0};
        cases++;GeneralAppStartModelAdmission.require(config,()->{calls[0]++;return HcsnModel.fromBytes(bytes,LocalRuntimeConfig.MODEL_SHA256);});
        check(calls[0]==1,"exactly one verified byte read; no legacy model path supplied");
        records.put(new JSONObject().put("case","edited_asset_without_legacy_model_file_argument").put("accepted",true)
                .put("checkpoint_sha256",LocalRuntimeConfig.MODEL_SHA256).put("bytes",bytes.length));
        rejected("null_configuration_before_read",()->GeneralAppStartModelAdmission.require(null,()->{calls[0]++;return null;}));
        check(calls[0]==1,"invalid configuration does not read a model");
        rejected("null_original_runtime_reader",()->GeneralAppStartModelAdmission.require(config,null));
        rejected("null_verified_asset",()->GeneralAppStartModelAdmission.require(config,()->null));
        byte[] baseBytes=Files.readAllBytes(base);
        rejected("valid_base_checkpoint_is_not_adopted",()->GeneralAppStartModelAdmission.require(config,
                ()->HcsnModel.fromBytes(baseBytes,HcsnModel.hash(baseBytes))));
        byte[] corrupt=bytes.clone();corrupt[100]^=1;
        rejected("corrupt_pinned_asset",()->GeneralAppStartModelAdmission.require(config,()->HcsnModel.fromBytes(corrupt,LocalRuntimeConfig.MODEL_SHA256)));
        byte[] shortBytes=Arrays.copyOf(bytes,bytes.length-1),longBytes=Arrays.copyOf(bytes,bytes.length+1);
        rejected("truncated_asset",()->GeneralAppStartModelAdmission.require(config,()->HcsnModel.fromBytes(shortBytes,LocalRuntimeConfig.MODEL_SHA256)));
        rejected("oversized_asset",()->GeneralAppStartModelAdmission.require(config,()->HcsnModel.fromBytes(longBytes,LocalRuntimeConfig.MODEL_SHA256)));
        byte[] header=bytes.clone();header[32]=31;
        rejected("different_feature_ABI",()->GeneralAppStartModelAdmission.require(config,()->HcsnModel.fromBytes(header,HcsnModel.hash(header))));
        byte[] nan=bytes.clone();nan[64]=0;nan[65]=0;nan[66]=(byte)192;nan[67]=127;
        rejected("nonfinite_coefficient",()->GeneralAppStartModelAdmission.require(config,()->HcsnModel.fromBytes(nan,HcsnModel.hash(nan))));
        final IllegalStateException retired=new IllegalStateException("test_original_runtime_retired");
        cases++;boolean same=false;try{GeneralAppStartModelAdmission.require(config,()->{calls[0]++;throw retired;});}
        catch(IllegalStateException actual){same=actual==retired;}
        check(same&&calls[0]==2,"original runtime reader refusal propagated; no second read or fallback");
        int retiredProfiles=0;
        for(Field f:ModelProfile.class.getFields())if(f.getType()==ModelProfile.class&&Modifier.isStatic(f.getModifiers())){
            ModelProfile p=(ModelProfile)f.get(null);if(p==ModelProfile.HCSN_RAZR_EDIT1)continue;
            retiredProfiles++;rejected("retired_profile:"+p.id,()->new LocalRuntimeConfig(p,"gpu",0,1));
        }
        check(retiredProfiles>20,"all declared legacy profile objects tested");
        rejected("CPU_fallback_configuration",()->new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"cpu",0,1));
        rejected("NPU_unqualified_configuration",()->new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"npu",0,1));
        System.out.println(new JSONObject().put("pass",true).put("cases",cases).put("checks",checks).put("retired_profiles",retiredProfiles)
                .put("records",records).put("scope","actual candidate admission gate and actual pinned checkpoint loader on HOST JVM")
                .put("Android_onClick_executed",false).put("real_runtime_currentness_tested",false)
                .put("GPU_initialized",false).put("phone_calls",0).put("business_success_claimed",false).toString(2));
    }
}
