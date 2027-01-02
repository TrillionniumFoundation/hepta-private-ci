package org.trillionnium.hepta.local;

/** Closed artifact allowlist. Names never select an arbitrary path or model family. */
public final class ModelProfile {
    /** The only admitted model in this build; legacy constants remain ABI metadata.
     * Repository/revision identify the upstream numerical research reference.
     * This 4092-coefficient checkpoint was authored and edited locally; it is not an upstream pretrained weight release. */
    public static final String HCSN_CHECKPOINT_PROVENANCE="locally-authored-and-weight-edited; no upstream pretrained checkpoint";
    public static final ModelProfile HCSN_RAZR_EDIT1=new ModelProfile(
            "hepta-hcsn-razr-edit1-gles","HCSN Razr · GPU · 权重编辑 1",
            "TrillionniumFoundation/hepta-private-ci","a09f6a410113eea200c5d4651d1c61d8dc7e0fea",
            "hcsn-razr-edit1.weights.bin",16432L,
            "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced",
            "hepta.razr.hcsn-renewal.v1",false,64L*1024*1024);
    public static final ModelProfile HCSN_RAZR_EDIT1_NPU=new ModelProfile(
            "hepta-hcsn-razr-edit1-qnn237-htp-fp16-retire-drain-business","HCSN Razr · NPU · 备忘录",
            "TrillionniumFoundation/hepta-private-ci","a09f6a410113eea200c5d4651d1c61d8dc7e0fea",
            "hcsn-razr-edit1.weights.bin",16432L,
            "cf801d92029d8d346abf6cd53b22356f80ce48cff913738292f02db0a2a1aced",
            "hepta.razr.hcsn-renewal.v1",false,256L*1024*1024);

    /** Upstream leased stem with a separate phone head, limited to Notes validation. */
    public static final ModelProfile HCSN_LEASED_PHONE=new ModelProfile(
            LeasedStemPhoneConfig.PROFILE,"HCSN 连续状态 · GPU · 备忘录验证",
            "TrillionniumFoundation/hepta-private-ci","a344ea8e4c45f4105bd9aa1bc7ac6109be872c24",
            "leased-stem-java-f64.bin",151768L,LeasedStemPhoneConfig.STEM_SHA,
            LeasedStemPhoneConfig.ARCH,false,128L*1024*1024);
    /** Same original stem/head and 316-F64 state; explicit HTP numerical backend. */
    public static final ModelProfile HCSN_LEASED_PHONE_HTP=new ModelProfile(
            LeasedStemHtpConfig.PROFILE,"HCSN 连续状态 · NPU · 备忘录验证",
            "TrillionniumFoundation/hepta-private-ci","a344ea8e4c45f4105bd9aa1bc7ac6109be872c24",
            "leased-stem-java-f64.bin",151768L,LeasedStemPhoneConfig.STEM_SHA,
            LeasedStemPhoneConfig.ARCH,false,256L*1024*1024);


