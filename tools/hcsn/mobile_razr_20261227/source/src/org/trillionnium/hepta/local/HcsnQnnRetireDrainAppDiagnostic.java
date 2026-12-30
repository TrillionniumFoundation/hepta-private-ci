package org.trillionnium.hepta.local;

import android.content.Context;
import android.os.Process;
import android.os.SystemClock;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.Locale;
import org.json.JSONArray;
import org.json.JSONObject;
import org.trillionnium.hepta.hcsn.HcsnModel;
import org.trillionnium.hepta.hcsn.HcsnRetireDrainNpuSelector;
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedHcsnProvider;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuProvider;
import org.trillionnium.hepta.hcsn.hia.HiaTensorGate;

/** Explicit retire-and-drain task-bound numeric diagnostic. The original GLES result remains selected. */
final class HcsnQnnRetireDrainAppDiagnostic {
    private static final String SCHEMA="hepta.hcsn-qnn-app-diagnostic-request.v2";
    private final Context context;
    private final LocalInference.CurrentTask exact;
    private final HiaCheckedRetireDrainNpuProvider.CurrentTask current;
    private final File request,directory;
    private final byte[] originalRequest;
    private final String parentIdentity,mode;
    private final String selectorSha256,selectorNonce;
    private final HcsnQnnRetireDrainAppProvider engine;
    private HiaCheckedRetireDrainNpuProvider hia;
    private int sequence;
    private boolean openAttempted,closed;
    private String cleanupRef;

