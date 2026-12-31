package org.trillionnium.hepta.local;

import android.content.Context;
import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnGpuForward;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedHcsnProvider;
import org.trillionnium.hepta.hcsn.hia.HiaTensorGate;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedNpuProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuBusinessProvider;

/** Actual GLES HCSN under the original task slot and runtime generation.
 * Numeric inference creates no Android input, window, display or network request. */
public final class HcsnLocalInferenceAdapter implements LocalInference {
    private final Context context;
    private final LocalModelEngine engine;
    private final LocalModelEngine.RuntimeGeneration runtime;
    private volatile Binding binding;
    private volatile GeneralAppHcsnNoteProposal.Request npuNotesRequest;
    private static final class Binding {
        final String taskId;
        final LocalModelEngine.TaskExternalLease lease;
        final Thread owner=Thread.currentThread();
        volatile boolean cancelled,ending;
        CurrentTask original;
        HcsnGpuForward gpu;
        HiaCheckedHcsnProvider.Bound hia;
        volatile HcsnQnnAppDiagnostic npu; // Retained original binding ABI; aliases the strict producer only.
        volatile HcsnQnnDiagnosticSelection diagnostic;
        volatile HcsnNpuBusinessSession business;
        boolean hiaInitializationAttempted,hiaLoaded;
        File directory;
        boolean initializationAttempted,closeAttempted,glCleanupKnown=true,ready;
        int forwards;
        byte[] cleanupReceipt;
        TaskCleanup finished;
        Binding(String taskId,LocalModelEngine.TaskExternalLease lease){this.taskId=taskId;this.lease=lease;}
    }
    public HcsnLocalInferenceAdapter(Context context,LocalModelEngine engine){
        if(context==null||engine==null)throw new IllegalArgumentException("context and original model engine required");
        this.context=context.getApplicationContext();this.engine=engine;runtime=engine.runtimeGeneration();
        if(runtime.source==null||!runtime.configuration().hcsnConfiguration())
            throw new IllegalStateException("HCSN requires the actual runtime generation and source snapshot");
    }
    @Override public LocalRuntimeConfig configuration(){return runtime.configuration();}
    @Override public boolean requiresObservedBinding(){return true;}
    @Override public long requestCompletionGraceMillis(){return 5000L;}
    public String modelSha256(){return ModelProfile.HCSN_RAZR_EDIT1.sha256;}
    public long editEpoch(){return HcsnRuntimeAssets.EDIT_EPOCH;}
    @Override public synchronized void beginTask(String taskId){
        TaskCleanup.requireTaskId(taskId);
        if(binding!=null||engine.runtimeGeneration()!=runtime||!configuration().hcsnConfiguration())
            throw new IllegalStateException("HCSN adapter is already bound or runtime changed");
        LocalModelEngine.TaskExternalLease lease=engine.reserveTaskExternal(taskId);
        binding=new Binding(taskId,lease);
        if(engine.runtimeGeneration()!=runtime){binding.cancelled=true;lease.cancel();
            throw new IllegalStateException("HCSN runtime changed while claiming the original slot");}
    }
    private Binding ownerBinding(){
        Binding value=binding;
        if(value==null||value.owner!=Thread.currentThread())
            throw new IllegalStateException("HCSN inference and cleanup require the original Run worker thread");
        return value;
    }
    private void current(Binding value,CurrentTask exact,long deadline)throws Exception{
        if(value!=binding||value.finished!=null||value.cancelled||value.ending||!value.lease.current()
                ||value.lease.isCancellationRequested()||engine.runtimeGeneration()!=runtime
                ||exact==null||!value.taskId.equals(exact.taskId)
                ||(value.original!=null&&value.original!=exact)||deadline<=0
                ||deadline>exact.taskDeadlineElapsedMillis||SystemClock.elapsedRealtime()>=deadline
                ||Thread.currentThread()!=value.owner)
            throw new IllegalStateException("HCSN original task, slot, runtime or deadline is no longer current");
        runtime.source.unchanged();exact.requireCurrent();
        if(value.cancelled||value.ending||value.lease.isCancellationRequested()
                ||engine.runtimeGeneration()!=runtime||SystemClock.elapsedRealtime()>=deadline)
            throw new IllegalStateException("HCSN task retired during currentness verification");
    }
    private static long nanoDeadline(long deadline){
        long nano=System.nanoTime(),elapsed=SystemClock.elapsedRealtime();
        if(deadline<=elapsed)throw new IllegalStateException("HCSN original deadline expired");
        try{return Math.addExact(nano,Math.multiplyExact(Math.subtractExact(deadline,elapsed),1000000L));}
        catch(ArithmeticException invalid){throw new IllegalArgumentException("HCSN deadline overflow",invalid);}
    }
    private File evidenceDirectory(Binding value)throws Exception{
        if(value.directory==null){
            File files=RuntimeConfigTransaction.contextFiles(context);
            File parent=MobiMindPrivateFiles.directory(new File(files,"hcsn-model-runs-v1"),false);
            value.directory=MobiMindPrivateFiles.directory(new File(parent,value.lease.generation()),true);
        }
        return value.directory;
    }
    private JSONObject identity(Binding value)throws Exception{
        if(configuration().hcsnNpuBusinessConfiguration())return npuIdentity(value);
        JSONObject out=new JSONObject().put("schema","hepta.hcsn-model-evidence.v1")
                .put("task_id",value.taskId).put("worker_generation",value.lease.generation())
                .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtime.source.sha())
                .put("model_profile",configuration().profile.id).put("model_sha256",modelSha256())
                .put("edit_epoch",editEpoch()).put("architecture",ModelProfile.HCSN_RAZR_EDIT1.architecture)
                .put("checkpoint_provenance",ModelProfile.HCSN_CHECKPOINT_PROVENANCE)
                .put("feature_abi",LocalRuntimeConfig.HCSN_FEATURE_ABI)
                .put("input_features",32).put("state_values",64).put("output_heads",28)
                .put("compute","gpu").put("backend","Adreno-GLES31")
                .put("cpu_fallback",false).put("npu_claimed",false)
                .put("process_started",false).put("created_android_window",false)
                .put("grants_action_authority",false).put("owner_thread_id",value.owner.getId());
        CurrentTask task=value.original;
        if(task!=null)out.put("owner_sha256",task.ownerSha256).put("display_id",task.displayId)
                .put("display_lease_sha256",task.displayLeaseSha256)
                .put("background_generation",task.backgroundGeneration).put("package_name",task.packageName)
                .put("original_task_deadline_elapsed_ms",task.taskDeadlineElapsedMillis);
        return out;
    }
    private static JSONArray array(float[] values)throws Exception{
        JSONArray out=new JSONArray();for(float value:values)out.put((double)value);return out;
    }
    private static JSONObject numeric(float[] input,float[] before,HcsnStep after)throws Exception{
        return new JSONObject().put("input_sha256",HcsnModel.floatHash(input))
                .put("state_before_sha256",HcsnModel.floatHash(before))
                .put("state_after_sha256",HcsnModel.floatHash(after.state))
                .put("heads_sha256",HcsnModel.floatHash(after.heads))
                .put("features",array(input)).put("state_before",array(before))
                .put("state_after",array(after.state)).put("heads",array(after.heads));
    }
    /** Keep a native linker failure inside the original Exception cleanup boundary. */
    static void loadNativeHia(File library)throws Exception {
        try {
            HiaTensorGate.load(library,HiaTensorGate.LIBRARY_SHA256,HiaTensorGate.CODE_SHA256);
        } catch(LinkageError linkage) {
            throw new IllegalStateException("native HIA linkage failed before GPU initialization",linkage);
        }
    }
    private HiaCheckedHcsnProvider.Bound bindHia(final Binding value,final CurrentTask exact) {
        return new HiaCheckedHcsnProvider.Bound(new HiaCheckedHcsnProvider.CurrentProvider() {
            public HiaCheckedHcsnProvider.RuntimeIdentity identity() {
                return new HiaCheckedHcsnProvider.RuntimeIdentity(configuration().profile.id,
                        ModelProfile.HCSN_RAZR_EDIT1.architecture,modelSha256(),editEpoch());
            }
            public String boundTaskId(){return value.taskId;}
            public void requireCurrent(long deadline)throws Exception {current(value,exact,deadline);}
            public HcsnStep forward(float[] input,float[] state,long deadline)throws Exception {
                current(value,exact,deadline);
                HcsnStep result=value.gpu.step(input,state,nanoDeadline(deadline));
                current(value,exact,deadline);return result;
            }
        },SystemClock::elapsedRealtime);
    }
    private HiaCheckedNpuProvider.CurrentTask bindNpuTask(final Binding value,final CurrentTask exact) {
        return new HiaCheckedNpuProvider.CurrentTask() {
            public HiaCheckedHcsnProvider.RuntimeIdentity parentIdentity() {
                return new HiaCheckedHcsnProvider.RuntimeIdentity(configuration().profile.id,
                        ModelProfile.HCSN_RAZR_EDIT1.architecture,modelSha256(),editEpoch());
            }
            public String boundTaskId(){return value.taskId;}
            public void requireCurrent(long deadline)throws Exception {current(value,exact,deadline);}
        };
    }
    private static JSONObject hiaEvidence(Binding value)throws Exception {
        if(value.business!=null)return value.business.hiaEvidence();
        HiaCheckedHcsnProvider.Bound gate=value.hia;
        return new JSONObject().put("schema","hepta.native-hia-tensor-provider.v1")
                .put("core_sha256",value.hiaLoaded?HiaTensorGate.CORE_SHA256:JSONObject.NULL)
                .put("library_sha256",value.hiaLoaded?HiaTensorGate.LIBRARY_SHA256:JSONObject.NULL)
                .put("loaded_code_sha256",value.hiaLoaded?HiaTensorGate.CODE_SHA256:JSONObject.NULL)
                .put("initialization_attempted",value.hiaInitializationAttempted)
                .put("loaded_code_verified",value.hiaLoaded)
                .put("attempted_gpu_forwards",gate==null?0L:gate.attemptedForwards())
                .put("input_guard_calls",gate==null?0L:gate.inputGuardCalls())
                .put("output_guard_calls",gate==null?0L:gate.outputGuardCalls())
                .put("guard_present",gate!=null).put("model_rewritten_in_hia",false)
                .put("numeric_state_committed",false).put("grants_action_authority",false);
    }
    /** Actual GPU probe state is separate from the policy transaction. */
    public void openHcsn(CurrentTask exact,long absoluteDeadlineElapsedMillis)throws Exception{
        Binding value=ownerBinding();current(value,exact,absoluteDeadlineElapsedMillis);
        if(value.ready)return;
        if(value.initializationAttempted||value.hiaInitializationAttempted)throw new IllegalStateException("failed HCSN initialization cannot be retried in this task");
        if(configuration().hcsnNpuBusinessConfiguration())requireNpuNotes(exact);
        value.original=exact;
        HcsnModel model=engine.requireHcsnModel(runtime);
        current(value,exact,absoluteDeadlineElapsedMillis);evidenceDirectory(value);
        value.hiaInitializationAttempted=true;
        loadNativeHia(new File(context.getApplicationInfo().nativeLibraryDir,"libhepta_hia_tensor.so"));
        value.hiaLoaded=true;
        current(value,exact,absoluteDeadlineElapsedMillis);
        if(configuration().hcsnNpuBusinessConfiguration()){
            openNpuBusiness(value,exact,model,absoluteDeadlineElapsedMillis);return;
        }
        value.diagnostic=HcsnQnnDiagnosticSelection.admitted(context,exact,bindNpuTask(value,exact),model,
                value.directory,identity(value),absoluteDeadlineElapsedMillis);
        value.npu=value.diagnostic==null?null:value.diagnostic.strictDiagnostic();
        current(value,exact,absoluteDeadlineElapsedMillis);
        value.initializationAttempted=true;value.glCleanupKnown=false;
        long began=SystemClock.elapsedRealtime();
        try{value.gpu=new HcsnGpuForward(model);}
        catch(HcsnGpuForward.InitializationFailure failure){
            // The frozen constructor attempts same-thread cleanup before returning this error.
            value.glCleanupKnown=failure.getSuppressed().length==0;throw failure;
        }
        current(value,exact,absoluteDeadlineElapsedMillis);
        value.hia=bindHia(value,exact);
        float[] input=new float[32];input[31]=1.0f;float[] state=HcsnModel.initialState();
        HcsnStep probe=value.hia.step(input,state,absoluteDeadlineElapsedMillis);
        current(value,exact,absoluteDeadlineElapsedMillis);
        if(value.diagnostic!=null){
            value.diagnostic.open(absoluteDeadlineElapsedMillis);
            value.diagnostic.compare(input,state,probe,absoluteDeadlineElapsedMillis,true);
            current(value,exact,absoluteDeadlineElapsedMillis);
        }
        JSONObject record=identity(value).put("stage","ready_after_actual_gpu_probe")
                .put("gl_vendor",value.gpu.vendor).put("gl_renderer",value.gpu.renderer)
                .put("gl_version",value.gpu.version).put("glsl_version",value.gpu.shadingLanguage)
                .put("gl_major",value.gpu.major).put("gl_minor",value.gpu.minor)
                .put("transition_shader_sha256",value.gpu.transitionShaderSha256)
                .put("head_shader_sha256",value.gpu.headShaderSha256)
                .put("began_elapsed_ms",began).put("ready_elapsed_ms",SystemClock.elapsedRealtime())
                .put("request_deadline_elapsed_ms",absoluteDeadlineElapsedMillis)
                .put("probe_state_committed",false).put("probe",numeric(input,state,probe))
                .put("native_hia_tensor_guard",hiaEvidence(value));
        MobiMindPrivateFiles.writeNew(new File(value.directory,"READY.json"),record.toString().getBytes(StandardCharsets.UTF_8));
        current(value,exact,absoluteDeadlineElapsedMillis);value.ready=true;
    }
    /** Returns actual GPU heads and state. Only the original workflow may commit state after effect readback. */
    public HcsnStep forwardHcsn(CurrentTask exact,float[] features32,float[] parentState64,
                               long absoluteDeadlineElapsedMillis)throws Exception{
        Binding value=ownerBinding();current(value,exact,absoluteDeadlineElapsedMillis);
        if(configuration().hcsnNpuBusinessConfiguration())return forwardNpuBusiness(value,exact,features32,parentState64,absoluteDeadlineElapsedMillis);
        if(!value.ready||value.gpu==null||value.hia==null)throw new IllegalStateException("HCSN GPU readiness has not completed");
        float[] input=features32==null?null:features32.clone(),parent=parentState64==null?null:parentState64.clone();
        HcsnModel.validateInput(input);HcsnModel.validateState(parent);long began=SystemClock.elapsedRealtime();
        HcsnStep next=value.hia.step(input,parent,absoluteDeadlineElapsedMillis);
        current(value,exact,absoluteDeadlineElapsedMillis);
        if(value.diagnostic!=null)value.diagnostic.compare(input,parent,next,absoluteDeadlineElapsedMillis,false);
        current(value,exact,absoluteDeadlineElapsedMillis);int sequence=++value.forwards;
        JSONObject record=identity(value).put("stage","gpu_forward_completed").put("sequence",sequence)
                .put("began_elapsed_ms",began).put("completed_elapsed_ms",SystemClock.elapsedRealtime())
                .put("request_deadline_elapsed_ms",absoluteDeadlineElapsedMillis)
                .put("state_committed_by_this_provider",false).put("numeric",numeric(input,parent,next))
                .put("native_hia_tensor_guard",hiaEvidence(value));
        MobiMindPrivateFiles.writeNew(new File(value.directory,String.format(Locale.ROOT,"FORWARD-%06d.json",sequence)),
                record.toString().getBytes(StandardCharsets.UTF_8));
        current(value,exact,absoluteDeadlineElapsedMillis);return new HcsnStep(next.state,next.heads,next.elapsedNanos);
    }
    @Override public void cancelTask(){
        Binding value=binding;if(value!=null){
            value.cancelled=true;value.lease.cancel();
            HcsnNpuBusinessSession business=value.business;
            if(business!=null)try{business.cancel();}
            catch(Exception failure){throw new IllegalStateException("original business NPU cancellation did not drain",failure);}
            HcsnQnnDiagnosticSelection npu=value.diagnostic;
            if(npu!=null)try{npu.cancel();}
            catch(Exception failure){throw new IllegalStateException("original App NPU cancellation did not drain",failure);}
        }
    }
    @Override public TaskCleanup endTask(){Binding value=binding;return value==null?TaskCleanup.noWorker():endTask(value.taskId);}
    @Override public TaskCleanup endTask(String expectedTaskId){
        TaskCleanup.requireTaskId(expectedTaskId);Binding value=binding;
        if(value==null)return TaskCleanup.noWorker(expectedTaskId);
        if(!value.taskId.equals(expectedTaskId))throw new IllegalStateException("HCSN cleanup belongs to another task");
        ownerBinding();if(value.finished!=null)return value.finished;value.cancelled=true;value.ending=true;
        if(configuration().hcsnNpuBusinessConfiguration())return endNpuBusiness(value);
        try{
            value.lease.endRequests();
            Exception npuCleanupFailure=null;
            if(value.diagnostic!=null)try{value.diagnostic.close();}catch(Exception failure){npuCleanupFailure=failure;}
            if(value.gpu!=null&&!value.closeAttempted){value.closeAttempted=true;value.gpu.close();value.glCleanupKnown=true;}
            if(npuCleanupFailure!=null)throw npuCleanupFailure;
            if(!value.glCleanupKnown)throw new IllegalStateException("HCSN EGL/GL cleanup remains unknown");
            if(value.cleanupReceipt==null){JSONObject completed=identity(value).put("stage","gpu_cleanup_completed")
                    .put("gl_initialization_attempted",value.initializationAttempted)
                    .put("gl_ready_observed",value.ready).put("gl_cleanup_known",true)
                    .put("forward_count",value.forwards).put("process_exit_observed",false)
                    .put("model_slot_release_permitted_by_cleanup",true)
                    .put("native_hia_tensor_guard",hiaEvidence(value))
                    .put("ended_elapsed_ms",SystemClock.elapsedRealtime());
                if(value.diagnostic!=null)completed.put("npu_diagnostic_cleanup",value.diagnostic.cleanupEvidence());
                value.cleanupReceipt=completed.toString().getBytes(StandardCharsets.UTF_8);
            }
            File receipt=new File(evidenceDirectory(value),"GPU-CLEANUP.json");
            if(MobiMindPrivateFiles.exists(receipt)){
                byte[] existing=MobiMindPrivateFiles.read(receipt,65536,true).bytes;
                if(!Arrays.equals(existing,value.cleanupReceipt))throw new IllegalStateException("HCSN cleanup receipt changed");
            }else MobiMindPrivateFiles.writeNew(receipt,value.cleanupReceipt);
            value.lease.releaseAfterTerminalPublication(true);
            value.finished=new TaskCleanup(true,false,false,null,value.lease.generation(),value.taskId,true,HcsnModel.hash(value.cleanupReceipt));
            return value.finished;
        }catch(Exception unknown){
            return new TaskCleanup(false,false,false,null,value.lease.generation(),value.taskId,false,null);
        }
    }
    private JSONObject npuIdentity(Binding value)throws Exception{
        JSONObject out=new JSONObject().put("schema","hepta.hcsn-npu-business-model-evidence.v1")
                .put("task_id",value.taskId).put("worker_generation",value.lease.generation())
                .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtime.source.sha())
                .put("model_profile",configuration().profile.id).put("model_sha256",modelSha256())
                .put("edit_epoch",editEpoch()).put("architecture",ModelProfile.HCSN_RAZR_EDIT1.architecture)
                .put("checkpoint_provenance",ModelProfile.HCSN_CHECKPOINT_PROVENANCE)
                .put("feature_abi",LocalRuntimeConfig.HCSN_FEATURE_ABI)
                .put("input_features",32).put("state_values",64).put("output_heads",28)
                .put("compute","npu").put("backend",HcsnNpuBusinessConfig.BACKEND)
                .put("cpu_fallback",false).put("npu_execution_observed",value.ready)
                .put("gpu_used",false).put("cancellation_mode","retire-and-drain")
                .put("host_selector_required",false).put("deadline_guarantees_call_return",false)
                .put("process_started",false).put("created_android_window",false)
                .put("grants_action_authority",false).put("owner_thread_id",value.owner.getId());
        CurrentTask task=value.original;
        if(task!=null)out.put("owner_sha256",task.ownerSha256).put("display_id",task.displayId)
                .put("display_lease_sha256",task.displayLeaseSha256)
                .put("background_generation",task.backgroundGeneration).put("package_name",task.packageName)
                .put("original_task_deadline_elapsed_ms",task.taskDeadlineElapsedMillis);
        return out;
    }

    /** Only the original typed Notes request enters this first business backend revision. */
    void bindNpuNotesRequest(GeneralAppHcsnNoteProposal.Request request)throws Exception{
        if(!configuration().hcsnNpuBusinessConfiguration()||request==null||request.adapter!=this
                ||request.runtime!=runtime||Thread.currentThread()!=request.thread
                ||npuNotesRequest!=null&&npuNotesRequest!=request)
            throw new IllegalStateException("exact original NPU Notes request required");
        request.requireScope();npuNotesRequest=request;
    }
    void requireNpuNotes(CurrentTask exact)throws Exception{
        GeneralAppHcsnNoteProposal.Request request=npuNotesRequest;
        if(request==null||request.originalTask!=exact||request.adapter!=this||request.runtime!=runtime)
            throw new IllegalStateException("NPU business currently requires its original typed Notes request");
        request.requireScope();
    }
    HiaCheckedRetireDrainNpuBusinessProvider.RuntimeIdentity businessIdentity(){
        if(!configuration().hcsnNpuBusinessConfiguration())throw new IllegalStateException("NPU business profile absent");
        return new HiaCheckedRetireDrainNpuBusinessProvider.RuntimeIdentity(configuration().profile.id,
                configuration().profile.architecture,modelSha256(),editEpoch(),runtime.id,runtime.source.sha());
    }
    private HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask bindBusinessTask(final Binding value,final CurrentTask exact){
        return new HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask(){
            public HiaCheckedRetireDrainNpuBusinessProvider.RuntimeIdentity runtimeIdentity(){return businessIdentity();}
            public String boundTaskId(){return value.taskId;}
            public void requireCurrent(long deadline)throws Exception{current(value,exact,deadline);requireNpuNotes(exact);}
        };
    }
    private void openNpuBusiness(Binding value,CurrentTask exact,HcsnModel model,long deadline)throws Exception{
        current(value,exact,deadline);requireNpuNotes(exact);
        if(value.gpu!=null||value.hia!=null||value.diagnostic!=null||value.npu!=null||value.business!=null)
            throw new IllegalStateException("NPU business cannot share a GPU or diagnostic owner");
        long began=SystemClock.elapsedRealtime();
        value.business=new HcsnNpuBusinessSession(context,bindBusinessTask(value,exact),model,
                exact.taskDeadlineElapsedMillis,value.directory,identity(value));
        value.initializationAttempted=true;value.business.open(deadline);current(value,exact,deadline);
        JSONObject ready=identity(value).put("stage","ready_after_actual_npu_probe")
                .put("npu_execution_observed",true).put("began_elapsed_ms",began)
                .put("ready_elapsed_ms",SystemClock.elapsedRealtime()).put("request_deadline_elapsed_ms",deadline)
                .put("probe_state_committed",false).put("npu_business",value.business.readyEvidence())
                .put("native_hia_tensor_guard",hiaEvidence(value));
        MobiMindPrivateFiles.writeNew(new File(value.directory,"READY.json"),ready.toString().getBytes(StandardCharsets.UTF_8));
        current(value,exact,deadline);value.ready=true;
    }
    private HcsnStep forwardNpuBusiness(Binding value,CurrentTask exact,float[] features,float[] state,long deadline)throws Exception{
        current(value,exact,deadline);requireNpuNotes(exact);
        if(!value.ready||value.business==null||value.gpu!=null||value.hia!=null||value.diagnostic!=null)
            throw new IllegalStateException("exclusive NPU business readiness required");
        float[] input=features==null?null:features.clone(),parent=state==null?null:state.clone();
        HcsnModel.validateInput(input);HcsnModel.validateState(parent);long began=SystemClock.elapsedRealtime();
        HcsnStep next=value.business.forward(input,parent,deadline);current(value,exact,deadline);
        JSONObject nativeRef=value.business.forwardReference(input,parent,next,deadline);int sequence=++value.forwards;
        JSONObject record=identity(value).put("stage","npu_business_forward_completed").put("sequence",sequence)
                .put("began_elapsed_ms",began).put("completed_elapsed_ms",SystemClock.elapsedRealtime())
                .put("request_deadline_elapsed_ms",deadline).put("state_committed_by_this_provider",false)
                .put("numeric",numeric(input,parent,next)).put("npu_business_forward",nativeRef)
                .put("native_hia_tensor_guard",hiaEvidence(value));
        MobiMindPrivateFiles.writeNew(new File(value.directory,String.format(Locale.ROOT,"FORWARD-%06d.json",sequence)),
                record.toString().getBytes(StandardCharsets.UTF_8));
        current(value,exact,deadline);return new HcsnStep(next.state,next.heads,next.elapsedNanos);
    }
    JSONObject npuBusinessForwardReference(CurrentTask exact,float[] features,float[] parent,HcsnStep step,long deadline)throws Exception{
        Binding value=ownerBinding();current(value,exact,deadline);requireNpuNotes(exact);
        if(!configuration().hcsnNpuBusinessConfiguration()||value.business==null)throw new IllegalStateException("NPU business result absent");
        return value.business.forwardReference(features,parent,step,deadline);
    }
    private TaskCleanup endNpuBusiness(Binding value){
        try{
            value.lease.endRequests();
            if(value.gpu!=null||value.hia!=null||value.diagnostic!=null||value.npu!=null)
                throw new IllegalStateException("foreign numerical owner prevents NPU cleanup");
            if(value.business!=null)value.business.close();
            else if(value.initializationAttempted)throw new IllegalStateException("NPU allocation owner missing");
            if(value.cleanupReceipt==null){JSONObject record=identity(value).put("stage","npu_business_cleanup_completed")
                    .put("initialization_attempted",value.initializationAttempted).put("npu_ready_observed",value.ready)
                    .put("native_cleanup_known",true).put("forward_count",value.forwards).put("gpu_forward_count",0)
                    .put("process_exit_observed",false).put("model_slot_release_permitted_by_cleanup",true)
                    .put("npu_business_cleanup",value.business==null?JSONObject.NULL:value.business.cleanupEvidence())
                    .put("native_hia_tensor_guard",hiaEvidence(value)).put("ended_elapsed_ms",SystemClock.elapsedRealtime());
                value.cleanupReceipt=record.toString().getBytes(StandardCharsets.UTF_8);
            }
            File target=new File(evidenceDirectory(value),"NPU-BUSINESS-CLEANUP.json");
            if(MobiMindPrivateFiles.exists(target)){
                if(!Arrays.equals(value.cleanupReceipt,MobiMindPrivateFiles.read(target,65536,true).bytes))
                    throw new IllegalStateException("NPU business cleanup bytes changed");
            }else MobiMindPrivateFiles.writeNew(target,value.cleanupReceipt);
            value.lease.releaseAfterTerminalPublication(true);
            value.finished=new TaskCleanup(true,false,false,null,value.lease.generation(),value.taskId,true,HcsnModel.hash(value.cleanupReceipt));
            return value.finished;
        }catch(Exception unknown){return new TaskCleanup(false,false,false,null,value.lease.generation(),value.taskId,false,null);}
    }
    @Override public Handle generate(String originalPrompt,String systemPrompt,File currentImage,
            DecisionGrammar grammar,int maximumTokens,long timeoutMillis,Callback callback){
        throw new IllegalArgumentException("HCSN has no legacy text generation API; use bound numeric proposal inference");
    }
    @Override public Handle generateBound(String originalPrompt,String systemPrompt,CurrentObservation observation,
            DecisionGrammar grammar,int maximumTokens,long timeoutMillis,Callback callback){
        throw new IllegalArgumentException("legacy LLM generation is retired; HCSN requires its original typed workflow");
    }
}
