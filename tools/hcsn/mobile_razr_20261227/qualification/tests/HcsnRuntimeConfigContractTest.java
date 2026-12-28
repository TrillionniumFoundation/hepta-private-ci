package org.trillionnium.hepta.local;

import java.lang.reflect.Field;
import java.lang.reflect.Modifier;
import java.util.LinkedHashMap;
import java.util.Map;

/** Run against the actual compiled candidate and unchanged 005 binary dependencies. No Android input. */
public final class HcsnRuntimeConfigContractTest {
    private static int checks;
    private static void need(boolean condition,String name){checks++;if(!condition)throw new AssertionError(name);}
    private interface Attempt{void run()throws Exception;}
    private static void refused(String name,Attempt attempt)throws Exception{
        boolean rejected=false;try{attempt.run();}catch(IllegalArgumentException|IllegalStateException expected){rejected=true;}
        need(rejected,name);
    }
    private static Map<String,Object> config(){
        Map<String,Object> map=new LinkedHashMap<String,Object>();
        map.put("schema","hepta.local-runtime.hcsn.v1");map.put("model_profile","hepta-hcsn-razr-edit1-gles");
        map.put("compute","gpu");map.put("checkpoint_sha256","cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced");
        map.put("edit_epoch",1);map.put("feature_abi","hepta.razr.hcsn.features32.v1");
        map.put("input_features",32);map.put("state_values",64);map.put("output_heads",28);map.put("worker_threads",1);
        return map;
    }
    public static void main(String[] args)throws Exception{
        LocalRuntimeConfig defaults=LocalRuntimeConfig.defaults();
        need(defaults.hcsnConfiguration(),"default HCSN admission");
        need(defaults.profile==ModelProfile.HCSN_RAZR_EDIT1,"singleton checkpoint");
        need(defaults.contextTokens==0&&defaults.threads==1,"numeric ABI has no LLM tokens");
        need("gpu".equals(defaults.compute),"GPU only");
        need(!defaults.generalAppTextToolsConfiguration()&&!defaults.nativeCalendarToolsConfiguration(),"legacy routes closed");
        need(LocalRuntimeConfig.fromFields(config()).hcsnConfiguration(),"exact serialized config");
        need(ModelProfile.named("hepta-hcsn-razr-edit1-gles")==ModelProfile.HCSN_RAZR_EDIT1,"named exact singleton");
        int retired=0;
        for(Field field:ModelProfile.class.getDeclaredFields()){
            if(field.getType()!=ModelProfile.class||!Modifier.isStatic(field.getModifiers()))continue;
            ModelProfile profile=(ModelProfile)field.get(null);
            if(profile==ModelProfile.HCSN_RAZR_EDIT1)continue;
            retired++;
            need(!profile.runtimeAdmissionAvailable,"retired metadata admission: "+profile.id);
            refused("retired named profile: "+profile.id,()->ModelProfile.named(profile.id));
            refused("retired constructor: "+profile.id,()->new LocalRuntimeConfig(profile,"gpu",0,1));
        }
        need(retired>=20,"actual retained legacy profile inventory");
        final Object[][] mutations={
            {"schema","hepta.local-runtime.v2"},{"model_profile","lfm3-1.7b-qad-q4_0"},
            {"compute","npu"},{"compute","cpu"},{"checkpoint_sha256","12faa076a795b723a6eaa44621565d45a70cd2cdd4ef26a1546f83d4f9a6df30"},
            {"edit_epoch",0},{"edit_epoch",2},{"edit_epoch",Long.valueOf(1)},
            {"feature_abi","other"},{"input_features",31},{"state_values",63},{"output_heads",27},{"worker_threads",2}
        };
        for(Object[] mutation:mutations){final Map<String,Object> changed=config();changed.put((String)mutation[0],mutation[1]);
            refused("mutation: "+mutation[0]+"="+mutation[1],()->LocalRuntimeConfig.fromFields(changed));}
        Map<String,Object> extra=config();extra.put("fallback","cpu");
        refused("unknown fallback field",()->LocalRuntimeConfig.fromFields(extra));
        Map<String,Object> missing=config();missing.remove("checkpoint_sha256");
        refused("missing pinned checkpoint",()->LocalRuntimeConfig.fromFields(missing));
        refused("text context rejected",()->new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"gpu",8192,1));
        refused("visual bypass rejected",()->new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"gpu",0,1,true));
        need(!defaults.matchesResolvedDevice("Adreno-GLES31",false,1),"legacy GPU layer receipt cannot prove HCSN readiness");
        System.out.println("{\"pass\":true,\"checks\":"+checks+",\"legacy_profiles_retired\":"+retired+",\"scope\":\"actual_config_classes_no_phone_no_GPU_execution\"}");
    }
}