    private HcsnQnnRetireDrainAppDiagnostic(Context context,LocalInference.CurrentTask exact,
            HiaCheckedRetireDrainNpuProvider.CurrentTask current,HcsnModel model,File request,byte[] bytes,
            File directory,String parentIdentity,String mode,String selectorSha,String selectorNonce,String expectedApkSha) {
        this.context=context;this.exact=exact;this.current=current;this.request=request;
        originalRequest=bytes.clone();this.directory=directory;this.parentIdentity=parentIdentity;this.mode=mode;
        this.selectorSha256=selectorSha;this.selectorNonce=selectorNonce;
        engine=HcsnQnnDiagnosticFactory.retireAndDrainDiagnostic(current,model,exact.taskDeadlineElapsedMillis,expectedApkSha);
    }
    private static void need(boolean value,String why){if(!value)throw new IllegalStateException("App NPU diagnostic: "+why);}
    static JSONObject requestTemplate(LocalInference.CurrentTask exact,JSONObject parent,HcsnRetireDrainNpuSelector selector)throws Exception {
        need(selector!=null,"explicit retire-and-drain selector required");String mode=selector.mode;
        need("probe".equals(mode)||"shadow".equals(mode),"unsupported diagnostic mode");
        return new JSONObject().put("schema",SCHEMA).put("task_id",exact.taskId)
                .put("owner_sha256",exact.ownerSha256).put("background_generation",exact.backgroundGeneration)
                .put("display_id",exact.displayId).put("display_lease_sha256",exact.displayLeaseSha256)
                .put("package_name",exact.packageName).put("runtime_generation",parent.getString("runtime_generation"))
                .put("runtime_config_sha256",parent.getString("runtime_config_sha256"))
                .put("model_sha256",HiaCheckedRetireDrainNpuProvider.CHECKPOINT).put("edit_epoch",1)
                .put("original_task_deadline_elapsed_ms",exact.taskDeadlineElapsedMillis)
                .put("mode",mode).put("cancel_mode",HcsnRetireDrainNpuSelector.CANCEL_MODE)
                .put("provider",HcsnRetireDrainNpuSelector.PROVIDER).put("provider_profile",HcsnRetireDrainNpuSelector.PROFILE)
                .put("native_receipt_schema",HcsnRetireDrainNpuSelector.NATIVE_SCHEMA)
                .put("native_library_sha256",HcsnRetireDrainNpuSelector.JNI_SHA256)
                .put("selector_nonce",selector.nonce).put("expected_app_apk_sha256",selector.apkSha256)
                .put("selected_for_business",false).put("numeric_state_committed",false).put("grants_action_authority",false);
    }
    static HcsnQnnRetireDrainAppDiagnostic admitted(Context context,LocalInference.CurrentTask exact,
            HiaCheckedRetireDrainNpuProvider.CurrentTask current,HcsnModel model,File parentDirectory,
            JSONObject parent,long deadline)throws Exception {
        current.requireCurrent(deadline);
        need(exact.ownerSha256.matches("[0-9a-f]{64}"),"original owner SHA required");
        File requests=new File(RuntimeConfigTransaction.contextFiles(context),"hcsn-npu-app-diagnostic-v2");
        File requested=new File(requests,exact.taskId+".json");
        File selectorFile=new File(requests,exact.ownerSha256+".selector.json");
        boolean hasTask=MobiMindPrivateFiles.exists(requested),hasSelector=MobiMindPrivateFiles.exists(selectorFile);
        if(!hasTask&&!hasSelector)return null;
        need(hasSelector&&!hasTask,"one-use selector required; orphan or duplicate task request refused");
        HcsnRetireDrainNpuSelector selector=null;byte[] selectorBytes=null;JSONObject claim=null;byte[] bytes;
        if(hasSelector){
            selectorBytes=MobiMindPrivateFiles.read(selectorFile,8192,true).bytes;
            selector=HcsnRetireDrainNpuSelector.parse(selectorBytes,exact.ownerSha256,exact.packageName,
                    parent.getString("runtime_generation"),parent.getString("runtime_config_sha256"),
                    SystemClock.elapsedRealtime());
            current.requireCurrent(deadline);
            bytes=requestTemplate(exact,parent,selector).toString().getBytes(StandardCharsets.UTF_8);
            long claimStarted=SystemClock.elapsedRealtime();
            need(claimStarted>=selector.createdElapsedMillis&&claimStarted<selector.expiresElapsedMillis,
                    "original opt-in expired before its one-use claim");
            claim=new JSONObject().put("schema","hepta.hcsn-qnn-app-selector-claim.v2")
                    .put("selector_sha256",HcsnModel.hash(selectorBytes)).put("selector_nonce",selector.nonce)
                    .put("original_task_request",new JSONObject(new String(bytes,StandardCharsets.UTF_8)))
                    .put("expected_app_apk_sha256",selector.apkSha256)
                    .put("cancel_mode",HcsnRetireDrainNpuSelector.CANCEL_MODE)
                    .put("provider",HcsnRetireDrainNpuSelector.PROVIDER)
                    .put("provider_profile",HcsnRetireDrainNpuSelector.PROFILE)
                    .put("native_receipt_schema",HcsnRetireDrainNpuSelector.NATIVE_SCHEMA)
                    .put("native_library_sha256",HcsnRetireDrainNpuSelector.JNI_SHA256)
                    .put("claimed_elapsed_ms",claimStarted)
                    .put("grants_action_authority",false).put("numeric_state_committed",false);
            // The existing global O_EXCL nonce ledger is shared with strict v1.
            // A nonce consumed under either mode cannot be replayed under the other mode.
            File claims=MobiMindPrivateFiles.directory(new File(RuntimeConfigTransaction.contextFiles(context),
                    "hcsn-npu-app-selector-claims-v1"),false);
            need(Arrays.equals(selectorBytes,MobiMindPrivateFiles.read(selectorFile,8192,true).bytes),
                    "original selector changed before its one-use claim");
            current.requireCurrent(deadline);
            MobiMindPrivateFiles.writeNew(new File(claims,selector.nonce+".json"),
                    claim.toString().getBytes(StandardCharsets.UTF_8));
            current.requireCurrent(deadline);
            need(SystemClock.elapsedRealtime()<selector.expiresElapsedMillis,"original opt-in expired while claiming");
            MobiMindPrivateFiles.writeNew(requested,bytes);
        }else throw new IllegalStateException("one-use selector absent");
        need(Arrays.equals(bytes,requestTemplate(exact,parent,selector).toString().getBytes(StandardCharsets.UTF_8)),
                "request does not exactly match the original task, explicit cancellation mode and native binding");
        String mode=selector.mode;
        current.requireCurrent(deadline);
        need(parentDirectory.getName().matches("[0-9a-f]{32}"),"original worker generation directory required");
        File npuParent=MobiMindPrivateFiles.directory(new File(RuntimeConfigTransaction.contextFiles(context),"hcsn-npu-app-runs-v2"),false);
        File target=MobiMindPrivateFiles.directory(new File(npuParent,parentDirectory.getName()),true);
        HcsnQnnRetireDrainAppDiagnostic result=new HcsnQnnRetireDrainAppDiagnostic(context,exact,current,model,requested,bytes,target,
                parent.toString(),mode,HcsnModel.hash(selectorBytes),selector.nonce,selector.apkSha256);
        if(selector!=null){
            JSONObject reference=result.raw("SELECTOR.original.json",new String(selectorBytes,StandardCharsets.UTF_8));
            result.record("SELECTOR-ADMISSION.json",claim.put("selector_original",reference));
        }
        current.requireCurrent(deadline);return result;
    }
    private void current(long deadline)throws Exception {
        current.requireCurrent(deadline);
        need(Arrays.equals(originalRequest,MobiMindPrivateFiles.read(request,8192,true).bytes),"original opt-in request changed");
        current.requireCurrent(deadline);
    }
    private JSONObject identity()throws Exception {
        HcsnQnnAppArtifacts artifacts=engine.artifacts();
        return new JSONObject().put("schema","hepta.hcsn-npu-app-diagnostic.v2")
                .put("task_id",exact.taskId).put("parent_gles_identity",new JSONObject(parentIdentity))
                .put("request_sha256",HcsnModel.hash(originalRequest)).put("mode",mode)
                .put("cancel_mode",HcsnRetireDrainNpuSelector.CANCEL_MODE)
                .put("provider",HcsnRetireDrainNpuSelector.PROVIDER)
                .put("native_receipt_schema",HcsnRetireDrainNpuSelector.NATIVE_SCHEMA)
                .put("expected_native_library_sha256",HcsnRetireDrainNpuSelector.JNI_SHA256)
                .put("deadline_guarantees_call_return",false).put("signal_abort_enabled",false)
                .put("selector_sha256",selectorSha256==null?JSONObject.NULL:selectorSha256)
                .put("selector_nonce",selectorNonce==null?JSONObject.NULL:selectorNonce)
                .put("compute","npu").put("provider_profile",HiaCheckedRetireDrainNpuProvider.PROFILE)
                .put("business_provider","Adreno-GLES31").put("selected_for_business",false)
                .put("numeric_state_committed",false).put("grants_action_authority",false)
                .put("cpu_fallback",false).put("uid",Process.myUid()).put("pid",Process.myPid())
                .put("owner_thread_id",Thread.currentThread().getId()).put("owner_tid",Process.myTid())
                .put("application_process_name",artifacts==null?JSONObject.NULL:artifacts.processName)
                .put("app_apk_sha256",artifacts==null?JSONObject.NULL:artifacts.apkSha256)
                .put("runtime_artifact_manifest_sha256",artifacts==null?JSONObject.NULL:artifacts.manifestSha256)
                .put("jni_sha256",artifacts==null?JSONObject.NULL:artifacts.identity.nativeLibrarySha256)
                .put("hia_core_sha256",HiaTensorGate.CORE_SHA256)
                .put("hia_library_sha256",HiaTensorGate.LIBRARY_SHA256)
                .put("hia_loaded_code_sha256",HiaTensorGate.CODE_SHA256)
                .put("hia_attempted_npu_forwards",hia==null?0L:hia.attemptedForwards())
                .put("hia_input_guard_calls",hia==null?0L:hia.inputGuardCalls())
                .put("hia_output_guard_calls",hia==null?0L:hia.outputGuardCalls());
    }
    private JSONObject raw(String name,String data)throws Exception {
        need(data!=null,"original native receipt absent");
        byte[] bytes=data.getBytes(StandardCharsets.UTF_8);need(bytes.length>0&&bytes.length<=1024*1024,"native receipt extent");
        MobiMindPrivateFiles.writeNew(new File(directory,name),bytes);
        return new JSONObject().put("name",name).put("bytes",bytes.length).put("sha256",HcsnModel.hash(bytes));
    }
    private void record(String name,JSONObject value)throws Exception {
        MobiMindPrivateFiles.writeNew(new File(directory,name),value.toString().getBytes(StandardCharsets.UTF_8));
    }
    void open(long deadline)throws Exception {
        current(deadline);need(!openAttempted,"diagnostic initialization cannot repeat");openAttempted=true;
        try{
            engine.open(context,deadline);current(deadline);
            hia=new HiaCheckedRetireDrainNpuProvider(current,engine,SystemClock::elapsedRealtime);
            JSONObject nativeRef=raw("OPEN.native.json",engine.openReceipt());
            record("OPEN.json",identity().put("stage","native_graph_ready").put("native_receipt",nativeRef)
                    .put("request_deadline_elapsed_ms",deadline));
            current(deadline);
        }catch(Exception failure){
            try{
                String nativeRaw=engine.openReceipt();
                JSONObject nativeRef=nativeRaw==null?null:raw("OPEN-FAILURE.native.json",nativeRaw);
                record("OPEN-FAILURE.json",identity().put("stage","native_open_failed")
                        .put("native_receipt",nativeRef==null?JSONObject.NULL:nativeRef)
                        .put("failure_class",failure.getClass().getName()).put("request_deadline_elapsed_ms",deadline));
            }catch(Exception evidenceFailure){failure.addSuppressed(evidenceFailure);}
            throw failure;
        }
    }

