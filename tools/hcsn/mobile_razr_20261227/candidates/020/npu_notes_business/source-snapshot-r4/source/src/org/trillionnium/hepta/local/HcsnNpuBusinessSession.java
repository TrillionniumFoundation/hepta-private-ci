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
import org.trillionnium.hepta.hcsn.HcsnStep;
import org.trillionnium.hepta.hcsn.hia.HiaCheckedRetireDrainNpuBusinessProvider;
import org.trillionnium.hepta.hcsn.hia.HiaTensorGate;

/** Original-task NPU numeric session. A result is a candidate, never an input grant or a state commit. */
final class HcsnNpuBusinessSession {
    static final String SCHEMA="hepta.hcsn-npu-business-session.v1";
    private final Context context;
    private final HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask original;
    private final HcsnQnnRetireDrainBusinessEngine engine;
    private final File directory;
    private final String parentIdentity;
    private final Thread owner=Thread.currentThread();
    private HiaCheckedRetireDrainNpuBusinessProvider gate;
    private boolean openAttempted,opened,closed;
    private int forwards;
    private long lastDeadline,lastCompleted;
    private JSONObject openRef,probeRef,lastForwardRef,cleanupRef;
    private float[] lastInput,lastParent,lastState,lastHeads;
    private byte[] cleanupBytes;
    HcsnNpuBusinessSession(Context context,HiaCheckedRetireDrainNpuBusinessProvider.CurrentTask original,
            HcsnModel model,long taskDeadline,File parent,JSONObject identity)throws Exception{
        if(context==null||original==null||model==null||identity==null)
            throw new IllegalArgumentException("original NPU business session required");
        this.context=context;this.original=original;parentIdentity=identity.toString();
        directory=MobiMindPrivateFiles.directory(new File(parent,"npu-business"),true);
        engine=HcsnQnnRetireDrainBusinessEngine.createBusiness(original,model,taskDeadline);
    }
    private static void need(boolean ok,String why){if(!ok)throw new IllegalStateException("NPU business: "+why);}
    private void owner(){need(Thread.currentThread()==owner,"original owner thread required");}
    private void current(long deadline)throws Exception{owner();need(!closed,"session closed");original.requireCurrent(deadline);}
    private JSONObject identity()throws Exception{
        JSONObject out=new JSONObject(parentIdentity).put("schema",SCHEMA)
                .put("compute","npu").put("backend",HcsnNpuBusinessConfig.BACKEND)
                .put("provider",HcsnNpuBusinessConfig.PROVIDER).put("cancellation_mode","retire-and-drain")
                .put("selected_numeric_backend_for_business",true).put("host_selector_required",false)
                .put("numeric_state_committed_by_provider",false).put("grants_action_authority",false)
                .put("gpu_forward_calls",0).put("cpu_fallback",false).put("deadline_guarantees_call_return",false)
                .put("app_uid",Process.myUid()).put("app_pid",Process.myPid())
                .put("native_library_sha256",HiaCheckedRetireDrainNpuBusinessProvider.NATIVE_LIBRARY_SHA256)
                .put("artifact_manifest_sha256",HcsnNpuBusinessConfig.ARTIFACT_MANIFEST_SHA256)
                .put("native_component_schema",HcsnNpuBusinessConfig.NATIVE_SCHEMA)
                .put("native_component_does_not_qualify_application",true);
        HcsnQnnAppArtifacts artifacts=engine.artifacts();
        if(artifacts!=null)out.put("installed_apk_sha256",artifacts.apkSha256).put("app_process_name",artifacts.processName);
        return out;
    }
    private static JSONArray values(float[] a)throws Exception{JSONArray out=new JSONArray();for(float v:a)out.put((double)v);return out;}
    private static JSONObject numeric(float[] input,float[] parent,HcsnStep step)throws Exception{
        return new JSONObject().put("features",values(input)).put("parent_state",values(parent))
                .put("next_state",values(step.state)).put("heads",values(step.heads))
                .put("features_sha256",HcsnModel.floatHash(input)).put("parent_state_sha256",HcsnModel.floatHash(parent))
                .put("next_state_sha256",HcsnModel.floatHash(step.state)).put("heads_sha256",HcsnModel.floatHash(step.heads));
    }
    private JSONObject record(String name,byte[] bytes)throws Exception{
        need(bytes.length>0&&bytes.length<=1024*1024,"bounded original receipt required");
        File file=new File(directory,name);MobiMindPrivateFiles.writeNew(file,bytes);
        byte[] saved=MobiMindPrivateFiles.read(file,1024*1024,true).bytes;
        need(Arrays.equals(bytes,saved),"receipt readback changed");
        return new JSONObject().put("path",file.getAbsolutePath()).put("bytes",bytes.length).put("sha256",HcsnModel.hash(bytes));
    }
    private JSONObject record(String name,JSONObject value)throws Exception{return record(name,value.toString().getBytes(StandardCharsets.UTF_8));}
    private JSONObject nativeRecord(String name,String raw)throws Exception{
        need(raw!=null,"same-call native receipt absent");return record(name,raw.getBytes(StandardCharsets.UTF_8));
    }
    private Exception failure(String stage,Exception failure,String raw){
        String description=null;
        try{
            JSONObject rawRef=raw==null?null:nativeRecord(stage+"-FAILURE.native.json",raw);
            if(raw!=null)description=HcsnQnnFailureSummary.describe(new JSONObject(raw),HcsnNpuBusinessConfig.NATIVE_SCHEMA);
            record(stage+"-FAILURE.json",identity().put("stage",stage.toLowerCase(Locale.ROOT)+"_failed")
                    .put("passed",false).put("native_failure",rawRef==null?JSONObject.NULL:rawRef)
                    .put("failure_class",failure.getClass().getName()).put("error",failure.toString())
                    .put("original_native_failure_summary",description==null?JSONObject.NULL:description));
        }catch(Exception evidenceFailure){failure.addSuppressed(evidenceFailure);}
        return description==null?failure:new IllegalStateException(description,failure);
    }
    void open(long deadline)throws Exception{
        current(deadline);need(!openAttempted,"initialization cannot repeat");openAttempted=true;
        long began=SystemClock.elapsedRealtime();
        try{
            engine.open(context,deadline);current(deadline);
            openRef=nativeRecord("OPEN.native.json",engine.openReceipt());
            gate=new HiaCheckedRetireDrainNpuBusinessProvider(original,engine,SystemClock::elapsedRealtime);
            float[] input=new float[32];input[31]=1f;float[] parent=HcsnModel.initialState();
            HiaCheckedRetireDrainNpuBusinessProvider.Result probe=gate.step(input,parent,deadline);current(deadline);
            JSONObject raw=nativeRecord("PROBE.native.json",probe.nativeEvidenceJson);
            probeRef=record("PROBE.json",identity().put("stage","readiness_probe_completed").put("probe",true)
                    .put("state_committed",false).put("native",raw).put("numeric",numeric(input,parent,probe.step))
                    .put("operation_deadline_elapsed_ms",deadline));
            record("OPEN.json",identity().put("stage","ready_after_actual_npu_probe").put("passed",true)
                    .put("native_open",openRef).put("readiness_probe",probeRef).put("probe_state_committed",false)
                    .put("began_elapsed_ms",began).put("ready_elapsed_ms",SystemClock.elapsedRealtime())
                    .put("operation_deadline_elapsed_ms",deadline).put("native_hia_tensor_guard",hiaEvidence()));
            current(deadline);opened=true;
        }catch(Exception failed){throw failure("OPEN",failed,engine.lastStepReceipt()!=null?engine.lastStepReceipt():engine.openReceipt());}
    }
    HcsnStep forward(float[] features,float[] parent,long deadline)throws Exception{
        current(deadline);need(opened&&gate!=null,"original NPU readiness incomplete");
        float[] input=features.clone(),before=parent.clone();long began=SystemClock.elapsedRealtime();
        try{
            HiaCheckedRetireDrainNpuBusinessProvider.Result result=gate.step(input,before,deadline);current(deadline);
            int sequence=forwards+1;String name=String.format(Locale.ROOT,"FORWARD-%06d",sequence);
            JSONObject raw=nativeRecord(name+".native.json",result.nativeEvidenceJson);
            JSONObject ref=record(name+".json",identity().put("stage","business_forward_completed").put("probe",false)
                    .put("sequence",sequence).put("native",raw).put("numeric",numeric(input,before,result.step))
                    .put("began_elapsed_ms",began).put("completed_elapsed_ms",SystemClock.elapsedRealtime())
                    .put("operation_deadline_elapsed_ms",deadline).put("native_hia_tensor_guard",hiaEvidence()));
            current(deadline);forwards=sequence;lastForwardRef=ref;lastDeadline=deadline;lastCompleted=SystemClock.elapsedRealtime();
            lastInput=input.clone();lastParent=before.clone();lastState=result.step.state.clone();lastHeads=result.step.heads.clone();
            return new HcsnStep(lastState,lastHeads,result.step.elapsedNanos);
        }catch(Exception failed){throw failure("FORWARD",failed,engine.lastStepReceipt());}
    }
    JSONObject forwardReference(float[] features,float[] parent,HcsnStep step,long deadline)throws Exception{
        current(Math.min(deadline,lastDeadline));need(lastForwardRef!=null&&Arrays.equals(features,lastInput)&&Arrays.equals(parent,lastParent)
                &&Arrays.equals(step.state,lastState)&&Arrays.equals(step.heads,lastHeads),"only the exact returned NPU candidate may be referenced");
        return new JSONObject(lastForwardRef.toString()).put("sequence",forwards).put("compute","npu")
                .put("parent_state_sha256",HcsnModel.floatHash(lastParent)).put("next_state_sha256",HcsnModel.floatHash(lastState))
                .put("features_sha256",HcsnModel.floatHash(lastInput)).put("heads_sha256",HcsnModel.floatHash(lastHeads))
                .put("operation_deadline_elapsed_ms",lastDeadline).put("completed_elapsed_ms",lastCompleted);
    }
    JSONObject readyEvidence()throws Exception{
        owner();need(opened&&openRef!=null&&probeRef!=null,"NPU readiness references absent");
        return identity().put("native_open",new JSONObject(openRef.toString())).put("readiness_probe",new JSONObject(probeRef.toString()));
    }
    JSONObject hiaEvidence()throws Exception{
        return new JSONObject().put("schema","hepta.native-hia-npu-business-provider.v1")
                .put("core_sha256",HiaTensorGate.CORE_SHA256).put("library_sha256",HiaTensorGate.LIBRARY_SHA256)
                .put("loaded_code_sha256",HiaTensorGate.CODE_SHA256).put("guard_present",gate!=null)
                .put("attempted_npu_forwards",gate==null?0L:gate.attemptedForwards())
                .put("input_guard_calls",gate==null?0L:gate.inputGuardCalls()).put("output_guard_calls",gate==null?0L:gate.outputGuardCalls())
                .put("model_rewritten_in_hia",false).put("numeric_state_committed",false).put("grants_action_authority",false);
    }
    void cancel()throws Exception{engine.cancel();}
    void close()throws Exception{
        owner();if(closed)return;
        engine.close();need(engine.cleanupKnown(),"native cleanup remains unknown");
        if(cleanupBytes==null){
            JSONObject nativeCleanup=engine.cleanupReceipt()==null?null:nativeRecord("CLEANUP.native.json",engine.cleanupReceipt());
            JSONObject cancellation=engine.cancelReceipt()==null?null:nativeRecord("CANCEL.native.json",engine.cancelReceipt());
            cleanupBytes=identity().put("stage","business_cleanup_completed").put("cleanup_known",true)
                    .put("native_allocation_attempted",engine.allocationAttempted()).put("native_cleanup",nativeCleanup==null?JSONObject.NULL:nativeCleanup)
                    .put("native_cancel",cancellation==null?JSONObject.NULL:cancellation).put("forward_count",forwards)
                    .put("native_hia_tensor_guard",hiaEvidence()).put("ended_elapsed_ms",SystemClock.elapsedRealtime())
                    .toString().getBytes(StandardCharsets.UTF_8);
        }
        File target=new File(directory,"CLEANUP.json");
        if(MobiMindPrivateFiles.exists(target))need(Arrays.equals(cleanupBytes,MobiMindPrivateFiles.read(target,1024*1024,true).bytes),"cleanup bytes changed");
        else record("CLEANUP.json",cleanupBytes);
        cleanupRef=new JSONObject().put("path",target.getAbsolutePath()).put("bytes",cleanupBytes.length).put("sha256",HcsnModel.hash(cleanupBytes));
        closed=true;
    }
    JSONObject cleanupEvidence()throws Exception{owner();need(closed&&cleanupRef!=null,"cleanup receipt unavailable");return new JSONObject(cleanupRef.toString());}
}
