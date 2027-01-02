package org.trillionnium.hepta.local;

import android.app.ActivityManager;
import android.content.Context;
import android.os.SystemClock;
import android.system.Os;
import org.json.JSONObject;
import org.json.JSONArray;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/** One on-device model ownership slot. HCSN is the only admitted production profile. */
public final class LocalModelEngine implements AutoCloseable {
    public static final long MIN_AVAILABLE_BYTES = 3L * 1024 * 1024 * 1024;
    private static final int TEXT_LIMIT = 65536;
    private static final int OUTPUT_LIMIT = 1024 * 1024;
    private final Context context;
    private final File files;
    private final java.util.concurrent.ThreadPoolExecutor executor = new java.util.concurrent.ThreadPoolExecutor(
            1,1,0L,TimeUnit.MILLISECONDS,new java.util.concurrent.LinkedBlockingQueue<Runnable>());
    private static final AtomicReference<RunHandle> PROCESS_ACTIVE = new AtomicReference<>();
    // Only flags/CAS/queue reservation run under this gate; no native signal, IO or exit wait.
    private static final TaskCancellationQueue ACTIVE_CANCELLATION = TaskCancellationQueue.processQueue();
    private static final Object PROCESS_ADMISSION = ACTIVE_CANCELLATION.admissionMonitor();
    private final AtomicReference<RunHandle> active = new AtomicReference<>();
    private final AtomicReference<WarmTask> warmActive = new AtomicReference<>();
    private final AtomicBoolean closed = new AtomicBoolean(false);
    private volatile Result lastResult;
    private volatile TaskCancellationQueue.Ticket lastCancellation;
    private volatile WarmTaskLateRecovery.Outcome lastWarmRecovery;
    /** Stable engine shell; one immutable configuration/cache generation per explicit settings commit. */
    static final class RuntimeGeneration {
        final String id=UUID.randomUUID().toString().replace("-","");
        final LocalRuntimeConfig config;
        final RuntimeConfigTransaction.Snapshot source;
        final ModelFileVerifier verifier;
        final String error;
        RuntimeGeneration(LocalRuntimeConfig config,RuntimeConfigTransaction.Snapshot source,
                ModelFileVerifier verifier,String error){
            this.config=config;this.source=source;this.verifier=verifier;this.error=error;
        }
        LocalRuntimeConfig configuration(){
            if(error!=null)throw new IllegalStateException("本地运行参数无效："+error);
            return config;
        }
    }
    private volatile RuntimeGeneration runtime;
    private volatile boolean settingsBlocked;
    private SettingsMemoryCheck settingsMemoryCheck;
    private SettingsReservation settingsReservation;

    public LocalModelEngine(Context context) {
        this.context = context.getApplicationContext();
        File privateFiles=this.context.getFilesDir();
        boolean contextValidated=false;
        try {
            privateFiles=RuntimeConfigTransaction.contextFiles(this.context);
            contextValidated=true;
            RuntimeConfigTransaction.Snapshot source=RuntimeConfigTransaction.current(privateFiles);
            runtime=generation(source,new ModelFileVerifier());
        } catch (Exception error) {
            runtime=new RuntimeGeneration(LocalRuntimeConfig.defaults(),null,new ModelFileVerifier(),error.toString());
        }
        this.files=privateFiles;
        try { settingsBlocked=!contextValidated||RuntimeConfigTransaction.pending(files); }
        catch(Exception unknown){settingsBlocked=true;}
    }

    /** Isolated diagnostic request: never a saved compute/profile or a tool action. */
    enum PrefillCase {
        CPU("cpu","CPU 参考",0), HTP16("htp16","HTP 16",16),
        HTP31("htp31","HTP 31",31), HTP32("htp32","HTP 32",32),
        HTP_DEFAULT("htp-default","HTP 默认",0),
        GDN2_CPU("cpu","GDN2 · CPU 参考",0,2), GDN2_HTP("htp-default","GDN2 · HTP 默认",0,2),
        GDN1_CPU("cpu","GDN1 · CPU 参考",0,1), GDN1_HTP("htp-default","GDN1 · HTP 默认",0,1),
        GDN1_OPLOWER0_HTP("htp-default","GDN1 · HTP · OPLOWER=0",0,1,0);
        final String id,label;final int requestedUbatch,gdnSelect,opLowerSelect;
        PrefillCase(String id,String label,int requestedUbatch){this(id,label,requestedUbatch,0);}
        PrefillCase(String id,String label,int requestedUbatch,int gdnSelect){this(id,label,requestedUbatch,gdnSelect,-1);}
        PrefillCase(String id,String label,int requestedUbatch,int gdnSelect,int opLowerSelect){
            this.id=id;this.label=label;this.requestedUbatch=requestedUbatch;this.gdnSelect=gdnSelect;this.opLowerSelect=opLowerSelect;
        }
        String compute(){return "cpu".equals(id)?"cpu":"npu";}
        String controlId(){return opLowerSelect==0?"gdn1-oplower0-"+id:gdnSelect==0?id:"gdn"+gdnSelect+"-"+id;}
    }
    private static final String PREFILL_SYSTEM="你正在执行手机本地数值诊断。只输出一个 JSON 对象，不调用工具，不修改任何应用，不解释推理过程。";
    private static final String PREFILL_PROMPT="这是固定的多词元预填充输入。请依次阅读这些事实：甲盒有十七颗蓝色珠子，乙盒有二十五颗蓝色珠子，两盒互不重叠，也没有移入或移出珠子。不要读取设备信息，不要搜索网络，不要执行任何工具。请把两盒珠子的总数放在 JSON 的 value 字段中，只输出这个对象。";
    private static final String PREFILL_RUNNER_SHA256="d00e92e4b7c742e22a7fdc5dae35413e0d86d088e403f372cd001f29324dcbb3";

    public static final class Request {
        public final String prompt, systemPrompt;
        public final File imageOrNull;
        public final DecisionGrammar controllerGrammar;
        public final int maxTokens;
        public final long timeoutMs;
        private final PrefillCase prefillCase;
        public Request(String prompt, String systemPrompt, File imageOrNull, int maxTokens, long timeoutMs) {
            this(prompt,systemPrompt,imageOrNull,maxTokens,timeoutMs,null);
        }
        public Request(String prompt, String systemPrompt, File imageOrNull, int maxTokens, long timeoutMs, DecisionGrammar controllerGrammar) {
            this(prompt,systemPrompt,imageOrNull,maxTokens,timeoutMs,controllerGrammar,null);
        }
        private Request(String prompt,String systemPrompt,File imageOrNull,int maxTokens,long timeoutMs,
                DecisionGrammar controllerGrammar,PrefillCase prefillCase){
            this.prompt = prompt;
            this.systemPrompt = systemPrompt;
            this.imageOrNull = imageOrNull;
            this.maxTokens = maxTokens;
            this.timeoutMs = timeoutMs;
            this.controllerGrammar = controllerGrammar;
            this.prefillCase = prefillCase;
        }
        static Request prefill(PrefillCase selected){
            if(selected==null)throw new IllegalArgumentException("explicit diagnostic case required");
            return new Request(PREFILL_PROMPT,PREFILL_SYSTEM,null,64,120000L,null,selected);
        }
    }
    public interface Listener { void onFinished(Result result); }

    public static final class Result {
        public final String runId, status, rawText;
        public final Integer exitCode;
        public final boolean processExitObserved, inferenceCompleted;
        public final boolean requestCommitted;
        public final String workerGeneration,taskId;
        public final JSONObject nativeReceipt, receipt;
        public final File runDirectory;
        Result(String runId, String status, String rawText, Integer exitCode,
                boolean processExitObserved, boolean inferenceCompleted,
                JSONObject nativeReceipt, JSONObject receipt, File runDirectory) {
            this.runId=runId; this.status=status; this.rawText=rawText; this.exitCode=exitCode;
            this.processExitObserved=processExitObserved; this.inferenceCompleted=inferenceCompleted;
            this.nativeReceipt=nativeReceipt; this.receipt=receipt; this.runDirectory=runDirectory;
            this.requestCommitted=receipt.optBoolean("request_committed",false);
            this.workerGeneration=receipt.optString("worker_generation",null);
            this.taskId=receipt.optString("task_id",null);
        }
    }

    public static final class RunHandle {
        public final String runId;
        private RunHandle(){this(UUID.randomUUID().toString().replace("-", ""));}
        private RunHandle(String runId){this(runId,null);}
        private RunHandle(String runId,RunHandle taskOwner){this.runId=runId;this.taskOwner=taskOwner;this.cancelTicket=TaskCancellationQueue.Ticket.forRun(this,runId);}
        private final RunHandle taskOwner;
        private RuntimeGeneration runtime;
        private final TaskCancellationQueue.Ticket cancelTicket;
        private final AtomicBoolean cancelRequested = new AtomicBoolean(false);
        // A caller may be Stop, a deadline, or lifecycle shutdown. Internal failure cleanup is separate.
        private final AtomicBoolean callerCancellationRequested = new AtomicBoolean(false);
        private final AtomicReference<Process> child = new AtomicReference<>();
        private volatile OwnedWorkerCancellation ownedCancellation;
        private volatile Runnable serviceCancellation;
        private volatile RetainedTaskReconciliation retainedReconciliation;
        private final AtomicBoolean retainedReconciliationQueued=new AtomicBoolean(false);
        private void requestCancellationOnly(){callerCancellationRequested.set(true);cancelRequested.set(true);if(taskOwner!=null)taskOwner.requestCancellationOnly();}
        private void markCallerCancellation(){callerCancellationRequested.set(true);if(taskOwner!=null)taskOwner.markCallerCancellation();}
        public void cancel() {markCallerCancellation();cancelForFailure();}
        private void cancelForFailure() {
            cancelRequested.set(true);
            if(taskOwner!=null){taskOwner.cancelForFailure();return;}
            Runnable service=serviceCancellation;if(service!=null){service.run();return;}
            OwnedWorkerCancellation owned=ownedCancellation;
            if(owned!=null){owned.cancel();return;}
            Process p = child.get();
            if (p != null && p.isAlive()) p.destroy();
        }
        public boolean isCancellationRequested() { return cancelRequested.get()||(taskOwner!=null&&taskOwner.isCancellationRequested()); }
        private boolean callerCancellationRequested(){return callerCancellationRequested.get()||(taskOwner!=null&&taskOwner.callerCancellationRequested());}
    }

    /** Retains the existing process-wide slot until the task worker really exits. */
    public final class WarmTask {
        public final String taskId;
        private final RunHandle owner=new RunHandle();
        private final RuntimeGeneration runtime;
        private final OwnedWorkerCancellation cancellation;
        private final AtomicReference<RunHandle> request=new AtomicReference<>();
        private final AtomicBoolean ending=new AtomicBoolean();
        private volatile WarmProcessSession session;
        private volatile LocalInference.TaskCleanup cleanup;
        private volatile WarmSdkFailure failedSdk;
        private final String scopeToken=UUID.randomUUID().toString().replace("-","");
        private volatile OwnedGenerationScope generationScope;
        private Future<LocalInference.TaskCleanup> finisher;
        private long finisherSubmittedNanos,finisherDeadlineNanos;
        private int acceptedRequests;
        private WarmTask(String taskId,RuntimeGeneration runtime){
            this.taskId=taskId;this.runtime=runtime;
            cancellation="npu".equals(runtime.configuration().compute)
                    ?OwnedWorkerCancellation.forWarmNpu(owner.runId,taskId)
                    :new OwnedWorkerCancellation(owner.runId,taskId);
            owner.ownedCancellation=cancellation; // Fixed before either task or Process can be published.
        }
        public String generation(){return owner.runId;}
        private File directory()throws IOException{return new File(new File(files,"runs"),generation()).getCanonicalFile();}
    }
    public synchronized WarmTask beginWarmTask(String taskId){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if(!WarmProcessSession.validId(taskId)||closed.get())throw new IllegalStateException("invalid or closed task model session");
        synchronized(PROCESS_ADMISSION){
            RuntimeGeneration snapshot=runtime;snapshot.configuration();
            if(snapshot.configuration().hcsnConfiguration())throw new IllegalStateException("HCSN requires its original task-bound GPU adapter; token generation is retired");
            if(snapshot.configuration().profile.mini5Moe())throw new IllegalStateException("Mini5 MoE requires its owned background task adapter");
            if(snapshot.configuration().profile.mobi047())throw new IllegalStateException("Mobi047 requires its owned background task adapter");
            if(snapshot.configuration().profile.litert021())throw new IllegalStateException("LiteRT requires its private service adapter");
            if(snapshot.configuration().profile.qwen4CompactV2())throw new IllegalStateException("Qwen4 Compact v2 requires its owned General-mode task adapter");
            WarmTask task=new WarmTask(taskId,snapshot);
            claimProcess(task.owner,active);warmActive.set(task);
            if(task.owner.runtime!=snapshot)throw new IllegalStateException("warm configuration generation changed");
            if(closed.get())task.owner.cancel();
            return task;
        }
    }
    public void cancelWarmTask(WarmTask task){
        if(task==null||warmActive.get()!=task)return;
        task.owner.cancel();WarmProcessSession session=task.session;if(session!=null)session.cancel();
    }
    public RunHandle startWarmRequest(final WarmTask task,final Request request,final Listener listener){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if(request==null||listener==null)throw new IllegalArgumentException("request and listener required");
        if(task==null||warmActive.get()!=task||task.ending.get()||task.owner.isCancellationRequested()
                ||PROCESS_ACTIVE.get()!=task.owner||closed.get())throw new IllegalStateException("task worker unavailable or retired");
        final RunHandle handle=new RunHandle(UUID.randomUUID().toString().replace("-",""),task.owner);
        handle.runtime=task.runtime;
        if(!task.request.compareAndSet(null,handle))throw new IllegalStateException("overlapping task model request");
        try{executor.execute(()->execute(handle,request,listener,task));}
        catch(RuntimeException error){task.request.compareAndSet(handle,null);throw error;}
        return handle;
    }
    /** Both endTask and lifecycle close share this single asynchronous submission.
     * Publish the original clock before enqueueing; a failed submission is not retried. */
    private Future<LocalInference.TaskCleanup> submitWarmFinisher(final WarmTask task){
        synchronized(task){
            if(task.finisher==null){
                if(task.finisherSubmittedNanos!=0)throw new IllegalStateException("finisher submission already attempted");
                task.finisherSubmittedNanos=System.nanoTime();
                task.finisherDeadlineNanos=Math.addExact(task.finisherSubmittedNanos,
                        TimeUnit.MILLISECONDS.toNanos(task.cancellation.finishFutureMillis()));
                task.finisher=executor.submit(()->finishWarmOwned(task));
            }
            return task.finisher;
        }
    }
    public LocalInference.TaskCleanup finishWarmTask(final WarmTask task){
        if(task.cleanup!=null)return task.cleanup;
        if(warmActive.get()!=task)throw new IllegalStateException("foreign task worker");
        task.ending.set(true);
        try{
            Future<LocalInference.TaskCleanup> finishing=submitWarmFinisher(task);
            return finishing.get(Math.max(0,task.finisherDeadlineNanos-System.nanoTime()),TimeUnit.NANOSECONDS);
        }
        catch(Exception failure){
            if(failure instanceof InterruptedException)Thread.currentThread().interrupt();
            cancelWarmTask(task);
            return new LocalInference.TaskCleanup(false,task.owner.child.get()!=null,false,null,task.generation(),task.taskId,false,null);
        }
    }
    private LocalInference.TaskCleanup finishWarmOwned(WarmTask task){
        if(task.cleanup!=null)return task.cleanup;
        Process process=task.owner.child.get();boolean observed=false,force=false,valid=false,persisted=false;
        Integer exit=null;String receiptHash=null;JSONObject nativeClose=new JSONObject();boolean cancelledSdkCleanup=false;
        JSONObject receipt=new JSONObject();byte[] nativeCloseBytes=new byte[0];boolean sdkExceptionCleanup=false;
        OwnedGenerationScope.Cleanup generationCleanup=null;boolean generationKnown=false,parentForce=false;
        try{
            if(task.session!=null){WarmProcessSession.Cleanup result=task.session.finish();observed=result.exitObserved;exit=result.exitCode;force=result.forceSent;}
            else if(process!=null){
                task.cancellation.attach(process,task.generation(),task.taskId);
                OwnedWorkerCancellation.Exit stopped=task.cancellation.awaitCancellation();
                observed=stopped.observed;exit=stopped.code;force=stopped.forceSent;
            }
            parentForce=force;
            if(process==null)generationKnown=true;
            else if(observed&&task.generationScope!=null&&warmActive.get()==task
                    &&active.get()==task.owner&&PROCESS_ACTIVE.get()==task.owner&&task.owner.child.get()==process){
                OwnedGenerationScope scope=task.generationScope;
                generationCleanup=scope.finish(true,task.finisherSubmittedNanos,task.finisherDeadlineNanos);
                generationKnown=generationCleanup.known&&task.generationScope==scope&&warmActive.get()==task
                        &&active.get()==task.owner&&PROCESS_ACTIVE.get()==task.owner&&task.owner.child.get()==process;
                force|=generationCleanup.forceKnown&&generationCleanup.forceUsed;
            }
            privateDirectory(files.getCanonicalFile());privateDirectory(new File(files,"runs"));
            File directory=task.directory();privateDirectory(directory);
            File nativeFile=new File(directory,"native-session-result.json");
            if(nativeFile.isFile()){nativeCloseBytes=MobiMindPrivateFiles.read(nativeFile,OUTPUT_LIMIT,true).bytes;
                nativeClose=new JSONObject(new String(nativeCloseBytes,StandardCharsets.UTF_8));}
            valid=process==null||(observed&&exit!=null&&exit==0&&task.session!=null
                    &&"hepta.geniex-task-session.result.v1".equals(nativeClose.optString("schema"))
                    &&task.generation().equals(nativeClose.optString("worker_generation"))&&task.taskId.equals(nativeClose.optString("task_id"))
                    &&task.session.workerPid()==nativeClose.optLong("pid",-1)
                    &&!nativeClose.optBoolean("process_exit_observed",true)
                    &&task.session.requestsSent()==nativeClose.optInt("requests_received",-1)
                    &&task.acceptedRequests==nativeClose.optInt("requests_completed",-1)
                    &&nativeClose.optInt("model_hash_count",-1)==1&&nativeClose.optInt("model_create_count",-1)==1
                    &&nativeClose.optInt("sdk_init_count",-1)==1
                    &&nativeClose.optInt("model_reset_count",-1)==task.session.requestsSent()
                    &&nativeClose.optBoolean("model_metadata_unchanged_before_close",false)&&nativeClose.optBoolean("close_requested",false)
                    &&nativeClose.optInt("signal_observed",-1)==0&&nativeClose.optInt("last_request_status",-1)==0
                    &&nativeClose.optBoolean("sdk_destroy_attempted",false)&&nativeClose.optInt("sdk_destroy_rc",-1)==0
                    &&nativeClose.optBoolean("sdk_deinit_attempted",false)&&nativeClose.optInt("sdk_deinit_rc",-1)==0);
            cancelledSdkCleanup=task.session!=null&&cancelledSdkCleanupBound(nativeClose,task.generation(),task.taskId,
                    task.session.workerPid(),task.session.requestsSent(),task.acceptedRequests,
                    task.owner.isCancellationRequested(),observed,exit,force,android.system.OsConstants.EPIPE);
            // The original 143 SDK predicate is retained; whole-generation
            // absence and zero descendant force are an additional conjunction.
            cancelledSdkCleanup=cancelledSdkCleanup&&generationKnown
                    &&generationCleanup!=null&&generationCleanup.unforced();
            sdkExceptionCleanup=sdkFailureCleanupBound(task,process,nativeCloseBytes,observed,exit,force,receipt);
            put(receipt,"caller_cancellation_requested",task.owner.callerCancellationRequested());
            put(receipt,"sdk_exception_failure_cleanup_binding_valid",sdkExceptionCleanup);
            put(receipt,"sdk_exception_failure",sdkExceptionCleanup?task.failedSdk.proof.audit():JSONObject.NULL);
            put(receipt,"schema","hepta.local-model.task-session.v1");put(receipt,"worker_generation",task.generation());put(receipt,"task_id",task.taskId);
            put(receipt,"app_uid",android.os.Process.myUid());put(receipt,"app_pid",android.os.Process.myPid());
            put(receipt,"process_started",process!=null);put(receipt,"process_exit_observed",observed);
            put(receipt,"exit_code",exit==null?JSONObject.NULL:exit);put(receipt,"force_destroy_sent",force);
            put(receipt,"requests_sent",task.session==null?0:task.session.requestsSent());put(receipt,"requests_accepted",task.acceptedRequests);
            put(receipt,"cleanup_known",process==null||observed&&generationKnown);put(receipt,"native_session_binding_valid",valid);
            put(receipt,"parent_force_destroy_sent",parentForce);
            put(receipt,"finisher_submitted_monotonic_ns",task.finisherSubmittedNanos);
            put(receipt,"finisher_deadline_monotonic_ns",task.finisherDeadlineNanos);
            put(receipt,"generation_cleanup_known",generationKnown);
            put(receipt,"generation_unforced",process==null||generationCleanup!=null&&generationCleanup.unforced());
            put(receipt,"worker_generation_cleanup",generationCleanup==null?JSONObject.NULL:generationCleanup.evidence);
            put(receipt,"native_session_receipt",nativeClose);put(receipt,"cancel_requested",task.owner.isCancellationRequested());
            put(receipt,"cancellation_sdk_cleanup_binding_valid",cancelledSdkCleanup);
            put(receipt,"cleanup_classification",process==null?"not_started":!observed?"exit_unobserved":
                    !generationKnown?"generation_cleanup_unknown":
                    generationCleanup!=null&&generationCleanup.forceUsed?"generation_force_recovery":
                    cancelledSdkCleanup?"expected_cancelled_exit_143_with_observed_sdk_cleanup":
                    sdkExceptionCleanup?"sdk_cpp_exception_exit_70_with_observed_sdk_cleanup":
                    valid?"normal_close_with_observed_sdk_cleanup":
                    exit!=null&&exit==143?"cancelled_exit_143_sdk_cleanup_unverified":
                    force&&exit!=null&&exit==137?"forced_exit_137":"other_exit_sdk_cleanup_unverified");
            put(receipt,"automatic_restart",false);put(receipt,"cross_task_reuse",false);
            recordCancellation(receipt,task.cancellation);
            File appReceipt=new File(directory,"app-session-receipt.json");
            MobiMindPrivateFiles.writeNew(appReceipt,receipt.toString(2).getBytes(StandardCharsets.UTF_8));
            receiptHash=sha256(MobiMindPrivateFiles.read(appReceipt,OUTPUT_LIMIT,true).bytes);persisted=true;
        }catch(Exception error){put(receipt,"close_error",error.toString());}
        boolean cleanup=persisted&&(process==null||observed&&generationKnown);
        LocalInference.TaskCleanup result=new LocalInference.TaskCleanup(cleanup,process!=null,observed,exit,task.generation(),task.taskId,valid,receiptHash);
        if(cleanup){task.owner.child.set(null);active.compareAndSet(task.owner,null);PROCESS_ACTIVE.compareAndSet(task.owner,null);warmActive.compareAndSet(task,null);}
        task.cleanup=result;
        if(!cleanup&&!closed.get())retainWarmForUserReconciliation(task,result,process,receipt);
        return result;
    }