    // Explicit 4096-context candidate; backend qualification is pinned at build time.
    // Explicit trials retain all task gates; backend qualification is not business qualification.
    public static final ModelProfile GEMMA4_E2B_LITERT021=new ModelProfile("gemma4-e2b-litert021-gpu-text","Gemma 4 E2B LiteRT GPU（实验）",
            "litert-community/gemma-4-E2B-it-litert-lm","ee5aff3ceb300961612fa38b314dd4ff8dfabea0",
            "gemma-4-E2B-it.litertlm",2481831936L,
            "3bbd6af6e175fec302cf1a0ebbbf13a0dd15a446215e20abec980042d9f27415","gemma4_litertlm",true);
    // Same immutable physical asset; only the explicit context/admission identity differs.
    public static final ModelProfile GEMMA4_E2B_LITERT021_2K=new ModelProfile(
            LiteRt021LowMemoryCandidate.PROFILE_ID,"Gemma 4 E2B LiteRT GPU（2K 实验）",GEMMA4_E2B_LITERT021);
    public static final String LLAMA_COMMIT="56354d960f6da37d0de1d52f3cc5254b24298423";
    public static final ModelProfile LFM3=new ModelProfile("lfm3-1.7b-qad-q4_0","LFM3-1.7B",
            "LiquidAI/LFM3-1.7B-GGUF","", "LFM3-1.7B-QAD-Q4_0.gguf",1049615680L,
            "43a7d09a0e9cba91b63eb7052488b9564569bddfd65754d2e426465e572a7452","lfm3",true,3L<<30);
    public static final ModelProfile MINICPM5=new ModelProfile("minicpm5-2b-q4_k_m","MiniCPM5-2B",
            "openbmb/MiniCPM5-2B-GGUF","2079a22f3beaa4e306449978533478fe0522f4b3","MiniCPM5-2B-Q4_K_M.gguf",1561318368L,
            "ec2d5801640099e97d8d7e8003ad4d81f336e757811f03a26173dddf386602fd","llama",true,3L<<30);
    public static final ModelProfile SPARK=new ModelProfile("spark-x2.6-4b-q4_k_m","Spark-X2.6-4B",
            "XHToken/Spark-X2.6-4B-GGUF","9d716770ac7477776de5f891f70cdf98b003a5cd","Spark-X2.6-4B-Q4_K_M.gguf",3543441312L,
            "91cb2811aebb47ac916aa619d27d4cdd7f4143106b7917accb8ead4cd7f5cbd9","spark2_5",true,5L<<30);
    // These are admission thresholds for qualification, not measured peak RAM.
    // GGUF text qualification does not admit a projector or image in this worker.
    public static final ModelProfile GEMMA4_E4B=new ModelProfile("gemma4-e4b-qat-q4_0","Gemma 4 E4B QAT",
            "google/gemma-4-E4B-it-qat-q4_0-gguf","4b4a2c1d584be7264f87aac328a1bc739ce81b6c","gemma-4-E4B_q4_0-it.gguf",5154941280L,
            "676c35070db6dbe52f93e9c864ee0fba4eddea94b9c875d9cb10daff453fbaee","gemma4",true,7L<<30);
    public static final ModelProfile GEMMA4_E2B=new ModelProfile("gemma4-e2b-qat-q4_0","Gemma 4 E2B QAT",
            "google/gemma-4-E2B-it-qat-q4_0-gguf","675cff42a74c774d6cb76f76d8eacb49b48c9b93","gemma-4-E2B_q4_0-it.gguf",3349516256L,
            "fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634","gemma4",true,5L<<30);
    // Experimental text-only candidate. The 8 GiB admission threshold is not a
    // measured peak; first device qualification is restricted to context 4096.
    public static final ModelProfile BOLT_E4B=new ModelProfile("nemotron-3.5-bolt-e4b-q4_k_m","Nemotron 3.5 Bolt E4B（实验）",
            "nvidia/NVIDIA-Nemotron-3.5-Bolt-E4B-4GB","1db54d5b12533ff1bcaa8e42cf4c667988a1f1be","Nemotron-3.5-Bolt-E4B-Q4_K_M.gguf",6180446208L,
            "c8af2b8aea10a690a1d9491db744a9446660173cb38fc489612b556615a69612","gemma4",true,8L<<30);
    // Experimental text-only MoE. This 7 GiB qualification threshold is not a
    // measured peak and does not treat active parameters as resident weight size.
    public static final ModelProfile LFM25_8B_A1B=new ModelProfile("lfm2.5-8b-a1b-q4_0","LFM2.5-8B-A1B（实验）",
            "LiquidAI/LFM2.5-8B-A1B-GGUF","49c14831707011e64d70b2ebd8462ba08d608434","LFM2.5-8B-A1B-Q4_0.gguf",4844678368L,
            "48ed1465d761311b2fd57b7fb46cf969a20b3a8281945b04e10f52bd1609e715","lfm2moe",true,7L<<30);
    // Pinned visual candidate. The original observation choice remains explicit;
    // tools are restricted to the qualified native flight route before bootstrap.
    // The language weights are distinct
    // from text LFM3 even though both use lfm3. A pinned F16 projector is required.
    // Four GiB is engineering admission headroom, not measured peak memory.
    public static final ModelProfile LFM3_VL_2B=new ModelProfile("lfm3-vl-2b-qad-q4_0","LFM3-VL 2B（视觉候选）",
            "LiquidAI/LFM3-VL-2B-GGUF","1add221a5ea6c047fcf1eaaf2d247939d7cf8849",
            "LFM3-VL-2B-QAD-Q4_0.gguf",1049615648L,
            "621c455376cb96a20891697deb9975c6fb47dd5ea98ed3ad1f3b7e8f24f0b1e6","lfm3",true,4L<<30);
    // Separate pinned projector and an observed image are required by the visual adapter.
    // This admission threshold is engineering headroom, not measured peak memory.
    // Explicit experimental visual profile. Six GiB is admission headroom,
    // not a measured peak or device qualification; no default selection changes.
    public static final ModelProfile SICO_GUI_4B=new ModelProfile("sico-gui-4b-q4_0","Sico-GUI 4B（视觉实验）",
            "bartowski/Sico-GUI-4B-GGUF","6624cc9393e036c7d9eec0fefb7b960ef28f6ba7",
            "Sico-GUI-4B-Q4_0.gguf",2634336864L,
            "5038943f1ac81f928b3a99428bff791c9549200ff920a20d4bd98b93cb67cdc4","qwen35",true,6L<<30);
    // Independent 2B General profile. 4.5 GiB is engineering admission headroom,
    // not a measured peak. The original 4B 6 GiB gate and default remain unchanged.
    public static final ModelProfile SICO_GUI_2B=new ModelProfile("sico-gui-2b-q4_k_m","Sico-GUI 2B（通用视觉候选）",
            "mradermacher/Sico-GUI-2B-GGUF","f71164168119b4504f46c244598cf29cc40407a0",
            "Sico-GUI-2B.Q4_K_M.gguf",1286904448L,
            "17c2f3b6e21f91e6ed774569f4fafff2da89bd42ac83e405afb3d276b04cd5cc","qwen35",true,9L<<29);
    // Explicit 4096-context General tools candidate with the same pinned Q4_0 language and
    // Q8 projector. 4.5 GiB is conservative cold admission headroom, not peak RAM
    // or a claim that any app task has passed. No default model is changed.
    public static final ModelProfile GUI_OWL_2B_Q8=new ModelProfile("gui-owl-1.5-2b-instruct-i1-q4_0-q8-projector","GUI-Owl 1.5 2B Q8投影（4K通用工具实验）",
            "mradermacher/GUI-Owl-1.5-2B-Instruct-i1-GGUF","ddb63f19f806cc074650c9c8adfef8e1501f9783",
            "GUI-Owl-1.5-2B-Instruct.i1-Q4_0.gguf",1056784160L,
            "8562873885a8e90ac4541340f2ceb8b95407fa223741cac63afa9c0934b39c3a","qwen3vl",true,9L<<29);
    public static final ModelProfile GUI_OWL_4B=new ModelProfile("gui-owl-1.5-4b-instruct-i1-q4_0","GUI-Owl 1.5 4B（视觉候选）",
            "mradermacher/GUI-Owl-1.5-4B-Instruct-i1-GGUF","86a5a5659edfba4f5e10efed46ac448ae3562467",
            "GUI-Owl-1.5-4B-Instruct.i1-Q4_0.gguf",2375774624L,
            "c71f372d2e2b71f173622f1966ac6a1bc60da1c2dbdd6d92534ab6f83724b8df","qwen3vl",true,6L<<30);
    // Separate exact visual profile; the existing E2B text profile is unchanged.
    // Six GiB is engineering admission headroom (text floor plus projector),
    // not a measured combined RAM peak. Current-frame and task gates still apply.
    public static final ModelProfile GEMMA4_E2B_VL=new ModelProfile("gemma4-e2b-qat-q4_0-vl","Gemma 4 E2B（视觉实验）",
            "google/gemma-4-E2B-it-qat-q4_0-gguf","675cff42a74c774d6cb76f76d8eacb49b48c9b93",
            "gemma-4-E2B_q4_0-it.gguf",3349516256L,
            "fa401b55b07ee70a54c6dae3903c783a6e65064312529ea57175cb5f8dec6634","gemma4",true,6L<<30);
    // Experimental text-only Qwen candidate. The 5 GiB admission threshold is
    // qualification headroom, not a measured peak. No projector is admitted.
    public static final ModelProfile QWEN35_4B=new ModelProfile("qwen3.5-4b-q4_0","Qwen 3.5 4B（实验）",
            "unsloth/Qwen3.5-4B-GGUF","e87f176479d0855a907a41277aca2f8ee7a09523","Qwen3.5-4B-Q4_0.gguf",2583221408L,
            "298fcb5fe7a77ccc79745ae24751560c5ac56874caff4bb39b1f2055bd72b8bb","qwen35",true,5L<<30);
    // Separate, fully pinned text-only quantization. Five GiB is the existing
    // 4B engineering admission floor, not a measured device peak or qualification.
    public static final ModelProfile QWEN35_4B_FRAQTL_V2=new ModelProfile("qwen3.5-4b-fraqtl-q4_0-v2","Qwen 3.5 4B fraQtl v2（实验）",
            "fraQtl/Qwen3.5-4B-NPU-GGUF","3e781c120242a21ad43edc86427c58bc0530fd90",
            "Qwen3.5-4B-fraQtl-Q4_0-v2.gguf",2583180384L,"b1f0dd85921d06f8e2a908ba6d1d65e1644ba3e06701812fb2bc3279e5fcaa67","qwen35",true,5L<<30);
    // Experimental 9B text-only candidate. This 8 GiB admission threshold is
    // qualification headroom, not measured peak RAM. Vision is not admitted.
    public static final ModelProfile QWEN35_9B=new ModelProfile("qwen3.5-9b-q4_0","Qwen 3.5 9B（实验）",
            "unsloth/Qwen3.5-9B-GGUF","3885219b6810b007914f3a7950a8d1b469d598a5","Qwen3.5-9B-Q4_0.gguf",5379417312L,
            "17670346b4260ddcb0173965145155885024f3c9a4a24389a3370751edbcde24","qwen35",true,8L<<30);
    // Experimental text candidates; RAM gates are not measured peaks or qualification.
    public static final ModelProfile BONSAI2_9B=new ModelProfile("bonsai2-9b-q2_0","Bonsai 2 9B（实验）",
            "prism-ml/Ternary-Bonsai-2-9B-gguf","82265ccc78ddaac4700286a35e9badcc32376dd9","Ternary-Bonsai-2-9B-Q2_0.gguf",2556640128L,
            "1f884aa56aacd2bbbb2e4b7abaead2b1102b74a9c75a23fc33dab916813a384d","qwen35",true,6L<<30);
    public static final ModelProfile ORVENA4B=new ModelProfile("orvena-4b-q4_k_m","Orvena 4B（实验）",
            "mradermacher/Orvena-4B-GGUF","a2f0300d9c43ee0911610d791ec3bfd302aafa6c","Orvena-4B.Q4_K_M.gguf",2783447904L,
            "c5d6df6e9a0828fa3068dfc6f6ca2ff6c4d950adc7e60e4b7202ece61595aa57","qwen35",true,5L<<30);
    // Experimental text-only candidate; the first device qualification plan
    // uses context 4096. The 6 GiB admission threshold is not a measured peak.
    public static final ModelProfile NANBEIGE42_3B=new ModelProfile("nanbeige4.2-3b-q4_k_m","Nanbeige4.2 3B（实验）",
            "bartowski/Nanbeige_Nanbeige4.2-3B-GGUF","210b0d6d6c1046044c7ea9d16c9ce3b5716ec2d2","Nanbeige_Nanbeige4.2-3B-Q4_K_M.gguf",2684023968L,
            "b92d2e35c9876b0c4bc671996360204f4149d0546c23d5954d5eb3b106c81f24","nanbeige",true,6L<<30);
    // Flash-streamed text-only candidate. Full trained top-k is retained; 5 GiB
    // is launch headroom and does not represent total RAM or a measured peak.
    public static final ModelProfile MOBI047_35B=new ModelProfile("minicpm47-35b-a3b-mobi047","MiniCPM-V 4.7 35B-A3B（专家流式实验）",
            "fengerhu1/MiniCPM-V-4.7-35B-A3B-gguf-hexagon","f125f5a71552e70ccc2d5b0061f77f311bee70c5",
            "minicpm47-les-hexagon.gguf",1662732800L,
            "a1e700ae07b0d46ccf06b3fc65da503ef3adaeaa149b741a3da04fb48d8f2f83","qwen35moe",true,5L<<30);
    // This fixed 054 text candidate requires its task-bound worker and full model bundle.
    // The admission floor is engineering headroom, not a measured device RAM peak.
    public static final ModelProfile QWEN4_Q3_V2=new ModelProfile(
            org.trillionnium.hepta.mobi048.Qwen4CompactV2Pins.PROFILE,"Qwen4 35B-A3B Q3 Compact v2（文本实验）",
            org.trillionnium.hepta.mobi048.Qwen4CompactV2Pins.REPOSITORY,
            org.trillionnium.hepta.mobi048.Qwen4CompactV2Pins.REVISION,"qwen4-les-hexagon.gguf",
            org.trillionnium.hepta.mobi048.Qwen4CompactV2Pins.MODEL_BYTES,
            org.trillionnium.hepta.mobi048.Qwen4CompactV2Pins.MODEL_SHA,"qwen4exp",true,8421225472L);
    // Independent pending identity; neither dense2B nor MiniCPM4.7 is rebound.
    public static final ModelProfile MINICPM5_MOE_15B_Q3_COMPACT=new ModelProfile(
            Mini5MoeModelDescriptor.MODEL_ID,"MiniCPM5 15B-A2.5B（候选）",Mini5MoePins.ADMISSION_AVAILABLE_BYTES);
    public final String id,displayName,repository,revision,fileName,sha256,architecture;
    public final long bytes,minimumAvailableBytes;
    public final boolean exactTokenizationRequired;
    public final boolean runtimeAdmissionAvailable;
    private ModelProfile(String id,String displayName,String repository,String revision,String fileName,long bytes,
                         String sha256,String architecture,boolean exact,long minimumAvailableBytes){
        this.id=id;this.displayName=displayName;this.repository=repository;this.revision=revision;
        this.fileName=fileName;this.bytes=bytes;this.sha256=sha256;this.architecture=architecture;
        this.exactTokenizationRequired=exact;this.minimumAvailableBytes=minimumAvailableBytes;this.runtimeAdmissionAvailable="hepta.razr.hcsn-renewal.v1".equals(architecture)||LeasedStemPhoneConfig.ARCH.equals(architecture);
    }
    /** Explicit LiteRT candidate. Backend admission and its engineering memory floor
     * are bound to the reviewed integrated-device qualification for this build. */
    private ModelProfile(String id,String displayName,String repository,String revision,String fileName,long bytes,
                         String sha256,String architecture,boolean exact){
        this.id=id;this.displayName=displayName;this.repository=repository;this.revision=revision;
        this.fileName=fileName;this.bytes=bytes;this.sha256=sha256;this.architecture=architecture;
        this.exactTokenizationRequired=exact;this.minimumAvailableBytes=LiteRt021GeneralCandidate.MINIMUM_AVAILABLE_BYTES;
        this.runtimeAdmissionAvailable=false;
    }
    /** A closed second configuration of the existing LiteRT asset, never a new import pin. */
    private ModelProfile(String id,String displayName,ModelProfile artifact){
        if(artifact!=GEMMA4_E2B_LITERT021||!LiteRt021LowMemoryCandidate.PROFILE_ID.equals(id))
            throw new IllegalArgumentException("fixed shared LiteRT artifact required");
        this.id=id;this.displayName=displayName;this.repository=artifact.repository;this.revision=artifact.revision;
        this.fileName=artifact.fileName;this.bytes=artifact.bytes;this.sha256=artifact.sha256;this.architecture=artifact.architecture;
        this.exactTokenizationRequired=artifact.exactTokenizationRequired;
        this.minimumAvailableBytes=LiteRt021LowMemoryCandidate.MINIMUM_AVAILABLE_BYTES;
        this.runtimeAdmissionAvailable=false;
    }
    private ModelProfile(String id,String displayName,long floor){
        if(!Mini5MoeModelDescriptor.MODEL_ID.equals(id)||floor!=Mini5MoePins.ADMISSION_AVAILABLE_BYTES)
            throw new IllegalArgumentException("only the fixed independent Mini5 candidate is allowed");
        this.id=id;this.displayName=displayName;this.repository=Mini5MoeModelDescriptor.REPOSITORY;
        this.revision=Mini5MoeModelDescriptor.MODEL_REVISION;this.fileName=Mini5MoeModelDescriptor.BASE_FILE;
        this.bytes=Mini5MoeModelDescriptor.BASE_BYTES;this.sha256=Mini5MoeModelDescriptor.BASE_SHA256;
        this.architecture=Mini5MoeModelDescriptor.ARCH;this.exactTokenizationRequired=true;
        this.minimumAvailableBytes=floor;this.runtimeAdmissionAvailable=false;
    }
    public static ModelProfile named(String id){
        if(HCSN_RAZR_EDIT1.id.equals(id))return HCSN_RAZR_EDIT1;
        if(HCSN_RAZR_EDIT1_NPU.id.equals(id))return HCSN_RAZR_EDIT1_NPU;
        if(HCSN_LEASED_PHONE.id.equals(id))return HCSN_LEASED_PHONE;
        if(HCSN_LEASED_PHONE_HTP.id.equals(id))return HCSN_LEASED_PHONE_HTP;
        throw new IllegalArgumentException("旧 LLM 已退役；仅允许内置 HCSN Razr GPU 或 NPU 配置");
    }
    public boolean hcsnRazr(){return this==HCSN_RAZR_EDIT1||this==HCSN_RAZR_EDIT1_NPU||this==HCSN_LEASED_PHONE||this==HCSN_LEASED_PHONE_HTP;}
    public boolean litert021(){return this==GEMMA4_E2B_LITERT021||this==GEMMA4_E2B_LITERT021_2K;}
    public int litert021ContextTokens(){
        if(this==GEMMA4_E2B_LITERT021)return LiteRt021GeneralCandidate.CONTEXT_TOKENS;
        if(this==GEMMA4_E2B_LITERT021_2K)return LiteRt021LowMemoryCandidate.CONTEXT_TOKENS;
        throw new IllegalArgumentException("fixed LiteRT profile required");
    }
    public boolean mobi047(){return this==MOBI047_35B;}
    public boolean mini5Moe(){return this==MINICPM5_MOE_15B_Q3_COMPACT;}
    public boolean qwen4CompactV2(){return this==QWEN4_Q3_V2;}
    public boolean visual(){return this==GUI_OWL_2B_Q8||this==GUI_OWL_4B||this==LFM3_VL_2B||this==GEMMA4_E2B_VL||this==SICO_GUI_4B||this==SICO_GUI_2B;}
    /** Closed private directories; a profile ID never becomes a filesystem path. */
    public String visualDirectory(){
        if(this==SICO_GUI_4B)return "sico-gui-model";
        if(this==SICO_GUI_2B)return "sico-gui-2b-model";
        if(this==GUI_OWL_4B)return "gui-owl-model";
        if(this==GUI_OWL_2B_Q8)return "gui-owl-2b-q8-model";
        if(this==GEMMA4_E2B_VL)return "gemma4-e2b-vl-model";
        if(this==LFM3_VL_2B)return "lfm3-vl-model";
        throw new IllegalArgumentException("text profile has no visual model directory");
    }
}
