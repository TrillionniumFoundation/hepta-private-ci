package org.trillionnium.hepta.local;

/** One pinned numerical HCSN ABI. Legacy method signatures are retained for binary compatibility. */
public final class LocalRuntimeConfig {
    public static final String HCSN_SCHEMA="hepta.local-runtime.hcsn.v1";
    public static final String HCSN_FEATURE_ABI="hepta.razr.hcsn.features32.v1";
    public static final String MODEL_ID="local:hepta-hcsn-razr-edit1-gles";
    public static final String MODEL_FILE="hcsn-razr-edit1.weights.bin";
    public static final String MODEL_SHA256="cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced";
    public static final long MODEL_BYTES=16432L;
    public static final String RUNTIME="hcsn_gles31";
    public static final String MODE="hcsn_typed_policy";
    public static final String SDK_VERSION="hcsn-gles31-v1";
    public static final String SDK_COMMIT="a09f6a410113eea200c5d4651d1c61d8dc7e0fea";
    /** ABI metadata for retained legacy callers; HCSN has no token generation. */
    public static final int GENERATION_TOKENS=0;
    public static final int GUI_OWL_GENERAL_CONTEXT_TOKENS=4096;
    public static boolean matchesSdkVersion(Object version){return SDK_VERSION.equals(version);}
    public final String compute;
    public final ModelProfile profile;
    /** HCSN contextTokens is exactly zero, not an LLM context window. */
    public final int contextTokens,threads;
    public final boolean visualObservationOnly;
    final boolean modelOnlyQualification;