    /** No failed finisher or business receipt is overwritten. A later explicit
     * Stop only proves and retires the exact still-held warm generation. */
    private void retainWarmForUserReconciliation(final WarmTask task,final LocalInference.TaskCleanup failed,
            final Process originalProcess,JSONObject originalObservation){
        try{
            JSONObject old=new JSONObject().put("task_id",failed.taskId).put("worker_generation",failed.generation)
                    .put("cleanup_known",failed.cleanupKnown).put("process_started",failed.processStarted)
                    .put("process_exit_observed",failed.processExitObserved)
                    .put("exit_code",failed.exitCode==null?JSONObject.NULL:failed.exitCode)
                    .put("receipt_valid",failed.receiptValid)
                    .put("receipt_sha256",failed.receiptSha256==null?JSONObject.NULL:failed.receiptSha256);
            final WarmTaskLateRecovery.Original original=new WarmTaskLateRecovery.Original(task.taskId,task.generation(),
                    task.scopeToken,task.runtime.id,task.runtime.source.sha(),originalProcess,
                    "npu".equals(task.runtime.configuration().compute),task.finisherSubmittedNanos,task.finisherDeadlineNanos,
                    android.os.Process.myUid(),android.os.Process.myPid(),old,
                    originalObservation.toString(2).getBytes(StandardCharsets.UTF_8));
            final WarmProcessSession originalSession=task.session;
            final OwnedGenerationScope originalScope=task.generationScope;
            final class RetainedWarm implements RetainedTaskReconciliation,WarmTaskLateRecovery.Owner {
                public long windowNanos(){return WarmTaskLateRecovery.windowNanos(original.warmNpu);}
                public void reconcile(long submitted,long deadline){
                    lastWarmRecovery=WarmTaskLateRecovery.reconcile(original,this,submitted,deadline);
                }
                private void currentLocked()throws IOException{
                    WarmTaskLateRecovery.need(!closed.get()&&warmActive.get()==task&&active.get()==task.owner
                            &&PROCESS_ACTIVE.get()==task.owner&&runtime==task.runtime&&task.ending.get()
                            &&task.cleanup==failed&&!failed.cleanupKnown&&task.finisher!=null&&task.finisher.isDone()
                            &&task.request.get()==null&&task.owner.child.get()==originalProcess
                            &&task.session==originalSession&&task.generationScope==originalScope
                            &&task.owner.retainedReconciliation==this&&task.owner.isCancellationRequested(),
                            "original failed warm finisher is no longer exclusively retained");
                }
                public void requireCurrent()throws Exception{
                    synchronized(PROCESS_ADMISSION){currentLocked();}
                    WarmTaskLateRecovery.need(task.owner.cancelTicket.awaitDrain(0),"captured Stop cancellation still pending");
                    if(originalProcess==null)WarmTaskLateRecovery.need(originalSession==null
                            &&!task.cancellation.snapshot().processBound&&task.acceptedRequests==0,
                            "a started warm worker cannot be recovered as unstarted");
                }
                public JSONObject originalReceipt()throws Exception{
                    File file=new File(task.directory(),"app-session-receipt.json");
                    if(!MobiMindPrivateFiles.exists(file))return null;
                    byte[] bytes=MobiMindPrivateFiles.read(file,OUTPUT_LIMIT,true).bytes;
                    return new JSONObject().put("path",file.getPath()).put("bytes",bytes.length).put("sha256",sha256(bytes));
                }
                public JSONObject generation(long submitted,long deadline)throws Exception{
                    requireCurrent();WarmTaskLateRecovery.need(originalProcess!=null&&originalScope!=null,
                            "original process generation scope unavailable");
                    WarmTaskLateRecovery.exited(originalProcess);
                    OwnedGenerationScope.Cleanup proof=originalScope.finishWarmRetainedRecovery(submitted,deadline,original.warmNpu);
                    requireCurrent();return proof.evidence;
                }
                public byte[] publish(String nonce,byte[] body)throws Exception{
                    requireCurrent();
                    MobiMindPrivateFiles.directory(files.getCanonicalFile(),false);
                    MobiMindPrivateFiles.directory(new File(files,"runs"),false);
                    File directory=MobiMindPrivateFiles.directory(task.directory(),false);
                    File file=new File(directory,"warm-retained-recovery-"+nonce+".json");
                    MobiMindPrivateFiles.writeNew(file,body);
                    return MobiMindPrivateFiles.read(file,OUTPUT_LIMIT,true).bytes;
                }
                public void release(long submitted,long deadline)throws Exception{
                    requireCurrent();
                    synchronized(PROCESS_ADMISSION){
                        currentLocked();
                        WarmTaskLateRecovery.window(submitted,deadline,System.nanoTime(),original.warmNpu);
                        WarmTaskLateRecovery.need(!ACTIVE_CANCELLATION.pending(),"native cancellation worker is still active");
                        task.owner.cancelTicket.observeNativeCleanup(true);
                        task.owner.child.set(null);task.owner.retainedReconciliation=null;
                        active.compareAndSet(task.owner,null);PROCESS_ACTIVE.compareAndSet(task.owner,null);
                        warmActive.compareAndSet(task,null);
                    }
                }
            }
            synchronized(PROCESS_ADMISSION){
                if(!closed.get()&&warmActive.get()==task&&active.get()==task.owner&&PROCESS_ACTIVE.get()==task.owner
                        &&task.cleanup==failed&&task.owner.retainedReconciliation==null)
                    task.owner.retainedReconciliation=new RetainedWarm();
            }
        }catch(Exception unavailable){
            lastWarmRecovery=new WarmTaskLateRecovery.Outcome(task.taskId,false,null,
                    "retained recovery binding unavailable: "+unavailable.getClass().getSimpleName()+": "+unavailable.getMessage());
        }
    }
    String warmRecoveryPresentation(String taskId){
        WarmTaskLateRecovery.Outcome value=lastWarmRecovery;
        if(value==null||!value.task.equals(taskId))return null;
        return value.released?"后续停止核验已确认原模型退出并释放模型槽；上一次任务仍保留原失败记录。":
                "原模型清理仍未确认，模型槽保留。可再次点击停止进行新的有限核验。";
    }


    /** Kept only after the failed request's own app receipt has been durably read back. */
    private static final class WarmSdkFailure {
        final Process process;
        final SdkExceptionFailure proof;
        final String appReceiptHash;
        WarmSdkFailure(Process process,SdkExceptionFailure proof,String appReceiptHash){
            this.process=process;this.proof=proof;this.appReceiptHash=appReceiptHash;
        }
    }
    private boolean currentSdkFailureOwner(WarmTask task,RunHandle h,Process process){
        if(task==null||h==null||process==null||warmActive.get()!=task||PROCESS_ACTIVE.get()!=task.owner
                ||active.get()!=task.owner||task.request.get()!=h||h.taskOwner!=task.owner
                ||task.owner.child.get()!=process||h.child.get()!=process||process.isAlive()||task.session==null)return false;
        OwnedWorkerCancellation.Snapshot stopped=task.cancellation.snapshot();
        Integer sessionExit=task.session.observedExitCode();
        return stopped.processBound&&stopped.exitObserved&&stopped.exitCode!=null&&stopped.exitCode.intValue()==70
                &&stopped.forceAttempts==0&&sessionExit!=null&&sessionExit.intValue()==70;
    }
    private SdkExceptionFailure readSdkFailure(WarmTask task,RunHandle h,Request request,Process process,File run,
            byte[] nativeRequest,boolean observed,Integer exit,boolean force)throws Exception{
        if(!currentSdkFailureOwner(task,h,process))throw new IOException("failed SDK request is no longer the owned wait70");
        File canonicalFiles=files.getCanonicalFile();
        File sessionDirectory=new File(new File(canonicalFiles,"runs"),task.generation());
        ArrayList<MobiMindPrivateFiles.Read> held=new ArrayList<>();
        MobiMindPrivateFiles.Read session=readSdkInput(new File(sessionDirectory,"native-session-result.json"),OUTPUT_LIMIT,held);
        MobiMindPrivateFiles.Read metadata=readSdkInput(new File(run,"prompt-evidence.json"),OUTPUT_LIMIT,held);
        MobiMindPrivateFiles.Read formatted=readSdkInput(new File(run,"formatted-prompt.txt"),262144,held);
        MobiMindPrivateFiles.Read ids=readSdkInput(new File(run,"formatted-input-ids.le32"),8192*4,held);
        MobiMindPrivateFiles.Read raw=readSdkInput(new File(run,"raw-text.txt"),OUTPUT_LIMIT,held);
        byte[] prompt=request.prompt.getBytes(StandardCharsets.UTF_8);
        byte[] system=request.systemPrompt==null||request.systemPrompt.isEmpty()?null:request.systemPrompt.getBytes(StandardCharsets.UTF_8);
        byte[] grammar=request.controllerGrammar==null?null:request.controllerGrammar.text.getBytes(StandardCharsets.UTF_8);
        if(request.imageOrNull!=null)throw new IOException("text-only failed request required");
        checkSdkOriginal(new File(run,"prompt.txt"),prompt,held);
        checkSdkOriginal(new File(run,"system.txt"),system,held);
        checkSdkOriginal(new File(run,"grammar.gbnf"),grammar,held);
        if(grammar!=null&&!sha256(grammar).equals(request.controllerGrammar.sha256))throw new IOException("original grammar identity differs");
        LocalRuntimeConfig configuration=task.runtime.configuration();
        String modelPath=new File(new File(canonicalFiles,"model"),configuration.profile.fileName).getPath();
        SdkExceptionFailure.Expected expected=new SdkExceptionFailure.Expected(configuration,task.generation(),task.taskId,h.runId,
                task.session.workerPid(),task.session.requestsSent(),task.acceptedRequests,request.maxTokens,
                modelPath,run.getPath(),prompt,system,grammar);
        SdkExceptionFailure proof=SdkExceptionFailure.bind(expected,nativeRequest,session.bytes,metadata.bytes,
                formatted.bytes,ids.bytes,raw.bytes,true,observed,exit,force);
        for(MobiMindPrivateFiles.Read value:held)value.unchangedPath();
        if(!currentSdkFailureOwner(task,h,process))throw new IOException("failed SDK owner changed during readback");
        return proof;
    }

    /** A rejected budget is diagnostic only. Keep original inputs and the same
     * physically exited request bound; no formatted-ID file exists at this stage. */
    private NativeContextBudgetFailure readContextBudgetFailure(WarmTask task,RunHandle h,Request request,
            Process process,File run,byte[] nativeRequest,boolean observed,Integer exit,boolean force,boolean timedOut)throws Exception{
        JSONObject nativeValue=new JSONObject(new String(nativeRequest,StandardCharsets.UTF_8));
        if(!NativeContextBudgetFailure.ERROR.equals(nativeValue.opt("error")))return null;
        if(!currentSdkFailureOwner(task,h,process))throw new IOException("context rejection is no longer the owned wait70");
        if(request.imageOrNull!=null)throw new IOException("text-only budget rejection required");
        ArrayList<MobiMindPrivateFiles.Read> held=new ArrayList<>();
        byte[] prompt=request.prompt.getBytes(StandardCharsets.UTF_8);
        byte[] system=request.systemPrompt==null||request.systemPrompt.isEmpty()?null:request.systemPrompt.getBytes(StandardCharsets.UTF_8);
        byte[] grammar=request.controllerGrammar==null?null:request.controllerGrammar.text.getBytes(StandardCharsets.UTF_8);
        checkSdkOriginal(new File(run,"prompt.txt"),prompt,held);
        checkSdkOriginal(new File(run,"system.txt"),system,held);
        checkSdkOriginal(new File(run,"grammar.gbnf"),grammar,held);
        if(grammar!=null&&!sha256(grammar).equals(request.controllerGrammar.sha256))throw new IOException("original grammar identity differs");
        LocalRuntimeConfig config=task.runtime.configuration();
        String modelPath=new File(new File(files.getCanonicalFile(),"model"),config.profile.fileName).getPath();
        NativeContextBudgetFailure.Expected expected=new NativeContextBudgetFailure.Expected(config,task.generation(),task.taskId,
                h.runId,task.session.workerPid(),task.session.requestsSent(),task.acceptedRequests,request.maxTokens,
                modelPath,run.getPath(),prompt,system,grammar);
        NativeContextBudgetFailure proof=NativeContextBudgetFailure.bind(expected,nativeRequest,observed,exit,force,timedOut);
        for(MobiMindPrivateFiles.Read value:held)value.unchangedPath();
        if(!currentSdkFailureOwner(task,h,process))throw new IOException("context rejection owner changed during readback");
        return proof;
    }

