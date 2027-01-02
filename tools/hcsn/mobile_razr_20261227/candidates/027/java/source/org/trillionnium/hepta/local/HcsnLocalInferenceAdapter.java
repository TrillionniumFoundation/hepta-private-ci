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
import org.trillionnium.hepta.hcsn.renewal.LeasedStemPhoneGlesMixed;
import org.trillionnium.hepta.hcsn.renewal.LeasedStemHtpDense;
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
    private volatile GeneralAppHcsnNoteProposal.Request leasedNotesRequest;
    private static final class Binding {
        final String taskId;
        final LocalModelEngine.TaskExternalLease lease;
        final Thread owner=Thread.currentThread();
        volatile boolean cancelled,ending;
        CurrentTask original;
        HcsnGpuForward gpu;
        LeasedStemPhoneGlesMixed leasedBackend;
        volatile LeasedStemHtpDense htpHolder;
        HcsnQnnAppArtifacts.LeasedHtpProcessLease htpProcessLease;
        LeasedStemHtpArtifacts htpArtifacts;
        String htpRuntimeBindingSha,htpCleanupFailure;
        GeneralAppHtpOwnerLoop.Ticket htpOwnerRetirement;
        LocalModelEngine.RetainedTaskReconciliation htpReconciliation;
        volatile GeneralAppLeasedStemState leasedOwner;
        LeasedStemHiaGate leasedGate;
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
    public String modelSha256(){return configuration().leasedStemPhoneConfiguration()?LeasedStemPhoneConfig.STEM_SHA:ModelProfile.HCSN_RAZR_EDIT1.sha256;}
    public long editEpoch(){return configuration().leasedStemPhoneConfiguration()?0L:HcsnRuntimeAssets.EDIT_EPOCH;}
    @Override public synchronized void beginTask(String taskId){
        TaskCleanup.requireTaskId(taskId);
        if(binding!=null||engine.runtimeGeneration()!=runtime||!configuration().hcsnConfiguration())
            throw new IllegalStateException("HCSN adapter is already bound or runtime changed");
        GeneralAppHtpOwnerLoop.Ticket ownerRetirement=null;
        if(configuration().leasedStemHtpConfiguration()){
            GeneralAppHtpOwnerLoop.requireOwnerScope();
            ownerRetirement=GeneralAppHtpOwnerLoop.attach(taskId,()->endTask(taskId).cleanupKnown);
        }
        LocalModelEngine.TaskExternalLease lease=engine.reserveTaskExternal(taskId);
        Binding value=new Binding(taskId,lease);value.htpOwnerRetirement=ownerRetirement;binding=value;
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
        if(configuration().leasedStemPhoneConfiguration())return leasedIdentity(value);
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
        if(configuration().leasedStemPhoneConfiguration()){
            openLeased(value,exact,absoluteDeadlineElapsedMillis);return;
        }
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
        if(configuration().leasedStemPhoneConfiguration())
            throw new IllegalStateException("316-F64 owner cannot execute or project through the legacy 64-F32 API");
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
            LeasedStemHtpDense htp=value.htpHolder;if(htp!=null)htp.requestRetirement();
            GeneralAppLeasedStemState leased=value.leasedOwner;if(leased!=null)leased.requestRetirement();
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
        if(configuration().leasedStemHtpConfiguration()){
            TaskCleanup completed=endLeasedHtp(value);
            retainLeasedHtpOwner(value,completed);return completed;
        }
        if(configuration().leasedStemPhoneConfiguration())return endLeased(value);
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

    /** This live original Request is the only authority admitted by the new state owner. */
    void bindLeasedNotesRequest(GeneralAppHcsnNoteProposal.Request request)throws Exception{
        if(!configuration().leasedStemPhoneConfiguration()||request==null||request.adapter!=this
                ||request.runtime!=runtime||Thread.currentThread()!=request.thread
                ||leasedNotesRequest!=null&&leasedNotesRequest!=request)
            throw new IllegalStateException("exact original leased Notes request required");
        request.requireScope();leasedNotesRequest=request;
    }
    void requireLeasedCurrent(GeneralAppHcsnNoteProposal.Request request,long deadline)throws Exception{
        if(!configuration().leasedStemPhoneConfiguration()||request==null||request!=leasedNotesRequest
                ||request.adapter!=this||request.runtime!=runtime)
            throw new IllegalStateException("original leased Notes task binding changed");
        current(ownerBinding(),request.originalTask,deadline);
    }
    private void openLeased(Binding value,CurrentTask exact,long deadline)throws Exception{
        GeneralAppHcsnNoteProposal.Request request=leasedNotesRequest;
        if(request==null||request.originalTask!=exact||value.gpu!=null||value.hia!=null
                ||value.business!=null||value.diagnostic!=null||value.leasedBackend!=null||value.leasedOwner!=null)
            throw new IllegalStateException("distinct original leased Notes binding required");
        requireLeasedCurrent(request,deadline);evidenceDirectory(value);
        if(configuration().leasedStemHtpConfiguration()){openLeasedHtp(value,exact,request,deadline);return;}
        byte[] stem=LeasedStemPhoneAssets.stem(context),head=LeasedStemPhoneAssets.head(context);
        current(value,exact,deadline);
        value.hiaInitializationAttempted=true;
        value.leasedGate=LeasedStemHiaGate.open(new File(context.getApplicationInfo().nativeLibraryDir,"libhepta_hia_leased316.so"));
        value.hiaLoaded=true;current(value,exact,deadline);
        value.initializationAttempted=true;value.glCleanupKnown=false;
        value.leasedBackend=LeasedStemPhoneGlesMixed.loadShared(stem,LeasedStemPhoneConfig.STEM_SHA,head,
                LeasedStemPhoneConfig.HEAD_SHA,HcsnGpuForward.class,nanoDeadline(deadline));
        current(value,exact,deadline);
        value.leasedOwner=GeneralAppLeasedStemState.attach(exact,request.began,value.leasedBackend,GeneralAppHcsnNoteAuthority.bind(request),value.leasedGate);
        request.attachLeasedOwner(value.leasedOwner);
        current(value,exact,deadline);
        JSONObject ready=leasedIdentity(value).put("stage","ready_after_actual_shared_backend_initialization")
                .put("actual_dense_driver",value.leasedBackend.kernelDiagnostics())
                .put("ready_elapsed_ms",SystemClock.elapsedRealtime()).put("request_deadline_elapsed_ms",deadline)
                .put("numeric_probe_claimed",false).put("numeric_state_committed",false);
        MobiMindPrivateFiles.writeNew(new File(value.directory,"LEASED-READY.json"),ready.toString().getBytes(StandardCharsets.UTF_8));
        current(value,exact,deadline);value.ready=true;
    }
    private HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask bindBusinessTask(final Binding value,final CurrentTask exact){
        return new HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask(){
            public HiaCheckedRetireDrainNpuBusinessProvider.RuntimeIdentity runtimeIdentity(){return businessIdentity();}
            public String boundTaskId(){return value.taskId;}
            public void requireCurrent(long deadline)throws Exception{current(value,exact,deadline);requireNpuNotes(exact);}
        };
    }
    private LeasedStemHtpDense.TaskScope bindLeasedHtp(final Binding value,final CurrentTask exact){
        return new LeasedStemHtpDense.TaskScope(){
            public String taskId(){return value.taskId;}
            public String workerGeneration(){return value.lease.generation();}
            public String runtimeBindingSha256(){
                if(value.htpRuntimeBindingSha==null)throw new IllegalStateException("HTP artifact/runtime binding is not complete");
                return value.htpRuntimeBindingSha;
            }
            public long taskDeadlineElapsedMillis(){return exact.taskDeadlineElapsedMillis;}
            public void requireCurrent(long deadline)throws Exception{
                current(value,exact,deadline);
                if(value.htpProcessLease==null)throw new IllegalStateException("original HTP process lease absent");
                value.htpProcessLease.requireActive(value.lease);
                if(value.htpArtifacts!=null)value.htpArtifacts.unchanged();
                current(value,exact,deadline);
            }
        };
    }
    /** Exact native bytes are journaled by owner/control workers under the original task. */
    private void recordLeasedHtp(Binding value,String operation,long sequence,String raw)throws Exception{
        if(!Arrays.asList("open","begin_event","dense","retire","close").contains(operation)
                ||sequence<=0||raw==null)throw new IllegalStateException("actual native receipt identity required");
        byte[] bytes=raw.getBytes(StandardCharsets.UTF_8);
        if(bytes.length>65536)throw new IllegalStateException("bounded original native receipt required");
        synchronized(value){
            if(value!=binding||value.directory==null||value.finished!=null||!value.lease.current())
                throw new IllegalStateException("original model slot must retain native receipt publication");
            File destination=new File(value.directory,String.format(Locale.ROOT,"HTP-%012d-%s.json",sequence,operation));
            if(MobiMindPrivateFiles.exists(destination)){
                if(!Arrays.equals(MobiMindPrivateFiles.read(destination,65536,true).bytes,bytes))
                    throw new IllegalStateException("native receipt bytes changed");
            }else MobiMindPrivateFiles.writeNew(destination,bytes);
        }
    }
    private void openLeasedHtp(Binding value,CurrentTask exact,
            GeneralAppHcsnNoteProposal.Request request,long deadline)throws Exception{
        current(value,exact,deadline);
        if(value.htpHolder!=null||value.htpProcessLease!=null||value.htpArtifacts!=null)
            throw new IllegalStateException("one original HTP initialization attempt");
        value.initializationAttempted=true;
        // The actual original model slot is held before artifact loading and partial native open.
        value.htpProcessLease=HcsnQnnAppArtifacts.claimLeasedHtp(value.lease);
        LeasedStemHtpDense.TaskScope scope=bindLeasedHtp(value,exact);
        value.htpArtifacts=LeasedStemHtpArtifacts.prepare(context,scope,deadline);
        LeasedStemHtpArtifacts artifacts=value.htpArtifacts;
        JSONObject bindingIdentity=new JSONObject().put("schema","hepta.leased316-htp-runtime-binding.v1")
                .put("task_id",value.taskId).put("worker_generation",value.lease.generation())
                .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtime.source.sha())
                .put("owner_sha256",exact.ownerSha256).put("display_lease_sha256",exact.displayLeaseSha256)
                .put("display_id",exact.displayId).put("background_generation",exact.backgroundGeneration)
                .put("target_package",exact.packageName).put("original_task_deadline_elapsed_ms",exact.taskDeadlineElapsedMillis)
                .put("model_profile",configuration().profile.id).put("stem_sha256",LeasedStemPhoneConfig.STEM_SHA)
                .put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA).put("backend",LeasedStemHtpConfig.BACKEND)
                .put("sdk_build",LeasedStemHtpConfig.SDK_BUILD).put("apk_sha256",artifacts.apkSha256)
                .put("jni_sha256",artifacts.jniSha256).put("artifact_manifest_sha256",artifacts.manifestSha256)
                .put("process_name",artifacts.processName).put("app_uid",artifacts.uid).put("owner_pid",artifacts.pid)
                .put("owner_tid",android.os.Process.myTid()).put("owner_thread_id",value.owner.getId())
                .put("grants_action_authority",false).put("cleanup_authority",false);
        byte[] bindingBytes=bindingIdentity.toString().getBytes(StandardCharsets.UTF_8);
        value.htpRuntimeBindingSha=HcsnModel.hash(bindingBytes);
        MobiMindPrivateFiles.writeNew(new File(value.directory,"HTP-RUNTIME-BINDING.json"),bindingBytes);
        scope.requireCurrent(deadline);
        HcsnQnnAppArtifacts.loadLeasedHtpJni(value.htpProcessLease,value.lease,artifacts);
        byte[] stem=LeasedStemPhoneAssets.stem(context),head=LeasedStemPhoneAssets.head(context);
        scope.requireCurrent(deadline);
        value.htpHolder=new LeasedStemHtpDense(scope,artifacts.nativeDirectory.getAbsolutePath(),
                artifacts.dspDirectory.getAbsolutePath(),artifacts.jniSha256,artifacts.manifestSha256,
                (operation,sequence,raw)->recordLeasedHtp(value,operation,sequence,raw));
        value.htpProcessLease.attach(value.lease,value.htpHolder);
        value.hiaInitializationAttempted=true;
        value.leasedGate=LeasedStemHiaGate.open(new File(context.getApplicationInfo().nativeLibraryDir,"libhepta_hia_leased316.so"));
        value.hiaLoaded=true;scope.requireCurrent(deadline);
        try{
            value.leasedBackend=LeasedStemPhoneGlesMixed.loadHtp(stem,LeasedStemPhoneConfig.STEM_SHA,head,
                    LeasedStemPhoneConfig.HEAD_SHA,value.htpHolder,nanoDeadline(deadline),deadline);
        }catch(LinkageError failure){
            throw new IllegalStateException("HTP316 native entry failed with original holder retained",failure);
        }
        scope.requireCurrent(deadline);
        value.leasedOwner=GeneralAppLeasedStemState.attach(exact,request.began,value.leasedBackend,
                GeneralAppHcsnNoteAuthority.bind(request),value.leasedGate);
        request.attachLeasedOwner(value.leasedOwner);scope.requireCurrent(deadline);
        JSONObject ready=leasedIdentity(value).put("stage","ready_after_actual_htp_affine_and_original_hia")
                .put("ready_elapsed_ms",SystemClock.elapsedRealtime()).put("request_deadline_elapsed_ms",deadline)
                .put("readiness_is_business_success",false).put("numeric_state_committed",false);
        MobiMindPrivateFiles.writeNew(new File(value.directory,"LEASED-HTP-READY.json"),ready.toString().getBytes(StandardCharsets.UTF_8));
        scope.requireCurrent(deadline);value.ready=true;
    }
    private void retainLeasedHtpOwner(final Binding value,TaskCleanup completed){
        final GeneralAppHtpOwnerLoop.Ticket retained=value.htpOwnerRetirement;
        if(retained==null||value.owner!=Thread.currentThread()||value!=binding)
            throw new IllegalStateException("original HTP owner loop was not retained before allocation");
        retained.noteCleanupResult(completed.cleanupKnown);
        if(completed.cleanupKnown)return;
        if(value.htpReconciliation==null)value.htpReconciliation=new LocalModelEngine.RetainedTaskReconciliation(){
            @Override public long windowNanos(){return java.util.concurrent.TimeUnit.SECONDS.toNanos(5);}
            @Override public void reconcile(long submittedNanos,long deadlineNanos){
                if(value!=binding||!value.cancelled||!value.ending||value.finished!=null
                        ||!value.lease.isCancellationRequested()
                        ||!value.lease.retainedInProcessOwnerCurrent(retained,this))return;
                // This engine executor only signals and waits for the original
                // GeneralApp worker; it never invokes a holder/native close.
                retained.requestReconciliation(submittedNanos,deadlineNanos);
            }
        };
        value.lease.retainInProcessOwnerForUserReconciliation(retained,value.htpReconciliation);
    }

    private TaskCleanup endLeasedHtp(Binding value){
        try{
            value.lease.endRequests();value.closeAttempted=true;
            // Construction may have failed before the model/owner existed. The Binding
            // still holds the actual allocation holder and its original process lease.
            if(value.leasedOwner!=null)value.leasedOwner.close();
            else if(value.leasedBackend!=null)value.leasedBackend.close();
            else if(value.htpHolder!=null)value.htpHolder.close();
            if((value.htpHolder!=null&&!value.htpHolder.cleanupKnown())
                    ||(value.leasedBackend!=null&&!value.leasedBackend.cleanupKnown())
                    ||(value.leasedOwner!=null&&!value.leasedOwner.cleanupKnown()))
                throw new IllegalStateException("HTP316 native cleanup remains unknown; original slot retained");
            if(value.htpProcessLease==null&&value.htpHolder!=null)
                throw new IllegalStateException("partial native holder lost its original process lease");
            if(value.cleanupReceipt==null)
                value.cleanupReceipt=leasedIdentity(value).put("stage","htp_owned_cleanup_completed")
                        .put("initialization_attempted",value.initializationAttempted).put("ready_observed",value.ready)
                        .put("native_cleanup_known",true).put("process_exit_observed",false)
                        .put("model_slot_release_permitted_by_cleanup",true)
                        .put("ended_elapsed_ms",SystemClock.elapsedRealtime()).toString().getBytes(StandardCharsets.UTF_8);
            File receipt=new File(evidenceDirectory(value),"LEASED-HTP-CLEANUP.json");
            if(MobiMindPrivateFiles.exists(receipt)){
                if(!Arrays.equals(MobiMindPrivateFiles.read(receipt,65536,true).bytes,value.cleanupReceipt))
                    throw new IllegalStateException("HTP cleanup terminal changed");
            }else MobiMindPrivateFiles.writeNew(receipt,value.cleanupReceipt);
            if(value.htpProcessLease!=null)value.htpProcessLease.releaseAfterKnownCleanup(value.lease);
            value.lease.releaseAfterTerminalPublication(true);
            value.finished=new TaskCleanup(true,false,false,null,value.lease.generation(),value.taskId,true,HcsnModel.hash(value.cleanupReceipt));
            return value.finished;
        }catch(Exception failure){
            value.htpCleanupFailure=failure.getClass().getName()+": "+String.valueOf(failure.getMessage());
            return new TaskCleanup(false,false,false,null,value.lease.generation(),value.taskId,false,null);
        }
    }

    private JSONObject leasedIdentity(Binding value)throws Exception{
        final boolean htp=configuration().leasedStemHtpConfiguration();
        JSONObject out=new JSONObject().put("schema",htp?"hepta.leased-stem-htp-owned-model-evidence.v1":"hepta.leased-stem-owned-model-evidence.v2")
                .put("task_id",value.taskId).put("worker_generation",value.lease.generation())
                .put("runtime_generation",runtime.id).put("runtime_config_sha256",runtime.source.sha())
                .put("model_profile",configuration().profile.id).put("architecture",LeasedStemPhoneConfig.ARCH)
                .put("stem_sha256",LeasedStemPhoneConfig.STEM_SHA).put("phone_head_sha256",LeasedStemPhoneConfig.HEAD_SHA)
                .put("feature_abi",LeasedStemPhoneConfig.FEATURE_ABI).put("state_abi",LeasedStemPhoneConfig.STATE_ABI)
                .put("input_features",32).put("state_values",316).put("state_scalar","f64")
                .put("original_output_heads",28).put("independent_phone_output_heads",28)
                .put("compute",htp?"npu":"gpu").put("backend",htp?LeasedStemHtpConfig.BACKEND:LeasedStemPhoneConfig.BACKEND)
                .put("dense_scalar","f32").put("state_arithmetic","Java StrictMath f64")
                .put("cpu_dense_fallback",false).put("npu_configuration_selected",htp).put("legacy_state64_used",false)
                .put("hardware_precision_observed",false).put("deadline_guarantees_call_return",false)
                .put("external_model_used",false).put("old_llm_used",false)
                .put("process_started",false).put("created_android_window",false).put("grants_action_authority",false)
                .put("owner_thread_id",value.owner.getId()).put("hia316_loaded",value.hiaLoaded)
                .put("hia316_library_sha256",value.hiaLoaded?LeasedStemHiaGate.LIBRARY_SHA:JSONObject.NULL)
                .put("hia316_code_sha256",value.hiaLoaded?LeasedStemHiaGate.CODE_SHA:JSONObject.NULL);
        if(value.original!=null)out.put("owner_sha256",value.original.ownerSha256).put("display_id",value.original.displayId)
                .put("display_lease_sha256",value.original.displayLeaseSha256)
                .put("background_generation",value.original.backgroundGeneration).put("package_name",value.original.packageName)
                .put("original_task_deadline_elapsed_ms",value.original.taskDeadlineElapsedMillis);
        if(value.leasedOwner!=null)out.put("runtime_profile",value.leasedOwner.runtimeProfile())
                .put("model_id",value.leasedOwner.modelId())
                .put(htp?"actual_htp_model_forwards":"actual_gpu_forward_calls",value.leasedOwner.forwardCount())
                .put("effect_commits",value.leasedOwner.commitCount()).put("state_sha256",value.leasedOwner.stateSha())
                .put("state_cursor",value.leasedOwner.cursor());
        if(value.leasedGate!=null){
            JSONArray calls=new JSONArray();for(long count:value.leasedGate.calls())calls.put(count);
            out.put("hia316_numeric_guard_calls",calls);
        }
        if(value.leasedBackend!=null)out.put("actual_dense_driver",value.leasedBackend.kernelDiagnostics());
        if(htp){
            out.put("runtime_binding_sha256",value.htpRuntimeBindingSha==null?JSONObject.NULL:value.htpRuntimeBindingSha)
                    .put("last_cleanup_error",value.htpCleanupFailure==null?JSONObject.NULL:value.htpCleanupFailure)
                    .put("native_receipt_journal","HTP-<native-call-sequence>-<operation>.json")
                    .put("native_hardware_counts_inferred_from_model_forwards",false);
            if(value.htpHolder!=null)out.put("actual_htp_holder",new JSONObject(value.htpHolder.diagnostics()))
                    .put("actual_accepted_dense_calls",value.htpHolder.acceptedDenseCalls())
                    .put("actual_complete_numeric_events",value.htpHolder.completedNumericEvents());
        }
        return out;
    }
    private TaskCleanup endLeased(Binding value){
        try{
            value.lease.endRequests();
            if(!value.closeAttempted){
                value.closeAttempted=true;
                if(value.leasedOwner!=null){value.leasedOwner.close();value.glCleanupKnown=value.leasedOwner.cleanupKnown();}
                else if(value.leasedBackend!=null){value.leasedBackend.close();value.glCleanupKnown=value.leasedBackend.cleanupKnown();}
            }
            if(!value.glCleanupKnown)throw new IllegalStateException("leased shared EGL cleanup remains unknown");
            if(value.cleanupReceipt==null)
                value.cleanupReceipt=leasedIdentity(value).put("stage","leased_cleanup_completed")
                        .put("gl_initialization_attempted",value.initializationAttempted).put("gl_ready_observed",value.ready)
                        .put("gl_cleanup_known",true).put("model_slot_release_permitted_by_cleanup",true)
                        .put("ended_elapsed_ms",SystemClock.elapsedRealtime()).toString().getBytes(StandardCharsets.UTF_8);
            File receipt=new File(evidenceDirectory(value),"LEASED-CLEANUP.json");
            if(MobiMindPrivateFiles.exists(receipt)){
                if(!Arrays.equals(MobiMindPrivateFiles.read(receipt,65536,true).bytes,value.cleanupReceipt))
                    throw new IllegalStateException("leased cleanup receipt changed");
            }else MobiMindPrivateFiles.writeNew(receipt,value.cleanupReceipt);
            value.lease.releaseAfterTerminalPublication(true);
            value.finished=new TaskCleanup(true,false,false,null,value.lease.generation(),value.taskId,true,HcsnModel.hash(value.cleanupReceipt));
            return value.finished;
        }catch(Exception failure){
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