    public LocalRuntimeConfig(String compute,int contextTokens,int threads){
        this(ModelProfile.HCSN_RAZR_EDIT1,compute,contextTokens,threads,false);
    }
    public LocalRuntimeConfig(ModelProfile profile,String compute,int contextTokens,int threads){
        this(profile,compute,contextTokens,threads,false);
    }
    public LocalRuntimeConfig(ModelProfile profile,String compute,int contextTokens,int threads,
                              boolean visualObservationOnly){
        if(profile==ModelProfile.HCSN_LEASED_PHONE_HTP){
            if(!profile.runtimeAdmissionAvailable||!"npu".equals(compute)||contextTokens!=0||threads!=1||visualObservationOnly)
                throw new IllegalArgumentException("explicit leased-stem 316-F64 HTP Notes configuration required");
            this.profile=profile;this.compute=compute;this.contextTokens=contextTokens;this.threads=threads;
            this.visualObservationOnly=false;this.modelOnlyQualification=false;return;
        }
        if(profile==ModelProfile.HCSN_LEASED_PHONE){
            if(!profile.runtimeAdmissionAvailable||!"gpu".equals(compute)||contextTokens!=0||threads!=1||visualObservationOnly)
                throw new IllegalArgumentException("explicit leased-stem 316-F64 Notes configuration required");
            this.profile=profile;this.compute=compute;this.contextTokens=contextTokens;this.threads=threads;
            this.visualObservationOnly=false;this.modelOnlyQualification=false;return;
        }
        if(profile==ModelProfile.HCSN_RAZR_EDIT1_NPU){
            if(!profile.runtimeAdmissionAvailable||!"npu".equals(compute)||contextTokens!=0||threads!=1||visualObservationOnly)
                throw new IllegalArgumentException("explicit HCSN NPU retire-and-drain business profile required");
            this.profile=profile;this.compute=compute;this.contextTokens=contextTokens;this.threads=threads;
            this.visualObservationOnly=false;this.modelOnlyQualification=false;return;
        }
        if(profile!=ModelProfile.HCSN_RAZR_EDIT1||!profile.runtimeAdmissionAvailable)
            throw new IllegalArgumentException("旧 LLM 已退役；仅允许 HCSN Razr 权重编辑 1");
        if(!"gpu".equals(compute)||contextTokens!=0||threads!=1||visualObservationOnly)
            throw new IllegalArgumentException("HCSN requires explicit GPU, context_tokens=0, one owner thread and typed tools");
        this.profile=profile;this.compute=compute;this.contextTokens=contextTokens;this.threads=threads;
        this.visualObservationOnly=false;this.modelOnlyQualification=false;
    }
    static LocalRuntimeConfig modelOnlyQualification(GuiOwlModelOnlySession.Permit permit){
        throw new IllegalStateException("legacy LLM model-only qualification is retired in the HCSN build");
    }
    /** Missing saved settings select the sole embedded checkpoint. Saved legacy settings are refused. */
    public static LocalRuntimeConfig defaults(){return new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,"gpu",0,1);}
    public boolean hcsnNpuBusinessConfiguration(){
        return profile==ModelProfile.HCSN_RAZR_EDIT1_NPU&&profile.runtimeAdmissionAvailable
                &&"npu".equals(compute)&&contextTokens==0&&threads==1
                &&!visualObservationOnly&&!modelOnlyQualification;
    }
    public boolean leasedStemHtpConfiguration(){
        return profile==ModelProfile.HCSN_LEASED_PHONE_HTP&&profile.runtimeAdmissionAvailable
                &&"npu".equals(compute)&&contextTokens==0&&threads==1&&!visualObservationOnly&&!modelOnlyQualification;
    }
    public boolean leasedStemGlesConfiguration(){
        return profile==ModelProfile.HCSN_LEASED_PHONE&&profile.runtimeAdmissionAvailable
                &&"gpu".equals(compute)&&contextTokens==0&&threads==1&&!visualObservationOnly&&!modelOnlyQualification;
    }
    /** Same original typed Notes/state316 workflow, with an explicit dense backend. */
    public boolean leasedStemPhoneConfiguration(){
        return leasedStemGlesConfiguration()||leasedStemHtpConfiguration();
    }
    public boolean hcsnConfiguration(){
        if(leasedStemPhoneConfiguration())return true;
        if(hcsnNpuBusinessConfiguration())return true;
        return profile==ModelProfile.HCSN_RAZR_EDIT1&&profile.runtimeAdmissionAvailable
                &&"gpu".equals(compute)&&contextTokens==0&&threads==1
                &&!visualObservationOnly&&!modelOnlyQualification;
    }
    public boolean generalAppTextToolsConfiguration(){return false;}
    public boolean litert021TextToolsConfiguration(){return false;}
    public boolean generalGuiOwlToolsConfiguration(){return false;}
    public boolean generalSicoToolsConfiguration(){return false;}
    public boolean nativeCalendarToolsConfiguration(){return false;}
    public boolean nativeCalendarOcrOnlyConfiguration(){return false;}
    public boolean nativeCalendarPixelToolsConfiguration(){return false;}

    public static LocalRuntimeConfig fromFields(java.util.Map<String,?> value){
        if(value!=null&&LeasedStemHtpConfig.SCHEMA.equals(value.get("schema")))return LeasedStemHtpConfig.decode(value);
        if(value!=null&&LeasedStemPhoneConfig.SCHEMA.equals(value.get("schema")))return LeasedStemPhoneConfig.decode(value);
        if(value!=null&&HcsnNpuBusinessConfig.SCHEMA.equals(value.get("schema")))
            return HcsnNpuBusinessConfig.decode(value);
        if(value==null||!HCSN_SCHEMA.equals(value.get("schema")))
            throw new IllegalArgumentException("旧 LLM 配置已退役；需要显式选择 HCSN Razr GPU 配置");
        java.util.Set<String> keys=new java.util.HashSet<String>(java.util.Arrays.asList(
                "schema","model_profile","compute","checkpoint_sha256","edit_epoch","feature_abi",
                "input_features","state_values","output_heads","worker_threads"));
        if(!keys.equals(value.keySet()))throw new IllegalArgumentException("HCSN configuration fields differ");
        if(!ModelProfile.HCSN_RAZR_EDIT1.id.equals(value.get("model_profile"))
                ||!MODEL_SHA256.equals(value.get("checkpoint_sha256"))
                ||!HCSN_FEATURE_ABI.equals(value.get("feature_abi"))
                ||!Integer.valueOf(1).equals(value.get("edit_epoch"))
                ||!Integer.valueOf(32).equals(value.get("input_features"))
                ||!Integer.valueOf(64).equals(value.get("state_values"))
                ||!Integer.valueOf(28).equals(value.get("output_heads"))
                ||!Integer.valueOf(1).equals(value.get("worker_threads")))
            throw new IllegalArgumentException("HCSN checkpoint, edit epoch, feature/state/head ABI or owner thread differs");
        if(!(value.get("compute") instanceof String))throw new IllegalArgumentException("HCSN compute type differs");
        return new LocalRuntimeConfig(ModelProfile.HCSN_RAZR_EDIT1,(String)value.get("compute"),0,1);
    }
    public String expectedDevice(){return leasedStemHtpConfiguration()?LeasedStemHtpConfig.BACKEND:leasedStemGlesConfiguration()?LeasedStemPhoneConfig.BACKEND:hcsnNpuBusinessConfiguration()?HcsnNpuBusinessConfig.BACKEND:"Adreno-GLES31";}
    public boolean matchesResolvedDevice(String device,boolean warningPresent,int gpuLayers){
        // Legacy SDK layer counts cannot prove this numerical GLES backend.
        return false;
    }
}