    private static MobiMindPrivateFiles.Read readSdkInput(File path,int maximum,List<MobiMindPrivateFiles.Read> held)throws Exception{
        MobiMindPrivateFiles.Read value=MobiMindPrivateFiles.read(path,maximum,true);held.add(value);return value;
    }
    private static void checkSdkOriginal(File path,byte[] expected,List<MobiMindPrivateFiles.Read> held)throws Exception{
        if(expected==null){if(MobiMindPrivateFiles.exists(path))throw new IOException("unexpected original "+path.getName());return;}
        if(!Arrays.equals(expected,readSdkInput(path,TEXT_LIMIT,held).bytes))throw new IOException("original "+path.getName()+" changed");
    }
    private boolean sdkFailureCleanupBound(WarmTask task,Process process,byte[] nativeClose,boolean observed,Integer exit,boolean force,
            JSONObject receipt){
        WarmSdkFailure saved=task.failedSdk;
        if(saved==null||saved.process!=process||task.session==null||warmActive.get()!=task||active.get()!=task.owner
                ||PROCESS_ACTIVE.get()!=task.owner||task.owner.child.get()!=process||task.request.get()!=null)return false;
        try{
            File runs=new File(files.getCanonicalFile(),"runs"),run=new File(runs,saved.proof.requestId);
            MobiMindPrivateFiles.Read nativeRequest=MobiMindPrivateFiles.read(new File(run,"native-result.json"),OUTPUT_LIMIT,true);
            MobiMindPrivateFiles.Read appRequest=MobiMindPrivateFiles.read(new File(run,"app-receipt.json"),OUTPUT_LIMIT,true);
            MobiMindPrivateFiles.Read session=MobiMindPrivateFiles.read(new File(new File(runs,task.generation()),"native-session-result.json"),OUTPUT_LIMIT,true);
            boolean bound=Arrays.equals(session.bytes,nativeClose)&&saved.appReceiptHash.equals(sha256(appRequest.bytes))
                    &&saved.proof.matches(task.runtime.configuration(),task.generation(),task.taskId,task.session.workerPid(),
                        task.session.requestsSent(),task.acceptedRequests,nativeRequest.bytes,session.bytes,observed,exit,force);
            nativeRequest.unchangedPath();appRequest.unchangedPath();session.unchangedPath();
            return bound;
        }catch(Exception unavailable){put(receipt,"sdk_exception_failure_binding_error",unavailable.toString());return false;}
    }

    /** Cancellation cleanup is a separate proof; it never fabricates CLOSE or normal success. */
    private static boolean cancelledSdkCleanupBound(JSONObject n,String generation,String taskId,long pid,int sent,int accepted,
            boolean cancellationRequested,boolean observed,Integer exit,boolean force,int brokenPipeErrno){
        if(!cancellationRequested||!observed||exit==null||exit.intValue()!=143||force||pid<=0
                ||sent<1||sent>64||accepted<0||accepted>sent||brokenPipeErrno<=0)return false;
        if(!"hepta.geniex-task-session.result.v1".equals(n.optString("schema"))
                ||!generation.equals(n.optString("worker_generation"))||!taskId.equals(n.optString("task_id")))return false;
        String[] truths={"model_metadata_unchanged_before_close","sdk_destroy_attempted","sdk_deinit_attempted"};
        for(String key:truths)if(n.opt(key)!=Boolean.TRUE)return false;
        if(n.opt("process_exit_observed")!=Boolean.FALSE||n.opt("close_requested")!=Boolean.FALSE)return false;
        String[] keys={"pid","requests_received","model_hash_count","model_create_count","sdk_init_count","model_reset_count",
                "signal_observed","last_request_status","sdk_destroy_rc","sdk_deinit_rc","control_done_attempts"};
        long[] expected={pid,sent,1,1,1,sent,15,143,0,0,sent};
        for(int i=0;i<keys.length;i++)if(exactReceiptInteger(n,keys[i])!=expected[i])return false;
        long completed=exactReceiptInteger(n,"requests_completed"),requestStatus=exactReceiptInteger(n,"last_request_return_status");
        if(completed<accepted||completed>sent||!(requestStatus==143&&completed==sent-1||requestStatus==0&&completed==sent))return false;
        long delivered=exactReceiptInteger(n,"control_done_delivered"),error=exactReceiptInteger(n,"control_channel_last_errno");
        Object failed=n.opt("control_channel_write_failed");
        return failed==Boolean.FALSE&&error==0&&delivered==sent
                ||failed==Boolean.TRUE&&error==brokenPipeErrno&&delivered==sent-1;
    }
    private static long exactReceiptInteger(JSONObject value,String key){
        Object raw=value.opt(key);
        return raw instanceof Integer||raw instanceof Long?((Number)raw).longValue():Long.MIN_VALUE;
    }

    /** API invocation evidence does not assert delivery, SDK health or successful generation. */
    private static void recordCancellation(JSONObject receipt,OwnedWorkerCancellation cancellation){
        OwnedWorkerCancellation.Snapshot s=cancellation.snapshot();JSONObject evidence=new JSONObject();
        put(evidence,"schema","hepta.owned-worker-cancellation.v1");put(evidence,"worker_generation",s.generation);put(evidence,"task_id",s.taskId);
        put(evidence,"requested",s.requested);put(evidence,"process_bound",s.processBound);put(evidence,"termination_started",s.terminationStarted);
        put(evidence,"cooperative_grace_ms",s.cooperativeGraceMillis);
        put(evidence,"policy",s.policy);put(evidence,"finish_future_ms",s.finishFutureMillis);
        put(evidence,"force_observation_ms",s.forceObservationMillis);
        put(evidence,"term_destroy_attempts",s.termAttempts);put(evidence,"term_destroy_returned",s.termReturned);
        put(evidence,"force_destroy_attempts",s.forceAttempts);put(evidence,"force_destroy_returned",s.forceReturned);
        put(evidence,"signal_error",s.signalError==null?JSONObject.NULL:s.signalError);
        put(evidence,"process_exit_observed",s.exitObserved);put(evidence,"exit_code",s.exitCode==null?JSONObject.NULL:s.exitCode);
        put(evidence,"sdk_cleanup_proven_by_this_object",false);put(receipt,"owned_worker_cancellation",evidence);
    }

    /** Retains the ordinary task's process slot across serial visual generations.
     * Each child keeps its own cancellation clock and generation cleanup proof.
     * Releasing a child never admits another task or diagnostic.
     */
    interface RetainedTaskReconciliation {
        default long windowNanos(){return Mobi047LateRecovery.WINDOW_NANOS;}
        void reconcile(long submittedNanos,long deadlineNanos);
    }
    public final class TaskExternalLease {
        public final String taskId;
        private final RunHandle handle=new RunHandle();
        private String childGeneration,childToken;
        private OwnedWorkerCancellation cancellation;
        private final Set<String> usedGenerations=new HashSet<>();
        private boolean requestReserved,ending,released;
        private final Thread inProcessOwner=Thread.currentThread();
        private GeneralAppHtpOwnerLoop.Ticket retainedInProcessOwner;
        private TaskExternalLease(String taskId){this.taskId=taskId;}
        public String generation(){return handle.runId;}
        public boolean isCancellationRequested(){return handle.isCancellationRequested();}
        public void cancel(){handle.cancel();}
        public synchronized boolean current(){
            return !released&&active.get()==handle&&PROCESS_ACTIVE.get()==handle;
        }
        public synchronized OwnedWorkerCancellation prepareRequest(String generation,String token){
            if(!current()||ending||requestReserved||handle.child.get()!=null
                    ||handle.isCancellationRequested()||!WarmProcessSession.validId(generation)
                    ||!WarmProcessSession.validId(token)||generation.equals(handle.runId)
                    ||usedGenerations.contains(generation))
                throw new IllegalStateException("visual task is retired, cancelled or already owns a request");
            childGeneration=generation;childToken=token;usedGenerations.add(generation);
            cancellation=new OwnedWorkerCancellation(generation,taskId);
            handle.ownedCancellation=cancellation;
            requestReserved=true;
            return cancellation;
        }
        public synchronized void attach(Process process,OwnedWorkerCancellation expected){
            if(!current()||!requestReserved||process==null||expected!=cancellation
                    ||!handle.child.compareAndSet(null,process))
                throw new IllegalStateException("foreign visual child ownership");
            cancellation.attach(process,childGeneration,taskId);
            if(handle.isCancellationRequested())cancellation.cancel();
        }
        public synchronized boolean ownsRequest(String generation,String token,
                                                OwnedWorkerCancellation expected,Process process){
            return current()&&requestReserved&&generation.equals(childGeneration)&&token.equals(childToken)
                    &&expected==cancellation&&handle.child.get()==process;
        }
        public synchronized void retireRequest(Process process,boolean directExitObserved,Integer exitCode,
                                               OwnedGenerationScope.Cleanup proof,
                                               boolean terminalPublished){
            if(!current()||!requestReserved||!terminalPublished||handle.child.get()!=process)
                throw new IllegalStateException("visual request terminal is not owned and published");
            if(process==null){
                if(directExitObserved||exitCode!=null||proof!=null||cancellation.snapshot().processBound)
                    throw new IllegalStateException("a started visual child cannot be retired as unstarted");
            }else if(!directExitObserved||exitCode==null||process.isAlive()||process.exitValue()!=exitCode.intValue()
                    ||proof==null||!proof.known
                    ||!taskId.equals(proof.evidence.optString("task_id"))
                    ||!childGeneration.equals(proof.evidence.optString("worker_generation"))
                    ||!childToken.equals(proof.evidence.optString("scope_token"))
                    ||!proof.evidence.optBoolean("direct_process_exit_observed",false)
                    ||!proof.evidence.optBoolean("cleanup_known",false))
                throw new IllegalStateException("visual generation exit or absence remains unknown");
            handle.child.set(null);handle.ownedCancellation=null;
            cancellation=null;childGeneration=null;childToken=null;requestReserved=false;
        }
        public synchronized void endRequests(){
            if(!current())throw new IllegalStateException("visual task slot is no longer current");
            ending=true;
        }
        public synchronized boolean requestPending(){return requestReserved;}
        synchronized boolean retainedReconciliationCurrent(){
            return !closed.get()&&current()&&ending&&requestReserved&&handle.child.get()!=null;
        }
        synchronized void retainForUserReconciliation(RetainedTaskReconciliation work){
            if(work==null||!retainedReconciliationCurrent()||handle.retainedReconciliation!=null)
                throw new IllegalStateException("failed task reconciliation is not exclusively retained");
            handle.retainedReconciliation=work;
        }
        /** Separate in-process HTP route. The child-process reconciliation
         * predicate above remains unchanged and never accepts a missing child. */
        synchronized void retainInProcessOwnerForUserReconciliation(
                GeneralAppHtpOwnerLoop.Ticket owner,RetainedTaskReconciliation work){
            if(owner==null||work==null||Thread.currentThread()!=inProcessOwner
                    ||!owner.canRegisterOnOwner(taskId,inProcessOwner)
                    ||closed.get()||!current()||!ending||requestReserved||handle.child.get()!=null
                    ||handle.runtime==null||!handle.runtime.configuration().leasedStemHtpConfiguration()
                    ||retainedInProcessOwner!=null&&retainedInProcessOwner!=owner
                    ||handle.retainedReconciliation!=null&&handle.retainedReconciliation!=work)
                throw new IllegalStateException("original in-process HTP cleanup owner is not exclusively retained");
            retainedInProcessOwner=owner;handle.retainedReconciliation=work;
        }
        synchronized boolean retainedInProcessOwnerCurrent(
                GeneralAppHtpOwnerLoop.Ticket owner,RetainedTaskReconciliation work){
            return owner!=null&&work!=null&&!closed.get()&&current()&&ending&&!requestReserved
                    &&handle.child.get()==null&&retainedInProcessOwner==owner
                    &&handle.retainedReconciliation==work&&owner.belongsTo(taskId,inProcessOwner)
                    &&owner.ownerAlive()&&handle.runtime!=null
                    &&handle.runtime.configuration().leasedStemHtpConfiguration();
        }
        public synchronized void releaseAfterTerminalPublication(boolean terminalPublished){
            if(released)return;
            if(!current()||!ending||requestReserved||handle.child.get()!=null||!terminalPublished)
                throw new IllegalStateException("visual task terminal cannot release its process slot");
            released=true;handle.retainedReconciliation=null;retainedInProcessOwner=null;
            active.compareAndSet(handle,null);PROCESS_ACTIVE.compareAndSet(handle,null);
        }
    }
    public TaskExternalLease reserveTaskExternal(String taskId){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if(closed.get()||!WarmProcessSession.validId(taskId))
            throw new IllegalStateException("invalid external task reservation");
        TaskExternalLease lease=new TaskExternalLease(taskId);
        claimProcess(lease.handle,active);
        if(closed.get())lease.cancel();
        return lease;
    }
    Future<?> submitTaskExternal(TaskExternalLease lease,Runnable work){
        if(lease==null||work==null||!lease.current()||closed.get())
            throw new IllegalStateException("visual request has no current process slot");
        return executor.submit(work);
    }

    /**
     * Distinct resident authority. Request retirement keeps the exact live child
     * and global slot; only task exit plus owned-generation absence can release.
     * The cold TaskExternalLease above is intentionally unchanged.
     */
    final class TaskResidentLease {
        final String taskId;
        private final RunHandle handle=new RunHandle();
        private final String workerGeneration,scopeToken;
        private final OwnedWorkerCancellation cancellation;
        private final Set<String> requestIds=new HashSet<String>(),requestNonces=new HashSet<String>();
        private String requestId,requestNonce;
        private long submitted,deadline;
        private int completedSequence,pendingSequence;
        private boolean requestReserved,processStarted,ending,released,taskRetired;
        private VlmResidentProcessSession session;
        private VlmInferenceAdapter.ResidentTaskRetirement taskRetirement;
        private TaskResidentLease(String taskId){
            this.taskId=taskId;
            workerGeneration=UUID.randomUUID().toString().replace("-","");
            scopeToken=UUID.randomUUID().toString().replace("-","");
            if(workerGeneration.equals(taskId)||workerGeneration.equals(handle.runId)
                    ||scopeToken.equals(taskId)||scopeToken.equals(handle.runId)||scopeToken.equals(workerGeneration))
                throw new IllegalStateException("resident original identities collided");
            cancellation=new OwnedWorkerCancellation(workerGeneration,taskId);
            handle.ownedCancellation=cancellation;
        }
        String generation(){return handle.runId;}
        String workerGeneration(){return workerGeneration;}
        String scopeToken(){return scopeToken;}
        boolean isCancellationRequested(){return handle.isCancellationRequested();}
        void cancel(){handle.cancel();}
        synchronized boolean current(){return !released&&active.get()==handle&&PROCESS_ACTIVE.get()==handle;}
        synchronized OwnedWorkerCancellation prepareRequest(String request,String nonce,int sequence,long start,long end){
            Process child=handle.child.get();
            if(!current()||ending||taskRetired||requestReserved||handle.isCancellationRequested()
                    ||!WarmProcessSession.validId(request)||!WarmProcessSession.validId(nonce)
                    ||request.equals(nonce)||request.equals(taskId)||request.equals(handle.runId)
                    ||request.equals(workerGeneration)||request.equals(scopeToken)
                    ||nonce.equals(taskId)||nonce.equals(handle.runId)||nonce.equals(workerGeneration)||nonce.equals(scopeToken)
                    ||sequence<1||sequence>64||sequence!=completedSequence+1
                    ||requestIds.contains(request)||requestNonces.contains(nonce)
                    ||start<=0||end<=start||end-start>120000000000L
                    ||processStarted&&(child==null||!child.isAlive()||session==null))
                throw new IllegalStateException("resident request ownership/sequence/deadline differs");
            requestId=request;requestNonce=nonce;pendingSequence=sequence;submitted=start;deadline=end;
            requestIds.add(request);requestNonces.add(nonce);requestReserved=true;return cancellation;
        }
        synchronized void attach(Process process,OwnedWorkerCancellation expected){
            if(!current()||!requestReserved||processStarted||process==null||expected!=cancellation
                    ||!handle.child.compareAndSet(null,process))
                throw new IllegalStateException("foreign resident child ownership");
            processStarted=true;cancellation.attach(process,workerGeneration,taskId);
            if(handle.isCancellationRequested())cancellation.cancel();
        }
        synchronized void bindSession(VlmResidentProcessSession actual)throws IOException{
            if(!current()||!requestReserved||actual==null||session!=null||handle.child.get()==null)
                throw new IllegalStateException("resident session is not exclusively owned");
            actual.requireOwner(handle.child.get(),cancellation,workerGeneration,taskId,handle.runId);session=actual;
        }
        synchronized boolean ownsRequest(String generation,String token,String request,String nonce,int sequence,
                OwnedWorkerCancellation expected,Process process){
            return current()&&requestReserved&&workerGeneration.equals(generation)&&scopeToken.equals(token)
                    &&requestId.equals(request)&&requestNonce.equals(nonce)&&pendingSequence==sequence
                    &&expected==cancellation&&handle.child.get()==process;
        }
        synchronized void retireRequest(VlmResidentProcessSession.Retirement proof,boolean terminalPublished)throws IOException{
            if(!current()||ending||taskRetired||!requestReserved||!terminalPublished||session==null
                    ||proof==null||handle.child.get()==null||handle.isCancellationRequested())
                throw new IllegalStateException("resident request cannot retire without live private authority");
            proof.requireHeld(session,handle.child.get(),true);
            if(!requestId.equals(proof.requestId)||!requestNonce.equals(proof.nonce)||pendingSequence!=proof.sequence
                    ||submitted!=proof.submitted||deadline!=proof.deadline)
                throw new IllegalStateException("resident retired proof belongs to a different original request");
            completedSequence=pendingSequence;requestReserved=false;
        }
        synchronized void endRequests(){
            if(!current())throw new IllegalStateException("resident model slot is not current");
            ending=true;
        }
        synchronized boolean requestPending(){return requestReserved;}
        private void requireTaskRetirement(VlmInferenceAdapter.ResidentTaskRetirement proof,boolean terminalRequired)throws Exception{
            if(proof==null)throw new IllegalStateException("private resident task retirement missing");
            Process child=handle.child.get();
            proof.requireHeld(this,child,cancellation,taskId,handle.runId,workerGeneration,scopeToken,
                    processStarted,session,terminalRequired);
        }
        synchronized void recordTaskExit(VlmInferenceAdapter.ResidentTaskRetirement proof)throws Exception{
            if(!current()||!ending||taskRetired)throw new IllegalStateException("resident task finalizer is not current");
            requireTaskRetirement(proof,false);
            taskRetirement=proof;taskRetired=true;requestReserved=false;
            // Keep handle.child and the global slot until terminal publication.
        }
        synchronized void releaseAfterTerminalPublication(boolean terminalPublished)throws Exception{
            if(released)return;
            if(!current()||!ending||requestReserved||!taskRetired||!terminalPublished)
                throw new IllegalStateException("resident task terminal has not proved full cleanup");
            requireTaskRetirement(taskRetirement,true);
            handle.child.set(null);handle.ownedCancellation=null;released=true;
            active.compareAndSet(handle,null);PROCESS_ACTIVE.compareAndSet(handle,null);
        }
    }
    TaskResidentLease reserveTaskResident(String taskId){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if(closed.get()||!WarmProcessSession.validId(taskId))
            throw new IllegalStateException("invalid resident task reservation");
        TaskResidentLease lease=new TaskResidentLease(taskId);claimProcess(lease.handle,active);
        if(closed.get())lease.cancel();return lease;
    }
    Future<?> submitTaskResident(TaskResidentLease lease,Runnable work){
        if(lease==null||work==null||!lease.current()||closed.get())
            throw new IllegalStateException("resident request has no current process slot");
        return executor.submit(work);
    }