    private static JSONArray array(float[] values)throws Exception {
        JSONArray out=new JSONArray();for(float value:values)out.put((double)value);return out;
    }
    private static double difference(float[] expected,float[] actual) {
        need(expected.length==actual.length,"comparison extent differs");double largest=0;
        for(int i=0;i<expected.length;i++){
            need(HcsnModel.finite(expected[i])&&HcsnModel.finite(actual[i]),"comparison has nonfinite value");
            largest=Math.max(largest,Math.abs((double)expected[i]-(double)actual[i]));
        }return largest;
    }
    void compare(float[] input,float[] parent,HcsnStep selectedGpu,long deadline,boolean probe)throws Exception {
        if(!probe&&"probe".equals(mode))return;
        current(deadline);need(hia!=null,"native HIA provider not ready");
        final int item=++sequence;String name=String.format(Locale.ROOT,"FORWARD-%06d",item);
        float[] x=input.clone(),before=parent.clone();
        try{
            HiaCheckedRetireDrainNpuProvider.Result result=hia.step(x,before,deadline);current(deadline);
            double stateError=difference(selectedGpu.state,result.step.state);
            double headError=difference(selectedGpu.heads,result.step.heads);
            boolean numeric=stateError<=0.005&&headError<=0.02;
            JSONObject nativeRef=raw(name+".native.json",result.nativeEvidenceJson);
            record(name+".json",identity().put("stage",probe?"probe_compare_completed":"shadow_compare_completed")
                    .put("sequence",item).put("probe",probe).put("native_receipt",nativeRef)
                    .put("features_sha256",HcsnModel.floatHash(x)).put("original_parent_sha256",HcsnModel.floatHash(before))
                    .put("gpu_state_sha256",HcsnModel.floatHash(selectedGpu.state)).put("gpu_heads_sha256",HcsnModel.floatHash(selectedGpu.heads))
                    .put("npu_state_sha256",HcsnModel.floatHash(result.step.state)).put("npu_heads_sha256",HcsnModel.floatHash(result.step.heads))
                    .put("gpu_state",array(selectedGpu.state)).put("gpu_heads",array(selectedGpu.heads))
                    .put("npu_state",array(result.step.state)).put("npu_heads",array(result.step.heads))
                    .put("maximum_state_error",stateError).put("maximum_head_error",headError)
                    .put("state_absolute_tolerance",0.005).put("head_absolute_tolerance",0.02)
                    .put("numeric_comparison_passed",numeric).put("policy_equivalence_claimed",false)
                    .put("request_deadline_elapsed_ms",deadline));
            need(numeric,"fixed original GPU numeric tolerance exceeded");current(deadline);
        }catch(Exception failure){
            try{
                String nativeRaw=engine.lastStepReceipt();
                JSONObject nativeRef=nativeRaw==null?null:raw(name+"-FAILURE.native.json",nativeRaw);
                record(name+"-FAILURE.json",identity().put("stage","native_step_failed").put("sequence",item)
                        .put("native_receipt",nativeRef==null?JSONObject.NULL:nativeRef)
                        .put("failure_class",failure.getClass().getName()).put("request_deadline_elapsed_ms",deadline));
            }catch(Exception evidenceFailure){failure.addSuppressed(evidenceFailure);}
            throw failure;
        }
    }
    void cancel()throws Exception {engine.cancel();}
    void close()throws Exception {
        if(closed)return;
        engine.close();need(engine.cleanupKnown(),"native cleanup remains unknown");
        JSONObject cancelRef=engine.cancelReceipt()==null?null:raw("CANCEL.native.json",engine.cancelReceipt());
        JSONObject nativeRef=engine.cleanupReceipt()==null?null:raw("CLEANUP.native.json",engine.cleanupReceipt());
        JSONObject result=identity().put("stage","native_diagnostic_cleanup_completed").put("cleanup_known",true)
                .put("native_allocation_attempted",engine.allocationAttempted())
                .put("native_receipt",nativeRef==null?JSONObject.NULL:nativeRef)
                .put("cancel_receipt",cancelRef==null?JSONObject.NULL:cancelRef)
                .put("native_result_selected_for_business",false).put("ended_elapsed_ms",SystemClock.elapsedRealtime());
        byte[] bytes=result.toString().getBytes(StandardCharsets.UTF_8);
        MobiMindPrivateFiles.writeNew(new File(directory,"CLEANUP.json"),bytes);
        cleanupRef=new JSONObject().put("private_path","files/hcsn-npu-app-runs-v2/"+directory.getName()+"/CLEANUP.json")
                .put("bytes",bytes.length).put("sha256",HcsnModel.hash(bytes)).put("cleanup_known",true).toString();
        closed=true;
    }
    JSONObject cleanupEvidence()throws Exception {
        need(closed&&cleanupRef!=null,"native diagnostic cleanup record absent");return new JSONObject(cleanupRef);
    }
}