    /** A Binder-owned model task. It never pretends to own java.lang.Process. */
    final class ServiceTaskLease {
        final String taskId;
        private final RunHandle handle=new RunHandle();
        private final RuntimeGeneration expected;
        private final LiteRt021BindingCleanup.Events binding=new LiteRt021BindingCleanup.Events();
        private boolean ending,released;
        private LiteRt021BindingCleanup.Retirement cleanupBindingProof;
        final boolean modelOnlyQualification;
        private ServiceTaskLease(String taskId,RuntimeGeneration expected,boolean modelOnly){this.taskId=taskId;this.expected=expected;modelOnlyQualification=modelOnly;}
        String generation(){return handle.runId;}
        synchronized boolean current(){return !released&&runtime==expected&&active.get()==handle&&PROCESS_ACTIVE.get()==handle;}
        boolean cancelled(){return handle.isCancellationRequested();}
        void cancel(){handle.cancel();}
        void cancellation(Runnable signal){
            synchronized(this){
                if(!current()||signal==null||handle.serviceCancellation!=null)throw new IllegalStateException("one owned service cancellation required");
                handle.serviceCancellation=signal;
            }
            if(cancelled())signal.run();
        }
        synchronized void dispatched(){
            if(!current()||ending||binding.wasDispatched()||cancelled())throw new IllegalStateException("service dispatch is not current");
            binding.dispatch();
        }
        synchronized void bindReturned(){
            if(!current())throw new IllegalStateException("service bind return has no current task");
            binding.returned();
        }
        synchronized boolean bindCallReturned(){return binding.hasReturned();}
        synchronized void attach(android.os.IBinder actual){
            // A late connection revokes pre-native absence and must use real Binder death.
            if(!current())throw new IllegalStateException("foreign service binder");
            binding.attach(actual);cleanupBindingProof=null;
        }
        synchronized void observedDeath(android.os.IBinder actual){
            if(current()&&binding.binder()==actual&&!actual.isBinderAlive())binding.death(actual);
        }
        synchronized void modelRequestDispatched(android.os.IBinder actual){
            if(!current()||ending||cancelled())throw new IllegalStateException("native request is no longer current");
            binding.request(actual);cleanupBindingProof=null;
        }
        synchronized boolean modelRequestDispatched(){return binding.requested();}
        synchronized void endRequests(){if(!current())throw new IllegalStateException("service model slot changed");ending=true;}
        synchronized boolean dispatchedAny(){return binding.wasDispatched();}
        synchronized boolean workerAttached(){return binding.attached();}
        synchronized boolean deathObserved(){return binding.death();}
        synchronized void connectionUnregistered(){
            if(!current())throw new IllegalStateException("service unregister does not own this task");
            binding.unregister();
        }
        synchronized boolean connectionWasUnregistered(){return binding.wasUnregistered();}
        synchronized void connectionCallbacksDrained(){
            if(!current()||!ending)throw new IllegalStateException("service callback drain is not retiring");
            binding.drain();
        }
        synchronized boolean cleanupBindingActive(){return binding.recovering();}
        synchronized boolean cleanupBindingEligible(){return current()&&ending&&binding.recoveryEligible();}
        synchronized void beginCleanupBinding(){
            if(!current()||!ending)throw new IllegalStateException("cleanup binding does not own retiring task");
            binding.beginRecovery();cleanupBindingProof=null;
        }
        synchronized void cleanupBindReturned(){if(!current())throw new IllegalStateException("cleanup task changed");binding.recoveryReturned();}
        synchronized void attachCleanupBinder(android.os.IBinder actual){
            if(!current()||!ending)throw new IllegalStateException("foreign cleanup binder");binding.attachRecovery(actual);
        }
        synchronized void cleanupConnectionUnregistered(){
            if(!current())throw new IllegalStateException("cleanup task changed");binding.unregisterRecovery();
        }
        synchronized void cleanupCallbacksDrained(){
            if(!current()||!ending)throw new IllegalStateException("cleanup task changed");binding.drainRecovery();
        }
        synchronized void retireCleanupBinding(LiteRt021BindingCleanup.Retirement proof){
            if(!current()||!ending||proof==null||!taskId.equals(proof.task)||!generation().equals(proof.worker)
                    ||proof.binder!=binding.binder()||proof.binder.isBinderAlive()||proof.pid<=0
                    ||!proof.evidence.optBoolean("worker_pid_esrch",false)
                    ||!proof.evidence.optBoolean("same_uid_worker_process_absent",false))
                throw new IllegalStateException("cleanup binding lacks exact death and acknowledged PID absence");
            binding.retireRecovery(proof.binder);cleanupBindingProof=proof;
        }
        synchronized String cleanupBasis(){return binding.basis();}
        synchronized JSONObject cleanupBindingEvidence(){return cleanupBindingProof==null?null:cleanupBindingProof.evidence;}
        synchronized boolean cleanupKnown(){return binding.known();}
        synchronized void retainForUserReconciliation(RetainedTaskReconciliation work){
            if(!current()||!ending||work==null)throw new IllegalStateException("no retained service cleanup");
            if(handle.retainedReconciliation==null)handle.retainedReconciliation=work;
        }
        synchronized LocalInference.TaskCleanup publishTerminal(String receiptSha){
            boolean known=cleanupKnown();
            if(!current()||!ending||receiptSha==null||!receiptSha.matches("[0-9a-f]{64}"))
                throw new IllegalStateException("same service task terminal publication required");
            if(known){
                synchronized(PROCESS_ADMISSION){
                    if(!current())throw new IllegalStateException("service slot changed before retirement");
                    handle.cancelTicket.observeNativeCleanup(true);
                    handle.serviceCancellation=null;handle.retainedReconciliation=null;released=true;
                    active.compareAndSet(handle,null);PROCESS_ACTIVE.compareAndSet(handle,null);
                }
            }
            return new LocalInference.TaskCleanup(known,binding.attached(),binding.death(),null,
                    generation(),taskId,true,receiptSha);
        }
    }
    ServiceTaskLease reserveTaskService(String taskId){
        return reserveServiceSlot(taskId,false);
    }
    /** The former LiteRT/Gemma diagnostic service is retired with the old models. */
    ServiceTaskLease reserveModelOnlyService(String taskId,int contextTokens){
        throw new IllegalStateException("LEGACY_MODEL_ONLY_SERVICE_RETIRED_HCSN_ONLY");
    }
    private ServiceTaskLease reserveServiceSlot(String taskId,boolean modelOnly){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        LocalInference.TaskCleanup.requireTaskId(taskId);
        final ServiceTaskLease lease;
        synchronized(PROCESS_ADMISSION){
            RuntimeGeneration expected=runtime;
            if(modelOnly)expected.configuration();else LiteRt021Contract.profile(expected.configuration());
            lease=new ServiceTaskLease(taskId,expected,modelOnly);
            claimProcess(lease.handle,active);
        }
        if(closed.get())lease.cancel();return lease;
    }
    Future<?> submitTaskService(ServiceTaskLease lease,Runnable work){
        if(lease==null||work==null||!lease.current()||closed.get())throw new IllegalStateException("no owned service model slot");
        return executor.submit(work);
    }

    /** Shares the existing single-model slot and visible Stop with a model-only native worker.
     * The caller must durably reserve its own diagnostic session before attaching a child,
     * and may release only after owned exit (or no start) and durable terminal publication.
     */
    public final class ExternalRunLease {
        private final RunHandle handle;private boolean released;
        private ExternalRunLease(RunHandle handle){this.handle=handle;}
        public String requestId(){return handle.runId;}
        public boolean isCancellationRequested(){return handle.isCancellationRequested();}
        public void cancel(){handle.cancel();}
        public synchronized void attach(Process process){
            if(released||process==null||!handle.child.compareAndSet(null,process))throw new IllegalStateException("invalid external child ownership");
            if(handle.isCancellationRequested()&&process.isAlive())process.destroy();
        }
        public synchronized void releaseAfterTerminalPublication(boolean cleanupKnown){
            if(!cleanupKnown)return;
            Process process=handle.child.get();if(process!=null&&process.isAlive())throw new IllegalStateException("external child still alive");
            if(released)return;released=true;handle.child.set(null);
            active.compareAndSet(handle,null);PROCESS_ACTIVE.compareAndSet(handle,null);
        }
    }
    public ExternalRunLease reserveExternal(String requestId){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())throw new IllegalStateException("external reservation must run on main thread");
        if(closed.get()||requestId==null||!requestId.matches("[0-9a-f]{32}"))throw new IllegalStateException("invalid external reservation");
        RunHandle handle=new RunHandle(requestId);
        claimProcess(handle,active);return new ExternalRunLease(handle);
    }
    /** A no-child capacity reservation for one actually read new-domain lease.
     * It does not acknowledge or bypass any legacy task/recovery barrier. */
    ExternalRunLease reserveExplicitReadOnlyRecovery(ExplicitReadOnlySession.RecoveryPermit permit)throws Exception{
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()||permit==null
                ||!(context instanceof LocalProbeApplication))throw new IllegalStateException("invalid explicit recovery admission");
        ((LocalProbeApplication)context).requireExplicitReadOnlyIdle(true);permit.requireCurrent(context);
        if(closed.get())throw new IllegalStateException("model capacity reservation is closed");
        RunHandle handle=new RunHandle(permit.lease.task);claimProcess(handle,active);return new ExternalRunLease(handle);
    }

    /** This new no-child slot never proves exit of the historical model worker. */
    ExternalRunLease reserveContactsModelReadRecovery(ContactsModelReadSession.RecoveryPermit permit)throws Exception{
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()||permit==null
                ||!(context instanceof LocalProbeApplication))throw new IllegalStateException("invalid Contacts model-read recovery admission");
        ((LocalProbeApplication)context).requireContactsModelReadIdle(true);permit.requireCurrent(context);
        if(closed.get())throw new IllegalStateException("model capacity reservation is closed");
        RunHandle handle=new RunHandle(permit.lease.task);claimProcess(handle,active);return new ExternalRunLease(handle);
    }


    /** Independent new task recovery permit; no legacy barrier is bypassed. */
    ExternalRunLease reserveExplicitAgentRecovery(ExplicitAgentSession.RecoveryPermit permit)throws Exception{
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()||permit==null
                ||!(context instanceof LocalProbeApplication))throw new IllegalStateException("invalid explicit task recovery admission");
        ((LocalProbeApplication)context).requireExplicitAgentIdle(true);permit.requireCurrent(context);
        if(closed.get())throw new IllegalStateException("model capacity reservation is closed");
        RunHandle handle=new RunHandle(permit.lease.task);claimProcess(handle,active);return new ExternalRunLease(handle);
    }

    /** Separate exact general-App recovery; cannot acknowledge legacy journals. */
    ExternalRunLease reserveGeneralAppRecovery(GeneralAppSession.RecoveryPermit permit)throws Exception{
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper()||permit==null
                ||!(context instanceof LocalProbeApplication))throw new IllegalStateException("invalid explicit task recovery admission");
        ((LocalProbeApplication)context).requireGeneralAppIdle(true);permit.requireCurrent(context);
        if(closed.get())throw new IllegalStateException("model capacity reservation is closed");
        RunHandle handle=new RunHandle(permit.lease.task);claimProcess(handle,active);return new ExternalRunLease(handle);
    }

    /** An aggregate startup barrier has no child attachment API and is never an external lease. */
    public final class RecoveryBarrier {
        private final LocalModelEngine owner=LocalModelEngine.this;
        private final RunHandle handle;
        private final RecoverySlotHandoff<RunHandle> handoff;
        private RecoveryBarrier(RunHandle handle,RecoverySlotHandoff<RunHandle> handoff){
            this.handle=handle;this.handoff=handoff;
        }
    }
    private static RecoverySlotHandoff.Slot<RunHandle> recoverySlot(final AtomicReference<RunHandle> value){
        return new RecoverySlotHandoff.Slot<RunHandle>(){
            @Override public RunHandle get(){return value.get();}
            @Override public boolean compareAndSet(RunHandle expected,RunHandle replacement){
                return value.compareAndSet(expected,replacement);
            }
        };
    }
    private void recoveryMainThread(){
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())
            throw new IllegalStateException("recovery ownership changes must run on main thread");
    }
    public RecoveryBarrier reserveRecoveryBarrier(){
        recoveryMainThread();
        if(closed.get())throw new IllegalStateException("engine is closed");
        RunHandle handle=new RunHandle();
        final RecoverySlotHandoff<RunHandle> handoff;
        synchronized(PROCESS_ADMISSION){
            if(ACTIVE_CANCELLATION.pending())throw new IllegalStateException("prior captured cancellation worker still active");
            handoff=RecoverySlotHandoff.acquire(recoverySlot(PROCESS_ACTIVE),recoverySlot(active),handle);
        }
        RecoveryBarrier barrier=new RecoveryBarrier(handle,handoff);
        if(closed.get())throw new IllegalStateException("engine closed while retaining recovery barrier");
        return barrier;
    }
    public boolean canReserveRecovery(RecoveryBarrier barrier){
        recoveryMainThread();
        return !ACTIVE_CANCELLATION.pending()&&!LocalProbeApplication.permissionPreparationBlocks(context)&&!closed.get()&&barrier!=null&&barrier.owner==this
                &&barrier.handle.child.get()==null&&barrier.handoff.canBorrow();
    }
    interface RecoveryCloseListener { void onClosed(RecoveryReservation reservation); }
    /** Fresh cancellation state per explicit confirmation; failure restores the same occupied barrier. */
    public final class RecoveryReservation implements RecoveryDispatch.Lease {
        private final RecoveryBarrier barrier;
        private final RunHandle handle;
        private final RecoverySlotHandoff<RunHandle>.Attempt attempt;
        private final AtomicBoolean released=new AtomicBoolean(false);
        private final AtomicBoolean closeFinished=new AtomicBoolean(false);
        private volatile RecoveryCloseListener closeListener;
        private RecoveryReservation(RecoveryBarrier barrier,RunHandle handle,
                RecoverySlotHandoff<RunHandle>.Attempt attempt){
            this.barrier=barrier;this.handle=handle;this.attempt=attempt;
        }
        public String transactionId(){return handle.runId;}
        boolean belongsTo(RecoveryBarrier expected){
            return expected!=null&&barrier==expected&&barrier.owner==LocalModelEngine.this;
        }
        boolean isCloseFinished(){return closeFinished.get();}
        boolean wasReleased(){return closeFinished.get()&&attempt.wasReleased();}
        void setCloseListener(RecoveryCloseListener listener){
            recoveryMainThread();
            if(listener==null||closeListener!=null||released.get())
                throw new IllegalStateException("recovery close listener already fixed");
            closeListener=listener;
        }
        public boolean isCancellationRequested(){
            return closed.get()||released.get()||handle.isCancellationRequested()||!attempt.isOwned();
        }
        void requireOwnedBy(RecoveryBarrier expected){
            if(expected==null||barrier!=expected||barrier.owner!=LocalModelEngine.this
                    ||isCancellationRequested()||handle.child.get()!=null)
                throw new IllegalStateException("recovery reservation is cancelled or has different ownership");
            attempt.requireOwned();
        }
        void commit(RecoveryBarrier expected){
            recoveryMainThread();requireOwnedBy(expected);attempt.commit();
        }
        @Override public void close(){
            if(!released.compareAndSet(false,true))return;
            try{
                synchronized(PROCESS_ADMISSION){
                    if(handle.child.get()!=null)
                        throw new IllegalStateException("recovery reservation unexpectedly owns a child");
                    if(closed.get()||handle.isCancellationRequested())attempt.retainBarrierOnClose();
                    attempt.close();
                }
            }finally{
                closeFinished.set(true);
                RecoveryCloseListener listener=closeListener;
                if(listener!=null){
                    try{listener.onClosed(this);}
                    catch(RuntimeException ignored){
                        // The Application still owns its references and can reconcile this receipt
                        // on its next main-thread entry; notification is never a release authority.
                    }
                }
            }
        }
    }
    public RecoveryReservation reserveRecovery(RecoveryBarrier barrier){
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        recoveryMainThread();
        if(closed.get()||barrier==null||barrier.owner!=this||barrier.handle.child.get()!=null)
            throw new IllegalStateException("owned recovery barrier is unavailable");
        RunHandle handle=new RunHandle();
        final RecoveryReservation reservation;
        synchronized(PROCESS_ADMISSION){
            if(ACTIVE_CANCELLATION.pending())throw new IllegalStateException("prior captured cancellation worker still active");
            reservation=new RecoveryReservation(barrier,handle,barrier.handoff.borrow(handle));
        }
        if(closed.get()){reservation.close();throw new IllegalStateException("engine closed during recovery handoff");}
        return reservation;
    }

    /**
     * Current in-process drain under a retained recovery reservation. Historical
     * process-exit receipts are checked separately by the background protocol.
     * Holding both admission slots prevents a new task or diagnostic between
     * this check and the caller's final private-evidence commit.
     */
    void requireBackgroundRecoveryQuiescent(RecoveryReservation reservation){
        synchronized(PROCESS_ADMISSION){
            if(reservation==null||reservation.barrier.owner!=this)
                throw new IllegalStateException("background recovery belongs to another engine");
            reservation.requireOwnedBy(reservation.barrier);
            if(closed.get()||PROCESS_ACTIVE.get()!=reservation.handle||active.get()!=reservation.handle
                    ||reservation.handle.child.get()!=null||warmActive.get()!=null
                    ||settingsReservation!=null||ACTIVE_CANCELLATION.pending()||!executorIdle()
                    ||LocalProbeApplication.permissionPreparationBlocks(context))
                throw new IllegalStateException("background recovery model work has not actually drained");
        }
    }

    /** Checks actual close ownership; it does not release or acknowledge any barrier. */
    boolean backgroundRecoveryReturnedToBarrier(RecoveryReservation reservation){
        synchronized(PROCESS_ADMISSION){
            return reservation!=null&&reservation.barrier.owner==this&&reservation.isCloseFinished()
                    &&!reservation.wasReleased()&&reservation.barrier.handle.child.get()==null
                    &&reservation.barrier.handoff.canBorrow();
        }
    }

    public RunHandle start(final Request request, final Listener listener) {
        LocalProbeApplication.requirePermissionPreparationIdle(context);
        if (request == null || listener == null) throw new IllegalArgumentException("request and listener required");
        if (closed.get()) throw new IllegalStateException("engine is closed");
        if(configuration().hcsnConfiguration())throw new IllegalStateException("HCSN has no text generation fallback; use original task-bound GPU forward");
        if(configuration().profile.mini5Moe())throw new IllegalStateException("Mini5 MoE requires the real bound background controller task");
        if(configuration().profile.mobi047())throw new IllegalStateException("Mobi047 requires the real bound background controller task");
        if(configuration().profile.litert021())throw new IllegalStateException("LiteRT requires the real bound General-mode controller task");
        if(configuration().profile.qwen4CompactV2())throw new IllegalStateException("Qwen4 Compact v2 requires the real bound General-mode controller task");
        final RunHandle handle = new RunHandle();
        handle.ownedCancellation=OwnedWorkerCancellation.forSingleRequest(handle.runId);
        claimProcess(handle,active);
        try {
            executor.execute(() -> execute(handle, request, listener));
        } catch (RuntimeException e) {
            active.compareAndSet(handle, null);
            PROCESS_ACTIVE.compareAndSet(handle, null);
            throw e;
        }
        return handle;
    }

    private void claimProcess(RunHandle handle,AtomicReference<RunHandle> local){
        synchronized(PROCESS_ADMISSION){
            if(closed.get()||settingsBlocked||ACTIVE_CANCELLATION.pending()||!PROCESS_ACTIVE.compareAndSet(null,handle))
                throw new IllegalStateException("local model, settings or captured cancellation still owns the process slot");
            handle.runtime=runtime;local.set(handle);
            LocalToolBenchmarkSession.modelSlotClaimed(this,handle);
        }
    }
    public boolean isBusy() { return settingsBlocked||PROCESS_ACTIVE.get() != null||ACTIVE_CANCELLATION.pending()||LocalProbeApplication.permissionPreparationBlocks(context); }
    public Result lastResult() { return lastResult; }
    /** Captures once under the same gate as all process admissions. Return is a request, never exit proof. */
    public void cancelActive() { cancelActive(false,null); }
    /** Ordinary explicit Stop may reconcile a failed retained task; lifecycle cancellation may not. */
    public void cancelActiveFromUser(Runnable presentationChanged) { cancelActive(true,presentationChanged); }
    private void cancelActive(boolean explicitUserStop,Runnable presentationChanged) {
        synchronized(PROCESS_ADMISSION){
            final RunHandle captured=active.get();
            if(captured==null||PROCESS_ACTIVE.get()!=captured)return;
            captured.requestCancellationOnly();lastCancellation=captured.cancelTicket;
            ACTIVE_CANCELLATION.request(captured.cancelTicket,new TaskCancellationQueue.Lease(){public boolean current(String runId){
                return captured.runId.equals(runId)&&active.get()==captured&&PROCESS_ACTIVE.get()==captured;
            }},new Runnable(){public void run(){captured.cancel();}});
            if(explicitUserStop)queueRetainedReconciliation(captured,presentationChanged);
        }
    }
    private void queueRetainedReconciliation(final RunHandle captured,final Runnable presentationChanged){
        final RetainedTaskReconciliation work=captured.retainedReconciliation;
        if(work==null||closed.get()||!captured.retainedReconciliationQueued.compareAndSet(false,true))return;
        final long submitted=System.nanoTime(),deadline=submitted+work.windowNanos();
        try{executor.execute(new Runnable(){public void run(){
            try{
                synchronized(PROCESS_ADMISSION){
                    if(closed.get()||active.get()!=captured||PROCESS_ACTIVE.get()!=captured
                            ||captured.retainedReconciliation!=work)return;
                }
                // Queue time and cancellation drain consume this one new user window.
                if(!captured.cancelTicket.awaitDrain(Math.max(0,TimeUnit.NANOSECONDS.toMillis(deadline-System.nanoTime()))))return;
                work.reconcile(submitted,deadline);
            }catch(InterruptedException interrupted){Thread.currentThread().interrupt();}
            finally{
                captured.retainedReconciliationQueued.set(false);
                if(presentationChanged!=null)try{presentationChanged.run();}catch(RuntimeException ignored){}
            }
        }});}catch(java.util.concurrent.RejectedExecutionException rejected){captured.retainedReconciliationQueued.set(false);}
    }

    /** Private reference captured by this App-owned diagnostic at the existing admission point.
     * It is not reconstructed from a PID, JSON record or old task identifier. */
    final class BenchmarkSlot {
        private final RunHandle original;
        private final RuntimeGeneration originalRuntime;
        private final LocalToolBenchmarkSession.Permit originalPermit;
        private boolean currentAbsenceRetired;
        private BenchmarkSlot(RunHandle original,LocalToolBenchmarkSession.Permit permit){
            this.original=original;originalRuntime=original.runtime;originalPermit=permit;
        }
        String generation(){return original.runId;}
        String taskId(){return originalPermit.taskId;}
        void cancelOriginal(LocalToolBenchmarkSession.RecoveryPermit permit){
            permit.requireOriginalSlot(this);
            synchronized(PROCESS_ADMISSION){
                if(currentAbsenceRetired)return;
                if(active.get()!=original||PROCESS_ACTIVE.get()!=original)
                    throw new IllegalStateException("benchmark original model slot is no longer held");
                // Same original cancellation object/policy; no PID or replacement Process.
                cancelActive(true,null);
            }
        }
        boolean stillHeld(LocalToolBenchmarkSession.RecoveryPermit permit){
            permit.requireOriginalSlot(this);
            synchronized(PROCESS_ADMISSION){
                if(currentAbsenceRetired)return false;
                if(active.get()==original&&PROCESS_ACTIVE.get()==original)return true;
                if(active.get()==null&&PROCESS_ACTIVE.get()==null&&warmActive.get()==null)return false;
                throw new IllegalStateException("a different model slot cannot be borrowed by diagnostic recovery");
            }
        }
        java.util.Map<String,Object> requireQuiet(LocalToolBenchmarkSession.RecoveryPermit permit){
            permit.requireOriginalSlot(this);
            synchronized(PROCESS_ADMISSION){
                if(currentAbsenceRetired||closed.get()||runtime!=originalRuntime
                        ||active.get()!=original||PROCESS_ACTIVE.get()!=original||settingsReservation!=null
                        ||ACTIVE_CANCELLATION.pending()||!executorIdle()||original.retainedReconciliationQueued.get()
                        ||original.serviceCancellation!=null)
                    throw new IllegalStateException("benchmark original model work has not actually drained");
                WarmTask warm=warmActive.get();
                if(warm!=null&&(warm.owner!=original||!warm.taskId.equals(taskId())||warm.runtime!=originalRuntime
                        ||warm.request.get()!=null||warm.finisher!=null&&!warm.finisher.isDone()))
                    throw new IllegalStateException("benchmark warm worker/callback is not drained");
                Process child=original.child.get();Integer exit=null;
                if(child!=null){
                    if(child.isAlive())throw new IllegalStateException("original model Process is still alive");
                    exit=child.exitValue();
                }
                java.util.Map<String,Object> out=new java.util.LinkedHashMap<>();
                out.put("schema","hepta.local-tool-benchmark.original-slot-drain.v1");
                out.put("logical_run_id",original.runId);out.put("task_id",taskId());
                out.put("original_runtime_generation",originalRuntime.id);out.put("original_slot_reference_held",true);
                out.put("executor_and_cancellation_drained",true);out.put("process_handle_present",child!=null);
                out.put("direct_process_exit_observed",child!=null);out.put("actual_exit_code",exit);
                out.put("native_sdk_cleanup_inferred",false);out.put("current_absence_still_required",true);
                return out;
            }
        }
        void retireCurrentAbsence(LocalToolBenchmarkSession.RecoveryPermit permit,LocalToolBenchmarkRecoveryClient.Verified proof){
            permit.requireVerified(proof);requireQuiet(permit);
            synchronized(PROCESS_ADMISSION){
                permit.requireOriginalSlot(this);
                if(active.get()!=original||PROCESS_ACTIVE.get()!=original||!executorIdle()
                        ||ACTIVE_CANCELLATION.pending()||original.retainedReconciliationQueued.get())
                    throw new IllegalStateException("original model slot changed before current absence commit");
                Process child=original.child.get();
                if(child!=null&&child.isAlive())throw new IllegalStateException("old worker became live");
                WarmTask warm=warmActive.get();
                if(warm!=null&&(warm.owner!=original||warm.request.get()!=null
                        ||warm.finisher!=null&&!warm.finisher.isDone()||!warmActive.compareAndSet(warm,null)))
                    throw new IllegalStateException("original warm slot changed before current absence commit");
                // The complete original failure/SDK receipt stays unchanged. This new,
                // independently verified current-absence receipt releases only these references.
                if(!active.compareAndSet(original,null)||!PROCESS_ACTIVE.compareAndSet(original,null))
                    throw new IllegalStateException("original diagnostic slot ownership changed at commit");
                currentAbsenceRetired=true;
            }
        }
    }
    BenchmarkSlot captureBenchmarkSlot(RunHandle original,LocalToolBenchmarkSession.Permit permit){
        permit.requireEngineAdmission(this);
        synchronized(PROCESS_ADMISSION){
            if(original==null||active.get()!=original||PROCESS_ACTIVE.get()!=original
                    ||original.runtime!=runtime||runtime!=permit.run.runtime)
                throw new IllegalStateException("diagnostic did not capture its actual newly claimed model slot");
            return new BenchmarkSlot(original,permit);
        }
    }

    JSONObject cancellationEvidence(){TaskCancellationQueue.Ticket value=lastCancellation;return value==null?null:new JSONObject(value.evidence());}
    public File modelDirectory() { return modelDirectory(configuration()); }
    public File modelFile() { return modelFile(configuration()); }
    private File modelDirectory(LocalRuntimeConfig config){return new File(files,config.hcsnConfiguration()?"hcsn-model":config.profile.mini5Moe()?Mini5MoePins.MODEL_DIRECTORY:config.profile.qwen4CompactV2()?Qwen4GeneralAssets.modelDirectory():config.profile.mobi047()?"mobi047-model":config.profile.visual()?config.profile.visualDirectory():"model");}
    private File modelFile(LocalRuntimeConfig config){return new File(modelDirectory(config),config.profile.fileName);}
    public LocalRuntimeConfig configuration() { return runtime.configuration(); }
    /** Read-only identity for a service-owned router; no runtime refresh or publication. */
    RuntimeGeneration runtimeGeneration(){return runtime;}
    /** Read-only admission: the original source snapshot, asset bytes and numerical ABI. */
    org.trillionnium.hepta.hcsn.HcsnModel requireHcsnModel(RuntimeGeneration expected)throws Exception{
        if(expected==null||runtime!=expected||closed.get()||settingsBlocked||expected.source==null
                ||!expected.configuration().hcsnConfiguration())
            throw new IllegalStateException("HCSN runtime generation is unavailable or retired");
        LeasedStemPhoneAssets.requireLegacy(expected.configuration());
        expected.source.unchanged();
        org.trillionnium.hepta.hcsn.HcsnModel model=HcsnRuntimeAssets.read(context);
        expected.source.unchanged();
        if(runtime!=expected||closed.get()||settingsBlocked)
            throw new IllegalStateException("HCSN runtime generation changed during asset admission");
        return model;
    }
    /** Two pinned assets for the distinct state316 ABI; never a Run or lease. */
    LeasedStemStartAssets requireLeasedStemStartAssets(RuntimeGeneration expected)throws Exception{
        if(expected==null||runtime!=expected||closed.get()||settingsBlocked||expected.source==null
                ||!expected.configuration().leasedStemPhoneConfiguration())
            throw new IllegalStateException("LEASED316_START_RUNTIME_UNAVAILABLE");
        expected.source.unchanged();
        LeasedStemStartAssets proof=LeasedStemStartAssets.read(context,expected);
        expected.source.unchanged();
        if(runtime!=expected||closed.get()||settingsBlocked)
            throw new IllegalStateException("LEASED316_START_RUNTIME_CHANGED_DURING_ASSET_READ");
        proof.require(expected);
        return proof;
    }
    static RuntimeGeneration generation(RuntimeConfigTransaction.Snapshot source,ModelFileVerifier verifier)throws Exception{
        return new RuntimeGeneration(RuntimeConfigTransaction.decode(source),source,verifier,null);
    }
    boolean settingsBlocked(){return settingsBlocked;}
    private boolean executorIdle(){return executor.getActiveCount()==0&&executor.getQueue().isEmpty();}
    boolean settingsAdmissionAvailable(boolean restoring){
        synchronized(PROCESS_ADMISSION){
            return !closed.get()&&(!settingsBlocked||restoring)&&settingsReservation==null
                    &&PROCESS_ACTIVE.get()==null&&active.get()==null&&warmActive.get()==null
                    &&!ACTIVE_CANCELLATION.pending()&&executorIdle();
        }
    }
    /** The immutable sample used by this reservation; never a later diagnostic reread. */
    static final class SettingsMemoryCheck {
        final SettingsReservation owner;final LocalRuntimeConfig configuration;final MemoryAvailability memory;final long elapsedMs;
        SettingsMemoryCheck(SettingsReservation owner,LocalRuntimeConfig configuration,MemoryAvailability memory,long elapsedMs){
            this.owner=owner;this.configuration=configuration;this.memory=memory;this.elapsedMs=elapsedMs;
        }
    }
    /** A settings reservation cannot attach a Process, signal a PID or borrow recovery authority. */
    final class SettingsReservation {
        private final LocalModelEngine owner=LocalModelEngine.this;
        private final RunHandle handle=new RunHandle();
        final RuntimeGeneration previous;
        private RuntimeGeneration expected;
        private boolean finished;
        private SettingsReservation(RuntimeGeneration previous){this.previous=previous;expected=previous;}
        void requireOwned(){
            synchronized(PROCESS_ADMISSION){
                if(finished||settingsReservation!=this||PROCESS_ACTIVE.get()!=handle
                        ||active.get()!=null||warmActive.get()!=null||handle.child.get()!=null
                        ||ACTIVE_CANCELLATION.pending()||!executorIdle()||runtime!=expected)
                    throw new IllegalStateException("settings reservation is no longer exclusive");
            }
        }
    }
    SettingsReservation reserveSettings(boolean restoring){
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())
            throw new IllegalStateException("settings must be requested by the ordinary owner UI");
        synchronized(PROCESS_ADMISSION){
            if(!settingsAdmissionAvailable(restoring))throw new IllegalStateException("model or settings work is not idle");
            SettingsReservation value=new SettingsReservation(runtime);
            if(!PROCESS_ACTIVE.compareAndSet(null,value.handle))throw new IllegalStateException("model slot changed");
            settingsReservation=value;return value;
        }
    }
    private void requireSettingsOwner(SettingsReservation lease){
        if(lease==null||lease.owner!=this)throw new IllegalStateException("settings reservation belongs to another engine");
        lease.requireOwned();
    }
    SettingsMemoryCheck settingsMemoryCheck(SettingsReservation lease){
        requireSettingsOwner(lease);SettingsMemoryCheck value=settingsMemoryCheck;
        return value!=null&&value.owner==lease?value:null;
    }
    ModelFileVerifier verifySettingsModel(SettingsReservation lease,LocalRuntimeConfig selected)throws Exception{
        requireSettingsOwner(lease);RuntimeConfigTransaction.requireSupported(selected);
        ActivityManager.MemoryInfo info=memoryInfo();
        MemoryAvailability memory=MemoryAvailability.read(info.availMem,info.totalMem,info.lowMemory);
        settingsMemoryCheck=new SettingsMemoryCheck(lease,selected,memory,android.os.SystemClock.elapsedRealtime());
        if(!memory.admits(selected.profile.minimumAvailableBytes))
            throw new ModelSettingsMemoryRefusal(selected,memory);
        if(selected.hcsnConfiguration()){
            // The selected numerical checkpoint is an exact APK asset.
            LeasedStemPhoneAssets.verifyConfiguration(context,selected);
            requireSettingsOwner(lease);return new ModelFileVerifier();
        }
        File directory=modelDirectory(selected).getCanonicalFile(),model=modelFile(selected).getCanonicalFile();
        String directoryName=selected.profile.mini5Moe()?Mini5MoePins.MODEL_DIRECTORY:selected.profile.qwen4CompactV2()?Qwen4GeneralAssets.modelDirectory():selected.profile.mobi047()?"mobi047-model":selected.profile.visual()?selected.profile.visualDirectory():"model";
        if(!directory.equals(new File(files.getCanonicalFile(),directoryName))||!directory.isDirectory()
                ||!model.getParentFile().equals(directory)||!model.getName().equals(selected.profile.fileName))
            throw new IOException("selected model is not the pinned app-private GGUF");
        android.system.StructStat before=settingsFile(model,selected.profile.bytes);
        VlmResultContract.Profile visual=selected.profile.visual()?VlmResultContract.named(selected.profile.id):null;
        File projector=visual==null?null:new File(directory,visual.projectorFilename);
        android.system.StructStat projectorBefore=projector==null?null:settingsFile(projector,visual.projectorBytes);
        ModelFileVerifier verifier=new ModelFileVerifier();
        verifier.verify(model,selected.profile,()->closed.get());
        if(projector!=null)new ModelFileVerifier().verifyPinned(projector,selected.profile.id+"/projector",
                visual.projectorFilename,visual.projectorBytes,visual.projectorSha256,()->closed.get());
        if(selected.profile.mobi047())Mobi047Assets.requireBundleLayout(directory);
        if(selected.profile.mini5Moe())Mini5MoeAssets.requireBundleLayout(directory);
        if(selected.profile.qwen4CompactV2())Qwen4GeneralAssets.requireModelsDirectory(directory);
        settingsFileUnchanged(model,before);
        if(projector!=null)settingsFileUnchanged(projector,projectorBefore);
        requireSettingsOwner(lease);return verifier;
    }
    private static android.system.StructStat settingsFile(File file,long bytes)throws Exception{
        if(!file.getAbsoluteFile().equals(file.getCanonicalFile()))
            throw new IOException("selected model asset is aliased");
        android.system.StructStat stat=Os.lstat(file.getPath());
        if(!android.system.OsConstants.S_ISREG(stat.st_mode)||stat.st_uid!=android.os.Process.myUid()
                ||stat.st_nlink!=1||stat.st_size!=bytes)
            throw new IOException("selected model asset owner, type, link count or size differs");
        return stat;
    }
    private static void settingsFileUnchanged(File file,android.system.StructStat before)throws Exception{
        android.system.StructStat after=settingsFile(file,before.st_size);
        if(before.st_dev!=after.st_dev||before.st_ino!=after.st_ino||before.st_size!=after.st_size
                ||before.st_uid!=after.st_uid||before.st_gid!=after.st_gid||before.st_mode!=after.st_mode
                ||before.st_nlink!=after.st_nlink||before.st_mtime!=after.st_mtime||before.st_ctime!=after.st_ctime)
            throw new IOException("selected model asset identity changed during verification");
    }
    void publishSettings(SettingsReservation lease,RuntimeGeneration next){
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())
            throw new IllegalStateException("settings generation publication must run on main");
        synchronized(PROCESS_ADMISSION){
            requireSettingsOwner(lease);
            if(closed.get()||next==null||next.error!=null||next.source==null)
                throw new IllegalStateException("settings generation is unavailable");
            runtime=next;lease.expected=next;
        }
    }
    void finishSettings(SettingsReservation lease,boolean exactStorageKnown){
        if(android.os.Looper.myLooper()!=android.os.Looper.getMainLooper())
            throw new IllegalStateException("settings completion must run on main");
        synchronized(PROCESS_ADMISSION){
            requireSettingsOwner(lease);settingsBlocked=!exactStorageKnown;
            if(!PROCESS_ACTIVE.compareAndSet(lease.handle,null))throw new IllegalStateException("settings slot changed");
            lease.finished=true;settingsReservation=null;settingsMemoryCheck=null;
        }
    }
    public long availableMemoryBytes() {
        ActivityManager.MemoryInfo info = memoryInfo();
        return MemoryAvailability.read(info.availMem,info.totalMem,info.lowMemory).availableBytes;
    }
    private ActivityManager.MemoryInfo memoryInfo() {
        ActivityManager.MemoryInfo info = new ActivityManager.MemoryInfo();
        ((ActivityManager)context.getSystemService(Context.ACTIVITY_SERVICE)).getMemoryInfo(info);
        return info;
    }

    private void execute(RunHandle h, Request r, Listener listener) { execute(h,r,listener,null); }

    private static OwnedWorkerCancellation.Exit cancelSingleRequest(RunHandle h,Process actual){
        OwnedWorkerCancellation cancellation=h==null?null:h.ownedCancellation;
        if(h==null||h.taskOwner!=null||actual==null||h.child.get()!=actual||cancellation==null
                ||!h.runId.equals(cancellation.generation)||!h.runId.equals(cancellation.taskId))
            throw new IllegalStateException("original single-request Process and run owner required");
        cancellation.attach(actual,h.runId,h.runId);
        return cancellation.awaitCancellation();
    }

    private void execute(RunHandle h, Request r, Listener listener, WarmTask task) {
        long start = SystemClock.elapsedRealtime();
        File run = new File(new File(files, "runs"), h.runId);
        JSONObject receipt = new JSONObject(), nativeResult = new JSONObject();
        String raw = "", status = "preflight_failed", error = null;
        byte[] rawBytes=new byte[0];
        Integer exit = null;
        boolean observed = false, complete = false, timedOut = false, forceSent = false;
        Process process = task==null?null:task.owner.child.get();
        WarmProcessSession.Reply warmReply=null;
        OwnedGenerationScope singleRequestScope=null;boolean singleRequestHelperExited=true;
        SdkExceptionFailure failedSdkProof=null;NativeContextBudgetFailure contextBudgetFailure=null;
        final GeneralLfmToolProtocol.Exchange toolExchange=r.controllerGrammar==null?null:r.controllerGrammar.lfm3Tools;
        try {
            privateDirectory(files.getCanonicalFile());
            privateDirectory(new File(files, "runs").getCanonicalFile());
            privateDirectory(run = run.getCanonicalFile());
            put(receipt, "schema", task==null?"hepta.local-model.receipt.v2":"hepta.local-model.task-request.v1");
            if(task!=null){put(receipt,"worker_generation",task.generation());put(receipt,"task_id",task.taskId);}
            put(receipt, "run_id", h.runId);
            put(receipt, "app_uid", android.os.Process.myUid());
            put(receipt, "app_pid", android.os.Process.myPid());
            put(receipt, "parent_death_guard_requested", true);
            put(receipt, "expected_parent_pid", android.os.Process.myPid());
            put(receipt, "parent_death_guard_is_cleanup_proof", false);
            put(receipt, "package_name", context.getPackageName());
            RuntimeGeneration snapshot=h.runtime;
            if(snapshot==null||(task!=null&&snapshot!=task.runtime))
                throw new IOException("request lacks its original runtime generation");
            LocalRuntimeConfig config = snapshot.configuration();
            snapshot.source.unchanged();
            requirePrefillRequest(r,config,task);
            final String requestCompute=r.prefillCase==null?config.compute:r.prefillCase.compute();
            if(r.prefillCase!=null){put(receipt,"prefill_case",r.prefillCase.id);put(receipt,"saved_compute",config.compute);
                put(receipt,"saved_configuration_modified",false);put(receipt,"prefill_diagnostic_only",true);}
            put(receipt,"runtime_generation_id",snapshot.id);
            put(receipt,"runtime_configuration_sha256",snapshot.source.sha());
            put(receipt,"runtime_configuration_present",snapshot.source.exists);
            if(config.profile.visual())throw new IOException("visual tasks require their current-frame adapter");
            if(toolExchange!=null)toolExchange.requireRequest(config,task==null?null:task.taskId,r.prompt,r.systemPrompt,r.controllerGrammar);
            else if(r.controllerGrammar!=null&&GeneralLfmToolProtocol.isToolGrammar(r.controllerGrammar.text))
                throw new IOException("Native tool grammar has no original typed exchange");
            put(receipt, "runtime", LocalRuntimeConfig.RUNTIME);
            put(receipt, "mode", LocalRuntimeConfig.MODE);
            put(receipt, "model_id", config.profile.repository);
            put(receipt, "model_profile", config.profile.id);
            put(receipt, "model_revision", config.profile.revision);
            put(receipt, "compute_requested", requestCompute);
            put(receipt, "context_tokens", config.contextTokens);
            put(receipt, "fallback_allowed", false);
            put(receipt, "image_sent_to_model", false);
            put(receipt, "hardware_execution_independently_verified", false);
            put(receipt, "sdk_version_expected", LocalRuntimeConfig.SDK_VERSION);
            put(receipt, "sdk_source_commit_expected", LocalRuntimeConfig.SDK_COMMIT);
            put(receipt, "production_agent_ready", false);
            put(receipt, "phone_actions_supported_by_engine", false);
            put(receipt, "automatic_retry", false);
            put(receipt, "started_wall_ms", System.currentTimeMillis());
            put(receipt, "minimum_available_memory_bytes", config.profile.minimumAvailableBytes);
            validateText(r.prompt, true);
            validateText(r.systemPrompt, false);
            if (r.imageOrNull != null) throw new IOException("selected text profile cannot contain an image");
            if (r.maxTokens < 1 || r.maxTokens > 1024) throw new IOException("maxTokens must be 1..1024");
            if (r.timeoutMs < 1000 || r.timeoutMs > 300000) throw new IOException("timeoutMs must be 1000..300000");
            ActivityManager.MemoryInfo memory = memoryInfo();
            MemoryAvailability admission=MemoryAvailability.read(memory.availMem,memory.totalMem,memory.lowMemory);
            recordMemory(receipt,admission,"before");
            put(receipt, "total_memory_bytes", memory.totalMem);
            put(receipt, "android_low_memory", memory.lowMemory);
            boolean retained=task!=null&&task.session!=null;
            put(receipt,"model_memory_already_reserved",retained);
            put(receipt,"memory_admission_scope",retained?"existing_owned_instance_no_second_weight_reservation":"new_model_instance");
            if (!admission.admits(retained?0:config.profile.minimumAvailableBytes)) {
                status = "insufficient_memory";
                throw new IOException("selected model refused: available physical RAM below profile threshold, invalid measurement, or Android lowMemory=true; source="+admission.source);
            }
            File model = modelDirectory(config).getCanonicalFile();
            if (!model.getParentFile().equals(files.getCanonicalFile()) || !model.isDirectory())
                throw new IOException("model must be imported into app private files/model");
            File selectedModel = modelFile(config).getCanonicalFile();
            if (!selectedModel.getParentFile().equals(model) || !selectedModel.getName().equals(config.profile.fileName))
                throw new IOException("only the selected pinned app-private GGUF is accepted");
            if (h.isCancellationRequested()) { status = "cancelled_before_start"; throw new IOException("cancel requested before model verification"); }
            snapshot.verifier.verify(selectedModel,config.profile, () -> h.isCancellationRequested());
            File nativeDir = new File(context.getApplicationInfo().nativeLibraryDir).getCanonicalFile();
            File runner = new File(nativeDir, prefillRunnerName(r.prefillCase)).getCanonicalFile();
            if (!runner.getParentFile().equals(nativeDir) || !runner.isFile() || !runner.canExecute())
                throw new IOException("installed nativeLibraryDir runner unavailable");
            if (!new File(nativeDir, "libgeniex_plugin_llama_cpp.so").isFile()) throw new IOException("llama_cpp plugin not installed");
            if(r.prefillCase!=null){
                MobiMindPrivateFiles.Read executable=MobiMindPrivateFiles.read(runner,1048576,false);
                requirePrefillRunnerIdentity(r.prefillCase,executable.bytes);
                executable.unchangedPath();put(receipt,"prefill_runner_sha256",prefillRunnerSha(r.prefillCase));
                put(receipt,"prefill_runner_file",prefillRunnerName(r.prefillCase));
                put(receipt,"prefill_control_id",r.prefillCase.controlId());
                if(r.prefillCase.gdnSelect!=0)put(receipt,"prefill_gdn_select",r.prefillCase.gdnSelect);
                if(r.prefillCase.opLowerSelect==0)put(receipt,"prefill_oplower_select",0);
            }
            put(receipt, "model_directory", model.getPath());
            put(receipt, "model_path", selectedModel.getPath());
            put(receipt, "model_sha256_verified", config.profile.sha256);
            put(receipt, "native_library_directory", nativeDir.getPath());
            put(receipt, "runner_path", runner.getPath());
            File prompt = new File(run, "prompt.txt"), system = new File(run, "system.txt");
            writePrivate(prompt, r.prompt.getBytes(StandardCharsets.UTF_8));
            if (r.systemPrompt != null && !r.systemPrompt.isEmpty()) writePrivate(system, r.systemPrompt.getBytes(StandardCharsets.UTF_8));
            if(toolExchange!=null){
                writePrivate(new File(run,"tool-dialogue.txt"),toolExchange.packet());
                writePrivate(new File(run,"controller-grammar.gbnf"),toolExchange.policy.text.getBytes(StandardCharsets.UTF_8));
                put(receipt,toolExchange.metadataKey(),toolExchange.requestEvidence(run,null,null));
            }
            File grammar=null;
            if(r.controllerGrammar!=null){
                grammar=new File(run,"grammar.gbnf");
                writePrivate(grammar,r.controllerGrammar.text.getBytes(StandardCharsets.UTF_8));
                put(receipt,"grammar_schema",r.controllerGrammar.schema);
                put(receipt,"grammar_sha256",r.controllerGrammar.sha256);
                put(receipt,"grammar_observation_id",r.controllerGrammar.observationId);
                put(receipt,"grammar_current_package",r.controllerGrammar.currentPackage);
                put(receipt,"grammar_file",grammar.getPath());
                ObservedTargetLabels targets=r.controllerGrammar.targets;
                put(receipt,"target_label_contract",new JSONObject().put("schema",ObservedTargetLabels.SCHEMA)
                        .put("encoding",ObservedTargetLabels.ENCODING).put("observation_id",targets.observationId)
                        .put("package",targets.packageName).put("sha256",targets.sha256).put("pairs_count",targets.labels.size()));
                ObservedAppLabels apps=r.controllerGrammar.appLabels;
                if(apps!=null)put(receipt,"app_label_contract",new JSONObject().put("schema",ObservedAppLabels.SCHEMA)
                        .put("encoding",ObservedAppLabels.ENCODING).put("observation_id",apps.observationId)
                        .put("package",apps.currentPackage).put("sha256",apps.sha256).put("pairs_count",apps.labels.size()));
            }
            File resultFile = new File(run, "native-result.json"), rawFile = new File(run, "raw-text.txt");
            File logDirectory=task==null?run:task.directory();privateDirectory(logDirectory);
            File stdout = new File(logDirectory, "stdout.log"), stderr = new File(logDirectory, "stderr.log");
            if(task==null||task.session==null){writePrivate(stdout, new byte[0]); writePrivate(stderr, new byte[0]);}
            List<String> args = new ArrayList<>(Arrays.asList(runner.getPath(),
                "--expected-parent-pid", Integer.toString(android.os.Process.myPid()),
                "--model-profile", config.profile.id,
                "--request-id", h.runId, "--mode", LocalRuntimeConfig.MODE, "--runtime", LocalRuntimeConfig.RUNTIME, "--compute", requestCompute,
                "--model", selectedModel.getPath(), "--prompt-file", prompt.getPath(),
                "--result-file", resultFile.getPath(), "--text-file", rawFile.getPath(),
                "--ctx-size", Integer.toString(config.contextTokens), "--max-tokens", Integer.toString(r.maxTokens),
                "--threads", Integer.toString(config.threads), "--timeout-ms", Long.toString(r.timeoutMs), "--log-level", "debug"));
            if (system.isFile()) { args.add("--system-file"); args.add(system.getPath()); }
            if (grammar != null) { args.add("--grammar-file"); args.add(grammar.getPath()); }
            if(task!=null){args.add("--warm-generation");args.add(task.generation());args.add("--warm-task-id");args.add(task.taskId);
                args.add("--warm-session-dir");args.add(task.directory().getPath());}
            else args.add("--hepta-owned-once-v1");
            if(r.prefillCase!=null){args.add("--hepta-prefill-diagnostic-v1");args.add(r.prefillCase.id);}
            put(receipt, "argv", task==null||task.session==null?new JSONArray(args):JSONObject.NULL);
            put(receipt,"worker_started_this_request",task==null||task.session==null);
            put(receipt, "prompt_sha256", sha256(r.prompt.getBytes(StandardCharsets.UTF_8)));
            put(receipt, "grammar_constraint_enabled", r.controllerGrammar != null);
            put(receipt, "stdout_file", stdout.getPath()); put(receipt, "stderr_file", stderr.getPath());
            if (h.isCancellationRequested()) { status = "cancelled_before_start"; throw new IOException("cancel requested before start"); }
            if(task!=null&&task.session==null){
                if(task.generationScope!=null)throw new IOException("generation scope already prepared");
                task.generationScope=new OwnedGenerationScope(files,runner,task.generation(),task.taskId,task.scopeToken);
            }else if(task==null){
                if(h.taskOwner!=null||h.ownedCancellation==null
                        ||!h.runId.equals(h.ownedCancellation.generation)||!h.runId.equals(h.ownedCancellation.taskId))
                    throw new IOException("single-request cancellation owner unavailable");
                singleRequestScope=new OwnedGenerationScope(files,runner,h.runId,h.runId,
                        UUID.randomUUID().toString().replace("-",""));
            }
            ProcessBuilder builder = new ProcessBuilder(args);
            builder.directory(run);
            if(task==null)builder.redirectOutput(stdout);
            builder.redirectError(stderr);
            Map<String, String> env = builder.environment();
            if(task!=null){
                if(task.generationScope==null)throw new IOException("generation scope unavailable before worker start");
                task.generationScope.initialEnvironment(env,task.cancellation);
            }else singleRequestScope.initialEnvironment(env,h.ownedCancellation);
            env.put("LD_LIBRARY_PATH", nativeDir.getPath() + ":/vendor/lib64");
            env.put("ADSP_LIBRARY_PATH", nativeDir.getPath() + ";/vendor/lib/rfsa/adsp;/system/lib/rfsa/adsp;/dsp");
            env.put("HEPTA_LOCAL_NATIVE_LIB_DIR", nativeDir.getPath());
            env.remove("GENIEX_QAIRT_LIB");
            // llama_cpp resolves its backend/DSP libraries from this directory.
            // The native adapter registers the renamed plugin explicitly.
            env.put("GENIEX_PLUGIN_PATH", nativeDir.getPath());
            if ("gpu".equals(config.compute)) {
                File cacheRoot = context.getCacheDir();
                if (cacheRoot == null) throw new IOException("app cache directory unavailable");
                cacheRoot = cacheRoot.getCanonicalFile();
                File kernelCache = new File(cacheRoot, "hepta-opencl-kernels");
                if (!cacheRoot.equals(kernelCache.getCanonicalFile().getParentFile()))
                    throw new IOException("OpenCL kernel cache must stay inside app cache");
                MobiMindPrivateFiles.directory(kernelCache, false);
                if (!kernelCache.equals(kernelCache.getCanonicalFile()))
                    throw new IOException("OpenCL kernel cache path changed");
                env.put("GGML_OPENCL_KERNEL_CACHE_DIR", kernelCache.getPath());
                put(receipt, "opencl_kernel_cache_directory", kernelCache.getPath());
            }
            if(r.prefillCase!=null&&r.prefillCase.gdnSelect!=0){
                requirePrefillEngineEnvironment(env,nativeDir.getPath());
                put(receipt,"prefill_engine_environment_contract","hepta.prefill-no-inherited-engine-overrides.v1");
            }
            if(task!=null){
                if(task.session==null){
                    process=builder.start();task.owner.child.set(process);
                    task.cancellation.attach(process,task.generation(),task.taskId);
                    task.session=new WarmProcessSession(process,task.generation(),task.taskId,task.cancellation);
                }else process=task.owner.child.get();
                h.child.set(process);
                if(h.isCancellationRequested()||task.ending.get())task.session.cancel();
                warmReply=task.session.exchange(h.runId,r.maxTokens,r.timeoutMs);
                put(receipt,"request_sequence",warmReply.sequence);
                put(receipt,"worker_pid",task.session.workerPid());
                status="request_returned";
            }else{
            process = builder.start(); h.child.set(process);
            h.ownedCancellation.attach(process,h.runId,h.runId);
            put(receipt, "process_started", true);
            status = "running";
            long launched = SystemClock.elapsedRealtime();
            while (true) {
                if (process.waitFor(200, TimeUnit.MILLISECONDS)) { exit = process.exitValue(); observed = true; break; }
                long now = SystemClock.elapsedRealtime();
                if (now - launched > r.timeoutMs + 2000) timedOut = true;
                if (h.isCancellationRequested() || timedOut) {
                    OwnedWorkerCancellation.Exit stopped=cancelSingleRequest(h,process);
                    observed=stopped.observed;exit=stopped.code;forceSent=stopped.forceSent;
                    if(!observed)status="termination_unknown";
                    break;
                }
            }
            }
            if(rawFile.isFile()){
                rawBytes=task==null?readBounded(rawFile,OUTPUT_LIMIT):MobiMindPrivateFiles.read(rawFile,OUTPUT_LIMIT,true).bytes;
                raw=new String(rawBytes,StandardCharsets.UTF_8);
            }
            if(resultFile.isFile())nativeResult=new JSONObject(new String(task==null?readBounded(resultFile,OUTPUT_LIMIT):
                MobiMindPrivateFiles.read(resultFile,OUTPUT_LIMIT,true).bytes,StandardCharsets.UTF_8));
            // The native deadline precedes the outer watchdog by two seconds.
            // Its owned exit/identity-bound deadline must retain timeout status.
            if (exit != null && exit == 124) timedOut = true;
            if ((task==null?"hepta.geniex-once.result.v1":"hepta.geniex-task-request.result.v1").equals(nativeResult.optString("schema"))
                    && h.runId.equals(nativeResult.optString("request_id"))
                    && LocalRuntimeConfig.RUNTIME.equals(nativeResult.optString("runtime"))
                    && nativeResult.optBoolean("deadline_observed", false)) timedOut = true;
            JSONObject nativeInputs=nativeResult.optJSONObject("input_sha256");
            boolean grammarBinding=nativeInputs!=null&&(r.controllerGrammar==null
                ?nativeInputs.has("grammar")&&nativeInputs.isNull("grammar")
                :r.controllerGrammar.sha256.equals(nativeInputs.optString("grammar")));
            put(receipt,"grammar_binding_valid",grammarBinding);
            boolean binding = (task==null?"hepta.geniex-once.result.v1":"hepta.geniex-task-request.result.v1").equals(nativeResult.optString("schema"))
                && h.runId.equals(nativeResult.optString("request_id"))
                && LocalRuntimeConfig.MODE.equals(nativeResult.optString("mode"))
                && LocalRuntimeConfig.RUNTIME.equals(nativeResult.optString("runtime"))
                && LocalRuntimeConfig.matchesSdkVersion(nativeResult.opt("sdk_version"))
                && LocalRuntimeConfig.SDK_COMMIT.equals(nativeResult.opt("sdk_source_commit"))
                && requestCompute.equals(nativeResult.optString("compute_requested"))
                && selectedModel.getPath().equals(nativeResult.optString("model_path"))
                && config.profile.id.equals(nativeResult.optString("model_profile"))
                && config.profile.sha256.equals(nativeResult.optString("model_sha256_verified"))
                && config.profile.architecture.equals(nativeResult.optString("model_architecture"))
                && config.profile.bytes==nativeResult.optLong("model_bytes_verified",-1)
                && nativeResult.optBoolean("model_metadata_unchanged",false)
                && nativeResult.has("chat_template_enable_thinking")&&!nativeResult.optBoolean("chat_template_enable_thinking",true)
                && nativeResult.has("automatic_cpu_fallback")&&!nativeResult.optBoolean("automatic_cpu_fallback",true)
                && nativeResult.optInt("n_ctx_create", 0) == config.contextTokens
                && requestDeviceMatches(r,config,nativeResult)
                && nativeBudgetValid(nativeResult, config, r.maxTokens)
                && grammarBinding
                && nativeInputs!=null&&sha256(r.prompt.getBytes(StandardCharsets.UTF_8)).equals(nativeInputs.optString("prompt"))
                && (system.isFile()?sha256(r.systemPrompt.getBytes(StandardCharsets.UTF_8)).equals(nativeInputs.optString("system"))
                    :nativeInputs.has("system")&&nativeInputs.isNull("system"))
                && !nativeResult.optBoolean("raw_text_truncated", true)
                && nativeResult.optBoolean("raw_text_utf8", false)
                && rawFile.isFile()
                && sha256(rawBytes).equals(nativeResult.optString("raw_text_sha256"))
                && rawBytes.length == nativeResult.optLong("raw_text_bytes", -1);
            if(task!=null)binding=binding&&warmReply!=null
                &&task.generation().equals(nativeResult.optString("worker_generation"))&&task.taskId.equals(nativeResult.optString("task_id"))
                &&warmReply.sequence==nativeResult.optInt("request_sequence",-1)
                &&task.session.workerPid()==nativeResult.optLong("pid",-1)
                &&nativeResult.optInt("model_hash_count",-1)==1&&nativeResult.optInt("model_create_count",-1)==1
                &&nativeResult.has("model_hash_performed_this_request")
                &&nativeResult.optBoolean("model_hash_performed_this_request",false)==(warmReply.sequence==1)
                &&nativeResult.optInt("sdk_init_count",-1)==1&&nativeResult.optInt("model_reset_count",-1)==warmReply.sequence
                &&nativeResult.optInt("model_reset_rc",-1)==0&&nativeResult.optInt("request_status",-1)==0
                &&nativeResult.optBoolean("worker_retained",false)&&!nativeResult.optBoolean("process_exit_observed",true)
                &&nativeResult.has("worker_exit_status_planned")&&nativeResult.isNull("worker_exit_status_planned");
            if(r.prefillCase!=null){boolean diagnosticBound=readPrefillEvidence(r,config,h.runId,run,nativeResult,receipt);
                binding=binding&&diagnosticBound;}
            put(receipt, "native_result_binding_valid", binding);
            put(receipt, "runtime_device_selection_valid", requestDeviceMatches(r,config,nativeResult));
            put(receipt, "device_resolved", nativeResult.opt("device_resolved"));
            put(receipt, "native_context_budget_valid", nativeBudgetValid(nativeResult, config, r.maxTokens));
            complete = (task==null?(observed && exit != null && exit == 0):
                (warmReply!=null&&!task.ending.get()&&process!=null&&process.isAlive())) && binding
                && nativeResult.optBoolean("generation_complete", false)
                && !h.isCancellationRequested() && !timedOut;
            if(complete&&toolExchange!=null){
                toolExchange.verifyNative(nativeResult,run);
                GeneralLfmToolProtocol.Decoded decoded=toolExchange.decode(raw,h.runId);
                byte[] normalized=decoded.normalized.getBytes(StandardCharsets.UTF_8);
                byte[] normalization=decoded.evidence().toString().getBytes(StandardCharsets.UTF_8);
                writePrivate(new File(run,"normalized-action.json"),normalized);
                writePrivate(new File(run,"tool-normalization.json"),normalization);
                put(receipt,toolExchange.metadataKey(),toolExchange.requestEvidence(run,decoded,normalization));
            }
            if (task!=null||observed) status = complete ? (task==null?"completed":"request_completed") : h.isCancellationRequested() ? "cancelled" : timedOut ? "timed_out" : "native_failed";
            if (!complete && error == null) error = nativeResult.optString("error", "native inference did not complete");
        } catch (Throwable e) {
            if(e instanceof WarmProcessSession.Failure){WarmProcessSession.Failure failure=(WarmProcessSession.Failure)e;
                timedOut=failure.timedOut;observed=failure.cleanup.exitObserved;exit=failure.cleanup.exitCode;forceSent=failure.cleanup.forceSent;}
            error = e.getClass().getSimpleName() + ": " + String.valueOf(e.getMessage());
            if(task!=null&&process!=null){
                task.cancellation.attach(process,task.generation(),task.taskId);
                task.owner.cancelForFailure();
                OwnedWorkerCancellation.Exit stopped=task.cancellation.awaitCancellation();
                observed=stopped.observed;exit=stopped.code;forceSent|=stopped.forceSent;
            }else if (process != null) {
                OwnedWorkerCancellation.Exit stopped=cancelSingleRequest(h,process);
                observed=stopped.observed;exit=stopped.code;forceSent|=stopped.forceSent;
            }
            if (process != null && !observed && !process.isAlive()) { observed = true; exit = process.exitValue(); }
            if (process != null && !observed) status = "termination_unknown";
            else if (process != null) status = h.isCancellationRequested() ? "cancelled" : "engine_failed";
            else if (h.isCancellationRequested()) status = "cancelled_before_start";
            complete = false;
        } finally {
            if(task!=null&&(h.isCancellationRequested()||task.ending.get())){complete=false;status="cancelled";}
            if(task==null&&h.isCancellationRequested()){
                complete=false;status=process==null?"cancelled_before_start":observed?"cancelled":"termination_unknown";
            }
            if(task==null&&singleRequestScope!=null){
                put(receipt,"single_request_force",singleRequestScope.singleRequestForceEvidence(h.runId));
                try{singleRequestScope.requireSingleRequestHelperExited();}
                catch(Exception unavailable){
                    singleRequestHelperExited=false;complete=false;status="termination_unknown";
                    put(receipt,"single_request_force_helper_error",unavailable.toString());
                }
                put(receipt,"single_request_force_helper_exit_known",singleRequestHelperExited);
            }
            if(task!=null&&!complete&&task.session!=null){
                task.owner.cancelForFailure();WarmProcessSession.Cleanup stopped=task.session.finish();
                observed=stopped.exitObserved;exit=stopped.exitCode;forceSent|=stopped.forceSent;
                if(!observed)status="termination_unknown";
            }
            // exchange throws before its success-only receipt read. Read a failed request only after physical exit.
            if(task!=null&&!complete&&observed&&process!=null&&task.session!=null){
                try{
                    File resultFile=new File(run,"native-result.json");
                    if(MobiMindPrivateFiles.exists(resultFile)){
                        MobiMindPrivateFiles.Read nativeRead=MobiMindPrivateFiles.read(resultFile,OUTPUT_LIMIT,true);
                        nativeResult=new JSONObject(new String(nativeRead.bytes,StandardCharsets.UTF_8));
                        put(receipt,"native_result_binding_valid",false);
                        if(exit!=null&&exit.intValue()==70&&!forceSent&&!timedOut){
                            try{contextBudgetFailure=readContextBudgetFailure(task,h,r,process,run,nativeRead.bytes,observed,exit,forceSent,timedOut);}
                            catch(Exception unavailable){contextBudgetFailure=null;put(receipt,"native_context_budget_failure_read_error",unavailable.toString());}
                            if(contextBudgetFailure==null)failedSdkProof=readSdkFailure(task,h,r,process,run,nativeRead.bytes,observed,exit,forceSent);
                        }
                        nativeRead.unchangedPath();
                    }
                }catch(Exception unavailable){failedSdkProof=null;contextBudgetFailure=null;put(receipt,"sdk_exception_failure_read_error",unavailable.toString());}
            }
            boolean callerCancellation=h.callerCancellationRequested();
            if(failedSdkProof!=null){
                complete=false;status=callerCancellation?"cancelled":"native_failed";
                error="sdk_cpp_exception ("+failedSdkProof.kind+")";
            }
            put(receipt,"native_context_budget_failure_binding_valid",false);
            put(receipt,"native_context_budget_failure",JSONObject.NULL);
            if(contextBudgetFailure!=null){
                try{
                    put(receipt,"native_context_budget_failure",contextBudgetFailure.audit());
                    put(receipt,"native_context_budget_failure_binding_valid",true);
                    complete=false;status=contextBudgetFailure.status(callerCancellation);
                    if(!callerCancellation){
                        put(receipt,"failure_transport_error",error==null?JSONObject.NULL:error);
                        error=contextBudgetFailure.message();
                    }
                }catch(Exception unavailable){
                    contextBudgetFailure=null;put(receipt,"native_context_budget_failure_binding_valid",false);
                    put(receipt,"native_context_budget_failure",JSONObject.NULL);
                    put(receipt,"native_context_budget_failure_read_error",unavailable.toString());
                }
            }
            put(receipt,"caller_cancellation_requested",callerCancellation);
            put(receipt,"sdk_exception_failure_binding_valid",failedSdkProof!=null);
            try{put(receipt,"sdk_exception_failure",failedSdkProof==null?JSONObject.NULL:failedSdkProof.audit());}
            catch(Exception unavailable){
                failedSdkProof=null;status=h.isCancellationRequested()?"cancelled":"engine_failed";
                put(receipt,"sdk_exception_failure_binding_valid",false);put(receipt,"sdk_exception_failure",JSONObject.NULL);
                put(receipt,"sdk_exception_failure_read_error",unavailable.toString());
            }
            try{
                ActivityManager.MemoryInfo after=memoryInfo();
                recordMemory(receipt,MemoryAvailability.read(after.availMem,after.totalMem,after.lowMemory),"after");
            }catch(Exception unavailable){put(receipt,"memory_after_error",unavailable.getClass().getSimpleName());}
            put(receipt, "status", status);
            put(receipt, "error", error == null ? JSONObject.NULL : error);
            put(receipt, "process_started", process != null);
            put(receipt, "process_exit_observed", observed);
            put(receipt, "exit_code", exit == null ? JSONObject.NULL : exit);
            put(receipt, "inference_completed", complete);
            put(receipt,"request_committed",task!=null&&complete);
            put(receipt, "cancel_requested", h.isCancellationRequested());
            put(receipt, "timeout_observed", timedOut);
            put(receipt, "force_destroy_sent", forceSent);
            if(task!=null)recordCancellation(receipt,task.cancellation);
            else if(h.ownedCancellation!=null)recordCancellation(receipt,h.ownedCancellation);
            put(receipt, "elapsed_ms", SystemClock.elapsedRealtime() - start);
            put(receipt, "native_receipt", nativeResult);
            put(receipt, "raw_text_file", new File(run, "raw-text.txt").getPath());
            put(receipt, "raw_text_sha256_read", failedSdkProof==null?sha256(raw.getBytes(StandardCharsets.UTF_8)):failedSdkProof.rawHash);
            try {
                File appReceipt=new File(run,"app-receipt.json");byte[] bytes=receipt.toString(2).getBytes(StandardCharsets.UTF_8);
                if(task==null)writePrivate(appReceipt,bytes);else MobiMindPrivateFiles.writeNew(appReceipt,bytes);
                if(failedSdkProof!=null){
                    byte[] persisted=MobiMindPrivateFiles.read(appReceipt,OUTPUT_LIMIT,true).bytes;
                    if(!Arrays.equals(bytes,persisted)||!currentSdkFailureOwner(task,h,process))
                        throw new IOException("failed SDK app receipt/owner changed");
                    task.failedSdk=new WarmSdkFailure(process,failedSdkProof,sha256(persisted));
                }
            }
            catch (Exception persistError) {
                put(receipt, "receipt_write_error", persistError.toString());
                if(task!=null){
                    complete=false;status="receipt_failed";put(receipt,"request_committed",false);put(receipt,"inference_completed",false);
                    task.owner.cancelForFailure();
                    if(task.session!=null){WarmProcessSession.Cleanup stopped=task.session.finish();observed=stopped.exitObserved;exit=stopped.exitCode;forceSent|=stopped.forceSent;}
                    if(!observed&&process!=null)status="termination_unknown";
                    put(receipt,"status",status);put(receipt,"process_exit_observed",observed);
                    put(receipt,"exit_code",exit==null?JSONObject.NULL:exit);put(receipt,"force_destroy_sent",forceSent);
                }
            }
            final boolean release = (process == null || observed)&&singleRequestHelperExited;
            if(task!=null){
                if(complete)task.acceptedRequests++;
                h.child.set(null);task.request.compareAndSet(h,null);
            }
            else if (release) { h.child.set(null); active.compareAndSet(h, null); PROCESS_ACTIVE.compareAndSet(h, null); }
            else {
                final Process stillOwned = process;
                final OwnedGenerationScope originalSingleScope=singleRequestScope;
                Thread watcher = new Thread(() -> reapSingleRequestAfterExit(h,stillOwned,originalSingleScope),
                        "local-model-owned-process-reaper");
                watcher.setDaemon(true); watcher.start();
            }
            lastResult = new Result(h.runId,status,raw,exit,observed,complete,nativeResult,receipt,run);
            try { listener.onFinished(lastResult); }
            catch (Throwable ignored) { /* A client callback cannot lose native process ownership. */ }
        }
    }

    /** Late ownership release only. It neither resubmits cancellation nor changes its original receipt. */
    private void reapSingleRequestAfterExit(RunHandle h,Process stillOwned,OwnedGenerationScope originalSingleScope) {
        try {
            if(stillOwned!=null)stillOwned.waitFor();
            if(originalSingleScope!=null)originalSingleScope.awaitSingleRequestHelperExitedForReaper();
        } catch(InterruptedException interrupted){Thread.currentThread().interrupt();return;}
        catch(Exception unknownHelper){return;}
        h.child.set(null);active.compareAndSet(h,null);PROCESS_ACTIVE.compareAndSet(h,null);
    }

    /** Explicit diagnostics never replace the ordinary or warm worker. */
    private static String prefillRunnerName(PrefillCase selected){
        if(selected==PrefillCase.GDN1_OPLOWER0_HTP)return "libhepta_diag_prefill_gdn1_oplower0.so";
        if(selected!=null&&selected.gdnSelect==1)return "libhepta_diag_prefill_gdn1.so";
        if(selected!=null&&selected.gdnSelect==2)return "libhepta_diag_prefill_gdn2.so";
        return "libhepta_local_runner.so";
    }
    private static String prefillRunnerSha(PrefillCase selected){
        if(selected==PrefillCase.GDN1_OPLOWER0_HTP)return "8b67fa97c39c0a177583c6cba0e1ce6bfc92990308ad03351a76b633799a8651";
        if(selected!=null&&selected.gdnSelect==1)return "3a1350b27e992c6ee32a997e9a7099d788540cffc328fceda80a54ed483a49b3";
        if(selected!=null&&selected.gdnSelect==2)return "a57fcc44ed1cb80186551a3ad7328a92af6b1c4ba48fe85c7f6ca4a2d462912b";
        return PREFILL_RUNNER_SHA256;
    }
    private static void requirePrefillRunnerIdentity(PrefillCase selected,byte[] bytes)throws IOException{
        if(selected==null||bytes==null||bytes.length!=(selected==PrefillCase.GDN1_OPLOWER0_HTP?137848:selected.gdnSelect==0?134616:136776)
                ||!prefillRunnerSha(selected).equals(sha256(bytes)))
            throw new IOException("installed diagnostic runner identity differs");
    }
    /** Exact readback of the selected compile-time experiment, not hardware proof. */
    private static boolean prefillOperatorMatches(PrefillCase selected,JSONObject value){
        if(selected==PrefillCase.GDN1_OPLOWER0_HTP)return prefillOpLowerZeroMatches(value);
        if(selected==null||selected.gdnSelect==0)return true;
        if(value==null||!"hepta.prefill-gdn-environment.v1".equals(value.optString("schema"))
                ||!Integer.valueOf(selected.gdnSelect).equals(value.opt("build_gdn_select"))
                ||!Boolean.TRUE.equals(value.opt("checked"))
                ||!value.has("previous_gdn_select")||!value.isNull("previous_gdn_select")
                ||!value.has("unchanged_ssm_environment")||!value.isNull("unchanged_ssm_environment")
                ||!Integer.valueOf(2).equals(value.opt("ssm_source_default_when_unset"))
                ||!Boolean.FALSE.equals(value.opt("ssm_environment_modified"))
                ||!Boolean.FALSE.equals(value.opt("mm_fwht_fa_modified_by_this_patch"))
                ||!Boolean.FALSE.equals(value.opt("device_execution_proven")))return false;
        if("cpu".equals(selected.compute()))
            return Boolean.FALSE.equals(value.opt("applied_before_plugin"))
                    &&value.has("gdn_select_readback")&&value.isNull("gdn_select_readback");
        return Boolean.TRUE.equals(value.opt("applied_before_plugin"))
                &&Integer.valueOf(selected.gdnSelect).equals(value.opt("gdn_select_readback"));
    }

    /** Environment-only evidence; it neither asserts all-F32 math nor hardware execution. */
    private static boolean prefillOpLowerZeroMatches(JSONObject value){
        return value!=null&&"hepta.prefill-gdn-oplower-environment.v1".equals(value.optString("schema"))
                &&Integer.valueOf(1).equals(value.opt("build_gdn_select"))
                &&Boolean.TRUE.equals(value.opt("checked"))
                &&Boolean.TRUE.equals(value.opt("applied_before_plugin"))
                &&Integer.valueOf(1).equals(value.opt("gdn_select_readback"))
                &&value.has("previous_gdn_select")&&value.isNull("previous_gdn_select")
                &&value.has("unchanged_ssm_environment")&&value.isNull("unchanged_ssm_environment")
                &&Integer.valueOf(2).equals(value.opt("ssm_source_default_when_unset"))
                &&Boolean.FALSE.equals(value.opt("ssm_environment_modified"))
                &&Boolean.FALSE.equals(value.opt("mm_fwht_fa_modified_by_this_patch"))
                &&Boolean.FALSE.equals(value.opt("device_execution_proven"))
                &&Integer.valueOf(0).equals(value.opt("build_oplower_select"))
                &&value.has("previous_oplower")&&value.isNull("previous_oplower")
                &&Integer.valueOf(0).equals(value.opt("oplower_set_rc"))
                &&Integer.valueOf(0).equals(value.opt("oplower_readback_before_plugin"))
                &&Integer.valueOf(0).equals(value.opt("oplower_readback_at_metadata"))
                &&Integer.valueOf(1).equals(value.opt("oplower_source_default_when_unset"))
                &&Boolean.TRUE.equals(value.opt("inherited_engine_overrides_rejected"));
    }

    /** Diagnostic-only preflight: reject inherited engine overrides, do not clear them. */
    private static void requirePrefillEngineEnvironment(Map<String,String> env,String nativeDirectory)throws IOException{
        if(env==null||nativeDirectory==null||!nativeDirectory.startsWith("/"))
            throw new IOException("diagnostic environment is unavailable");
        for(String key:env.keySet()){
            if(key==null||key.startsWith("GGML_")||key.startsWith("LLAMA_")||"LD_PRELOAD".equals(key)
                    ||key.startsWith("GENIEX_")&&!"GENIEX_PLUGIN_PATH".equals(key))
                throw new IOException("diagnostic environment has an inherited engine override");
        }
        if(!nativeDirectory.equals(env.get("GENIEX_PLUGIN_PATH"))
                ||!nativeDirectory.equals(env.get("HEPTA_LOCAL_NATIVE_LIB_DIR"))
                ||!(nativeDirectory+":/vendor/lib64").equals(env.get("LD_LIBRARY_PATH"))
                ||!(nativeDirectory+";/vendor/lib/rfsa/adsp;/system/lib/rfsa/adsp;/dsp").equals(env.get("ADSP_LIBRARY_PATH")))
            throw new IOException("diagnostic environment differs from the installed native directory");
    }

    private static void requirePrefillRequest(Request request,LocalRuntimeConfig config,WarmTask task)throws IOException{
        if(request.prefillCase==null)return;
        if(task!=null||config.profile!=ModelProfile.QWEN35_4B||!"npu".equals(config.compute)
                ||config.contextTokens!=8192||config.threads!=4||config.visualObservationOnly
                ||request.imageOrNull!=null||request.controllerGrammar!=null
                ||request.maxTokens!=64||request.timeoutMs!=120000L
                ||!PREFILL_PROMPT.equals(request.prompt)||!PREFILL_SYSTEM.equals(request.systemPrompt))
            throw new IOException("diagnostic requires the saved Qwen3.5-4B NPU/8192/4 and fixed owned-once request; no settings change");
    }
    private static boolean requestDeviceMatches(Request request,LocalRuntimeConfig config,JSONObject nativeResult){
        if(request.prefillCase!=null&&"cpu".equals(request.prefillCase.compute()))
            return nativeResult.has("device_resolved")&&nativeResult.isNull("device_resolved")
                    &&nativeResult.has("device_warning")&&nativeResult.isNull("device_warning")
                    &&nativeResult.has("n_gpu_layers_create")&&nativeResult.optInt("n_gpu_layers_create",-1)==0;
        return config.matchesResolvedDevice(nativeResult.optString("device_resolved"),
                !nativeResult.has("device_warning")||!nativeResult.isNull("device_warning"),
                nativeResult.optInt("n_gpu_layers_create",0));
    }
    /** Binds saved diagnostics only. It never marks numerical equivalence or authorizes an action. */
    private static boolean readPrefillEvidence(Request request,LocalRuntimeConfig config,String runId,File run,
            JSONObject nativeResult,JSONObject receipt){
        if(request.prefillCase==null)return true;
        put(receipt,"prefill_diagnostic_only",true);put(receipt,"prefill_numerical_equivalence_verified",false);
        try{
            MobiMindPrivateFiles.Read metadata=MobiMindPrivateFiles.read(new File(run,"prefill-logits.json"),65536,true);
            JSONObject value=new JSONObject(new String(metadata.bytes,StandardCharsets.UTF_8));
            put(receipt,"prefill_metadata",value);put(receipt,"prefill_metadata_sha256",sha256(metadata.bytes));
            put(receipt,"prefill_metadata_bytes",metadata.bytes.length);
            MobiMindPrivateFiles.Read logits=MobiMindPrivateFiles.read(new File(run,"prefill-logits.f32"),OUTPUT_LIMIT,true);
            JSONObject budget=nativeResult.optJSONObject("prompt_budget");
            int width=value.optInt("row_width",-1),nonfinite=0;
            java.nio.ByteBuffer data=java.nio.ByteBuffer.wrap(logits.bytes).order(java.nio.ByteOrder.LITTLE_ENDIAN);
            while(data.remaining()>=4){float sample=data.getFloat();if(Float.isNaN(sample)||Float.isInfinite(sample))nonfinite++;}
            boolean operatorBound=prefillOperatorMatches(request.prefillCase,value.optJSONObject("operator_triage"));
            if(request.prefillCase.gdnSelect!=0)put(receipt,"prefill_operator_binding_valid",operatorBound);
            boolean bound=operatorBound&&"hepta.prefill-boundary-diagnostic.v1".equals(value.optString("schema"))
                    &&runId.equals(value.optString("request_id"))&&request.prefillCase.id.equals(value.optString("case"))
                    &&request.prefillCase.compute().equals(value.optString("compute"))
                    &&config.profile.id.equals(value.optString("model_profile"))&&config.profile.sha256.equals(value.optString("model_sha256"))
                    &&value.optInt("requested_n_batch",-1)==0
                    &&value.optInt("requested_n_ubatch",-1)==request.prefillCase.requestedUbatch
                    &&Boolean.TRUE.equals(value.opt("actual_params_observed"))&&value.optInt("context_blocks",0)>0
                    &&value.optInt("actual_n_batch",0)>0&&value.optInt("actual_n_ubatch",0)>0
                    &&value.optInt("actual_n_ubatch",0)<=value.optInt("actual_n_batch",0)
                    &&value.optInt("input_ids_count",0)>32&&budget!=null
                    &&value.optInt("input_ids_count",-1)==budget.optInt("input_ids_count",-2)
                    &&value.optString("input_ids_sha256").matches("[0-9a-f]{64}")
                    &&value.optString("input_ids_sha256").equals(budget.optString("input_ids_sha256"))
                    &&value.optInt("forward_calls",-1)==1&&Boolean.FALSE.equals(value.opt("all_positions"))
                    &&value.optInt("top_n",-1)==0&&value.optInt("forward_rc",-1)==0
                    &&Boolean.TRUE.equals(value.opt("shape_valid"))&&value.optInt("n_rows",-1)==1
                    &&width>0&&width==value.optInt("vocab_size",-1)&&4L*width==logits.bytes.length
                    &&Boolean.TRUE.equals(value.opt("logits_published"))&&value.optLong("logits_bytes",-1)==logits.bytes.length
                    &&sha256(logits.bytes).equals(value.optString("logits_sha256"))
                    &&value.optLong("nonfinite_count",-1)==nonfinite
                    &&"IEEE754-float32-little-endian".equals(value.optString("logits_encoding"))
                    &&Boolean.TRUE.equals(value.opt("diagnostic_only"))&&Boolean.FALSE.equals(value.opt("business_action_authorized"))
                    &&Boolean.TRUE.equals(value.opt("does_not_prove_worker_exit_or_cleanup"));
            metadata.unchangedPath();logits.unchangedPath();
            put(receipt,"prefill_logits_sha256",sha256(logits.bytes));put(receipt,"prefill_logits_bytes",logits.bytes.length);
            put(receipt,"prefill_nonfinite_count_independently_read",nonfinite);
            put(receipt,"prefill_evidence_binding_valid",bound);return bound;
        }catch(Exception unavailable){
            put(receipt,"prefill_evidence_binding_valid",false);put(receipt,"prefill_evidence_error",unavailable.toString());return false;
        }
    }

    private static boolean nativeBudgetValid(JSONObject nativeResult, LocalRuntimeConfig config, int generation) {
        JSONObject budget = nativeResult.optJSONObject("prompt_budget");
        if (budget == null) return false;
        Map<String,Object> fields=new java.util.HashMap<>();
        Iterator<String> names=budget.keys();while(names.hasNext()){String key=names.next();fields.put(key,budget.opt(key));}
        JSONObject profile=nativeResult.optJSONObject("profile");
        if(profile==null)return false;
        Map<String,Object> sdkProfile=new java.util.HashMap<>();
        sdkProfile.put("total_prompt_tokens",profile.opt("total_prompt_tokens"));
        sdkProfile.put("prompt_tokens",profile.opt("prompt_tokens"));
        JSONObject sampler=nativeResult.optJSONObject("sampler_requested");
        Object setFields=sampler==null?null:sampler.opt("set_fields");
        return (setFields instanceof Integer||setFields instanceof Long)&&((Number)setFields).longValue()==255
                &&NativeBudgetVerifier.validProfile(fields,config,generation,sdkProfile);
    }

    private static void recordMemory(JSONObject receipt,MemoryAvailability value,String phase){
        put(receipt,"available_memory_"+phase+"_bytes",value.availableBytes);
        put(receipt,"available_memory_"+phase+"_source",value.source);
        put(receipt,"activity_manager_available_"+phase+"_bytes",value.activityManagerAvailable);
        put(receipt,"activity_manager_total_"+phase+"_bytes",value.activityManagerTotal);
        put(receipt,"activity_manager_low_memory_"+phase,value.lowMemory);
        put(receipt,"kernel_memavailable_"+phase+"_bytes",value.kernelAvailable==null?JSONObject.NULL:value.kernelAvailable);
        put(receipt,"kernel_memtotal_"+phase+"_bytes",value.kernelTotal==null?JSONObject.NULL:value.kernelTotal);
        put(receipt,"kernel_memory_"+phase+"_status",value.kernelStatus);
        put(receipt,"kernel_memory_"+phase+"_detail",value.detail==null?JSONObject.NULL:value.detail);
        put(receipt,"memory_measurement_"+phase+"_valid",value.measurementValid);
    }

    private static void validateText(String text, boolean required) throws IOException {
        if (text == null || text.isEmpty()) { if (required) throw new IOException("prompt is empty"); return; }
        if (text.indexOf('\0') >= 0 || text.getBytes(StandardCharsets.UTF_8).length > TEXT_LIMIT)
            throw new IOException("text exceeds 65536 UTF-8 bytes or contains NUL");
        try { ConservativeTokenBudget.bytesUpper(text); }
        catch (IllegalArgumentException invalid) { throw new IOException("invalid Unicode prompt", invalid); }
    }
    private static void privateDirectory(File dir) throws Exception {
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException("cannot create private directory " + dir);
        Os.chmod(dir.getPath(), 0700);
    }
    private static void writePrivate(File file, byte[] data) throws IOException {
        try (FileOutputStream out = new FileOutputStream(file, false)) { out.write(data); out.getFD().sync(); }
        try { Os.chmod(file.getPath(), 0600); } catch (Exception e) { throw new IOException(e); }
    }
    private static byte[] readBounded(File file, int maximum) throws IOException {
        if (!file.isFile() || file.length() > maximum) throw new IOException("file missing or above bound: " + file.getName());
        try (InputStream in = new FileInputStream(file); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int n;
            while ((n = in.read(buffer)) != -1) {
                if (out.size() + n > maximum) throw new IOException("file grew beyond bound");
                out.write(buffer, 0, n);
            }
            return out.toByteArray();
        }
    }
    private static String sha256(byte[] bytes) {
        try {
            byte[] hash = MessageDigest.getInstance("SHA-256").digest(bytes);
            StringBuilder result = new StringBuilder(64);
            for (byte b : hash) result.append(String.format(Locale.US, "%02x", b & 255));
            return result.toString();
        } catch (Exception e) { throw new IllegalStateException(e); }
    }
    private static void put(JSONObject target, String key, Object value) {
        try { target.put(key, value); } catch (Exception e) { throw new IllegalStateException(e); }
    }
    @Override public synchronized void close() {
        if (closed.compareAndSet(false, true)) {
            try{
                RunHandle h = active.get(); if (h != null) h.cancel();
                WarmTask task=warmActive.get();
                if(task!=null){
                    task.ending.set(true);
                    submitWarmFinisher(task);
                }
            }finally{executor.shutdown();}
        }
    }
}
